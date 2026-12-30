// Loaded into each terminal by run.py, with DYLD_INSERT_LIBRARIES. The app itself is unmodified.
// It types, pastes and scrolls in the app's own window, and notes when output arrives and frames are ready.
// It has its own clipboard, so yours is neither read nor changed.
//
// Orders arrive on a socket, one a line, and notes go back the same way:
//   S when        a frame that shows `shapes` things was sent, ready, and on screen (0 if unknown)
//   K when        a key, paste or scroll was posted
//   M when name   a marker from mark.c arrived from a program
//   W, E, I      the window opened, a run of keys or scrolls ended, and facts about the window
#import <AppKit/AppKit.h>
#import <IOSurface/IOSurface.h>
#import <Metal/Metal.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/runtime.h>
#include <fcntl.h>
#include <pthread.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static int sock = -1;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t some = PTHREAD_COND_INITIALIZER;
static double now(void) { return CACurrentMediaTime(); }

// Notes wait in memory, and are written by a thread of their own so that no caller waits.
static char *pending;
static size_t used, room;
static void note(const char *fmt, ...) {
    char b[256];
    va_list a;
    va_start(a, fmt);
    int n = vsnprintf(b, sizeof b, fmt, a);
    va_end(a);
    pthread_mutex_lock(&lock);
    if (used + n > room) pending = realloc(pending, room = (used + n) * 2 + 65536);
    memcpy(pending + used, b, n);
    used += n;
    pthread_cond_signal(&some);
    pthread_mutex_unlock(&lock);
}
static void *writer(void *x) {
    for (;; usleep(2000)) { // sleeps for good when there is nothing to say, so that CPU at rest is the app's own
        pthread_mutex_lock(&lock);
        while (!used) pthread_cond_wait(&some, &lock);
        char *b = pending;
        size_t n = used;
        pending = NULL;
        used = room = 0;
        pthread_mutex_unlock(&lock);
        for (size_t i = 0; i < n;) {
            ssize_t w = write(sock, b + i, n - i);
            if (w <= 0) _exit(0);
            i += w;
        }
        free(b);
    }
}

// Output. A marker is ESC ]7777;NAME BEL, which terminals ignore. It may be split between two reads.
static const char MARK[] = "\033]7777;";
static struct { char b[96]; size_t n; } tails[1024];
static void scan(int fd, const char *b, size_t n) {
    if (fd < 0 || fd >= 1024) return;
    double t = now();
    // While text is printing, only the start of the marker is looked for, which costs next to nothing.
    char *joined = NULL;
    const char *s = b;
    size_t len = n;
    if (tails[fd].n) {
        len = tails[fd].n + n;
        joined = malloc(len);
        memcpy(joined, tails[fd].b, tails[fd].n);
        memcpy(joined + tails[fd].n, b, n);
        s = joined;
        tails[fd].n = 0;
    }
    const char *p = s, *end = s + len;
    while ((p = memmem(p, end - p, MARK, 7))) {
        const char *e = memchr(p, 7, end - p);
        if (!e) break;
        note("M %.6f %.*s\n", t, (int)(e - p - 7), p + 7);
        p = e;
    }
    if (!p) for (p = end - (len < 6 ? len : 6); p < end && memcmp(p, MARK, end - p); p++) {}
    if (p < end && end - p < 96) memcpy(tails[fd].b, p, tails[fd].n = end - p);
    free(joined);
}
static ssize_t my_read(int fd, void *b, size_t n) {
    ssize_t r = read(fd, b, n);
    if (r > 0 && fd != sock) scan(fd, b, r);
    return r;
}
__attribute__((used, section("__DATA,__interpose"))) static const void *swap_read[] = { my_read, read };

