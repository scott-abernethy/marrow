/* What Blood's packages don't offer yet: control of the terminals that commands run in, and one thread
   that sleeps until any of them has output.
   macOS waits with kqueue, Linux with epoll and inotify. */
#ifdef __linux__
#define _GNU_SOURCE /* ptsname_r */
#endif
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/epoll.h>
#include <sys/inotify.h>
#include <sys/syscall.h>
#else
#include <mach-o/dyld.h>
#include <objc/message.h>
#include <objc/runtime.h>
#include <sys/event.h>
#endif

extern uint64_t blood_ui_post_event(uint64_t host, uint64_t kind, uint64_t mods, int64_t a, int64_t b);

static int kq = -1; /* the kqueue or epoll descriptor */
static uint64_t ui_host;
/* One wake at a time: cleared by the window before it reads, so none is lost. */
static _Atomic int woken;

static int cloexec(int fd) { return fd < 0 ? -1 : (fcntl(fd, F_SETFD, FD_CLOEXEC), fd); }

enum { MAX_WORDS = 4096 };
/* Splits "a\0b\0" into pointers, ending with NULL. */
static int words(uint8_t *b, size_t n, char **out) {
    int k = 0;
    for (size_t at = 0; at < n && k < MAX_WORDS - 1; at += strlen((char *)b + at) + 1) out[k++] = (char *)b + at;
    out[k] = NULL;
    return k;
}
/* The session's terminal settings (stty), which every new terminal starts with. */
static struct termios settings;
static int have_settings;
/* Takes them from a terminal. Only do this while its shell is waiting for us: zsh's editor changes them
   while it is at the prompt. If the shell has gone, no process group has the terminal, and the settings may be the
   ones that marrow_take was using, so the last good ones stay. */
void marrow_remember(int32_t fd) {
    struct termios t;
    if (tcgetattr(fd, &t) == 0 && tcgetpgrp(fd) > 0) { settings = t; have_settings = 1; }
}
/* Gives them to a terminal that was started before they last changed. */
void marrow_refresh(int32_t fd) { if (have_settings) tcsetattr(fd, TCSANOW, &settings); }

/* Starts a program in a new terminal, with the session's settings. They are in place before it
   starts, which is why this isn't Blood's pty package. An empty `dir` means Marrow's own. `args` and `env` are strings
   that each end in NUL. Returns the controlling side of the terminal, or -1. */
int32_t marrow_spawn(uint8_t *args, size_t an, uint8_t *env, size_t en, uint32_t rows, uint32_t cols, const uint8_t *dir, size_t dn, int32_t *pid) {
    char name[256], *argv[MAX_WORDS], *envp[MAX_WORDS];
    if (!words(args, an, argv)) return -1;
    words(env, en, envp);
    int m = cloexec(posix_openpt(O_RDWR | O_NOCTTY));
    if (m < 0) return -1;
    struct winsize ws = { .ws_row = (unsigned short)rows, .ws_col = (unsigned short)cols };
    int s = grantpt(m) || unlockpt(m) || ptsname_r(m, name, sizeof name) ? -1 : cloexec(open(name, O_RDWR | O_NOCTTY));
    if (s < 0 || ioctl(s, TIOCSWINSZ, &ws) < 0 || fcntl(m, F_SETFL, O_NONBLOCK) < 0) {
        if (s >= 0) close(s);
        close(m);
        return -1;
    }
    if (have_settings) tcsetattr(s, TCSANOW, &settings);
    pid_t p = fork();
    if (p == 0) {
        sigset_t none;
        sigemptyset(&none);
        sigprocmask(SIG_SETMASK, &none, NULL);
        for (int i = 1; i < 32; i++) signal(i, SIG_DFL);
        if (setsid() < 0 || ioctl(s, TIOCSCTTY, 0) < 0) _exit(127);
        for (int i = 0; i < 3; i++) dup2(s, i);
        if (dir[0] && chdir((const char *)dir) < 0) {} /* the shell checks where it is */
        execve(argv[0], argv, envp);
        _exit(127);
    }
    close(s);
    if (p < 0) { close(m); return -1; }
    *pid = p;
    return m;
}
/* Starts a program with no terminal, in a folder, with what it prints going to a file. Returns its process, or -1. */
int32_t marrow_helper(uint8_t *args, size_t an, uint8_t *env, size_t en, const uint8_t *dir, size_t dn, const uint8_t *path, size_t pn) {
    char *argv[MAX_WORDS], *envp[MAX_WORDS];
    if (!words(args, an, argv)) return -1;
    words(env, en, envp);
    int in = cloexec(open("/dev/null", O_RDWR));
    int out = cloexec(open((const char *)path, O_WRONLY | O_CREAT | O_TRUNC | O_NOFOLLOW, 0600));
    pid_t p = in < 0 || out < 0 ? -1 : fork();
    if (p == 0) {
        sigset_t none;
        sigemptyset(&none);
        sigprocmask(SIG_SETMASK, &none, NULL);
        for (int i = 1; i < 32; i++) signal(i, SIG_DFL);
        setsid();
        dup2(in, 0);
        dup2(out, 1);
        dup2(in, 2);
        if (chdir((const char *)dir) < 0) _exit(127);
        execve(argv[0], argv, envp);
        _exit(127);
    }
    if (in >= 0) close(in);
    if (out >= 0) close(out);
    return p;
}
/* How a program ended: its exit code, or 256 plus the signal that killed it. -1 while it runs. */
int32_t marrow_ended(int32_t pid) {
    int st;
    pid_t r;
    do r = waitpid(pid, &st, WNOHANG); while (r < 0 && errno == EINTR);
    if (r == 0) return -1;
    return r < 0 ? 0 : WIFSIGNALED(st) ? 256 + WTERMSIG(st) : WEXITSTATUS(st);
}
/* What the program in a terminal is doing with the keyboard, as bits: 1 it takes single keys, 2 typing is
   hidden, 4 it is waiting for a line, 8 it is a program and not the shell itself, 16 it belongs to someone
   else (such as root), so we can't see whether it is waiting. *group says which program. */
