/* How `pretend` uses the terminal. It is put back as it was at the end, also after Ctrl-C. */
#include <errno.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <termios.h>
#include <unistd.h>

static struct termios usual;
static volatile sig_atomic_t have, whole;

static void restore(void) {
    if (have) tcsetattr(0, TCSANOW, &usual);
    if (whole) (void)!write(1, "\033[?1049l", 8);
    if (isatty(1)) (void)!write(1, "\033[?25h", 6);
}
static void on_signal(int s) {
    restore();
    signal(s, SIG_DFL);
    raise(s);
}
void pretend_start(void) {
    have = tcgetattr(0, &usual) == 0;
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);
}
/* 0: as usual. 1: keys one at a time, unechoed. 2: whole lines, unechoed. */
void pretend_input(int32_t how) {
    if (!have) return;
    struct termios t = usual;
    if (how == 1) { t.c_lflag &= ~(tcflag_t)(ICANON | ECHO); t.c_cc[VMIN] = 1; t.c_cc[VTIME] = 0; }
    if (how == 2) t.c_lflag &= ~(tcflag_t)ECHO;
    tcsetattr(0, TCSADRAIN, &t);
}
void pretend_whole(int32_t on) {
    whole = on;
    (void)!write(1, on ? "\033[?1049h" : "\033[?1049l", 8);
}
int64_t pretend_read(uint8_t *b, size_t n) {
    ssize_t r;
    do r = read(0, b, n); while (r < 0 && errno == EINTR);
    return r;
}
void pretend_write(int32_t fd, const uint8_t *b, size_t n) {
    while (n > 0) {
        ssize_t w = write(fd, b, n);
        if (w < 0) { if (errno == EINTR) continue; return; }
        b += w;
        n -= (size_t)w;
    }
}