// Frames. Each is known by the surface it is drawn on: Marrow and bterm present drawables, and Ghostty
// gives its layer a finished surface.
typedef struct { unsigned id, shapes; double gpu; } Frame;
static Frame frames[64];
static __thread int drawing;
static Frame *frame(unsigned id) {
    static int next;
    for (int i = 0; i < 64; i++) if (frames[i].id == id) return &frames[i];
    next = (next + 1) % 64;
    frames[next] = (Frame){ id };
    return &frames[next];
}
static IMP hook(Class k, SEL s, IMP new) {
    Method m = class_getInstanceMethod(k, s);
    if (!m) return NULL;
    IMP old = method_getImplementation(m);
    if (!class_addMethod(k, s, new, method_getTypeEncoding(m))) method_setImplementation(m, new);
    return old;
}
static id (*old_encoder)(id, SEL, MTLRenderPassDescriptor *);
static id my_encoder(id s, SEL c, MTLRenderPassDescriptor *d) {
    IOSurfaceRef io = d.colorAttachments[0].texture.iosurface;
    drawing = io ? (int)IOSurfaceGetID(io) : 0;
    if (io && d.colorAttachments[0].loadAction != MTLLoadActionLoad) {
        pthread_mutex_lock(&lock);
        frame(drawing)->shapes = 0;
        pthread_mutex_unlock(&lock);
    }
    return old_encoder(s, c, d);
}
static void drew(NSUInteger n) {
    if (!drawing) return;
    pthread_mutex_lock(&lock);
    frame(drawing)->shapes += (unsigned)n;
    pthread_mutex_unlock(&lock);
}
static void (*old_draw_base)(id, SEL, NSUInteger, NSUInteger, NSUInteger, NSUInteger, NSUInteger);
static void my_draw_base(id s, SEL c, NSUInteger t, NSUInteger v, NSUInteger vn, NSUInteger n, NSUInteger b) { drew(n); old_draw_base(s, c, t, v, vn, n, b); }
static void (*old_draw)(id, SEL, NSUInteger, NSUInteger, NSUInteger, NSUInteger);
static void my_draw(id s, SEL c, NSUInteger t, NSUInteger v, NSUInteger vn, NSUInteger n) { drew(n); old_draw(s, c, t, v, vn, n); }
static void (*old_present)(id, SEL, id<CAMetalDrawable>);
static void my_present(id<MTLCommandBuffer> s, SEL c, id<CAMetalDrawable> d) {
    double sent = now();
    IOSurfaceRef io = d.texture.iosurface;
    pthread_mutex_lock(&lock);
    unsigned n = io ? frame(IOSurfaceGetID(io))->shapes : 0;
    pthread_mutex_unlock(&lock);
    __block double ready = 0, seen = -1;
    __block int left = 2;
    void (^done)(void) = ^{
        pthread_mutex_lock(&lock);
        int last = --left == 0;
        pthread_mutex_unlock(&lock);
        if (last) note("S %.6f %.6f %.6f %u\n", sent, ready, seen, n);
    };
    [s addCompletedHandler:^(id<MTLCommandBuffer> b) { ready = b.GPUEndTime; done(); }];
    [d addPresentedHandler:^(id<MTLDrawable> x) { seen = x.presentedTime; done(); }];
    old_present(s, c, d);
}
static void (*old_contents)(id, SEL, id);
static void my_contents(id s, SEL c, id v) {
    if (v && CFGetTypeID((__bridge CFTypeRef)v) == IOSurfaceGetTypeID()) {
        double t = now();
        pthread_mutex_lock(&lock);
        unsigned n = frame(IOSurfaceGetID((__bridge IOSurfaceRef)v))->shapes;
        pthread_mutex_unlock(&lock);
        note("S %.6f %.6f 0 %u\n", t, t, n);
    }
    old_contents(s, c, v);
}
static void hook_drawing(void) {
    id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
    id<MTLCommandBuffer> cb = [[dev newCommandQueue] commandBuffer];
    MTLTextureDescriptor *td = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:4 height:4 mipmapped:NO];
    td.usage = MTLTextureUsageRenderTarget;
    MTLRenderPassDescriptor *rp = [MTLRenderPassDescriptor renderPassDescriptor];
    rp.colorAttachments[0].texture = [dev newTextureWithDescriptor:td];
    id<MTLRenderCommandEncoder> e = [cb renderCommandEncoderWithDescriptor:rp];
    old_draw_base = (void *)hook(object_getClass(e), @selector(drawPrimitives:vertexStart:vertexCount:instanceCount:baseInstance:), (IMP)my_draw_base);
    old_draw = (void *)hook(object_getClass(e), @selector(drawPrimitives:vertexStart:vertexCount:instanceCount:), (IMP)my_draw);
    old_present = (void *)hook(object_getClass(cb), @selector(presentDrawable:), (IMP)my_present);
    old_encoder = (void *)hook(object_getClass(cb), @selector(renderCommandEncoderWithDescriptor:), (IMP)my_encoder);
    [e endEncoding];
    [cb commit];
    old_contents = (void *)hook(CALayer.class, @selector(setContents:), (IMP)my_contents);
}

