// Stands between a terminal and the Wayland compositor on Linux, started by run.py. The app is unmodified.
// It types, pastes and scrolls as a compositor would, and notes when frames are sent, ready and on screen.
// The app sees nothing of the real keyboard and pointer, and gets a clipboard that is only here.
//
//     relay NOTES DISPLAY MARKS SHAPES
//
// NOTES is run.py's socket, and takes the same orders and gives the same notes as probe.m. DISPLAY is the
// socket to make for the app. The library in preload.c writes to the other two: markers, and how much was drawn.
//
// Messages pass through as they are, except the few named here. To make objects of its own at the compositor
// without renumbering the app's, it uses the numbers of the app's clipboard objects, which the compositor never hears of.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>
#include <xkbcommon/xkbcommon.h>

static int notes;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static void say(const char *b, size_t n) {
    for (size_t i = 0; i < n;) {
        ssize_t w = send(notes, b + i, n - i, MSG_NOSIGNAL);
        if (w <= 0) exit(0);
        i += w;
    }
}
static void note(const char *fmt, ...) {
    char b[512];
    va_list a;
    va_start(a, fmt);
    int n = vsnprintf(b, sizeof b, fmt, a);
    va_end(a);
    say(b, n < (int)sizeof b ? n : (int)sizeof b - 1);
}
static void give_up(const char *why) { note("X %s\n", why); exit(1); }

// --- the two connections

enum { BIG = 1 << 20, FDS = 256 };
typedef struct { int fd, fds[FDS], nfds, out_fds[FDS], nout_fds; size_t n, nout; uint8_t in[BIG]; uint8_t *out; size_t room; } Side;
static Side app, comp;

static int receive(Side *s) {
    char ctl[CMSG_SPACE(28 * sizeof(int))];
    struct iovec v = { s->in + s->n, BIG - s->n };
    struct msghdr m = { .msg_iov = &v, .msg_iovlen = 1, .msg_control = ctl, .msg_controllen = sizeof ctl };
    ssize_t r = recvmsg(s->fd, &m, MSG_DONTWAIT | MSG_CMSG_CLOEXEC);
    if (r < 0) return errno == EAGAIN || errno == EINTR ? 1 : 0;
    if (!r) return 0;
    for (struct cmsghdr *c = CMSG_FIRSTHDR(&m); c; c = CMSG_NXTHDR(&m, c)) {
        if (c->cmsg_type != SCM_RIGHTS) continue;
        int k = (c->cmsg_len - CMSG_LEN(0)) / sizeof(int);
        if (s->nfds + k > FDS) give_up("too many files");
        memcpy(s->fds + s->nfds, CMSG_DATA(c), k * sizeof(int));
        s->nfds += k;
    }
    s->n += r;
    return 1;
}
static void flush(Side *s) {
    while (s->nout) {
        char ctl[CMSG_SPACE(28 * sizeof(int))] = { 0 };
        int k = s->nout_fds < 28 ? s->nout_fds : 28;
        // With more files than fit, send little, so that none comes after the message it belongs to.
        struct iovec v = { s->out, s->nout_fds > 28 ? 1 : s->nout };
        struct msghdr m = { .msg_iov = &v, .msg_iovlen = 1 };
        if (k) {
            m.msg_control = ctl;
            m.msg_controllen = CMSG_SPACE(k * sizeof(int));
            struct cmsghdr *c = CMSG_FIRSTHDR(&m);
            *c = (struct cmsghdr){ .cmsg_level = SOL_SOCKET, .cmsg_type = SCM_RIGHTS, .cmsg_len = CMSG_LEN(k * sizeof(int)) };
            memcpy(CMSG_DATA(c), s->out_fds, k * sizeof(int));
        }
        ssize_t w = sendmsg(s->fd, &m, MSG_DONTWAIT | MSG_NOSIGNAL);
        if (w < 0) { if (errno == EAGAIN || errno == EINTR) return; exit(0); }
        for (int i = 0; i < k; i++) close(s->out_fds[i]);
        memmove(s->out_fds, s->out_fds + k, (s->nout_fds -= k) * sizeof(int));
        memmove(s->out, s->out + w, s->nout -= w);
    }
}
static void put(Side *s, const void *b, size_t n) {
    if (s->nout + n > s->room) s->out = realloc(s->out, s->room = (s->nout + n) * 2 + 65536);
    memcpy(s->out + s->nout, b, n);
    s->nout += n;
}
static void put_fd(Side *s, int fd) { if (s->nout_fds == FDS) give_up("too many files"); s->out_fds[s->nout_fds++] = fd; }
static int take_fd(Side *s) {
    if (!s->nfds) give_up("a file is missing");
    int fd = s->fds[0];
    memmove(s->fds, s->fds + 1, --s->nfds * sizeof(int));
    return fd;
}