#ifdef __linux__
static int reads_tty(int pid, int group, int *unknown) {
    char path[64], text[512], link[64];
    snprintf(path, sizeof path, "/proc/%d/stat", pid);
    FILE *f = fopen(path, "re");
    if (!f) return 0;
    size_t n = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[n] = 0;
    int pgrp = 0;
    char *end = strrchr(text, ')'); /* the name can hold anything */
    if (end && sscanf(end + 1, " %*c %*d %d", &pgrp) == 1 && pgrp == group) {
        long call = -1;
        unsigned long from = 0;
        snprintf(path, sizeof path, "/proc/%d/syscall", pid);
        if ((f = fopen(path, "re"))) { if (fscanf(f, "%ld %lx", &call, &from) != 2) call = -1; fclose(f); }
        else if (errno == EACCES || errno == EPERM) *unknown = 1;
        if (call == SYS_read || call == SYS_splice) { /* newer versions of cat use splice */
            snprintf(path, sizeof path, "/proc/%d/fd/%lu", pid, from);
            ssize_t k = readlink(path, link, sizeof link - 1);
            if (k > 0) { link[k] = 0; if (!strncmp(link, "/dev/pts/", 9) || !strcmp(link, "/dev/tty")) return 1; }
        }
    }
    snprintf(path, sizeof path, "/proc/%d/task/%d/children", pid, pid);
    if (!(f = fopen(path, "re"))) return 0;
    int kid, found = 0;
    while (!found && fscanf(f, "%d", &kid) == 1) found = reads_tty(kid, group, unknown);
    fclose(f);
    return found;
}
#endif
int32_t marrow_asks(int32_t fd, int32_t pid, int32_t *group) {
    struct termios t;
    int bits = 0;
    *group = tcgetpgrp(fd);
    if (tcgetattr(fd, &t) == 0) bits = !(t.c_lflag & ICANON) ? 1 : !(t.c_lflag & ECHO) ? 2 : 0;
#ifdef __linux__
    int unknown = 0;
    if (reads_tty(pid, *group, &unknown)) bits |= 4;
    else if (unknown) bits |= 16;
#endif
    return bits | (*group > 0 && *group != pid ? 8 : 0);
}
/* The key that clears a line which hasn't been sent, or 0 if the program reads keys one at a time. */
int32_t marrow_clear_key(int32_t fd) {
    struct termios t;
    if (tcgetattr(fd, &t) != 0 || !(t.c_lflag & ICANON)) return 0;
    return t.c_cc[VKILL] == _POSIX_VDISABLE ? 21 : t.c_cc[VKILL];
}
/* Ends everything in a terminal at once. */
void marrow_kill(int32_t fd, int32_t pid) {
    pid_t g = tcgetpgrp(fd);
    if (g > 1 && g != pid) kill(-g, SIGKILL);
    if (pid > 1) kill(-pid, SIGKILL);
}
/* Takes back keys that were sent to a terminal and not read by anything there. */
uint64_t marrow_take(int32_t m, uint8_t *b, size_t n) {
    char name[256];
    struct termios was, raw;
    size_t got = 0;
    int s = ptsname_r(m, name, sizeof name) ? -1 : cloexec(open(name, O_RDWR | O_NOCTTY | O_NONBLOCK));
    if (s < 0) return 0;
    if (tcgetattr(s, &was) == 0) {
        raw = was;
        raw.c_lflag &= ~(tcflag_t)(ICANON | ECHO); /* or an unfinished line can't be read */
        raw.c_cc[VMIN] = raw.c_cc[VTIME] = 0;
        tcsetattr(s, TCSANOW, &raw);
        for (ssize_t r; got < n && (r = read(s, b + got, n - got)) > 0;) got += (size_t)r;
        tcsetattr(s, TCSANOW, &was);
        /* The terminal has turned Return into a new line. It will do so again where the keys go next. */
        if (was.c_iflag & ICRNL) for (size_t i = 0; i < got; i++) if (b[i] == '\n') b[i] = '\r';
    }
    close(s);
    return got;
}
/* Makes a pipe with a name, for answering a shell. It is held open at both ends, so neither side waits
   for the other to open it. */
