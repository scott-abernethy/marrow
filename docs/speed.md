# Speed tests

One command times Marrow against two other terminals, doing the same things in real windows:

| | Terminal | Shell |
|---|---|---|
| Ghostty + zsh | Ghostty, as installed | The system's zsh |
| bterm + fish | Blood's own terminal, built from the version Marrow uses, without [our patches](../patches/blood/README.md) | fish |
| Marrow + flesh | The build in `app/build` | [`flesh-shell`](flesh-shell.md) |

## Run them

```sh
mise run speed -- --quick                  # one round, about 4 minutes, for a look
mise run speed -- --save 2027-01-15        # three rounds, about 11 minutes, for a baseline
mise run speed -- --compare 2026-12-31     # adds Marrow's figures from an earlier baseline
mise run speed -- --only marrow --tests typing,scroll
```

**Before you start:** unlock the screen, plug the computer in and close anything busy. Windows open one at a time, so leave the computer alone until it ends. On a Mac they take the keyboard. On Linux they never see yours, but they have to stay in view.

It needs Ghostty and fish, and:

- **on a Mac**, Apple's command line tools
- **on Linux**, a Wayland session, a C compiler, `pkg-config` and `libxkbcommon`

The first run downloads Blood's source from GitHub, about 300 MB on disk, and builds `bterm`.

Your settings, history, saved commands and clipboard aren't used: each window gets an empty home folder and a clipboard of its own. So these are the speeds of a plain setup, not of yours.

## Baseline on a Mac

31 December 2026, Marrow `3605ba9`, Ghostty 1.4.0, Blood 0.0.26, fish 4.10.0, macOS 27.0, M1 Pro, plugged in. Medians over three windows each, 118 by 35 cells. Kept in [`results/2026-12-31.json`](../tools/speed/results/2026-12-31.json).

### Opening

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Open a window | 359 ms | 242 ms | 360 ms |
| Open it and run a first line | 884 ms | 508 ms | 444 ms |

### Typing: key press to the letter being drawn

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| New window | 15 ms | 14 ms | 4.0 ms |
| New window, slowest 5% | 18 ms | 15 ms | 5.9 ms |
| After all the tests below | 15 ms | 14 ms | 5.1 ms |
| New window, until it is on the screen | – | 40 ms | 26 ms |

### Pasting

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| 3 KB at the prompt, until it is drawn | 902 ms | 18 ms | 8.7 ms |
| 1 MB into a program | 3.5 MB/s | 13 MB/s | 0.15 MB/s |

### Running: Return to the end of the output

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| A program that does nothing | 18 ms | 11 ms | 35 ms |
| `ls -la`, 500 files | 40 ms | 28 ms | 57 ms |
| `git status` | 33 ms | 30 ms | 65 ms |
| `git log`, 200 commits | 39 ms | 39 ms | 67 ms |
| `grep -rn`, 500 files | 50 ms | 46 ms | 67 ms |
| `cat \| sort \| uniq \| wc` | 71 ms | 67 ms | 92 ms |
| `cat`, a 10 MB file | 82 ms | 90 ms | 92 ms |
| `cd` there and back | 64 ms | 51 ms | 34 ms |
| A loop, 2,000 times | 30 ms | 24 ms | 51 ms |
| A loop that starts 50 programs | 143 ms | 122 ms | 151 ms |
| Ten lines, each typed as the last ends | 589 ms | 534 ms | 691 ms |
| Sets of ten that lost a line | 0 | 0 | 56 % |

### Printing

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Plain text | 195 MB/s | 171 MB/s | 241 MB/s |
| Coloured text | 136 MB/s | 207 MB/s | 181 MB/s |
| Unicode text | 189 MB/s | 162 MB/s | 214 MB/s |
| Cursor movement | 189 MB/s | 207 MB/s | 164 MB/s |

### Scrolling back

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Frames a second | 113 fps | 120 fps | 91 fps |
| Longest wait between frames (95%) | 15 ms | 8.7 ms | 13 ms |
| Scroll to a new frame | 1.5 ms | 12 ms | 9.0 ms |

