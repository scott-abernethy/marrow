# Why was Blood slower than Ghostty?

**Blood's packages aren't slow. The `bterm` app reads output in an inefficient way, and a 13-line change makes it as fast as Ghostty or faster.** Marrow doesn't use `bterm`, so it needs no patch, only a well-built reading loop.

We also found that `bterm` shows each typed letter about 15 ms late. That is fixable too, and Marrow must avoid the same mistake.

**Recommendation:** use Blood's `vt` and `pty` as they are. Don't carry patches, don't wait for upstream, and don't switch to `libghostty-vt` for speed.

Tested on 30 December 2026 with Blood 0.0.26, Ghostty 1.4.0, macOS 27.0 and an M1 Pro.

## Printing speed

| MB/s | `bterm` before | `bterm` patched | Ghostty |
|---|---|---|---|
| Plain text | 157 | 211 | 197 |
| Coloured text | 158 | 226 | 141 |
| Unicode text | 157 | 197 | 185 |
| Cursor movement | 160 | 233 | 182 |

Each figure is the median of nine runs over three launches, in alternating order, with both patches applied. Treat plain text and unicode as a tie with Ghostty.

### The cause

The cause is the same for plain text, unicode and cursor movement. macOS hands over a program's output at most 1 KiB at a time. `bterm` went to sleep after almost every piece and had to be woken for the next one.

| Layer, MB/s | Plain | Colour | Unicode | Cursor |
|---|---|---|---|---|
| `vt` alone, from memory | 1,613 | 279 | 598 | 328 |
| Reading only, sleeping after each piece (C) | 182 | 194 | 193 | 191 |
| Reading only, checking 8 more times first (C) | 319 | 344 | 317 | 332 |
| `pty` and `vt`, one thread | 184 | 112 | 208 | 115 |
| `pty` and `vt`, two threads | 222 | 223 | 197 | 219 |

- **`vt` isn't the limit.** It is faster than either terminal on every kind of output.
- **One thread isn't enough** for colour and cursor movement, because the program has to wait while we parse. It is fine for unicode, and close for plain text.
- **Two threads match or beat Ghostty** with Blood's packages unmodified.

## Typing

| Key press to screen, inside `bterm` | Before | Patched |
|---|---|---|
| Typical (median) | 43 ms | 28 ms |
| Slow (95th percentile) | 48 ms | 32 ms |

`bterm` drew a frame for the key press before the letter came back from the program. Its limit of one frame per 8 ms then delayed the frame with the letter in it. The patch waits up to 4 ms for the letter, so both share one frame. Of the remaining 28 ms, about 25 ms is macOS and the display.

**We still can't compare this with Ghostty**, because the method needs a change inside the app. What we can compare is how long each takes to answer a question from a program, which leaves out drawing: about 0.5 ms for `bterm` and 0.7 ms for Ghostty.

### Measuring it

[`latency.py`](../spikes/bench/latency.py) uses a specially built app that types into its own window and asks macOS when each frame was shown. It needs no permission and records nothing. Marrow can use the same method on itself.

To compare with Ghostty, film the keyboard and screen with a phone in slow motion, at 240 frames a second. That is accurate to about 4 ms and includes everything. The software alternative needs Accessibility and Screen Recording permission.

## Idle CPU

**A quiet `bterm` window uses no more CPU than Ghostty.** Step 0 measured just after the speed test, when `bterm` still has tidying to do, such as compressing old output.

| CPU use | `bterm` | Ghostty |
|---|---|---|
| New window, doing nothing | 0.2–0.6% | 0.4–0.8% |
| 1.5 s after the speed test, as in step 0 | 1.5% | 0.5% |
| 12 s after the speed test (two runs) | 0.7–0.8% | 0.4% |

Compression explains only part of the last two rows, and we haven't found the rest. The suspected timers aren't significant in a new window: turning off cursor blink made no measurable difference.

**Guests cost almost nothing when idle.** With only `vt` and `pty`, and no timers, 100 idle guests used no measurable CPU after starting, and about 30 KB of memory each. Checking all 100 every 50 ms for a hidden password prompt, as `bterm` does, added about 0.05 seconds of CPU over 10 seconds. Memory will be much higher for guests with a lot of saved output.

## What Marrow should do

Marrow now does the first two, which made it print faster than Ghostty on most tests: see [step 2](step-2.md#measurements). It also avoids `bterm`'s typing delay, by not drawing for a key press that changes nothing visible, so it needs no 4 ms wait.

1. **Use separate threads for reading and parsing.** `two` in [`layers`](../spikes/bench/layers/main.blood) is a working example.
2. **After a full 1 KiB read, check about 8 more times before sleeping.**
3. **Make the PTY non-blocking and read with `Pty.read_some`.** Use `Pty.read_within` only to sleep. Using it for every read limited us to about 150 MB/s.
4. **Don't draw for a key press alone.** Wait up to 4 ms for the program's reply.
5. **Check for password prompts only in the guest being typed into.**

## Patches and issues

The [patches](../patches/blood/README.md) apply to `bterm` only. All 158 of its tests pass with them, but we added no new ones. Two [issue drafts](blood/issues) are on hold; neither has been posted. We found no existing reports of either problem, and no security problems, though we didn't look for those specifically.

One idea failed: collecting more output before parsing, on a single thread, made unicode about a third slower.

## How far to trust this

- **The printing and typing gains are solid.** They are far larger than the variation between runs, and both appeared in every comparison we made.
- **The Mac was in normal use.** Treat differences under 10% as a tie. The layer table is rougher: an earlier set of the same runs came out up to 20% lower.
- **Everything in the tables was repeated.** Another session had loaded the Mac heavily during some of our first runs. The speed, typing, layer and idle figures here are from a second set, taken once it was quiet, and the conclusions didn't change.
- **Typing times leave out the keyboard** and macOS's delivery of the key press. They come from two runs of about 160 keys each, before and after.
- **Only macOS was tested.** Linux returns larger pieces, so the printing gap may not exist there.

## Repeating it

Get Blood's source at `v0.0.26` and apply the patches. Build `bterm.main`, then package it with `apps/bterm/scripts/package-mac.sh --stage-only`. Run [`drive.py`](../spikes/bench/drive.py) for speed. For typing, also apply [`latency-probe.patch`](../spikes/bench/latency-probe.patch) and run `latency.py`. For the layers, copy `spikes/bench/layers` to `apps/layers` in Blood's source and build `layers.main`.