int32_t marrow_pipe(const uint8_t *path, size_t n) {
    return mkfifo((const char *)path, 0600) ? -1 : cloexec(open((const char *)path, O_RDWR | O_NONBLOCK));
}

/* macOS hands over terminal output about 1 KB at a time, and the program waits while we aren't
   reading. So the watching thread collects it here, and the window takes it in large pieces. */
enum { FDS = 4096, FULL = 4 << 20, CHUNK = 65536, READS = 64, RETRIES = 8 };
struct inbox { uint8_t *b; size_t at, len; int full, ended, reading, closing; };
static struct inbox *boxes[FDS];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t idle = PTHREAD_COND_INITIALIZER; /* a terminal is no longer being read */

#ifdef __linux__
/* A terminal that hangs up is reported even when no events are asked for, so pausing removes it. */
enum { START = EPOLL_CTL_ADD, PAUSE = EPOLL_CTL_DEL, RESUME = EPOLL_CTL_ADD, STOP = EPOLL_CTL_DEL };
static const uint64_t A_FILE = (uint64_t)1 << 32; /* marks a watched file, not a terminal */
static void change(int fd, int what) {
    struct epoll_event ev = { .events = EPOLLIN, .data.u64 = (uint32_t)fd };
    epoll_ctl(kq, what, fd, &ev);
}
/* Wakes the window once, when a terminal that was full can take more. */
void marrow_room(int32_t fd) {
    struct epoll_event ev = { .events = EPOLLIN | EPOLLOUT, .data.u64 = (uint32_t)fd };
    epoll_ctl(kq, EPOLL_CTL_MOD, fd, &ev); /* fails if paused, and then the window looks again by itself */
}
#else
enum { START = EV_ADD, PAUSE = EV_DISABLE, RESUME = EV_ENABLE, STOP = EV_DELETE };
static void change(int fd, int what) {
    struct kevent ev;
    EV_SET(&ev, fd, EVFILT_READ, what, 0, 0, NULL);
    kevent(kq, &ev, 1, NULL, 0, NULL);
}
/* Wakes the window once, when a terminal that was full can take more. */
void marrow_room(int32_t fd) {
    struct kevent ev;
    EV_SET(&ev, fd, EVFILT_WRITE, EV_ADD | EV_ONESHOT, 0, 0, NULL);
    kevent(kq, &ev, 1, NULL, 0, NULL);
}
#endif
/* Reads what is waiting, up to a limit so that the window hears about it soon; the watch reports the
   rest at once. After a full piece the program is usually about to write more, and sleeping costs
   more than checking again. When the inbox is full the program is made to wait, as it should be.
   A read can take 0.1 ms on Linux, so the lock isn't held for it, or the window would wait for most of
   them. Only this thread adds to an inbox, and marrow_close waits until it isn't reading. */
