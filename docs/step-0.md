# Step 0: is Blood ready to build on?

**Yes. Continue to step 1.** Blood's terminal packages work, programs run correctly in them, and a separate project can use them. `bterm` is slower than Ghostty at printing most kinds of output, and we haven't measured typing latency, which matters most.

Tested on 30 December 2026: Blood 0.0.26, Ghostty 1.4.0, macOS 27.0, M1 Pro with 32 GB.

## Speed

| Measure | bterm | Ghostty | bterm compared |
|---|---|---|---|
| Plain text | 149 MB/s | 194 MB/s | 23% slower |
| Coloured text | 148 MB/s | 140 MB/s | 6% faster |
| Unicode text | 131 MB/s | 176 MB/s | 26% slower |
| Cursor movement | 132 MB/s | 167 MB/s | 21% slower |
| Launch to first reply | 279 ms | 325 ms | 14% faster |
| Memory after the test | 72 MB | 71 MB | Same |
| CPU when idle | 1.5% | 0.5% | Higher |

Throughput is the median of nine runs across three launches, and launch time is the median of five. Both windows were 100 by 30 for throughput, using default settings.

**How far to trust this:** the Mac was in normal use, and a leftover `top` from our own tests was running throughout. Runs alternated between the two terminals, so this should affect both alike, but treat differences under about 10% as a tie. Throughput measures reading and processing output, not drawing it. The launch time includes starting Python, which is the same for both. `bterm`'s very first launch took 695 ms and isn't counted.

The throughput goal isn't met yet, and we don't know the cause of the gap. It doesn't block us, because both are far faster than normal use needs. Idle CPU deserves an early look, because Marrow will have many guests open at once.

**Update:** we have since [found the cause](blood-speed.md), and Marrow avoids it.

## Programs

Each was run in `bterm` and its screen checked by eye.

| Program | Result |
|---|---|
| `vim` with split windows and colour | Correct |
| `nvim` with true colour | Correct |
| `less` | Correct |
| `top`, inside `tmux` | Correct |
| `tmux` with three panes | Correct |
| `vim` over `ssh`, to a temporary server on the same Mac | Correct |

## Using Blood's packages

[`spikes/guests`](../spikes/guests/main.blood) is a separate project that uses `pty`, `vt` and `ui`. Its tests passed ten times in a row, and show that:

- **Guests are contained.** One sent 200 KB of random bytes and awkward terminal modes. The other's screen was untouched.
- Each guest gets its own real terminal, and `/dev/tty` points to it.
- `vim` opens and closes cleanly as a guest.

It also opens a native window. We confirmed the window appears, but not what it draws.

This does **not** answer the step 1 question. These guests are separate commands that share no shell state.

## What Blood is like to work with

- **Fast to build:** `bterm` took 20 seconds from nothing, and the spike 7 seconds.
- **Clear errors:** most say exactly what to change.
- **`pty` doesn't set `TERM`.** Without it, `vim` assumes a very basic terminal. Marrow must set it.

## Not tested

- **Typing latency.** It needs a tool or camera that times a key press to the screen.
- **Typing, mouse and resizing.** The checks only looked at output.
- **`htop`.** It isn't in mise's registry, so `top` stood in for it.
- **Long sessions,** and many guests at once.

## Repeating it

`mise install` in the project folder installs the pinned Blood and `tmux`. Then run `mise exec -- blood test` in `spikes/guests`. The benchmark is in [`spikes/bench`](../spikes/bench/drive.py).