// A message being made: u() adds a number, text() a string.
static struct { uint32_t w[256]; int n; } msg;
static void begin(uint32_t id, int op) { msg.w[0] = id; msg.w[1] = op; msg.n = 2; }
static void u(uint32_t v) { msg.w[msg.n++] = v; }
static void text(const char *s) {
    size_t n = strlen(s) + 1;
    u(n);
    msg.w[msg.n + (n - 1) / 4] = 0;
    memcpy(msg.w + msg.n, s, n);
    msg.n += (n + 3) / 4;
}
static void end(Side *s) { msg.w[1] |= (uint32_t)msg.n * 4 << 16; put(s, msg.w, msg.n * 4); }

// --- what each number stands for

enum Kind { OTHER, REGISTRY, COMPOSITOR, SURFACE, SEAT, KEYBOARD, POINTER, SHM, POOL, BUFFER, DMABUF, PARAMS, TABLE, SHELL, ROLE, TOPLEVEL,
            MANAGER, SOURCE, DEVICE, /* the clipboard */
            HELD /* one the compositor thinks is a finished callback */ };
enum { IDS = 1 << 17 };
static struct { uint8_t kind, ours; int file; uint32_t buffer; } objects[IDS];
static uint32_t surface, keyboards[8], pointers[8], device, offer = 0xfeffffff, serial = 1000000;
static uint32_t clock_name, clock_id, feedback, stage; // stage: 0 not made, 1 free, 2 in use
static int nkeyboards, npointers, opened;

// Anything not named here is hidden, so that no message can carry a file we don't know about.
static const struct { const char *name; int kind; } KNOWN[] = {
    { "wl_compositor", COMPOSITOR }, { "wl_seat", SEAT }, { "wl_shm", SHM }, { "zwp_linux_dmabuf_v1", DMABUF }, { "xdg_wm_base", SHELL }, { "wl_data_device_manager", MANAGER },
    { "wl_subcompositor", OTHER }, { "wl_output", OTHER }, { "wp_viewporter", OTHER }, { "wp_fractional_scale_manager_v1", OTHER }, { "wp_presentation", OTHER },
    { "wp_cursor_shape_manager_v1", OTHER }, { "wp_single_pixel_buffer_manager_v1", OTHER }, { "zxdg_decoration_manager_v1", OTHER }, { "org_kde_kwin_server_decoration_manager", OTHER },
    { "zxdg_output_manager_v1", OTHER }, { "wp_fifo_manager_v1", OTHER }, { "wp_commit_timing_manager_v1", OTHER }, { "wp_tearing_control_manager_v1", OTHER }, { "wp_content_type_manager_v1", OTHER }, { "wp_alpha_modifier_v1", OTHER },
};
static int known(const char *s) { for (size_t i = 0; i < sizeof KNOWN / sizeof *KNOWN; i++) if (!strcmp(s, KNOWN[i].name)) return (int)i; return -1; }

static void set(uint32_t id, int kind) {
    if (id >= IDS) give_up("too many objects");
    if (objects[id].file > 0) close(objects[id].file);
    memset(&objects[id], 0, sizeof *objects);
    objects[id].kind = kind;
}
static int kind(uint32_t id) { return id < IDS ? objects[id].kind : OTHER; }
// The compositor needs every number to be used in turn, so one it isn't told about becomes a callback that ends at once.
static void hold(uint32_t id) { objects[id].ours = 1; begin(1, 0); u(id); end(&comp); }

// --- frames

