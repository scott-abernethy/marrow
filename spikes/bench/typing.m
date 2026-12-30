// Times typing in an unmodified Marrow. Loaded only by typing.py, with DYLD_INSERT_LIBRARIES.
// It types "a" into Marrow's own window and notes when each stage happens:
//   K key posted   W sent to the shell   R output received   P frame sent, frame on screen, size
// The size is how many shapes the frame draws, so the frame with a new letter is a larger one.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/runtime.h>
#include <pthread.h>
#include <unistd.h>

static struct { char kind; double a, b; unsigned n; } notes[200000];
static int count;
static unsigned shapes;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static void note(char kind, double a, double b, unsigned n) {
    pthread_mutex_lock(&lock);
    if (count < 200000) { notes[count].kind = kind; notes[count].a = a; notes[count].b = b; notes[count++].n = n; }
    pthread_mutex_unlock(&lock);
}

static ssize_t my_read(int fd, void *b, size_t n) {
    ssize_t r = read(fd, b, n);
    if (r > 0 && isatty(fd)) note('R', CACurrentMediaTime(), 0, (unsigned)r);
    return r;
}
static ssize_t my_write(int fd, const void *b, size_t n) {
    if (isatty(fd)) note('W', CACurrentMediaTime(), 0, (unsigned)n);
    return write(fd, b, n);
}
#define SWAP(new, old) __attribute__((used, section("__DATA,__interpose"))) static const void *swap_##old[] = { new, old }
SWAP(my_read, read);
SWAP(my_write, write);

typedef void (*Draw)(id, SEL, MTLPrimitiveType, NSUInteger, NSUInteger, NSUInteger, NSUInteger);
typedef void (*Present)(id, SEL, id<MTLDrawable>);
static Draw old_draw;
static Present old_present;
static void my_draw(id s, SEL c, MTLPrimitiveType t, NSUInteger v, NSUInteger vn, NSUInteger n, NSUInteger base) {
    shapes += (unsigned)n;
    old_draw(s, c, t, v, vn, n, base);
}
static void my_present(id s, SEL c, id<MTLDrawable> d) {
    double sent = CACurrentMediaTime();
    unsigned n = shapes;
    shapes = 0;
    [d addPresentedHandler:^(id<MTLDrawable> x) { note('P', sent, x.presentedTime, n); }];
    old_present(s, c, d);
}
static IMP hook(Class k, SEL s, IMP new) {
    Method m = class_getInstanceMethod(k, s);
    IMP old = method_getImplementation(m);
    if (!class_addMethod(k, s, new, method_getTypeEncoding(m))) method_setImplementation(m, new);
    return old;
}
static void finish(void) {
    FILE *f = fopen(getenv("MARROW_TYPING"), "w");
    pthread_mutex_lock(&lock);
    for (int i = 0; f && i < count; i++) fprintf(f, "%c %.6f %.6f %u\n", notes[i].kind, notes[i].a, notes[i].b, notes[i].n);
    if (f) fclose(f);
    _exit(0);
}

__attribute__((constructor)) static void start(void) {
    if (!getenv("MARROW_TYPING")) return;
    unsetenv("DYLD_INSERT_LIBRARIES"); // the shell and its programs run as normal
    id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
    id<MTLCommandBuffer> cb = [[dev newCommandQueue] commandBuffer];
    MTLTextureDescriptor *td = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:4 height:4 mipmapped:NO];
    td.usage = MTLTextureUsageRenderTarget;
    MTLRenderPassDescriptor *rp = [MTLRenderPassDescriptor renderPassDescriptor];
    rp.colorAttachments[0].texture = [dev newTextureWithDescriptor:td];
    id<MTLRenderCommandEncoder> e = [cb renderCommandEncoderWithDescriptor:rp];
    old_draw = (Draw)hook(object_getClass(e), @selector(drawPrimitives:vertexStart:vertexCount:instanceCount:baseInstance:), (IMP)my_draw);
    old_present = (Present)hook(object_getClass(cb), @selector(presentDrawable:), (IMP)my_present);
    [e endEncoding];
    [cb commit];

    static dispatch_source_t timer;
    static int left;
    left = atoi(getenv("MARROW_KEYS"));
    timer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, dispatch_get_main_queue());
    dispatch_source_set_timer(timer, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC), 173 * NSEC_PER_MSEC, 0);
    dispatch_source_set_event_handler(timer, ^{
        NSWindow *w = NSApp.windows.firstObject;
        if (!left-- || !w) finish();
        usleep(arc4random_uniform(17000)); // spread keys over the display's refresh cycle
        double t = CACurrentMediaTime();
        note('K', t, 0, 0);
        for (int up = 0; up < 2; up++)
            [NSApp postEvent:[NSEvent keyEventWithType:up ? NSEventTypeKeyUp : NSEventTypeKeyDown location:NSZeroPoint modifierFlags:0 timestamp:t windowNumber:w.windowNumber context:nil characters:@"a" charactersIgnoringModifiers:@"a" isARepeat:NO keyCode:0] atStart:NO];
    });
    dispatch_resume(timer);
}
