/* What flesh needs from the system: starting programs with their input and output connected,
   and job control. See shell.blood. Each line has a process of its own, so nothing here is shared with
   the window. */
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

static volatile sig_atomic_t broke;
static int tty = -1, me, controls;
static struct termios usual, theirs;
static void on_int(int s) { broke = 1; }
/* The groups that this line left running with "&". They have no terminal to lose, so nothing else would tell them
   that the window has closed or that the line was stopped. One started with `nohup` goes on, as it should. */
enum { MOST_BEHIND = 256 };
static pid_t behind[MOST_BEHIND];
static volatile sig_atomic_t behinds;
static void hang_up(void) { for (int i = 0; i < behinds; i++) { kill(-behind[i], SIGHUP); kill(-behind[i], SIGCONT); } }
static void on_hup(int s) { hang_up(); kill(getpid(), SIGKILL); }
/* Adds a group to those, or forgets them all if it is 0. */
void marrow_sh_behind(int32_t group) {
    if (!controls) return;
    if (!group) behinds = 0;
    else if (group > 1 && behinds < MOST_BEHIND) { behind[behinds] = group; behinds++; }
}

static int keep(int fd) { /* out of the way of 0, 1 and 2, and closed in programs */
    if (fd < 0) return -errno;
    int n = fcntl(fd, F_DUPFD_CLOEXEC, 10);
    int why = errno;
    close(fd);
    return n < 0 ? -why : n;
}

/* Gets ready to run lines. With `jobs`, programs get groups of their own and Ctrl-Z works. Returns the terminal. */
int32_t marrow_sh_start(int32_t jobs) {
    struct sigaction a = { .sa_handler = on_int }; /* no SA_RESTART, so that Ctrl-C ends a read */
    sigaction(SIGINT, &a, NULL);
    signal(SIGPIPE, SIG_IGN);
    controls = jobs;
    me = getpid();
    if (jobs) {
        signal(SIGHUP, on_hup);
        signal(SIGTTOU, SIG_IGN);
        signal(SIGTTIN, SIG_IGN);
        signal(SIGTSTP, SIG_IGN);
        signal(SIGQUIT, SIG_IGN);
        tty = keep(open("/dev/tty", O_RDWR));
        if (tty >= 0) tcgetattr(tty, &usual);
    }
    return tty;
}
/* True if Ctrl-C was pressed since the last call. */
int32_t marrow_sh_broke(void) { int b = broke; broke = 0; return b; }

static int split(uint8_t *b, size_t n, char ***out) {
    size_t k = 0;
    for (size_t i = 0; i < n; i++) k += b[i] == 0;
    char **v = malloc((k + 1) * sizeof *v);
    if (!v) return 0;
    size_t j = 0;
    for (size_t at = 0; at < n && j < k; at += strlen((char *)b + at) + 1) v[j++] = (char *)b + at;
    v[j] = NULL;
    *out = v;
    return (int)j;
}

/* Starts a program. The first of `args` is its path, and the rest are its arguments from its name on.
   A `group` of 0 means a new one. Returns its process, or minus the reason it couldn't start. */
int32_t marrow_sh_exec(uint8_t *args, size_t an, uint8_t *env, size_t en, int32_t i, int32_t o, int32_t e, int32_t group, int32_t front) {
    char **argv, **envp;
    int why[2];
    if (split(args, an, &argv) < 2) return -EINVAL;
    split(env, en, &envp);
    if (pipe(why) < 0) return -errno;
    int r = keep(why[0]), w = keep(why[1]);
    pid_t p = fork();
    if (p == 0) {
        int fds[3] = { i, o, e }, err;
        if (controls) {
            setpgid(0, group);
            if (front) tcsetpgrp(tty, getpgrp());
        }
        sigset_t none;
        sigemptyset(&none);
        sigprocmask(SIG_SETMASK, &none, NULL);
        for (int s = 1; s < 32; s++) signal(s, SIG_DFL);
        /* Copied first, so that swapping two of them works. -1 is one that was closed. */
        for (int k = 0; k < 3; k++) if (fds[k] >= 0 && fds[k] < 3 && fds[k] != k) fds[k] = fcntl(fds[k], F_DUPFD_CLOEXEC, 10);
        for (int k = 0; k < 3; k++) { if (fds[k] < 0) close(k); else if (fds[k] != k) dup2(fds[k], k); }
        execve(argv[0], argv + 1, envp);
        err = errno;
        if (err == ENOEXEC) { /* a script with no first line saying what runs it */
            argv[1] = argv[0];
            argv[0] = "/bin/sh";
            char **v = argv;
            execve("/bin/sh", v, envp);
        }
        if (write(w, &err, sizeof err) < 0) {}
        _exit(127);
    }
    int err = p < 0 ? errno : 0;
    if (p > 0 && controls) {
        setpgid(p, group ? group : p);
        if (front) tcsetpgrp(tty, group ? group : p);
    }
    close(w);
    if (p > 0) while (read(r, &err, sizeof err) < 0 && errno == EINTR) {}
    close(r);
    free(argv);
    free(envp);
    /* It was given the keyboard, and isn't there to have it. */
    if (err && front && controls && !group) tcsetpgrp(tty, getpgrp());
    if (err && p > 0) while (waitpid(p, NULL, 0) < 0 && errno == EINTR) {}
    return err ? -err : p;
}
/* How a program is doing: its exit code, 256 plus the signal that killed it, 1024 if it is paused, -1 if it is
   still running and `hang` is 0, or -2 if it isn't ours. */