typedef struct { double sent, ready, seen; unsigned shapes; int file, asked, on; } Frame;
static Frame frames[64];
static _Atomic unsigned *shapes;
static void settle(Frame *f, int now_or_never) {
    if (!f->on || (!now_or_never && (f->ready < 0 || f->seen < 0))) return;
    note("S %.6f %.6f %.6f %u\n", f->sent, f->ready < 0 ? f->sent : f->ready, f->seen < 0 ? 0 : f->seen, f->shapes);
    if (f->file >= 0) close(f->file);
    f->on = 0;
}
static void focus(void);
static void sent(uint32_t buffer) {
    static int next;
    Frame *f = &frames[next = (next + 1) % 64];
    settle(f, 1);
    *f = (Frame){ .sent = now(), .ready = -1, .seen = -1, .shapes = *shapes, .file = -1, .on = 1 };
    if (objects[buffer].file > 0) f->file = fcntl(objects[buffer].file, F_DUPFD_CLOEXEC, 3); // readable once the GPU has finished with it
    if (f->file < 0) f->ready = f->sent;
    if (stage == 1) { f->asked = 1; stage = 2; } else f->seen = 0; // one at a time, which is enough for typing
    if (!opened) { opened = 1; note("W %.6f\n", f->sent); focus(); }
}

// --- keys, scrolling and the clipboard

static struct { uint8_t code, shift; } codes[128];
static char *layout;
static uint32_t held;
static void make_keys(void) {
    struct xkb_context *c = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
    struct xkb_rule_names us = { .rules = "evdev", .model = "pc105", .layout = "us" };
    struct xkb_keymap *k = xkb_keymap_new_from_names(c, &us, XKB_KEYMAP_COMPILE_NO_FLAGS);
    if (!k) give_up("no keyboard layout");
    layout = xkb_keymap_get_as_string(k, XKB_KEYMAP_FORMAT_TEXT_V1);
    for (int shift = 1; shift >= 0; shift--) for (int code = 58; code > 0; code--) {
        const xkb_keysym_t *s;
        if (xkb_keymap_key_get_syms_by_level(k, code + 8, 0, shift, &s) != 1) continue;
        uint32_t ch = xkb_keysym_to_utf32(s[0]);
        if (ch >= 32 && ch < 127) { codes[ch].code = code; codes[ch].shift = shift; }
    }
    codes['\r'].code = 28; codes[127].code = 14; codes[27].code = 1;
}
static uint32_t ms(void) { return (uint32_t)(uint64_t)(now() * 1000); }
static void mods(uint32_t m) {
    if (m == held) return;
    held = m;
    for (int i = 0; i < nkeyboards; i++) { begin(keyboards[i], 4); u(++serial); u(m); u(0); u(0); u(0); end(&app); }
}
static void key(int ch, uint32_t extra) {
    if (ch < 0 || ch > 127 || !codes[ch].code) return;
    mods(extra | codes[ch].shift);
    for (int down = 1; down >= 0; down--)
        for (int i = 0; i < nkeyboards; i++) { begin(keyboards[i], 3); u(++serial); u(ms()); u(codes[ch].code); u(down); end(&app); }
    if (extra) mods(0);
}
static void focus_keyboard(uint32_t id) {
    begin(id, 1); u(++serial); u(surface); u(0); end(&app);
    begin(id, 4); u(++serial); u(0); u(0); u(0); u(0); end(&app);
}
static void focus_pointer(uint32_t id) {
    begin(id, 0); u(++serial); u(surface); u(300 << 8); u(200 << 8); end(&app);
    begin(id, 5); end(&app);
}
static void focus(void) {
    for (int i = 0; i < nkeyboards; i++) focus_keyboard(keyboards[i]);
    for (int i = 0; i < npointers; i++) focus_pointer(pointers[i]);
}
static void scroll(double by) {
    for (int i = 0; i < npointers; i++) {
        begin(pointers[i], 6); u(1); end(&app); // as fingers on a touchpad do
        begin(pointers[i], 4); u(ms()); u(0); u((uint32_t)(int32_t)(-by * 256)); end(&app);
        begin(pointers[i], 5); end(&app);
    }
}
static char *board;
static size_t board_n;
static void copy(char *b, size_t n) {
    board = b; // the last one may still be going out, so it isn't freed
    board_n = n;
    begin(device, 0); u(++offer); end(&app);
    const char *types[] = { "text/plain;charset=utf-8", "UTF8_STRING", "text/plain" };
    for (int i = 0; i < 3; i++) { begin(offer, 0); text(types[i]); end(&app); }
    begin(device, 5); u(offer); end(&app);
}
typedef struct { int fd; const char *b; size_t n; } Gift;
static void *give(void *x) {
    Gift g = *(Gift *)x;
    free(x);
    fcntl(g.fd, F_SETFL, fcntl(g.fd, F_GETFL) & ~O_NONBLOCK);
    for (size_t i = 0; i < g.n;) { ssize_t w = write(g.fd, g.b + i, g.n - i); if (w > 0) i += w; else if (errno != EINTR) break; }
    close(g.fd);
    return NULL;
}