// A clipboard of its own.
static NSPasteboard *board;
static id my_board(id s, SEL c) { return board; }

// Scrolls made here have no window of their own, so they are told ours.
static const int64_t OURS = 0x6d617272;
static BOOL ours(NSEvent *e) { return e.type == NSEventTypeScrollWheel && e.CGEvent && CGEventGetIntegerValueField(e.CGEvent, kCGEventSourceUserData) == OURS; }
static NSWindow *window(void) {
    for (NSWindow *w in NSApp.windows) if (w.visible && w.canBecomeKeyWindow && w.frame.size.height > 200) return w;
    return nil;
}
static id (*old_window)(id, SEL);
static id my_window(id s, SEL c) { return ours(s) ? window() : old_window(s, c); }
static NSInteger (*old_number)(id, SEL);
static NSInteger my_number(id s, SEL c) { return ours(s) ? window().windowNumber : old_number(s, c); }
static NSPoint (*old_place)(id, SEL);
static NSPoint my_place(id s, SEL c) {
    if (!ours(s)) return old_place(s, c);
    NSSize z = window().contentView.bounds.size;
    return NSMakePoint(z.width / 2, z.height / 2);
}

static void key(NSString *c, NSEventModifierFlags f, int code) {
    NSWindow *w = window();
    for (int up = 0; up < 2; up++)
        [NSApp postEvent:[NSEvent keyEventWithType:up ? NSEventTypeKeyUp : NSEventTypeKeyDown location:NSZeroPoint modifierFlags:f timestamp:now() windowNumber:w.windowNumber context:nil characters:c charactersIgnoringModifiers:c isARepeat:NO keyCode:code] atStart:NO];
}
// Runs `step` `n` times on the main thread, `ms` apart, a little at random so that it doesn't keep time with the display.
static void repeat(int n, double ms, BOOL vary, void (^step)(int)) {
    __block int i = 0;
    dispatch_source_t t = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, dispatch_get_main_queue());
    dispatch_source_set_timer(t, DISPATCH_TIME_NOW, ms * NSEC_PER_MSEC, 0);
    dispatch_source_set_event_handler(t, ^{
        if (i == n) { note("E %.6f\n", now()); dispatch_source_cancel(t); return; }
        if (vary) usleep(arc4random_uniform(17000));
        step(i++);
    });
    dispatch_resume(t);
}
static void order(NSString *line) {
    NSArray<NSString *> *a = [line componentsSeparatedByString:@"\t"];
    NSString *v = a[0];
    if ([v isEqual:@"keys"]) repeat(a[1].intValue, a[2].doubleValue, YES, ^(int i) { note("K %.6f\n", now()); key(@"a", 0, 0); });
    else if ([v isEqual:@"type"]) { // the text, then Return, as fast as they can go
        note("K %.6f\n", now());
        for (NSUInteger i = 0; i < a[1].length; i++) key([a[1] substringWithRange:NSMakeRange(i, 1)], 0, 0);
        key(@"\r", 0, 36);
    }
    else if ([v isEqual:@"erase"]) for (int i = 0; i < a[1].intValue; i++) key(@"\x7f", 0, 51);
    else if ([v isEqual:@"return"]) { note("K %.6f\n", now()); key(@"\r", 0, 36); }
    else if ([v isEqual:@"escape"]) key(@"\x1b", 0, 53);
    else if ([v isEqual:@"paste"] || [v isEqual:@"line"]) {
        [board clearContents];
        [board setString:[v isEqual:@"line"] ? a[1] : [NSString stringWithContentsOfFile:a[1] encoding:NSUTF8StringEncoding error:nil] forType:NSPasteboardTypeString];
        note("K %.6f\n", now());
        key(@"v", NSEventModifierFlagCommand, 9);
    }
    else if ([v isEqual:@"scroll"]) {
        double by = a[3].doubleValue;
        repeat(a[1].intValue, a[2].doubleValue, NO, ^(int i) {
            CGEventRef e = CGEventCreateScrollWheelEvent(NULL, kCGScrollEventUnitPixel, 1, (int)by);
            CGEventSetIntegerValueField(e, kCGEventSourceUserData, OURS);
            CGEventSetIntegerValueField(e, kCGScrollWheelEventIsContinuous, 1);
            NSEvent *n = [NSEvent eventWithCGEvent:e];
            note("K %.6f\n", now());
            [NSApp postEvent:n atStart:NO];
            CFRelease(e);
        });
    }
    else if ([v isEqual:@"state"]) {
        NSWindow *w = window();
        note("I %.0f %.0f %d %d %.0f\n", w.frame.size.width, w.frame.size.height, w.isKeyWindow, (w.occlusionState & NSWindowOcclusionStateVisible) != 0, (double)w.screen.maximumFramesPerSecond);
    }
    else if ([v isEqual:@"front"]) { [window() makeKeyAndOrderFront:nil]; [NSApp activateIgnoringOtherApps:YES]; }
}
static void *reader(void *x) {
    FILE *f = fdopen(dup(sock), "r");
    char *b = NULL;
    size_t n = 0;
    ssize_t r;
    while ((r = getline(&b, &n, f)) > 0) {
        b[r - 1] = 0;
        NSString *s = @(b);
        if ([s isEqual:@"quit"]) break;
        dispatch_async(dispatch_get_main_queue(), ^{ order(s); });
    }
    _exit(0);
}