int32_t marrow_sh_wait(int32_t pid, int32_t hang) {
    int st;
    pid_t r;
    do r = waitpid(pid, &st, (hang ? 0 : WNOHANG) | (controls ? WUNTRACED : 0)); while (r < 0 && errno == EINTR && hang != 2);
    if (r == 0 || (r < 0 && errno == EINTR)) return -1;
    if (r < 0) return -2;
    return WIFSTOPPED(st) ? 1024 : WIFSIGNALED(st) ? 256 + WTERMSIG(st) : WEXITSTATUS(st);
}
/* Gives a group the keyboard. 0 means this shell. */
void marrow_sh_front(int32_t group) { if (controls) tcsetpgrp(tty, group ? group : getpgrp()); }
void marrow_sh_signal(int32_t group, int32_t sig) { if (group > 1) kill(-group, sig); }
/* The terminal's settings: 0 keeps a paused program's and puts back the usual ones, 1 gives it its own again.
   2 takes what there is now as the usual ones, and 3 puts those back after a crash. */
void marrow_sh_modes(int32_t what) {
    if (tty < 0) return;
    if (what == 0) { tcgetattr(tty, &theirs); tcsetattr(tty, TCSADRAIN, &usual); }
    else if (what == 1) tcsetattr(tty, TCSADRAIN, &theirs);
    else if (what == 2) tcgetattr(tty, &usual);
    else tcsetattr(tty, TCSADRAIN, &usual);
}

