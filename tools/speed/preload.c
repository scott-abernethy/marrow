// Loaded into each terminal on Linux by run.py, with LD_PRELOAD. The app itself is unmodified.
// It tells the relay when markers arrive from programs, and how many shapes the last finished frame had.
// The relay does the rest: see relay.c.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdarg.h>
#include <stdint.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

static int sock = -1;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static void note(const char *fmt, ...) {
    char b[256];
    va_list a;
    va_start(a, fmt);
    int n = vsnprintf(b, sizeof b, fmt, a);
    va_end(a);
    send(sock, b, n, MSG_DONTWAIT | MSG_NOSIGNAL);
}
#include "marks.h"
#define REAL(f) static __typeof__(f) *real; if (!real) real = (__typeof__(f) *)dlsym(RTLD_NEXT, #f)
ssize_t read(int fd, void *b, size_t n) {
    REAL(read);
    ssize_t r = real(fd, b, n);
    if (sock >= 0 && r > 0) scan(fd, b, r);
    return r;
}
ssize_t readv(int fd, const struct iovec *v, int n) {
    REAL(readv);
    ssize_t r = real(fd, v, n);
    if (sock >= 0) for (ssize_t left = r, i = 0; left > 0 && i < n; left -= v[i++].iov_len) scan(fd, v[i].iov_base, left < (ssize_t)v[i].iov_len ? (size_t)left : v[i].iov_len);
    return r;
}

// Shapes. Marrow and bterm draw with wgpu, and Ghostty with OpenGL, which it finds through EGL.
static _Atomic unsigned *shapes;
static unsigned count;
static void finished(void) { if (shapes) *shapes = count; count = 0; }
void wgpuRenderPassEncoderDraw(void *e, uint32_t v, uint32_t n, uint32_t first, uint32_t base) { REAL(wgpuRenderPassEncoderDraw); count += n; real(e, v, n, first, base); }
int wgpuSurfacePresent(void *s) { REAL(wgpuSurfacePresent); finished(); return real(s); }

static void (*gl_arrays)(unsigned, int, int, int);
static void my_arrays(unsigned mode, int first, int n, int times) { count += times; gl_arrays(mode, first, n, times); }
static void (*gl_blit)(int, int, int, int, int, int, int, int, unsigned, unsigned);
static void my_blit(int a, int b, int c, int d, int e, int f, int g, int h, unsigned mask, unsigned filter) { finished(); gl_blit(a, b, c, d, e, f, g, h, mask, filter); }
void *eglGetProcAddress(const char *name) {
    REAL(eglGetProcAddress);
    void *f = real(name);
    if (!f || !shapes) return f;
    if (!strcmp(name, "glDrawArraysInstanced")) { gl_arrays = f; return my_arrays; }
    if (!strcmp(name, "glBlitFramebuffer")) { gl_blit = f; return my_blit; }
    return f;
}

__attribute__((constructor)) static void start(void) {
    const char *marks = getenv("MARROW_SPEED"), *drawn = getenv("MARROW_SPEED_SHAPES");
    struct sockaddr_un a = { .sun_family = AF_UNIX };
    if (!marks || !drawn || strlen(marks) >= sizeof a.sun_path) return;
    strcpy(a.sun_path, marks);
    int s = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0), f = open(drawn, O_RDWR | O_CLOEXEC);
    void *m = f < 0 ? MAP_FAILED : mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, f, 0);
    if (f >= 0) close(f);
    if (m == MAP_FAILED || connect(s, (void *)&a, sizeof a)) _exit(9);
    shapes = m;
    unsetenv("LD_PRELOAD"); // the shell and its programs run as normal
    unsetenv("MARROW_SPEED");
    unsetenv("MARROW_SPEED_SHAPES");
    sock = fcntl(s, F_DUPFD_CLOEXEC, 100); // clear of the numbers that apps expect
    close(s);
}
