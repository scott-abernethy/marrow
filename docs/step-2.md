# Step 2: the first app

**Question:** does treating commands as objects feel better?

The app is built. The answer needs two weeks of real use, which began on 30 December 2026. See [using Marrow](using-marrow.md) for what it does and what is missing.

## How it works

- Each command gets its own terminal, using the design from [step 1](step-1.md). Marrow edits the line, and [flesh](flesh-shell.md) runs it.
- A finished command gives up its emulator. Its saved output is replayed when it is shown.
- A separate thread collects output. macOS returned it in pieces of about 1 KB, and reading those from the window's loop was too slow.
- Keys typed while the shell changes terminals are handed over in order. An early version lost one command in a burst of 12, so the handover no longer depends on timing.
- When the app still forked the shell, error messages were lost until the shell reconnected its error output after each move, a bug that [step 1](step-1.md) missed. The app no longer [works that way](session.md#in-the-app).
- `app/core` cannot use the VT package. The build enforces it.

## Measurements

Marrow and Ghostty in real windows, using the same test as [step 0](step-0.md), a few minutes apart on 30 December 2026.

| Measure | Marrow, first version | Marrow now | Ghostty 1.4.0 |
|---|---|---|---|
| Plain text | 149 MB/s | 228 MB/s | 193 MB/s |
| Coloured text | 156 MB/s | 197 MB/s | 142 MB/s |
| Unicode text | 152 MB/s | 221 MB/s | 190 MB/s |
| Cursor movement | 162 MB/s | 177 MB/s | 186 MB/s |

Each figure is the median of six samples from two runs. Marrow was also saving output, up to its 16 MiB limit. Treat differences under 10% as a tie. Marrow's window was larger: 118 × 35, not 100 × 30.

The gain came from checking for more output a few times before sleeping, because macOS returns at most 1 KB per read.

A new Marrow window used 0.0–0.1% CPU when idle, over 10 seconds.

### Typing

| Key press to letter on screen | Before | Now |
|---|---|---|
| Typical (median) | 42 ms | 27 ms |
| Slow (95th percentile) | 47 ms | 31 ms |
| Frames drawn per key | 2 | 1 |

Marrow drew a frame for each key press before the letter came back from the shell, and the letter then waited for the next frame. Now it draws only when something visible has changed.

Of the 27 ms, about 2.5 ms is Marrow and the shell. The rest is macOS and the display.

These are from two runs of 95 keys for each version, typed at a plain zsh prompt. One of the "before" runs matched only 65 keys. The times leave out the keyboard and macOS's delivery of the key press. We have no Ghostty figure, because the tool only works with Marrow. [`typing.py`](../spikes/bench/typing.py) repeats the measurement on an ordinary build.