/* 0 reads, 1 replaces, 2 adds to the end, 3 makes a new file. Returns a descriptor, or minus the reason. */
int32_t marrow_sh_open(const uint8_t *path, size_t n, int32_t how) {
    static const int flags[] = { O_RDONLY, O_WRONLY | O_CREAT | O_TRUNC, O_WRONLY | O_CREAT | O_APPEND, O_WRONLY | O_CREAT | O_EXCL };
    int fd;
    do fd = open((const char *)path, flags[how & 3], 0666); while (fd < 0 && errno == EINTR && !broke);
    return keep(fd);
}
/* A file with no name, so nothing is left behind. */
int32_t marrow_sh_temp(const uint8_t *dir, size_t n) {
    char path[1024];
    if (n + 16 > sizeof path) return -ENAMETOOLONG;
    strcpy(path, (const char *)dir);
    strcat(path, "/hold.XXXXXX");
    int fd = mkstemp(path);
    if (fd >= 0) unlink(path);
    return keep(fd);
}
/* How much has been written to a file so far, by this and by the programs that have it too. */
int64_t marrow_sh_at(int32_t fd) { return lseek(fd, 0, SEEK_CUR); }
void marrow_sh_seek(int32_t fd, int64_t at) { lseek(fd, at, SEEK_SET); }
/* Leaves a file ready for more at its end. Emptying it each time would take longer than writing to it. */
void marrow_sh_rest(int32_t fd) { if (lseek(fd, 0, SEEK_END) > 1 << 20 && !ftruncate(fd, 0)) lseek(fd, 0, SEEK_SET); }
int32_t marrow_sh_pipe(int32_t *from, int32_t *to) {
    int p[2];
    if (pipe(p) < 0) return -errno;
    *from = keep(p[0]);
    *to = keep(p[1]);
    return 0;
}
int64_t marrow_sh_read(int32_t fd, uint8_t *b, size_t n) {
    ssize_t r;
    do r = read(fd, b, n); while (r < 0 && errno == EINTR && !broke);
    return r;
}
int32_t marrow_sh_write(int32_t fd, const uint8_t *b, size_t n) {
    while (n > 0) {
        ssize_t w = write(fd, b, n);
        if (w < 0) { if (errno == EINTR && !broke) continue; return -errno; }
        b += w;
        n -= (size_t)w;
    }
    return 0;
}
/* True if nothing will ever read what is written to a pipe. */
int32_t marrow_sh_unread(int32_t fd) {
    struct pollfd p = { .fd = fd, .events = POLLOUT };
    return poll(&p, 1, 0) > 0 && (p.revents & (POLLERR | POLLHUP));
}
int32_t marrow_sh_tty(int32_t fd) { return isatty(fd); }
/* Reads keys one at a time and unechoed, or as usual again. Marrow sees this, and gives the line the keyboard. */
void marrow_sh_keys(int32_t fd, int32_t on) {
    struct termios t;
    if (tcgetattr(fd, &t)) return;
    if (on) t.c_lflag &= ~(tcflag_t)(ICANON | ECHO); else t.c_lflag |= ICANON | ECHO;
    t.c_cc[VMIN] = 1;
    t.c_cc[VTIME] = 0;
    tcsetattr(fd, TCSADRAIN, &t);
}
int32_t marrow_sh_chdir(const uint8_t *path, size_t n) { return chdir((const char *)path) ? errno : 0; }
/* What is at a path: 0 nothing, 1 something, 2 a program that can be run, 3 a folder. */
int32_t marrow_sh_look(const uint8_t *path, size_t n) {
    struct stat s;
    if (stat((const char *)path, &s)) return 0;
    if (S_ISDIR(s.st_mode)) return 3;
    return S_ISREG(s.st_mode) && !access((const char *)path, X_OK) ? 2 : 1;
}
/* Sets the umask, or only reads it if that is negative. */
int32_t marrow_sh_mask(int32_t mask) {
    mode_t was = umask(mask < 0 ? 0 : (mode_t)mask);
    if (mask < 0) umask(was);
    return was;
}
int32_t marrow_sh_pid(void) { return getpid(); }
void marrow_sh_leave(int32_t status) { hang_up(); _exit(status); }
/* Where this program is, if `path` is somewhere else: whoever started it may have moved without saying so in $PWD.
   Returns its length, or 0 if `path` is right. */
uint64_t marrow_sh_here(const uint8_t *path, size_t pn, uint8_t *b, size_t n) {
    struct stat a, z;
    if (path[0] == '/' && !stat((const char *)path, &a) && !stat(".", &z) && a.st_dev == z.st_dev && a.st_ino == z.st_ino) return 0;
    return getcwd((char *)b, n) ? strlen((char *)b) : 0;
}
/* Passes on what is written to two pipes, in a process of its own, until nothing holds their other ends. -1
   is a pipe that isn't there. With a `mark`, errors are marked, so that Marrow can tell them from output. */
static void pass_on(const char *s, size_t n, int to) { while (n > 0) { ssize_t w = write(to, s, n); if (w < 0) { if (errno == EINTR) continue; _exit(1); } s += w; n -= (size_t)w; } }
int32_t marrow_sh_relay(int32_t out, int32_t err, int32_t to_out, int32_t to_err, const uint8_t *mark, size_t mn) {
    pid_t p = fork();
    if (p) return p < 0 ? -errno : p;
    /* Keys that stop the program must not lose what it said last. */
    signal(SIGINT, SIG_IGN); signal(SIGQUIT, SIG_IGN); signal(SIGTSTP, SIG_IGN); signal(SIGTTOU, SIG_IGN);
    signal(SIGTERM, SIG_DFL); signal(SIGHUP, SIG_DFL);
    /* This process has a copy of every pipe, and would keep them open for good. */
    long top = sysconf(_SC_OPEN_MAX);
    for (int fd = 3; fd < (top > 0 && top < 4096 ? top : 4096); fd++) if (fd != out && fd != err && fd != to_out && fd != to_err) close(fd);
    static char b[65536 + 256];
    struct pollfd ps[2] = { { .fd = out, .events = POLLIN }, { .fd = err, .events = POLLIN } };
    char on[128] = "", off[128] = "";
    size_t k = 0;
    if (mn > 1 && mn < 100) {
        k = (size_t)snprintf(on, sizeof on, "\033]7133;%s;errors;1\a", (const char *)mark);
        snprintf(off, sizeof off, "\033]7133;%s;errors;0\a", (const char *)mark);
        if (err >= 0) pass_on(off, k, to_err);
    }
    while (ps[0].fd >= 0 || ps[1].fd >= 0) {
        if (poll(ps, 2, -1) < 0) { if (errno == EINTR) continue; break; }
        for (int i = 0; i < 2; i++) {
            if (ps[i].fd < 0 || !ps[i].revents) continue;
            size_t room = i ? k : 0;
            ssize_t n = read(ps[i].fd, b + room, 65536);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) { close(ps[i].fd); ps[i].fd = -1; continue; }
            memcpy(b, on, room);
            memcpy(b + room + n, off, room);
            pass_on(b, (size_t)n + 2 * room, i ? to_err : to_out);
        }
    }
    _exit(0);
}
void marrow_sh_end(int32_t pid, int32_t sig) { if (pid > 1) kill(pid, sig); }

