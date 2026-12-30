/* What only a window needs from the system. The rest is in engine/native.c. */
#include <stddef.h>
#include <stdint.h>
#ifndef __linux__
#include <objc/message.h>
#include <objc/runtime.h>
#endif

extern uint64_t blood_ui_post_event(uint64_t host, uint64_t kind, uint64_t mods, int64_t a, int64_t b);
extern void marrow_wake_with(void (*f)(void));

/* Wakes the window's loop when the engine has something new. Call it before the engine starts. */
static uint64_t window;
static void wake(void) { blood_ui_post_event(window, 0x4d52, 0, 0, 0); }
void desktop_wake(uint64_t host) { window = host; marrow_wake_with(wake); }

/* Shows the image at `path` in the Dock and the app switcher, which a program outside an .app bundle
   can't declare any other way. Call it on the main thread, once the window is open.
   Linux takes the icon from a .desktop file instead, so there this does nothing. */
void desktop_icon(const uint8_t *path) {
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
int32_t desktop_still(void) {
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
