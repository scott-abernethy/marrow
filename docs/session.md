# Session prototype: can Marrow own the session?

**Yes, for zsh, bash and fish on macOS.** Commands ran in disposable shells, and the user's own shell edited the line and drew the prompt. It needs no fork and no C module. With a heavy setup it adds 12 to 30 ms per command, depending on the shell.

Tested on 30 December 2026 with Apple's `/bin/zsh` 5.9 and `/bin/bash` 3.2, and Homebrew's bash 5.3 and fish 4.10, on macOS 27.0. This is throwaway code in [`spikes/session`](../spikes/session/run.zsh), and the app still forks. The idea is described in [feasibility](feasibility.md#proposal-marrow-owns-the-session).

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

The interactive runner is the better design. Ctrl-C and Ctrl-Z work without special care, because nothing unusual is happening. zsh should probably move to it.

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

## Limits

| What | Why, and what we could do |
|---|---|
| `jobs`, `fg` and `wait` don't see earlier jobs | As in step 1, the shell that started a job owns it. Marrow must handle these |
| `history` and `fc` find nothing | History is in the prompt shell. Marrow could supply it |
| Files opened with `exec` close after each command | This worked with forking. We see no fix |
| `$$` changes with each command | As in step 1 |
| A user's own `DEBUG` trap is replaced (zsh) | The prompt shell needs it |
| Key bindings set with `bind` at the prompt are lost (bash) | They work from `.bashrc`. We could run `bind` in the prompt shell |
| Handing over a line leaves our command on the screen (bash and fish) | Marrow would hide it, because it shows the command itself |
| A command that redefines something like `print` could break the hooks | Call the built-in versions explicitly |

**Not tested:** Linux, bash 4 to 5.2, `direnv` itself, a full fish setup with plugins, and long real use.

## Lessons for the app

- Run the line with `eval` at the top level of the runner. Inside a block, Ctrl-Z makes zsh copy the shell to finish it later.
- Tell `fg` which job to resume. After a second Ctrl-Z, zsh forgets which one is current.
- Take unread keys before the runner leaves, because they vanish with it.
- On macOS, closing a terminal waits until its output has been read, so keep reading while a shell leaves.

## Decision

Replace forking with this design in the app. Fish and a newer bash were the most likely to break it, and they didn't.

**If it doesn't work out, the next choice is our own shell**, not forking and not one shared terminal. Little would be wasted, because a Marrow shell would need the same parts: Marrow owning the session, a terminal for each command, and jobs and history handled by Marrow. It would also still run existing scripts in the shell they were written for.

Run the checks with `python3 spikes/session/checks.py`, and add `--bash`, `--bash5` or `--fish` for the others. Those named `MINE` load your own `~/.zshrc`.