### At rest, after everything

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| CPU | 0.78 % | 0.39 % | 0 |
| Memory | 89 MB | 70 MB | 92 MB |

## Baseline on Linux

31 December 2026, Marrow `0497482`, Ghostty 1.4.0, Blood 0.0.26, fish 4.9.3, CachyOS (Linux 7.4) with niri, Intel i7-9750H, 60 Hz screen, plugged in. Medians over three windows each, 122 by 29 cells. Kept in [`results/2026-12-31-linux.json`](../tools/speed/results/2026-12-31-linux.json).

### Opening

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Open a window | 508 ms | 402 ms | 421 ms |
| Open it and run a first line | 511 ms | 600 ms | 428 ms |

### Typing: key press to the letter being drawn

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| New window | 20 ms | 12 ms | 3.2 ms |
| New window, slowest 5% | 27 ms | 12 ms | 3.3 ms |
| After all the tests below | 19 ms | 12 ms | 3.8 ms |
| New window, until it is on the screen | 33 ms | – | 13 ms |

### Pasting

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| 3 KB at the prompt, until it is drawn | 65 ms | 34 ms | 5.8 ms |
| 1 MB into a program | 6.2 MB/s | 31 MB/s | 27 MB/s |

### Running: Return to the end of the output

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| A program that does nothing | 4.0 ms | 6.3 ms | 4.8 ms |
| `ls -la`, 500 files | 23 ms | 27 ms | 23 ms |
| `git status` | 12 ms | 15 ms | 12 ms |
| `git log`, 200 commits | 39 ms | 43 ms | 33 ms |
| `grep -rn`, 500 files | 27 ms | 30 ms | 25 ms |
| `cat \| sort \| uniq \| wc` | 256 ms | 258 ms | 255 ms |
| `cat`, a 10 MB file | 339 ms | 336 ms | 488 ms |
| `cd` there and back | 4.5 ms | 9.1 ms | 4.9 ms |
| A loop, 2,000 times | 15 ms | 35 ms | 34 ms |
| A loop that starts 50 programs | 145 ms | 186 ms | 145 ms |
| Ten lines, each typed as the last ends | 63 ms | 613 ms | 158 ms |
| Sets of ten that lost a line | 0 | 0 | 0 |

### Printing

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Plain text | 120 MB/s | 95 MB/s | 71 MB/s |
| Coloured text | 60 MB/s | 155 MB/s | 31 MB/s |
| Unicode text | 190 MB/s | 240 MB/s | 45 MB/s |
| Cursor movement | 127 MB/s | 118 MB/s | 32 MB/s |

### Scrolling back

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| Frames a second | 61 fps | 61 fps | 62 fps |
| Longest wait between frames (95%) | 18 ms | 18 ms | 18 ms |
| Scroll to a new frame | 8.9 ms | 9.9 ms | 9.2 ms |

### At rest, after everything

| | Ghostty + zsh | bterm + fish | Marrow + flesh |
|---|---|---|---|
| CPU | 0.57 % | 0.17 % | 0 |
| Memory | 92 MB | 60 MB | 131 MB |

`sort` takes most of the time in the `cat | sort` row, in all three.

**Marrow is best** at drawing a typed letter and a paste at the prompt, and uses no CPU at rest.

**Worse, and worth fixing:**

1. **Printing was slow. Now fixed.** Coloured text printed at a fifth of `bterm`'s speed, though `bterm` uses the same engine. The thread that reads output held a lock through up to 64 reads, and a read here takes about 0.1 ms, so the window spent much of its time waiting for its turn. Now the lock is held only to hand the output over. In one round after the fix: plain text 105 MB/s, coloured 161, unicode 256 and cursor movement 143. The Mac hasn't been measured with this change.
2. **It uses more memory:** 131 MB, against 92 and 60.
## What it says about Marrow on a Mac

**Better than both:** the time to draw a typed letter, a paste at the prompt, plain and unicode text, and CPU at rest.

**Worse, and worth fixing:**

