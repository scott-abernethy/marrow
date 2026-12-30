// How fast can anything read a terminal on this Mac? No emulator, no window.
// reader STRATEGY COMMAND...   STRATEGY: poll | spinN (N empty reads before poll)
// Answers cursor-position queries so child.py can time itself. Prints read statistics.
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <util.h>
int main(int c, char **v) {
    int spin = strncmp(v[1], "spin", 4) ? 0 : atoi(v[1] + 4), m;
    struct winsize w = {30, 100, 0, 0};
    pid_t p = forkpty(&m, 0, 0, &w);
    if (!p) { execvp(v[2], v + 2); _exit(127); }
    fcntl(m, F_SETFL, O_NONBLOCK);
    static char b[65536];
    unsigned long long bytes = 0, reads = 0, again = 0, polls = 0; int empty = 0;
    for (;;) {
        ssize_t n = read(m, b, sizeof b);
        if (n > 0) {
            bytes += n; reads++; empty = 0;
            if (n >= 4 && !memcmp(b + n - 4, "\x1b[6n", 4)) write(m, "\x1b[1;1R", 6);
            continue;
        }
        if (n < 0 && errno == EAGAIN) {
            again++;
            if (empty++ < spin) continue;
            struct pollfd f = {m, POLLIN, 0}; polls++; empty = 0; poll(&f, 1, -1);
            continue;
        }
        break;
    }
    int s; waitpid(p, &s, 0);
    struct rusage r; getrusage(RUSAGE_SELF, &r);
    fprintf(stderr, "bytes/read %.0f  empty reads %llu  polls %llu  cpu %.2fs\n",
            (double)bytes / reads, again, polls, r.ru_utime.tv_sec + r.ru_stime.tv_sec + (r.ru_utime.tv_usec + r.ru_stime.tv_usec) / 1e6);
}