static void collect(int fd) {
    static uint8_t got[CHUNK];
    int reads = 0, retries = RETRIES, more = 1;
    pthread_mutex_lock(&lock);
    struct inbox *x = fd < FDS ? boxes[fd] : NULL;
    while (more && x && !x->full && !x->ended && !x->closing && reads < READS) {
        x->reading = 1;
        pthread_mutex_unlock(&lock);
        size_t n = 0;
        int ended = 0;
        while (n < CHUNK && reads < READS) {
            ssize_t r = read(fd, got + n, CHUNK - n);
            if (r > 0) { n += (size_t)r; reads++; retries = r >= 1024 ? 0 : RETRIES; }
            else if (r < 0 && errno == EINTR) continue;
            else if (r < 0 && errno == EAGAIN) { if (retries++ >= RETRIES) { more = 0; break; } }
            else { ended = 1; break; }
        }
        pthread_mutex_lock(&lock);
        x->reading = 0;
        if (x->closing) { pthread_cond_broadcast(&idle); break; }
        if (x->at && x->at + x->len + n > FULL) { memmove(x->b, x->b + x->at, x->len); x->at = 0; }
        memcpy(x->b + x->at + x->len, got, n);
        x->len += n;
        if (ended) { x->ended = 1; change(fd, STOP); }
        else if (x->len + CHUNK > FULL) { x->full = 1; change(fd, PAUSE); }
    }
    pthread_mutex_unlock(&lock);
}
/* Bytes taken, 0 if nothing is waiting, -1 once the terminal has ended and all was taken. */
int64_t marrow_read(int32_t fd, uint8_t *b, size_t n) {
    int64_t got = -1;
    pthread_mutex_lock(&lock);
    struct inbox *x = fd >= 0 && fd < FDS ? boxes[fd] : NULL;
    if (x) {
        size_t k = x->len < n ? x->len : n;
        memcpy(b, x->b + x->at, k);
        x->at += k;
        x->len -= k;
        if (!x->len) x->at = 0;
        if (x->full && x->len < FULL / 2) { x->full = 0; change(fd, RESUME); }
        got = k ? (int64_t)k : x->ended ? -1 : 0;
    }
    pthread_mutex_unlock(&lock);
    return got;
}

/* Bytes accepted, which may be fewer than asked, or -1. */
int64_t marrow_write(int32_t fd, const uint8_t *b, size_t n) {
    size_t at = 0;
    while (at < n) {
        ssize_t r = write(fd, b + at, n - at);
        if (r > 0) at += (size_t)r;
        else if (r < 0 && errno == EINTR) continue;
        else if (r < 0 && errno == EAGAIN) break;
        else return -1;
    }
    return (int64_t)at;
}

void marrow_resize(int32_t fd, uint32_t rows, uint32_t cols) {
    struct winsize ws = { .ws_row = (unsigned short)rows, .ws_col = (unsigned short)cols };
    ioctl(fd, TIOCSWINSZ, &ws);
}
void marrow_nonblock(int32_t fd) { fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) | O_NONBLOCK); }
void marrow_close(int32_t fd) {
    if (fd < 0) return;
    pthread_mutex_lock(&lock);
    if (fd < FDS && boxes[fd]) {
        boxes[fd]->closing = 1;
        while (boxes[fd]->reading) pthread_cond_wait(&idle, &lock);
        free(boxes[fd]->b);
        free(boxes[fd]);
        boxes[fd] = NULL;
    }
    close(fd);
    pthread_mutex_unlock(&lock);
}

/* True if `line` has the word at `w`, which is in lower case. Only ASCII letters match in either case. */
static int has_word(const uint8_t *line, size_t n, const uint8_t *w, size_t len) {
    if (len > n) return 0;
    for (size_t i = 0; i + len <= n; i++) {
        const uint8_t *at = memchr(line + i, w[0], n - len - i + 1);
        if (!at) return 0;
        i = (size_t)(at - line);
        if (!memcmp(at, w, len)) return 1;
    }
    return 0;
}

/* True if saved output has every one of `words`, which each end in NUL. Like core.plain, it looks at what
   a line said in the end: without colours, and without what a progress bar wrote over. */
