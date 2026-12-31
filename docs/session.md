# Marrow owns the session

> **Replaced.** Marrow still owns the session, but [flesh](flesh-shell.md) runs the lines, not your own shell. The zsh version was removed on 31 December 2026, and was last present in `4feffc0`. This page is kept as a record.

**Yes, for zsh, bash and fish on macOS.** Commands ran in disposable shells, and the user's own shell edited the line and drew the prompt. It needs no fork and no C module. With a heavy setup it adds 12 to 30 ms per command, depending on the shell.

Tested on 30 December 2026 with Apple's `/bin/zsh` 5.9 and `/bin/bash` 3.2, and Homebrew's bash 5.3 and fish 4.10, on macOS 27.0. The prototype is throwaway code in [`spikes/session`](../spikes/session/run.zsh). The idea is described in [feasibility](feasibility.md#proposal-marrow-owns-the-session).

**The app now works this way for zsh**, and no longer forks: see [In the app](#in-the-app). Bash and fish are still only in the prototype.

**It doesn't yet meet the goal of [simple rules, not tricks](goals.md#goals).** The idea is simple, but the zsh code is about 490 lines. It wraps the user's key bindings and hooks, skips lines with a trap, and works out what changed by comparing all of the shell's state. Before adding more, see [the simpler design](own-prompt.md) that could replace it. A first version, `flesh`, is on trial.

## How it works

1. **The prompt shell** is the user's own interactive shell. When they press Enter, it hands the line to Marrow and doesn't run it.
2. **A runner**, already started in a new terminal with the session's state loaded, runs the line.
3. The runner writes down **what changed**, as ordinary shell code, and leaves. If it has jobs, it stays to look after them.
4. The prompt shell loads the changes and draws the next prompt. Marrow has already started the next runner.

Marrow keeps the state as a list of small changes, and a waiting runner sometimes rewrites it as one file.

The shells differ in two places:

| | Not running the line | The runner |
|---|---|---|
| zsh | A `DEBUG` trap that sets `ERR_EXIT` skips it. This is documented | Runs a script |
| bash 3 | Enter puts a command of ours in front, which turns the line into a comment | An ordinary interactive shell. Marrow types one line into it, without showing it |
| bash 4 and later | Enter swaps the line for a command of ours, using `bind -x` | The same |
| fish | Enter swaps the line for a command of ours, using `commandline` | The same, but fish draws what is typed, so Marrow drops everything before a marker |

The interactive runner is the better design. Ctrl-C and Ctrl-Z work without special care, because nothing unusual is happening. In the app, zsh uses it too.

`bind -x` was tested only in 5.3. The code uses it from version 4.

## What works

All of the [step 1](step-1.md) checks pass in zsh, except the limits below. Bash and fish have their own versions of most of them, and they pass too. These are new, and were checked in zsh:

| Area | Checked |
|---|---|
| A real setup | 2,156 functions and aliases from a customised zsh, none missing |
| The prompt | Starship, suggestions, highlighting, completion, vi mode and history search sent **the same bytes** as plain zsh, including after `cd` into a git repository and after a failure |
| More state | Read-only and tied variables, `IFS`, named folders, `pushd`, limits, `unset`, and `bindkey` or `zle` typed at the prompt |
| Hooks | Changes made by prompt hooks reach commands, which is how `mise` and `direnv` work. Exit and `preexec` hooks don't run extra times |
| Crashes | Killing the shell in the middle of a command loses only that command's changes. Killing a waiting shell loses nothing |
| Typing ahead | Keys typed during a command appear at the next prompt |

In bash we also checked that nothing runs in the prompt shell (including `$(...)`), that history holds only what the user typed, vi mode, and Starship with `mise`. We didn't compare the prompt's bytes. Bash 5.3 also passes with several lines pasted at once, associative arrays and name references. Fish passes checks for abbreviations, universal variables, vi mode, and none of its own drawing getting into the output.

## Speed

Median time from Enter to the next prompt, for `true`:

| | Plain shell | Prototype | Added |
|---|---|---|---|
| zsh, the user's full setup | 69 ms | 86 ms | 17 ms |
| bash 3.2, with Starship and `mise` | 65 ms | 95 ms | 30 ms |
| bash 5.3, with Starship and `mise` | 64 ms | 81 ms | 17 ms |
| fish, with Starship and `mise` | 63 ms | 75 ms | 12 ms |

zsh added 59 ms at first. Three changes brought it down:

- Compare the state once when Enter is pressed and once after the command, not three times.
- Let each change say what it touched, so that nothing else has to be copied again.
- Start the next runner when a command ends, not after the prompt is drawn.

With a small setup, a command starts about 4 ms after Enter in zsh, 12 ms in bash 3.2 and 9 ms in fish. Fish's next runner takes about 67 ms to get ready, so commands entered faster than that have to wait.

## In the app

The code is in [`session.blood`](../app/engine/session.blood) and `app/shell`. It differs from the prototype in these ways:

- **The runner is an ordinary interactive zsh.** Marrow's code puts the line in its editor and accepts it, so error messages, Ctrl-C and Ctrl-Z are zsh's own.
- **Shells report to Marrow through marks in the terminal**, each with a secret key. Every runner has a new key. Marrow answers through named pipes.
- **The user's options can't break it.** Marrow's shell code runs under its own options. This matters most for the trap that stops the prompt shell from running a line: under `emulate sh` it failed to parse, and the line would have run twice. The tests now check which shell ran each line.
- **Each window uses its own copy of the shell files**, so updating Marrow doesn't affect open windows.
- **If a runner crashes**, only that command's changes are lost. If runners can't start, the line is not run, and Marrow says so.

**Speed:** with the user's full setup, this is the extra time from one command to the next, compared with forking (medians of 14 commands, run three times, without a window):

| Line | First version | Now |
|---|---|---|
| Only starts programs, such as `git status` or `ls -la \| sort` | 42 to 48 ms | 10 to 16 ms |
| Anything else, such as `cd`, or a line with `$` or `>` | 35 to 50 ms | 39 to 45 ms |

Almost all of it is comparing the shell's state before and after a line: 1,800 functions and 200 variables here. Programs can't change the shell, and see only what they inherit, so for the first kind of line Marrow compares just exported variables, the folder, limits, aliases and options. It does this only when it is sure. Other changes wait for the next full comparison.

`cd` can't be skipped the same way, because it runs `chpwd` hooks, and those can change anything. Each comparison takes about 14 ms with this setup: functions 4.5, variables 7 and key bindings 2. Doing a practice comparison first, to wake the processor, made no measurable difference.

After a short pause, the processor slows down and the comparison takes about twice as long, so timings taken in a tight loop look too good.

**The prompt doesn't wait.** When a program has run for 80 ms without wanting the keyboard, Marrow tells the prompt shell that the line is over, and starts the next runner. What the line changes is sent to the prompt shell through another pipe when it ends, and loaded while the user edits. A line entered meanwhile is queued: it gets a runner of its own when its turn comes, so it starts with everything the earlier lines changed. See [Keep typing while a command runs](using-marrow.md#keep-typing-while-a-command-runs).

**State files** hold the values of shell variables, including any secrets in them. They are in a private folder that is deleted when the window closes. If Marrow itself crashes, the folder stays until the system clears its temporary files.

## Limits

| What | Why, and what we could do |
|---|---|
| `jobs`, `wait` and `fg %1` don't see earlier jobs | As in step 1, the shell that started a job owns it. In the app, Marrow handles `fg` and `bg` on their own |
| `history` and `fc` find nothing | History is in the prompt shell. Marrow could supply it |
| Files opened with `exec` close after each command | This worked with forking. We see no fix |
| `EXIT`, `ZERR` and `DEBUG` traps don't carry over to later commands | They would also run in Marrow's own functions. Other traps carry over |
| `set -e` has no effect on later commands | The prompt shell uses that option to skip lines |
| `$$` changes with each command | As in step 1 |
| A user's own `DEBUG` trap is replaced (zsh) | The prompt shell needs it |
| Key bindings set with `bind` at the prompt are lost (bash) | They work from `.bashrc`. We could run `bind` in the prompt shell |
| Handing over a line leaves our command on the screen (bash and fish) | Marrow would hide it, because it shows the command itself |
| A command that redefines something like `print` could break the hooks | Fixed in the app for `print`, `read` and `kill`. Turning them off with `disable` still breaks it |

**Not tested:** the prototype on Linux, bash 4 to 5.2, `direnv` itself, a full fish setup with plugins, and long real use.

## Lessons for the app

- If a runner uses `eval`, do it at the top level. Inside a block, Ctrl-Z makes zsh copy the shell to finish it later. The app avoids `eval`.
- Tell `fg` which job to resume. After a second Ctrl-Z, zsh forgets which one is current.
- Never list zsh's `widgets` table: `${(kv)widgets}` can crash zsh 5.9.
- Load state with `local_traps` off, or zsh drops the traps again.
- Take unread keys before the runner leaves, because they vanish with it.
- On macOS, closing a terminal waits until its output has been read, so keep reading while a shell leaves.

## Decision

Replace forking with this design in the app. Fish and a newer bash were the most likely to break it, and they didn't. This is done for zsh. The app's tests pass on Linux too.

**If it doesn't work out, the next choice is our own shell**, not forking and not one shared terminal. Little would be wasted, because a Marrow shell would need the same parts: Marrow owning the session, a terminal for each command, and jobs and history handled by Marrow. It would also still run existing scripts in the shell they were written for.

Run the checks with `python3 spikes/session/checks.py`, and add `--bash`, `--bash5` or `--fish` for the others. Those named `MINE` load your own `~/.zshrc`.
