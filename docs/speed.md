# Speed tests

One command times Marrow against two other terminals, doing the same things in real windows:

| | Terminal | Shell |
|---|---|---|
| Ghostty + zsh | Ghostty, as installed | macOS's zsh |
| bterm + fish | Blood's own terminal, built from the version Marrow uses, without [our patches](../patches/blood/README.md) | fish |
| Marrow + flesh | The build in `app/build` | [`flesh-shell`](flesh-shell.md) |

## Run them

```sh
mise run speed -- --quick                  # one round, about 4 minutes, for a look
mise run speed -- --save 2027-01-15        # three rounds, about 11 minutes, for a baseline
mise run speed -- --compare 2026-12-31     # adds Marrow's figures from an earlier baseline
mise run speed -- --only marrow --tests typing,scroll
```

**Before you start:** unlock the screen, plug the Mac in and close anything busy. Windows open and take the keyboard, so leave the Mac alone until it ends.

It needs a Mac, Ghostty, fish and Apple's command line tools. The first run downloads Blood's source from GitHub, about 300 MB on disk, and builds `bterm`.

Your settings, history, saved commands and clipboard aren't used: each window gets an empty home folder and a clipboard of its own. So these are the speeds of a plain setup, not of yours.

## Baseline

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

## What it says about Marrow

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

[`probe.m`](../tools/speed/probe.m) is loaded into each terminal. It types, pastes and scrolls inside the app, and notes when output arrives and when each frame is ready. [`run.py`](../tools/speed/run.py) gives it the same orders in all three. Nothing needs permission to control the Mac or record the screen.

- **macOS doesn't let anything load into Ghostty as installed.** So the tests use a copy in `tools/speed/build`, signed again for this Mac only. The installed app isn't changed.
- **Running** is timed from Return until the terminal reads a mark printed after the command. It leaves out drawing the result.
- **Printing** is timed inside the terminal, as in [step 0](step-0.md). It leaves out drawing too.
- **Each terminal goes first in turn**, after opening once uncounted.

## How far to trust it

- **Most figures repeat within about 5%** between full runs. The shortest commands and typing can move by 20%, and `git status` in Ghostty moved by 30%. Run it again before believing a small change there.
- **Typing in Ghostty looks a little worse than it is.** Ghostty waits for the screen's next refresh before drawing, and the other two wait after. "Drawn" counts only the first kind of wait. We can't see when Ghostty's letter reaches the screen, so the last typing row has no figure for it.
- **The shell matters as much as the terminal.** zsh draws a long paste a few letters at a time, which is why that takes 900 ms. It isn't Ghostty.
- **"Open it and run a first line" is rough**, at three samples a run. `bterm` gave 320 to 520 ms.
- **The keyboard is left out**, and so is macOS's handling of a real key press.
- **Only this Mac has been tested.** Compare a baseline only with others from the same machine.
