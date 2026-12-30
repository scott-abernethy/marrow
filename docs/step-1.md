# Step 1: can each command have its own terminal?

> **Replaced.** The app no longer forks the shell. It uses [a session that Marrow owns](session.md). This page is kept as a record of the test.

**Yes, with your existing zsh on macOS.** Every command ran in its own terminal, while `cd`, variables, aliases, functions and options carried on as normal. We don't need to replace the shell to make Marrow work.

Tested on 30 December 2026 with Apple's `/bin/zsh` 5.9 on macOS 27.0. The prototype is throwaway code in [`spikes/shell`](../spikes/shell/marrow.zsh).

## How it works

Just before a command runs, the shell **forks itself**.

1. Marrow opens a new, empty terminal.
2. The shell makes a copy of itself. The copy has all the same state.
3. The copy moves to the new terminal, runs the command and carries on as your shell.
4. The original never runs another command line. If it has background or stopped jobs, it stays to look after them. If not, it exits.

This needs a small zsh module, about 70 lines of C, because zsh can't change its own terminal.

We first tried having one shell switch terminals. macOS doesn't allow that: the process that leads a session can't let go of its terminal.

## What works

| Area | Checked |
|---|---|
| State | `cd`, variables, arrays, exports, aliases, functions, options, exit status, open files |
| Ctrl-C | Stops programs and shell loops, and the shell survives |
| Ctrl-Z | Stopped jobs resume with `fg` and `bg`, in their own terminal, more than once |
| Background jobs | Late output goes to the job's own terminal, not the current one |
| Full-screen programs | `vim` edits and saves, including after Ctrl-Z. `less` at the end of a pipeline. `fzf` |
| Prompts | `sudo`, `ssh` host checks and `read` ask in the right terminal |
| Containment | Random bytes in one command don't affect the next |
| Resizing | Programs are told the new size |

All 22 of these checks passed three times in a row. They missed one bug, found in step 2: error output stayed connected to the old terminal and was lost. The app fixes and tests this, but the prototype still has it. We tested `sudo` only as far as its password prompt.

**With a real setup:** it also ran with a heavily customised `.zshrc`. All its aliases and functions survived, and tab completion behaved the same as in an ordinary shell.

**Cost:** starting a command took about 3 ms with a bare zsh and 9 ms with the full setup. The worst cases on a busy machine were 50 to 270 ms, which needs a closer look.

## What doesn't work

These follow from the design. Jobs belong to the shell that started them, and that is no longer the shell at the prompt.

| Limit | What we'd do |
|---|---|
| Typing `jobs`, `fg` or `bg` finds nothing from earlier commands | Marrow answers these itself. It knows every job and can reach the shell that owns it. The prototype does this, but not yet from the prompt. |
| `wait` can't wait for a job from an earlier command | The same, by asking Marrow. It works within one command line. |
| `$$` changes with each command | Set a fixed variable for people who need one. Scripts aren't affected. |

## A bug worth remembering

In an early version, 3 of 18 test shells disappeared under load. The original sometimes exited before its copy had fully separated, and macOS then hung up on both. Now the original waits for the copy to confirm. If the switch fails, the original runs the command itself. With that fix, none were lost in the same test.

Losing someone's shell is about the worst thing a terminal can do, so the real version needs this kind of stress test permanently.

## Risks

- **The module depends on zsh's internals.** It could break with a new zsh version, and Apple could stop its zsh from loading other people's modules. We should detect either and fall back to one terminal per session.
- **Not tested:** Linux, bash and fish. Each shell needs its own module. The bash that comes with macOS is very old and may not support this.
- **Windows can't do this.** It has no equivalent of forking a shell, so it needs a different design.
- **Remote shells** over `ssh` stay in a single terminal unless the module is installed there.

## Should we replace the shell anyway?

We said we would if we had to, or if the opportunity was much better. **We don't have to.** On opportunity:

| Owning the shell would give us | Can we get it while keeping zsh? |
|---|---|
| One terminal per command | Yes, shown here |
| Reusing and searching past output | Yes. Marrow stores it either way |
| Proper job handling | Mostly, through Marrow |
| Structured data between commands in a pipeline | Only between commands that use Marrow's protocol |
| One design for macOS, Linux and Windows | No |
| No dependence on zsh's internals | No |

**Recommendation:** keep the user's shell for step 2. Our main bet, output you can keep and reuse, doesn't need a new one. Look again when we reach structured pipelines or Windows, because those are the real reasons to own the shell.

## Repeating it

Run `python3 checks.py` in `spikes/shell`. It needs Apple's Command Line Tools and `fzf`, takes about 15 seconds, and opens no windows. The four checks named `LIMIT_` are expected to fail.