int32_t marrow_search(const uint8_t *path, size_t path_n, const uint8_t *words, size_t words_n) {
    const uint8_t *word[64];
    size_t len[64], count = 0;
    for (size_t i = 0; i < words_n && count < 64; i += len[count++] + 1) {
        word[count] = words + i;
        len[count] = strlen((const char *)words + i);
    }
    int fd = open((const char *)path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    struct stat st;
    if (fd < 0) return 0;
    uint8_t *b = NULL, *line = NULL;
    size_t n = 0, used = 0, left = count;
    if (!fstat(fd, &st) && st.st_size > 0) {
        b = malloc((size_t)st.st_size);
        line = malloc((size_t)st.st_size);
    }
    if (b && line) for (ssize_t r; n < (size_t)st.st_size && (r = read(fd, b + n, (size_t)st.st_size - n)) != 0;) {
        if (r > 0) n += (size_t)r;
        else if (errno != EINTR) break;
    }
    close(fd);
    int cr = 0;
    size_t slow = 0; /* a special character comes before this, so go one at a time until then */
    for (size_t i = 0; i <= n && left && line; i++) {
        while (!cr && i >= slow && i + 16 <= n) {
            int special = 0;
            for (int j = 0; j < 16; j++) {
                uint8_t c = b[i + j];
                special |= (c < 32) | (c == 127);
                line[used + j] = (uint8_t)(c + (((uint8_t)(c - 'A') < 26) << 5));
            }
            if (special) { slow = i + 16; break; }
            i += 16;
            used += 16;
        }
        uint8_t c = i < n ? b[i] : '\n';
        if (c == '\n') {
            for (size_t k = 0; k < count; k++) if (word[k] && has_word(line, used, word[k], len[k])) { word[k] = NULL; left--; }
            used = 0;
            cr = 0;
        } else if (c == '\r') cr = 1;
        else if (c == '\b') {
            while (used && (line[--used] & 0xc0) == 0x80) {}
        } else if (c == 27 && i + 1 < n) {
            uint8_t kind = b[++i];
            if (kind == '[') { do i++; while (i < n && (b[i] < 64 || b[i] > 126)); }
            else if (kind == ']' || kind == 'P' || kind == '_' || kind == '^' || kind == 'X') {
                do i++; while (i < n && b[i] != 7 && b[i] != 27);
                if (i < n && b[i] == 27) i++;
            } else if (kind >= 32 && kind <= 47) { do i++; while (i < n && b[i] >= 32 && b[i] <= 47); }
            if (i >= n) i = n - 1; /* so that the last line is still looked at */
        } else if ((c >= 32 && c != 127) || c == '\t') {
            if (cr) used = 0;
            cr = 0;
            line[used++] = c >= 'A' && c <= 'Z' ? c + 32 : c;
        }
    }
    free(b);
    free(line);
    return !left;
}

/* Opens a private file for appending. */
int32_t marrow_append(const uint8_t *path, size_t n) {
    return cloexec(open((const char *)path, O_WRONLY | O_CREAT | O_APPEND | O_NOFOLLOW, 0600));
}
/* Holds a lock shared by every Marrow until marrow_close. */
int32_t marrow_lock(const uint8_t *path, size_t n) {
    int fd = marrow_append(path, n);
    if (fd >= 0) while (flock(fd, LOCK_EX) < 0 && errno == EINTR) {}
    return fd;
}

/* Sleeps until something happens, and collects from the terminals. Returns how much happened. */
static int wait_once(void) {
#ifdef __linux__
    struct epoll_event ev[16];
    int n = epoll_wait(kq, ev, 16, -1);
    for (int i = 0; i < n; i++) {
        int fd = (int)(uint32_t)ev[i].data.u64;
        char skip[4096];
        if (ev[i].data.u64 & A_FILE) while (read(fd, skip, sizeof skip) > 0) {}
        else {
            if (ev[i].events & EPOLLOUT) change(fd, EPOLL_CTL_MOD); /* once is enough */
            if (ev[i].events & ~(uint32_t)EPOLLOUT) collect(fd);
        }
    }
#else
    struct kevent ev[16];
    int n = kevent(kq, NULL, 0, ev, 16, NULL);
    for (int i = 0; i < n; i++) if (ev[i].filter == EVFILT_READ) collect((int)ev[i].ident);
#endif
    return n;
}
static void *watch(void *arg) {
    for (;;) {
        errno = 0;
        int n = wait_once();
        if (n < 0 && errno != EINTR) return NULL;
        if (n > 0 && ui_host && !atomic_exchange(&woken, 1)) blood_ui_post_event(ui_host, 0x4d52, 0, 0, 0);
    }
}
int32_t marrow_watch_start(uint64_t host) {
    pthread_t t;
    ui_host = host;
#ifdef __linux__
    kq = epoll_create1(EPOLL_CLOEXEC);
#else
    kq = cloexec(kqueue());
#endif
    if (kq < 0 || pthread_create(&t, NULL, watch, NULL)) return -1;
    return pthread_detach(t);
}
/* Starts collecting a terminal's output. */
int32_t marrow_watch(int32_t fd) {
    struct inbox *x = fd >= 0 && fd < FDS ? calloc(1, sizeof *x) : NULL;
    if (!x || !(x->b = malloc(FULL))) { free(x); return -1; }
    pthread_mutex_lock(&lock);
    boxes[fd] = x;
    pthread_mutex_unlock(&lock);
    change(fd, START);
    return 0;
}
/* Watches a file for changes. Returns a descriptor to close when done. */
int32_t marrow_watch_file(const uint8_t *path, size_t n) {
#ifdef __linux__
    int fd = inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
    if (fd < 0) return -1;
    struct epoll_event ev = { .events = EPOLLIN, .data.u64 = A_FILE | (uint32_t)fd };
    if (inotify_add_watch(fd, (const char *)path, IN_MODIFY | IN_DELETE_SELF | IN_MOVE_SELF) < 0
        || epoll_ctl(kq, EPOLL_CTL_ADD, fd, &ev) < 0) { close(fd); return -1; }
#else
    int fd = cloexec(open((const char *)path, O_EVTONLY));
    struct kevent ev;
    if (fd < 0) return -1;
    EV_SET(&ev, fd, EVFILT_VNODE, EV_ADD | EV_CLEAR, NOTE_WRITE | NOTE_EXTEND | NOTE_DELETE | NOTE_RENAME, 0, NULL);
    if (kevent(kq, &ev, 1, NULL, 0, NULL) < 0) { close(fd); return -1; }
#endif
    return fd;
}
void marrow_awake(void) { atomic_store(&woken, 0); }

/* The path of the running program. Returns its length, or 0. */
uint64_t marrow_exe(uint8_t *b, size_t n) {
#ifdef __linux__
    ssize_t r = readlink("/proc/self/exe", (char *)b, n);
    if (r <= 0 || (size_t)r >= n) return 0;
    b[r] = 0;
    return (uint64_t)r;
#else
    uint32_t cap = (uint32_t)n;
    char raw[4096], real[PATH_MAX];
    if (_NSGetExecutablePath(raw, &(uint32_t){sizeof raw}) || !realpath(raw, real) || strlen(real) >= cap) return 0;
    strcpy((char *)b, real);
    return strlen(real);
#endif
}

/* Fills `b` with random hex digits and a final NUL. */
void marrow_random(uint8_t *b, size_t n) {
    arc4random_buf(b, n);
    for (size_t i = 0; i < n; i++) b[i] = (uint8_t)"0123456789abcdef"[b[i] & 15];
    if (n) b[n - 1] = 0;
}

/* Shows the image at `path` in the Dock and the app switcher, which a program outside an .app bundle
   can't declare any other way. Call it on the main thread, once the window is open.
   Linux takes the icon from a .desktop file instead, so there this does nothing. */
void marrow_icon(const uint8_t *path) {
#ifndef __linux__
    id (*send)(id, SEL) = (id (*)(id, SEL))objc_msgSend;
    id (*with)(id, SEL, const void *) = (id (*)(id, SEL, const void *))objc_msgSend;
    id file = with((id)objc_getClass("NSString"), sel_registerName("stringWithUTF8String:"), path);
    id image = file ? with(send((id)objc_getClass("NSImage"), sel_registerName("alloc")), sel_registerName("initWithContentsOfFile:"), file) : NULL;
    if (!image) return;
    id app = send((id)objc_getClass("NSApplication"), sel_registerName("sharedApplication"));
    ((void (*)(id, SEL, id))objc_msgSend)(app, sel_registerName("setApplicationIconImage:"), image);
    ((void (*)(id, SEL))objc_msgSend)(image, sel_registerName("release"));
#endif
}

/* True if nothing should move by itself: the user has turned on Reduce Motion, or no window can be seen.
   Call it on the main thread. Linux has no one setting for this, so there it is always false. */
int32_t marrow_still(void) {
#ifndef __linux__
    id (*send)(id, SEL) = (id (*)(id, SEL))objc_msgSend;
    id space = send((id)objc_getClass("NSWorkspace"), sel_registerName("sharedWorkspace"));
    if (((BOOL (*)(id, SEL))objc_msgSend)(space, sel_registerName("accessibilityDisplayShouldReduceMotion"))) return 1;
    id app = send((id)objc_getClass("NSApplication"), sel_registerName("sharedApplication"));
    return !(((unsigned long (*)(id, SEL))objc_msgSend)(app, sel_registerName("occlusionState")) & 2); /* NSApplicationOcclusionStateVisible */
#else
    return 0;
#endif
}