// --- messages. Each returns 1 if the message should go on as it is

static const char *string(const uint32_t *w, int *next) { const char *s = (const char *)(w + *next + 1); *next += 1 + (w[*next] + 3) / 4; return s; }

static int from_app(uint32_t id, int op, const uint32_t *w) {
    if (id >= 0xff000000) { // our clipboard's contents
        if (op == 1) {
            Gift *g = malloc(sizeof *g);
            *g = (Gift){ take_fd(&app), board, board_n };
            pthread_t t;
            pthread_create(&t, NULL, give, g);
            pthread_detach(t);
        }
        return 0;
    }
    if (id == 1) { if (op == 1) set(w[0], REGISTRY); else set(w[0], OTHER); return 1; }
    switch (kind(id)) {
    case REGISTRY: {
        int at = 1;
        const char *s = string(w, &at);
        int k = known(s);
        if (k < 0) give_up("the app used something it wasn't offered");
        uint32_t new = w[at + 1];
        set(new, KNOWN[k].kind);
        if (KNOWN[k].kind != MANAGER) return 1;
        if (clock_name && !clock_id) { // this number is where we ask when frames are shown
            objects[new].ours = 1;
            begin(id, 0); u(clock_name); text("wp_presentation"); u(1); u(clock_id = new); end(&comp);
        } else hold(new);
        return 0;
    }
    case COMPOSITOR: set(w[0], op == 0 ? SURFACE : OTHER); return 1;
    case SURFACE:
        if (op == 1) objects[id].buffer = w[0];
        else if (op == 6 && id == surface && objects[id].buffer) {
            uint32_t b = objects[id].buffer;
            objects[id].buffer = 0;
            if (stage == 1) { begin(clock_id, 1); u(id); u(feedback); end(&comp); }
            sent(b);
        } else if (op == 2 || op == 3 || op == 4 || op == 5) { if (op == 3) set(w[0], OTHER); }
        return 1;
    case SEAT:
        if (op == 0 && npointers < 8) { set(w[0], POINTER); pointers[npointers++] = w[0]; if (opened) focus_pointer(w[0]); }
        else if (op == 1 && nkeyboards < 8) { set(w[0], KEYBOARD); keyboards[nkeyboards++] = w[0]; if (opened) focus_keyboard(w[0]); }
        return 1;
    case KEYBOARD: if (op == 0) for (int i = 0; i < nkeyboards; i++) if (keyboards[i] == id) keyboards[i--] = keyboards[--nkeyboards]; return 1;
    case POINTER: if (op == 1) for (int i = 0; i < npointers; i++) if (pointers[i] == id) pointers[i--] = pointers[--npointers]; return 1;
    case SHM: if (op == 0) { set(w[0], POOL); put_fd(&comp, take_fd(&app)); } return 1;
    case POOL: if (op == 0) set(w[0], BUFFER); return 1;
    case DMABUF: if (op == 1) set(w[0], PARAMS); else if (op >= 2) set(w[0], TABLE); return 1;
    case PARAMS:
        if (op == 1) {
            int fd = take_fd(&app);
            if (w[0] == 0 && objects[id].file <= 0) objects[id].file = fcntl(fd, F_DUPFD_CLOEXEC, 3);
            put_fd(&comp, fd);
        } else if (op == 3) { set(w[0], BUFFER); objects[w[0]].file = objects[id].file; objects[id].file = 0; }
        else if (op == 2) give_up("this app makes its frames in a way the relay doesn't know (zwp_linux_buffer_params_v1.create)");
        return 1;
    case SHELL: if (op == 2) { set(w[0], ROLE); if (!surface) surface = w[1]; } else if (op == 1) set(w[0], OTHER); return 1;
    case ROLE: if (op == 1) set(w[0], TOPLEVEL); return 1;
    case MANAGER:
        if (op == 0) { set(w[0], SOURCE); hold(w[0]); }
        else if (op == 1) { set(w[0], DEVICE); device = w[0]; hold(w[0]); if (!feedback) feedback = w[0]; }
        return 0;
    case SOURCE: case DEVICE: return 0;
    }
    return 1;
}