__attribute__((constructor)) static void start(void) {
    char *path = getenv("MARROW_SPEED");
    unsetenv("DYLD_INSERT_LIBRARIES"); // the shell and its programs run as normal
    unsetenv("MARROW_SPEED");
    if (!path) return;
    sock = socket(AF_UNIX, SOCK_STREAM, 0);
    struct sockaddr_un a = { .sun_family = AF_UNIX };
    strlcpy(a.sun_path, path, sizeof a.sun_path);
    if (connect(sock, (void *)&a, sizeof a)) _exit(9);
    fcntl(sock, F_SETFD, FD_CLOEXEC);
    int on = 1;
    setsockopt(sock, SOL_SOCKET, SO_NOSIGPIPE, &on, sizeof on);
    board = [NSPasteboard pasteboardWithUniqueName];
    hook(object_getClass(NSPasteboard.class), @selector(generalPasteboard), (IMP)my_board);
    old_window = (void *)hook(NSEvent.class, @selector(window), (IMP)my_window);
    old_number = (void *)hook(NSEvent.class, @selector(windowNumber), (IMP)my_number);
    old_place = (void *)hook(NSEvent.class, @selector(locationInWindow), (IMP)my_place);
    hook_drawing();
    pthread_t t;
    pthread_create(&t, NULL, writer, NULL);
    pthread_create(&t, NULL, reader, NULL);
    // The window is ready once it is on screen and takes keys.
    dispatch_source_t w = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, dispatch_get_main_queue());
    dispatch_source_set_timer(w, DISPATCH_TIME_NOW, 2 * NSEC_PER_MSEC, 0);
    dispatch_source_set_event_handler(w, ^{
        NSWindow *n = window();
        if (!n) return;
        dispatch_source_cancel(w);
        note("W %.6f\n", now());
    });
    dispatch_resume(w);
}
