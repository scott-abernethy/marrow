# Step 2: the first app

**Question:** does treating commands as objects feel better?

The app is built. The answer needs two weeks of real use, which has not started.

## Use it

```bash
mise run start
```

See [setup](install.md) for a new computer. Marrow needs zsh on macOS or Linux, and uses your own zsh setup. `mise run test` runs every test.

| Mac | Linux | What they do |
|---|---|---|
| Cmd-Up, Cmd-Down | Ctrl-Up, Ctrl-Down | Select a command. If it is running, what you type goes to it |
| Esc | Esc | While typing into a command, clear what hasn't been sent. If there is nothing, go back to the prompt |
| Cmd-Return | Ctrl-Shift-Return | While something runs, run the line you are typing now, or the last one queued. If a command needs an answer, move the keyboard to it. With a card selected, run it again, or go back to the prompt if it is running |
| Cmd-E | Ctrl-Shift-E | Watch the selected command, or stop watching |
| Cmd-Minus, Cmd-Plus | Ctrl-Shift-Minus, Ctrl-Shift-Plus | Watch with a shorter or longer wait |
| Cmd-Left, Cmd-Right | Ctrl-Shift-Left, Ctrl-Shift-Right | Show an earlier or later run |
| Cmd-O | Ctrl-Shift-O | Open or close the selected result |
| Cmd-F or Cmd-K | Ctrl-Shift-F or Ctrl-Shift-K | Search earlier commands, including ones from before a restart |
| Cmd-P | Ctrl-Shift-P | Pipe the selected result into a new command |
| Cmd-R | Ctrl-Shift-R | Put the selected command back on the prompt |
| Cmd-C | Ctrl-Shift-C | Copy |
| Cmd-T | Ctrl-Shift-T | Switch between the plain and formatted view |
| Cmd-Delete | Ctrl-Shift-Backspace | Delete a command and its output |
| Cmd-Shift-S | Ctrl-Shift-S | Pause or resume saving |
| Cmd-W | Ctrl-Shift-W | Quit |

On Linux, Ctrl-Up and Ctrl-Down go to the program while one is running. Ctrl-Shift-Up and Ctrl-Shift-Down always select a command.

A command is green if it worked, red if it failed, blue while it runs and amber if it was interrupted by Marrow closing. Point at a command or select it to see how long it took and when it ran.

`out` prints the last result and `out 3` prints the third most recent, so `out | grep error` works.

## Keep typing while a command runs

A program that runs for more than about a tenth of a second is *let go*: it carries on in its card, and the prompt comes back.

- **Typing into a command:** select its card and type. It works for anything that is running, whether or not it seems to be waiting, and what you type appears in the card. Nothing is sent until you press Return, except to programs that read single keys, which also get Esc themselves. Lines queued behind the command go on waiting. If it ends while you are part way through a line, the rest of that line is dropped, and not run as a command.
- **Watched commands** are the exception: they come and go too quickly to type into, so the prompt keeps the keys.
- **Questions:** if the command you just started needs an answer, it takes over the input area, and gives it back when it has what it needs. If you have started typing, or have run something else since, a line above the prompt says which command is waiting. Press Cmd-Return (Ctrl-Shift-Return on Linux) or click it to answer.
- **Full-screen programs**, and ones that read single keys, such as `vim`, `less` and `ssh`, keep the keyboard until they end. The same keys take you back to the prompt. If you select one's card it stays in the card, and Cmd-Return (Ctrl-Shift-Return on Linux) gives it the whole window.
- **Order:** a line you enter while another runs is *queued*. It starts when the ones before it have ended, whether or not they worked, and sees what they changed. To run it only if they worked, use one line: `make && ./app`.
- **Run now:** Cmd-Return (Ctrl-Shift-Return on Linux) runs a line at once instead. It works on the line you are typing, or on the last one queued. Queued cards also have a Run now button.
- **Servers:** later lines don't wait for a command that you ran with Run now, or left with the same key while it had the keyboard. For one that is already running, enter `bg`.
- **Changes to the session**, such as `cd` or a new variable, arrive when a line ends. A line that you run now doesn't see them before that. If a later line has already run, a `cd` doesn't move you.
- **Work done by the shell itself**, such as `x=$(slow)`, holds the prompt for up to a second.
- **Ctrl-C** at an empty prompt stops the command you just started. If you have typed something, it clears that first. For older commands, select the card and choose Stop. Either way, lines queued behind it are not run. `exit` isn't queued.
- **Ctrl-Z** pauses. `fg` or Resume carries on in the same card, and `bg` does so without giving it the keyboard. `fg` also gives the keyboard to a command that is running.
- **Closing Marrow** ends everything that is still running, and drops what is queued.

