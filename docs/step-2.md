# Step 2: the first app

**Question:** does treating commands as objects feel better?

The app is built. The answer needs two weeks of real use, which has not started.

## Use it

```bash
mise run start
```

Press Cmd-K (Ctrl-Shift-K on Linux) to see what you can do and the key for it.

See [setup](install.md) for a new computer. You type lines in [flesh](flesh-shell.md), a shell with a language like fish's, with the aliases and exported variables of your usual shell. `mise run test` runs every test.

| Mac | Linux | What they do |
|---|---|---|
| Cmd-Up, Cmd-Down | Ctrl-Up, Ctrl-Down | Select a command. If it is running, what you type goes to it |
| Esc | Esc | Let go of the selected command. While typing into one, clear what hasn't been sent first |
| Cmd-Return | Ctrl-Shift-Return | While something runs, run the line you are typing now, or the last one queued. If a command needs an answer, move the keyboard to it. With a card selected, run it again, or go back to the prompt if it is running |
| Cmd-E | Ctrl-Shift-E | Watch the selected command, or stop watching |
| Cmd-Minus, Cmd-Plus | Ctrl-Shift-Minus, Ctrl-Shift-Plus | Watch with a shorter or longer wait |
| Cmd-Left, Cmd-Right | Ctrl-Shift-Left, Ctrl-Shift-Right | Show an earlier or later run |
| Cmd-O | Ctrl-Shift-O | Expand or collapse the selected result, or the last one if none is selected |
| Cmd-B | Ctrl-Shift-B | Move a running command to the background, so that later lines stop waiting for it: the selected one, or the one they wait for |
| Cmd-K | Ctrl-Shift-K | List everything you can do. See [Commands](#commands) |
| Cmd-L | Ctrl-Shift-L | Clear the commands from before this window opened. They stay saved, and Search still finds them |
| Cmd-F | Ctrl-Shift-F | Search commands, folders and saved output, including from before a restart. See [Search](#search) |
| Cmd-P | Ctrl-Shift-P | Pipe the selected result into a new command |
| Cmd-R | Ctrl-Shift-R | Put the selected command back on the prompt |
| Cmd-C | Ctrl-Shift-C | Copy |
| Cmd-T | Ctrl-Shift-T | Switch between the plain and formatted view |
| Cmd-Delete | Ctrl-Shift-Backspace | Delete the selected command and its output. With none selected, clear the line you are typing (Mac only) |
| Cmd-Z | Ctrl-Shift-Z | Bring back the command you just deleted, for 10 seconds |
| Cmd-Shift-S | Ctrl-Shift-S | Pause or resume saving |
| Cmd-W | Ctrl-Shift-W | Quit. If something hasn't finished, Marrow asks first, and pressing it again quits |

On Linux, Ctrl-Up and Ctrl-Down go to the program while one is running. Ctrl-Shift-Up and Ctrl-Shift-Down always select a command.

Typing at the prompt lets go of the selected command, so these keys then act on the line you are typing.

An icon in front of each command says how it stands. Only what is running, waiting for you or failed has a colour.

| Icon | Meaning |
|---|---|
| ✓ | It worked |
| ✕, red | It failed |
| Dot, blue and pulsing | It is running. It keeps still if the Mac's Reduce Motion setting is on |
| ?, amber | It needs an answer |
| Two bars, amber | It is paused |
| Ring | It is queued |
| Dash | It was queued, but not run |
| ! | Marrow closed before it ended |

Point at a command or select it to see how long it took, when it ran and in which folder. The folder is always shown if it isn't the one your prompt is in. A running command counts the seconds, and after two minutes only the minutes.

Pointing at a command also shows its buttons: Copy, Re-run, three dots, and Expand if there is more of it to see. The dots open a menu with the rest, and their keys.

**The last command is expanded**, and collapses when you run another. If you collapse it, it stays that way. An earlier one that you expand stays open. To expand or collapse any command, click the arrow or icon in front of it. Only commands with more to show have an arrow. Expanding also shows all of a long command line. What an agent or another window ran doesn't count as the last command.

Saving output, at the top of the window, stops and starts saving when you click it. A narrow window shows it only when saving is off.

The prompt stays at the bottom of the window. Under it are its folder, the git branch, and how many commands are queued. A squiggly line in the list marks where this window's commands begin. Choose Clear on it, or press Cmd-L (Ctrl-Shift-L on Linux), to take everything above it out of this window. Nothing is deleted: Search still finds those commands, `out` still counts them, and a new window lists them again. One that you open from a search is listed until you let go of it. Clear leaves commands that you have run again in this window, or are watching.

**Running** and **Background**, at the top of the window, count the commands that are still going, wherever they are in the list. Click one to [search](#search) only those, with their latest output and buttons. Click a command, or press Return, to go to its place in the full list. A search, or an offer to undo a deletion, covers the counts for as long as it is there.

## Use a result again

`out` prints the last result, so `out | grep error` works.

| Command | What it prints |
|---|---|
| `out 3` | The third most recent result. After your next command, that is `out 4` |
| `out @k3fa` | The result with that name, which never changes. Pipe on a card types it for you |
| `out --list` | The names and numbers of the last 20 |
| `out --json` | The result as a table. So far only `git status` has one |
| `out --bundle` | Every form of the result, labelled by type, as Jupyter does |
| `out --errors`, `out --output` | One or the other, for something [run with `piped`](flesh-shell.md#pipes-instead-of-a-terminal) |

`marrow out` does the same from a script or another shell, for results that were saved.

## Keep typing while a command runs

A program that runs for more than about a tenth of a second is *let go*: it carries on in its card, and the prompt comes back.

- **Typing into a command:** select its card and type. It works for anything that is running, whether or not it seems to be waiting, and what you type appears in the card. Nothing is sent until you press Return, except to programs that read single keys, which also get Esc themselves. Lines queued behind the command go on waiting. If it ends while you are part way through a line, the rest of that line is dropped, and not run as a command.
- **Watched commands** are the exception: they come and go too quickly to type into, so the prompt keeps the keys.
- **Questions:** if the command you just started needs an answer, it takes over the input area, and gives it back when it has what it needs, but never while you are part way through an answer. Its output stays in one piece in its card. Only if the question is out of sight, or other cards are between, are its last rows shown in the input area. If you have started typing, or have run something else since, a line above the prompt says that one is waiting, and names it if its card is out of sight. Choose Answer, or press Cmd-Return (Ctrl-Shift-Return on Linux) with no card selected.
- **One key**, such as the `y` that `brew upgrade` waits for, counts as a question too. The prompt comes back about a second after the program stops reading keys.
- **Full-screen programs**, and ones that go on reading single keys, such as `vim`, `less` and `ssh`, keep the keyboard until they end. So does one that asks for keys again after giving them back, such as Python's prompt. The same keys take you back to the prompt. If you select one's card it stays in the card, and Cmd-Return (Ctrl-Shift-Return on Linux) gives it the whole window.
- **Order:** a line you enter while another runs is *queued*. It starts when the ones before it have ended, whether or not they worked, and sees what they changed. To run it only if they worked, use one line: `make && ./app`.
- **Run now:** Cmd-Return (Ctrl-Shift-Return on Linux) runs a line at once instead. It works on the line you are typing, or on the last one queued. Queued cards also have a Run now button. Lines you enter later wait for it as well, but ones already queued don't.
- **Servers:** if a command that won't end, such as a port-forward, is holding up other lines, move it to the *background* with Cmd-B (Ctrl-Shift-B on Linux). What was queued starts, and later lines don't wait for it. The first queued card and the line under the prompt offer the same, and so does Background on its own card. Entering `bg` does it too. A command that you left with Cmd-Return (Ctrl-Shift-Return on Linux) while it had the keyboard is already in the background.
- **Changes to the session**, such as `cd` or a new variable, arrive when a line ends. A line that you run now doesn't see them before that. If a later line has already run, a `cd` doesn't move you.
- **Work done by the shell itself**, such as `set x (slow)`, holds the prompt for up to a second.
- **Ctrl-C** at an empty prompt stops the command you just started. If you have typed something, it clears that first. For older commands, select the card and choose Stop. Either way, lines queued behind it are not run. `exit` isn't queued.
- **Ctrl-Z** pauses. `fg` or Resume carries on in the same card, and `bg` does so without giving it the keyboard. `fg` also gives the keyboard to a command that is running.
- **Closing Marrow** ends everything that is still running, and drops what is queued. It asks first if a command is running, paused, watched or queued. It doesn't notice jobs started with `&`.

On Linux, Marrow can see that a program is waiting for a line. On macOS, and for programs run as another user, it guesses: output has stopped part way along a line. This only decides whether a question takes over the input area by itself. A program that waits without printing anything is missed, so select its card and type.

To see how Marrow treats each kind of program, run `mise run install-pretend`, and then `pretend --help`. For example, `pretend --brew` behaves like `brew upgrade`, and `pretend --part --wait 5` looks like a question but isn't one. It is a program of its own, so you can run the same thing in another terminal and compare.

## Run a command again, or watch it

Both happen in the command's own card, and the prompt stays free.

- **Again:** if its card is selected, it gets what you type. Press Esc to go back to the prompt. Re-run on a card that isn't selected leaves the keyboard at the prompt. The last result stays until the new one is ready. Earlier runs are kept.
- **Watch:** the command runs again 5 seconds after each run ends, or 1 second to 15 minutes if you change it. Changed lines get a blue bar. Only results that differ are kept, and about the last 20 to 40 of those. "Watching" at the top of the window takes you to it. Closing Marrow ends it.
- **Typing:** keys go to the prompt until you choose Type here on the card. If it needs an answer, a line above the prompt says so.

Each run starts in the folder the command first ran in, with your session's variables and functions as they are now. It can't change your session. Running `cd` again therefore does nothing useful: choose Edit in prompt instead, under the three dots.

`out 2` still means the second most recent command. It prints that command's latest run.

## Settings

Marrow reads `~/.config/marrow/config.toml` if it exists, or `$XDG_CONFIG_HOME/marrow/config.toml`. Create it yourself; everything in it is optional.

```toml
theme = "light"      # "dark" is the default
save_output = false  # true is the default
```

Changes apply to the next window you open.

`theme` can be one of 16 built-in themes, such as `gruvbox-dark` or `nord`, or a file of your own. Themes made for Ghostty work. See [themes](themes.md).

`save_output = false` starts each window with saving paused, so neither commands nor their output reach the disk. Cmd-Shift-S (Ctrl-Shift-S on Linux) still turns it on for one window. It also stops `marrow hook` saving an agent's commands. While saving is paused in one window, commands that an agent runs in it aren't saved either. Anything already saved stays until it expires or you delete it.

`prompt` used to choose between shells. It does nothing now, and you can remove it.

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

## Commands

Cmd-K (Ctrl-Shift-K on Linux), or Commands at the top of the window, lists what Marrow can do now, with the key for each. Type to narrow the list, choose with Up and Down, and press Return or click.

If a command is selected, what you can do to it comes first. If none is, the list still shows those keys, but dimmed. The last row searches your saved output for what you typed. Marrow's other keys work while the list is open, and Esc closes it.

## Search

A result has every word you type, in any order, in its command, its folder or its saved output. Matches are marked, and a result shows the part of its output with the last of them.

Up and Down choose a result, and Return opens it at the match. The matches stay marked until you select something else. Esc or Done closes the search. On a Mac, Option-Delete removes a word and Cmd-Delete the whole search, unless a result is selected: then Cmd-Delete deletes that card, as it does elsewhere.

Commands and folders are searched as you type. Output is read from disk, newest first and a little at a time, so with a lot of it the count says "so far" until all of it has been read.

A result that writes over itself, as a progress bar does, is searched for what it said in the end. Output of over 1 MB shows only its end until you expand it, so it may ask you to do that to see the match.

**The prompt stays in view.** Press Tab or click it to run a command without leaving the search. The command is listed only if it matches. Cmd-F (Ctrl-Shift-F on Linux) or a click goes back to the search, and Esc closes it.

A search that began from Running or Background has a tag that says so. Press Backspace in an empty search to remove the tag and search everything.

## What is missing

- `sudo` can keep the keyboard until it ends, even when it isn't asking anything.
- Search ignores the case of accented letters in commands and folders, but not in output.
- Only Bash commands are recorded from agents.
- There are no tabs or clickable links, and only two [settings](#settings).
- Lines can't be written for zsh or bash, and Windows doesn't work yet. Linux is new and has had little use.
- Typing delay has not been compared with Ghostty's.
