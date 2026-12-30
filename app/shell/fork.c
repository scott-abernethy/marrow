/* `zmodload marrow/fork` forks the shell. The copy moves to the terminal named in the file `next`
   and carries on (load succeeds). The original sees the load fail, and stays behind to look after
   its jobs. If anything goes wrong there is no fork: load succeeds with the pid unchanged.
   No zsh headers: only a few plain symbols that zsh exports are used. */
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
extern int SHTTY, SHIN, curjob, prevjob;
extern pid_t mypgrp;
extern long long mypid;
extern void clearjobtab(int monitor);
extern char *getsparam(char *name);
extern void *setsparam(char *name, char *value);
extern char *ztrdup(const char *s);
int setup_(void *m) { return 0; }
int features_(void *m, char ***f) { return 1; }
int enables_(void *m, int **e) { return 1; }
int cleanup_(void *m) { return 0; }
int finish_(void *m) { return 0; }

/* Keys can reach the old terminal right up to the moment Marrow learns that the command has moved.
   Marrow then writes END there, and sends nothing more. The original shell collects everything
   before END, so that Marrow can type it into the new terminal. No key depends on timing.
   Call it with the terminal already quiet, or END is echoed into the last command's output. */
static const char END[] = "\033]7133;end\007";
static void take_typed(const struct termios *was) {
    size_t n = 0, cap = 4096, e = sizeof END - 1;
    char *b = malloc(cap), *hex;
    if (!b) { tcsetattr(SHTTY, TCSANOW, was); return; }
    struct pollfd p = { .fd = SHTTY, .events = POLLIN };
    while (n < e || memcmp(b + n - e, END, e)) {
        if (n == cap) { char *more = realloc(b, cap *= 2); if (!more) break; b = more; }
        if (poll(&p, 1, 5000) <= 0) { if (errno == EINTR) continue; break; }
        ssize_t r = read(SHTTY, b + n, 1); /* one at a time: nothing after END is ours */
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) break;
        n++;
    }
    tcsetattr(SHTTY, TCSANOW, was);
    if (n >= e && !memcmp(b + n - e, END, e)) n -= e;
    if ((hex = malloc(2 * n + 1))) {
        hex[0] = 0;
        for (size_t i = 0; i < n; i++) snprintf(hex + 2 * i, 3, "%02x", (unsigned char)b[i]);
        setsparam("_marrow_typed", ztrdup(hex));
    }
    free(hex);
    free(b);
}

int boot_(void *m) {
    char path[1024], tty[256] = {0};
    const char *dir = getsparam("_marrow_dir");
    if (!dir || SHTTY < 0) return 0;
    snprintf(path, sizeof path, "%s/next", dir);
    int f = open(path, O_RDONLY | O_CLOEXEC);
    if (f < 0) return 0;
    ssize_t got = read(f, tty, sizeof tty - 1);
    close(f);
    unlink(path); /* each terminal is used once */
    int fd = got > 0 ? open(tty, O_RDWR | O_NOCTTY) : -1;
    if (fd < 0) return 0;
    struct termios modes, raw;
    int have_modes = tcgetattr(SHTTY, &modes) == 0;
    /* The original must not leave until the copy is safely on its new terminal. */
    int ok[2], err = 0;
    if (pipe(ok) < 0) { close(fd); return 0; }
    /* Marrow can write END as soon as the copy has moved, so the old terminal is made quiet first. */
    int quiet = 0;
    if (have_modes) {
        raw = modes;
        raw.c_lflag &= ~(tcflag_t)(ICANON | ECHO | ISIG); /* Ctrl-C is for the command, not for us */
        quiet = tcsetattr(SHTTY, TCSANOW, &raw) == 0;
    }
    pid_t pid = fork();
    if (pid < 0) { if (quiet) tcsetattr(SHTTY, TCSANOW, &modes); close(ok[0]); close(ok[1]); close(fd); return 0; }
    if (pid) {
        close(ok[1]);
        close(fd);
        ssize_t n;
        do n = read(ok[0], &err, sizeof err); while (n < 0 && errno == EINTR);
        close(ok[0]);
        if (n != sizeof err || err) { if (quiet) tcsetattr(SHTTY, TCSANOW, &modes); return 0; }
        if (quiet) take_typed(&modes);
        return 1;
    }
    close(ok[0]);
    if (setsid() < 0 || ioctl(fd, TIOCSCTTY, 0) < 0) {
        err = errno;
        write(ok[1], &err, sizeof err);
        _exit(97);
    }
    if (have_modes) tcsetattr(fd, TCSANOW, &modes); /* keep the user's stty settings */
    write(ok[1], &err, sizeof err);
    close(ok[1]);
    for (int i = 0; i < 3; i++) dup2(fd, i);
    if (SHTTY > 2) { dup2(fd, SHTTY); fcntl(SHTTY, F_SETFD, FD_CLOEXEC); }
    if (SHIN > 2 && SHIN != SHTTY) { dup2(fd, SHIN); fcntl(SHIN, F_SETFD, FD_CLOEXEC); }
    if (fd > 2 && fd != SHTTY && fd != SHIN) close(fd);
    mypgrp = getpid();
    mypid = getpid();
    clearjobtab(0); /* 1 would leave a stale copy that $jobstates reads instead */
    curjob = prevjob = -1;
    return 0;
}
