/* marrow spike: `zmodload marrow/fork` forks the shell. The copy moves to the terminal named in
   $MARROW_DIR/next and carries on (load succeeds). The original sees the load fail, and stays
   behind to look after its jobs. No zsh headers: only plain ints exported by zsh are touched. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
extern int SHTTY, SHIN, curjob, prevjob;
extern pid_t mypgrp;
extern long long mypid;
extern void clearjobtab(int monitor);
int setup_(void *m) { return 0; }
int features_(void *m, char ***f) { return 1; }
int enables_(void *m, int **e) { return 1; }
int cleanup_(void *m) { return 0; }
int finish_(void *m) { return 0; }
/* Load succeeds and no fork happened: the caller notices because its pid is unchanged. */
static int fail(const char *dir, const char *what, int e) {
    char p[1024];
    snprintf(p, sizeof p, "%s/errors", dir);
    FILE *f = fopen(p, "a");
    if (f) { fprintf(f, "%s: %s\n", what, strerror(e)); fclose(f); }
    return 0;
}
int boot_(void *m) {
    char p[1024], tty[256] = {0};
    const char *dir = getenv("MARROW_DIR");
    if (!dir) return 2;
    snprintf(p, sizeof p, "%s/next", dir);
    int f = open(p, O_RDONLY);
    if (f < 0 || read(f, tty, 255) <= 0) return 2;
    close(f);
    /* The original must not leave until the copy is safely on its new terminal. If the copy
       fails, the original runs the command itself, on the old terminal, and nothing is lost. */
    int ok[2], err = 0;
    if (pipe(ok) < 0) return fail(dir, "pipe", errno);
    pid_t pid = fork();
    if (pid < 0) { err = errno; close(ok[0]); close(ok[1]); return fail(dir, "fork", err); }
    if (pid) {
        close(ok[1]);
        ssize_t n;
        do n = read(ok[0], &err, sizeof err); while (n < 0 && errno == EINTR);
        close(ok[0]);
        if (n != sizeof err) return fail(dir, "copy died", 0);
        return err ? fail(dir, "terminal", err) : 1;
    }
    close(ok[0]);
    setsid();
    int fd = open(tty, O_RDWR | O_NOCTTY);
    if (fd < 0 || ioctl(fd, TIOCSCTTY, 0) < 0) {
        err = errno;
        write(ok[1], &err, sizeof err);
        _exit(97);
    }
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