/* For "test". Whether a file is as its option says: "test -d" gives 'd'. */
int32_t marrow_sh_file(const uint8_t *path, size_t n, int32_t what) {
    struct stat s;
    const char *p = (const char *)path;
    if (what == 'L' || what == 'h') return !lstat(p, &s) && S_ISLNK(s.st_mode);
    if (what == 'r' || what == 'w' || what == 'x') return !access(p, what == 'r' ? R_OK : what == 'w' ? W_OK : X_OK);
    if (stat(p, &s)) return 0;
    switch (what) {
    case 'e': return 1;
    case 'f': return S_ISREG(s.st_mode);
    case 'd': return S_ISDIR(s.st_mode);
    case 's': return s.st_size > 0;
    case 'p': return S_ISFIFO(s.st_mode);
    case 'S': return S_ISSOCK(s.st_mode);
    case 'b': return S_ISBLK(s.st_mode);
    case 'c': return S_ISCHR(s.st_mode);
    case 'O': return s.st_uid == geteuid();
    case 'G': return s.st_gid == getegid();
    case 'u': return !!(s.st_mode & S_ISUID);
    case 'g': return !!(s.st_mode & S_ISGID);
    case 'k': return !!(s.st_mode & S_ISVTX);
    }
    return 0;
}
/* Whether a file is newer ('n') or older ('o') than another, or the same one ('e'). One that isn't there is oldest. */
int32_t marrow_sh_files(const uint8_t *a, size_t an, const uint8_t *b, size_t bn, int32_t what) {
    struct stat s, t;
    int x = !stat((const char *)a, &s), y = !stat((const char *)b, &t);
    if (what == 'e') return x && y && s.st_dev == t.st_dev && s.st_ino == t.st_ino;
    if (!x || !y) return what == 'n' ? x && !y : !x && y;
#ifdef __APPLE__
    struct timespec p = s.st_mtimespec, q = t.st_mtimespec;
#else
    struct timespec p = s.st_mtim, q = t.st_mtim;
#endif
    int d = p.tv_sec != q.tv_sec ? (p.tv_sec > q.tv_sec ? 1 : -1) : (p.tv_nsec > q.tv_nsec) - (p.tv_nsec < q.tv_nsec);
    return what == 'n' ? d > 0 : d < 0;
}

/* Numbers in text. They return 0, 1 if something is left over, 2 if there is no number, or 3 if it is too big. */
static int32_t how_read(const char *s, const char *end) { return errno == ERANGE ? 3 : end == s ? 2 : *end ? 1 : 0; }
int32_t marrow_sh_whole(const uint8_t *text, size_t n, int32_t base, int32_t positive, int64_t *v) {
    const char *s = (const char *)text;
    char *end;
    errno = 0;
    *v = positive && !strchr(s, '-') ? (int64_t)strtoull(s, &end, base) : (int64_t)strtoll(s, &end, base);
    return how_read(s, end);
}
int32_t marrow_sh_real(const uint8_t *text, size_t n, double *v) {
    const char *s = (const char *)text;
    char *end;
    errno = 0;
    *v = strtod(s, &end);
    /* A number too close to 0 to hold isn't a mistake. */
    if (errno == ERANGE && *v < 1 && *v > -1) errno = 0;
    return how_read(s, end);
}
/* Writes a number as "%5d" and the like say. The caller has checked `how`, whose letter fits `real` or not. */
int64_t marrow_sh_number(const uint8_t *how, size_t n, int32_t real, int64_t whole, double part, uint8_t *b, size_t bn) {
    return real ? snprintf((char *)b, bn, (const char *)how, part) : snprintf((char *)b, bn, (const char *)how, (long long)whole);
}