1. **It could lose a line. Now fixed.** In five of nine tries, one of ten quick lines vanished. A line's process left before Marrow had finished with its terminal, so a later line could start as if it wanted single keys, and was given what was typed for the prompt. With the fix, none was lost in nine tries, or in 600 lines typed one after another.
2. **A big paste into a program was slow. Now fixed.** 1 MB took about 7 seconds, against 0.3 in Ghostty and 0.1 in `bterm`. A terminal takes about 1 KB at a time, and Marrow slept 5 ms after each piece. Now it is woken as soon as there is room, and 1 MB takes 0.1 seconds (8.8 MB/s).
3. **Short commands take longer:** 35 ms, against 18 and 11. Marrow starts a process and a terminal for each line.
4. **Scrolling misses frames:** about 91 a second, where the screen can show 120 and `bterm` does.
5. **Cursor movement** prints about 13% slower than in Ghostty.

Two more things turned up while building the tests, and aren't in the tables:

- If you paste and press Return in the same instant, Marrow takes the Return first, and the line isn't run.
- Marrow and `bterm` always ask before pasting several lines into a program, even one that says it can handle them, as editors do. The rule is Blood's.

## How it works

[`run.py`](../tools/speed/run.py) gives the same orders to all three terminals and works out the results, on both systems. What each system needs is in [`on_mac.py`](../tools/speed/on_mac.py) and [`on_linux.py`](../tools/speed/on_linux.py). Each has its own probe, which types, pastes and scrolls, and notes when output arrives and when each frame is ready. Nothing needs permission to control the computer or record the screen.

**On a Mac**, [`probe.m`](../tools/speed/probe.m) is loaded into each terminal and does all of it from inside. macOS doesn't let anything load into Ghostty as installed. So the tests use a copy in `tools/speed/build`, signed again for this Mac only. The installed app isn't changed.

**On Linux** there are two parts:

- [`relay.c`](../tools/speed/relay.c) stands between the terminal and the Wayland compositor. It sends the keys, scrolling and pastes that a compositor would, and sees each frame go past. A frame is ready when the graphics card has finished with it, and on the screen when the compositor says so.
- [`preload.c`](../tools/speed/preload.c) is loaded into the terminal. It notes when output arrives, and counts what is drawn in each frame.

The relay hides your keyboard, pointer and clipboard from the terminal, and the features it doesn't know. It also lets each window choose its size, so that a tiling desktop doesn't give each terminal a different number of cells.

On both:

- **Running** is timed from Return until the terminal reads a mark printed after the command. It leaves out drawing the result.
- **Printing** is timed inside the terminal, as in [step 0](step-0.md). It leaves out drawing too.
- **Each terminal goes first in turn**, after opening once uncounted.

## How far to trust it

- **Most figures repeat within about 5%** between full runs. The shortest commands and typing can move by 20%, and `git status` in Ghostty moved by 30%. Run it again before believing a small change there.
- **Typing in Ghostty looks a little worse than it is.** Ghostty waits for the screen's next refresh before drawing, and the other two wait after. "Drawn" counts only the first kind of wait. We can't see when Ghostty's letter reaches the screen, so the last typing row has no figure for it.
- **The shell matters as much as the terminal.** zsh draws a long paste a few letters at a time, which is why that takes 900 ms. It isn't Ghostty.
- **"Open it and run a first line" is rough**, at three samples a run. `bterm` gave 320 to 520 ms.
- **The keyboard is left out**, and so is macOS's handling of a real key press.
- **One Mac and one Linux PC have been tested.** Compare a baseline only with others from the same machine. The two here differ in processor, graphics and screen, so they say nothing about macOS against Linux.
- **On Linux, only niri has been tried.** The relay should work with any Wayland compositor, but not with X11. It stops and says so if a terminal draws in a way it doesn't know.
- **The time until a letter is on the screen** is missing for `bterm` on Linux. The relay times one frame at a time, and `bterm` draws two for each key.
- **Memory on Linux** leaves out what the graphics card holds, and shares out libraries among the programs that use them. A Mac counts differently.