On Linux, Marrow can see that a program is waiting for a line. On macOS, and for programs run as another user, it guesses: output has stopped part way along a line. This only decides whether a question takes over the input area by itself. A program that waits without printing anything is missed, so select its card and type.

## Run a command again, or watch it

Both happen in the command's own card, and the prompt stays free.

- **Again:** its card is still selected, so it gets what you type. Press Esc to go back to the prompt. The last result stays until the new one is ready. Earlier runs are kept.
- **Watch:** the command runs again 5 seconds after each run ends, or 1 second to 15 minutes if you change it. Changed lines get a blue bar. Only results that differ are kept, and about the last 20 to 40 of those. "Watching" at the top of the window takes you to it. Closing Marrow ends it.
- **Typing:** keys go to the prompt until you choose Type on the card. If it needs an answer, a line above the prompt says so.

Each run starts in the folder the command first ran in, with your session's variables and functions as they are now. It can't change your session. Running `cd` again therefore does nothing useful: use Reuse.

`out 2` still means the second most recent command. It prints that command's latest run.

## Settings

Marrow reads `~/.config/marrow/config.toml` if it exists, or `$XDG_CONFIG_HOME/marrow/config.toml`. Create it yourself; everything in it is optional.

```toml
theme = "light"      # "dark" is the default
save_output = false  # true is the default
```

Changes apply to the next window you open.

The themes are [Catppuccin](https://catppuccin.com)'s four flavours. `light` is `catppuccin-latte` and `dark` is `catppuccin-mocha`. You can also use those names, `catppuccin-macchiato` or `catppuccin-frappe`. A theme sets Marrow's own colours and the 16 colours programs ask for by name. It can't change exact colours that a program picks itself.

`save_output = false` starts each window with saving paused, so neither commands nor their output reach the disk. Cmd-Shift-S (Ctrl-Shift-S on Linux) still turns it on for one window. It also stops `marrow hook` saving an agent's commands. Anything already saved stays until it expires or you delete it.

If the file has a mistake, Marrow says so in the terminal you started it from, and still opens. Saving is off until you fix it, in case the mistake was in `save_output`. A wrong `theme` value only falls back to dark.

## What it saves

Commands and their output are saved in `~/.local/share/marrow`, or `$XDG_DATA_HOME/marrow` if that is set, readable only by your user account. They are not encrypted. Output is kept for 30 days, up to 1 GiB in total and 16 MiB per command.

To keep a command out, start it with a space or pause saving. To save nothing by default, see [settings](#settings).

## Show Claude Code's commands

Add this to `~/.claude/settings.json`, with the full path to Marrow. If you [installed it](install.md#install-it-as-an-app), that is `~/.local/lib/marrow/marrow` on Linux or `~/Applications/Marrow.app/Contents/MacOS/marrow` on a Mac, with `~` written out. Merge it with any hooks you already have.

```json
{
  "hooks": {
    "PreToolUse": [{ "matcher": "Bash", "hooks": [{ "type": "command", "command": "/path/to/marrow hook" }] }],
    "PostToolUse": [{ "matcher": "Bash", "hooks": [{ "type": "command", "command": "/path/to/marrow hook" }] }],
    "PostToolUseFailure": [{ "matcher": "Bash", "hooks": [{ "type": "command", "command": "/path/to/marrow hook" }] }]
  }
}
```

This saves the text of every Bash command the agent runs, and its output, in the folder above. We have tested it with sample hook messages, but not yet with a live Claude Code session.

## How it works

- Each command gets its own terminal, using the design from [step 1](step-1.md). zsh still does the line editing.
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

## What is missing

- `jobs`, `wait` and `fg %1` don't see other commands. Only `fg` and `bg` on their own do.
- `sudo` can keep the keyboard until it ends, even when it isn't asking anything.
- Search covers the command and its folder, not its output.
- Only Bash commands are recorded from agents.
- There are no tabs or clickable links, and only two [settings](#settings).
- bash, fish and Windows don't work yet. Linux is new and has had little use.
- Typing delay has not been compared with Ghostty's.
