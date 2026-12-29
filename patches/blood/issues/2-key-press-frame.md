Draft, not posted. Checked for duplicates on 30 December 2026: none found.

# [bterm] Each key press draws an unchanged frame first, which delays the echo by about 10 ms

**Version:** 0.0.26, macOS 27.0, M1 Pro, built-in display.

## What happens

Typing one letter at a shell draws two frames. The first is drawn because of the key press (`input_dirty`) and shows nothing new. The echo arrives about a millisecond later, but `dm_MIN_FRAME_NS` then holds its frame back for 8 ms.

## Evidence

An instrumented build posted key events to its own window and logged each frame's glyph count, when it was committed, and `presentedTime` from `addPresentedHandler`. The child echoed one letter per key. The cursor didn't blink. The new glyph was in the second frame:

```
key       0.0 ms
echo      1.6 ms
frame     2.6 ms   28 glyphs
frame    12.5 ms   29 glyphs
```

## Suggested change

When a key press is the only reason to draw, wait up to about 4 ms for output from the program. Draw as soon as output arrives, or when the time is up.

Two runs of each, about 160 keys per run, medians:

| | Before | After |
|---|---|---|
| Frames per key | 2.0 | 1.0 |
| Echo written to frame committed | 10 ms | 1.2 ms |
| Key event to frame on screen | 43 ms | 27 ms |

These times start when the event is posted inside the app, so they leave out the keyboard and the system's own event delivery.