static int from_comp(uint32_t id, int op, const uint32_t *w) {
    if (id >= 0xff000000) give_up("the compositor made an object, and that number is ours");
    if (id == 1) {
        if (op == 0) { int at = 2; note("X the compositor said: %s\n", string(w, &at)); return 1; }
        if (w[0] == feedback) { stage = clock_id ? 1 : 0; return 0; }
        if (w[0] < IDS && objects[w[0]].ours) return 0;
        set(w[0], OTHER);
        return 1;
    }
    if (id == feedback && op == 1) {
        for (int i = 0; i < 64; i++) if (frames[i].on && frames[i].asked && frames[i].seen < 0) { frames[i].seen = (double)((uint64_t)w[0] << 32 | w[1]) + w[2] / 1e9; settle(&frames[i], 0); }
        return 0;
    }
    if (id == feedback) { if (op == 2) for (int i = 0; i < 64; i++) if (frames[i].on && frames[i].asked && frames[i].seen < 0) { frames[i].seen = 0; settle(&frames[i], 0); } return 0; }
    if (id < IDS && objects[id].ours) return 0;
    switch (kind(id)) {
    case REGISTRY: {
        if (op) return 1;
        int at = 1;
        const char *s = string(w, &at);
        if (!strcmp(s, "wp_presentation")) clock_name = w[0];
        int k = known(s);
        if (k >= 0 && KNOWN[k].kind == MANAGER) { begin(id, 0); u(w[0]); text(s); u(w[at] < 3 ? w[at] : 3); end(&app); return 0; }
        return k >= 0;
    }
    case KEYBOARD:
        if (op == 0) { // always the same layout, so that we know which key types what
            close(take_fd(&comp));
            size_t n = strlen(layout) + 1;
            int fd = memfd_create("layout", MFD_CLOEXEC);
            if (write(fd, layout, n) != (ssize_t)n) give_up("no room for a keyboard layout");
            begin(id, 0); u(1); u(n); end(&app);
            put_fd(&app, fd);
            return 0;
        }
        return op == 5; // how fast keys repeat
    case POINTER: return 0;
    case TABLE: if (op == 1) put_fd(&app, take_fd(&comp)); return 1;
    case PARAMS: if (op == 0) give_up("the compositor made a buffer, and that number is ours"); return 1;
    case TOPLEVEL:
        // It may be any size it likes, as on a Mac: tiling would give each terminal a different number of cells.
        if (op == 0) { begin(id, 0); u(0); u(0); u(4); u(4); end(&app); return 0; }
        return 1;
    }
    return 1;
}
static void pass(Side *from, Side *to, int (*look)(uint32_t, int, const uint32_t *)) {
    size_t at = 0;
    while (from->n - at >= 8) {
        uint32_t *w = (uint32_t *)(from->in + at);
        size_t len = w[1] >> 16;
        if (len < 8 || len % 4) give_up("a message makes no sense");
        if (from->n - at < len) break;
        if (look(w[0], w[1] & 0xffff, w + 2)) put(to, w, len);
        at += len;
    }
    memmove(from->in, from->in + at, from->n -= at);
    if (!from->n && from->nfds) give_up("a file came with a message the relay doesn't know");
}

// --- orders

static struct { int left, i, vary; double every, by, next; char what; } run;
static void step(void) {
    note("K %.6f\n", now());
    if (run.what == 'k') key('a', 0); else scroll(run.by);
}
static void after(void) { // a little at random, so that it doesn't keep time with the display
    run.i++;
    run.next = run.next + run.every;
    if (run.next < now()) run.next = now();
    if (run.vary) run.next += rand() % 17000 / 1e6 - .0085;
}
static void order(char *l) {
    char *a[4] = { l };
    for (int i = 1; i < 4; i++) { if (!a[i - 1] || !(a[i] = strchr(a[i - 1], '\t'))) break; *a[i]++ = 0; if (!strcmp(l, "line") || !strcmp(l, "type")) break; }
    if (!strcmp(l, "quit")) exit(0);
    else if (!strcmp(l, "keys")) { run = (typeof(run)){ .left = atoi(a[1]), .every = atof(a[2]) / 1e3, .vary = 1, .next = now(), .what = 'k' }; }
    else if (!strcmp(l, "scroll")) { run = (typeof(run)){ .left = atoi(a[1]), .every = atof(a[2]) / 1e3, .by = atof(a[3]), .next = now(), .what = 's' }; }
    else if (!strcmp(l, "type")) { note("K %.6f\n", now()); for (char *c = a[1]; *c; c++) key(*c, 0); key('\r', 0); }
    else if (!strcmp(l, "erase")) for (int i = atoi(a[1]); i > 0; i--) key(127, 0);
    else if (!strcmp(l, "return")) { note("K %.6f\n", now()); key('\r', 0); }
    else if (!strcmp(l, "escape")) key(27, 0);
    else if (!strcmp(l, "line") || !strcmp(l, "paste")) {
        if (!device) give_up("the app has no clipboard");
        if (*l == 'l') copy(strdup(a[1]), strlen(a[1]));
        else {
            FILE *f = fopen(a[1], "r");
            char *b = NULL;
            size_t room = 0;
            ssize_t n = f ? getdelim(&b, &room, 0, f) : -1;
            if (n < 0) give_up("no file to paste");
            fclose(f);
            copy(b, n);
        }
        note("K %.6f\n", now());
        key('V', 4); // Ctrl-Shift-V
    }
}

