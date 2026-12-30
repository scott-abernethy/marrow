# Session prototype: can Marrow own the session?

**Yes, for zsh on macOS.** Commands ran in disposable shells, and the user's own zsh drew the prompt exactly as before. It needs no fork and no C module. The main cost is speed with a heavy setup, which we think can be reduced.

Tested on 30 December 2026 with Apple's `/bin/zsh` 5.9 on macOS 27.0. This is throwaway code in [`spikes/session`](../spikes/session/run.zsh), and the app still forks. The idea is described in [feasibility](feasibility.md#proposal-marrow-owns-the-session).

## How it works

1. **The prompt shell** is the user's own interactive zsh. When they press Enter, zsh checks the line as usual, then a hook hands it to Marrow and skips running it.
2. **A runner**, already started in a new terminal with the session's state loaded, runs the line.
3. The runner writes down **what changed**, as ordinary zsh code, and leaves. If it has jobs, it stays to look after them.
4. The prompt shell loads the changes and draws the next prompt. Marrow starts the next runner while the user types.

Marrow keeps the state as a list of small changes, and a waiting runner sometimes rewrites it as one file.

Skipping the line relies on a documented zsh feature: a `DEBUG` trap that sets `ERR_EXIT` skips the next command. It also lets the prompt show the real exit status.

## What works

All of the [step 1](step-1.md) checks pass, except the limits below. These are new:

| Area | Checked |
|---|---|
| A real setup | 2,156 functions and aliases from a customised zsh, none missing |
| The prompt | Starship, suggestions, highlighting, completion, vi mode and history search sent **the same bytes** as plain zsh, including after `cd` into a git repository and after a failure |
| More state | Read-only and tied variables, `IFS`, named folders, `pushd`, limits, `unset`, and `bindkey` or `zle` typed at the prompt |
| Hooks | Changes made by prompt hooks reach commands, which is how `mise` and `direnv` work. Exit and `preexec` hooks don't run extra times |
| Crashes | Killing the shell in the middle of a command loses only that command's changes. Killing a waiting shell loses nothing |
| Typing ahead | Keys typed during a command appear at the next prompt |

## Speed

| Median time | Small setup | Real setup |
|---|---|---|
| Enter to the command running | 6 ms | 36 ms |
| Enter to the next prompt, for `true` | Not measured | 129 ms, against 70 ms in plain zsh |

So a heavy setup adds about 60 ms per command. Most of what we profiled is comparing and copying the whole state several times per command. Two ideas are untried: remember only what changed, and let the prompt appear before the bookkeeping is finished.

## Limits

| What | Why, and what we could do |
|---|---|
| `jobs`, `fg` and `wait` don't see earlier jobs | As in step 1, the shell that started a job owns it. Marrow must handle these |
| `history` and `fc` find nothing | History is in the prompt shell. Marrow could supply it |
| Files opened with `exec` close after each command | This worked with forking. We see no fix |
| `$$` changes with each command | As in step 1 |
| A user's own `DEBUG` trap is replaced | The prompt shell needs it |
| A command that redefines something like `print` could break the hooks | Call the built-in versions explicitly |

**Not tested:** Linux, bash as a prompt shell, fish, `direnv` itself, and long real use.

## Lessons for the app

- Run the line with `eval` at the top level of the runner. Inside a block, Ctrl-Z makes zsh copy the shell to finish it later.
- Tell `fg` which job to resume. After a second Ctrl-Z, zsh forgets which one is current.
- Take unread keys before the runner leaves, because they vanish with it.
- On macOS, closing a terminal waits until its output has been read, so keep reading while a shell leaves.

## Decision

Replace forking with this design in the app, after reducing the delay. Bash and fish should be tried early, because working with every shell is a main reason to do it.

Run the checks with `python3 spikes/session/checks.py`. Those named `MINE` load your own `~/.zshrc`.