static int address(struct sockaddr_un *a, const char *path) { a->sun_family = AF_UNIX; if (strlen(path) >= sizeof a->sun_path) return -1; strcpy(a->sun_path, path); return 0; }
int main(int n, char **v) {
    struct sockaddr_un a;
    signal(SIGPIPE, SIG_IGN);
    if (n != 5 || address(&a, v[1])) return 2;
    notes = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (connect(notes, (void *)&a, sizeof a)) return 9;
    make_keys();
    int f = open(v[4], O_RDWR | O_CREAT | O_CLOEXEC, 0600);
    if (f < 0 || ftruncate(f, 4096) || (shapes = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, f, 0)) == MAP_FAILED) give_up("no shared memory");
    int marks = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (address(&a, v[3]) || bind(marks, (void *)&a, sizeof a)) give_up("no socket for markers");
    int door = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (address(&a, v[2]) || bind(door, (void *)&a, sizeof a) || listen(door, 4)) give_up("no display socket");
    const char *d = getenv("WAYLAND_DISPLAY"), *dir = getenv("XDG_RUNTIME_DIR");
    char path[256];
    snprintf(path, sizeof path, *d == '/' ? "%.0s%s" : "%s/%s", dir ? dir : "", d);
    comp.fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (address(&a, path) || connect(comp.fd, (void *)&a, sizeof a)) give_up("can't reach the compositor");
    note("R\n");
    app.fd = accept4(door, NULL, NULL, SOCK_CLOEXEC);
    close(door);

    static char orders[1 << 20];
    size_t got = 0;
    for (;;) {
        struct pollfd p[4 + 64] = { { notes, POLLIN, 0 }, { app.fd, POLLIN | (app.nout ? POLLOUT : 0), 0 }, { comp.fd, POLLIN | (comp.nout ? POLLOUT : 0), 0 }, { marks, POLLIN, 0 } };
        int np = 4, who[64];
        for (int i = 0; i < 64; i++) if (frames[i].on && frames[i].ready < 0) { who[np - 4] = i; p[np++] = (struct pollfd){ frames[i].file, POLLIN, 0 }; }
        struct timespec t = { 0 }, *wait = NULL;
        if (run.what) {
            double s = run.next - now();
            if (s > 0) { t.tv_sec = (time_t)s; t.tv_nsec = (long)((s - (time_t)s) * 1e9); }
            wait = &t;
        }
        if (ppoll(p, np, wait, NULL) < 0 && errno != EINTR) give_up("can't wait");
        for (int i = 4; i < np; i++) if (p[i].revents) { Frame *f = &frames[who[i - 4]]; f->ready = now(); settle(f, 0); }
        if (p[3].revents) {
            char b[256];
            ssize_t r;
            while ((r = recv(marks, b, sizeof b, MSG_DONTWAIT)) > 0) say(b, r);
        }
        if (p[2].revents & (POLLIN | POLLHUP)) { if (!receive(&comp)) give_up("the compositor closed the connection"); pass(&comp, &app, from_comp); }
        if (p[1].revents & (POLLIN | POLLHUP)) { if (!receive(&app)) exit(0); pass(&app, &comp, from_app); }
        if (p[0].revents) {
            ssize_t r = read(notes, orders + got, sizeof orders - got);
            if (r <= 0) exit(0);
            got += r;
            char *s = orders, *e;
            while ((e = memchr(s, '\n', orders + got - s))) { *e = 0; order(s); s = e + 1; }
            memmove(orders, s, got -= s - orders);
        }
        if (run.what && now() >= run.next) {
            if (run.i == run.left) { note("E %.6f\n", now()); run.what = 0; } else { step(); after(); }
        }
        flush(&app);
        flush(&comp);
    }
}
