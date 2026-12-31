# Roadmap

The order is set by risk: answer the questions that could end the project first, and build the polished parts last. There are no dates yet. Step 0 will show how fast work in Blood really goes.

## Step 0: Check the ground

**Question:** is Blood ready enough to build on?

**Result (30 December 2026):** yes, continue. See [step 0](step-0.md). Marrow's typing delay was measured in [step 2](step-2.md#typing).

- Install Blood, pin the version, and build `bterm` on macOS.
- Run `vim`, `htop`, `tmux` and `ssh` in it, and note what breaks.
- Measure `bterm` against Ghostty on the same Mac: latency, throughput, startup and memory.
- Build a small separate project that uses `pkg/vt`, `pkg/pty` and `pkg/ui`.

**Continue if** `bterm` is close to Ghostty, or the gap has a cause we can fix. **Otherwise** find out why, and consider `libghostty-vt` for guests. Pre-alpha rough edges are expected and don't stop us.

## Step 1: Test the shell

**Question:** can each command have its own PTY while the user's shell keeps its state?

**Result (30 December 2026):** yes, for zsh on macOS. Linux, bash and fish are untested. See [step 1](step-1.md).

A throwaway prototype, with no interface work. Using zsh, check:

- `cd`, `export`, aliases and functions carry over to the next command.
- Ctrl-C and Ctrl-Z reach the right program, and `fg` and `bg` work.
- `vim`, `less`, `sudo`, `ssh` and `fzf` work. Several of these open `/dev/tty` directly.
- Pipelines such as `git log | less` work.
- A background job writes only to its own output.

**If it works,** one guest per command becomes the design. **If not,** own the interactive shell. Before choosing, sketch what an owned shell would make possible, because a much better experience is reason enough to do it.

## Step 2: Test the experience

**Question:** does treating commands as objects feel better?

**Status (30 December 2026):** the app is built and its tests pass. The two weeks of real use began on 30 December 2026. See [step 2](step-2.md).

A rough app on macOS, good enough to use for real work:

- A list of commands with state, exit code and duration.
- Full-screen programs that work normally.
- Piping an earlier result into a new command.
- Finding yesterday's command and opening its result.
- An agent's commands shown as items, using Claude Code hooks.
- One adapter, probably `git status`.

**Continue if** we choose it over our usual terminal for two weeks. **Otherwise** try other ideas from [experience](experience.md) before going further.

## Step 3: Build on flesh

**Question:** what can Marrow do once its own shell runs the line, and nothing has to be inferred?

[Prior art](prior-art.md) had to work around its shell. Warp cuts blocks from one stream using hooks, and Jupyter and Nushell need programs to cooperate. [flesh](flesh-shell.md) already knows each program, its arguments, how each part of a pipe ended and what the line changed.

**Status (31 December 2026):** built, and the tests pass on one Mac. Real use has yet to say whether it is right. See [what it can do](flesh-shell.md#what-it-can-do-because-it-runs-the-line).

**First, purge.** Remove the zsh prompt and the version of flesh that ran lines in fish, so that they don't hold the design back. flesh's own shell, until now called `flesh-shell`, becomes the only way to run lines. fish is still asked for completions if it is installed.

**Then add**, in this order:

1. **Keep what the shell knows** (Warp, TermKit). Each record says which programs ran, how each ended, and what the line changed in the session.
2. **Let a line talk to Marrow while it runs** (Arcan's Cat9). `jobs`, `wait` and `fg` see other cards, and `out` can name a result for good.
3. **Pipes instead of a terminal, for one command** (Arcan, reversed). A terminal stays the default.
4. **Typed results** (Jupyter, Nushell, libxo), starting with `git status`. See [the proposal](architecture.md#proposal-one-format-for-typed-results).

**And, to rely on it every day:**

- Completion that is useful without fish.
- `mise` and `direnv` follow you from folder to folder.
- A startup that goes wrong says so.
- A window and the `marrow` that runs its lines notice if they are different versions.

**Later:** undo what a line changed, tables for more programs, and `jobs` and the rest [for agents](agents.md).

**Not here:** typed pipes between programs, our own `ls` or `ps`, and the rest of fish. A new feature should be something people type at a prompt.

**Continue if** the fortnight of real use ends with us still choosing it. **Otherwise** the older modes are in git's history, last present in `4feffc0`.

## Step 4: Test the protocol

**Question:** is a native program clearly better than its VT version?

- Write two or three real programs, such as a file picker, a process viewer and a log viewer.
- Write the protocol down only after they work.
- Check that each still prints sensible text in another terminal.

**Continue if** they are better to use and no harder to write.

## Step 5: Daily use on macOS

More settings, tabs and splits, accessibility, crash recovery, more adapters, SSH with remote hooks, and a signed release. Meet every speed target in [architecture](architecture.md#speed).

## Step 6: Linux, then Windows

Linux comes first because its PTYs work the same way as on macOS. Windows waits until Blood's support is no longer experimental.

## Decisions

| Decision | Status |
|---|---|
| Written in Blood, from [`anomalyco/blood`](https://github.com/anomalyco/blood), accepting pre-alpha pain | Decided |
| macOS first, then Linux and Windows | Decided |
| VT is a contained guest, not the foundation | Proposed |
| Reuse Blood's `vt`, `pty` and `ui` packages | Supported by step 0 |
| Every command has its own terminal. Never split a shared one, even as a fallback | Decided. It is [a goal](../README.md#goals) |
| Keep the user's shell if possible, replace it if needed or clearly better | Decided, and replaced: our own is clearly better. See the row below about supporting only flesh |
| Fork the shell onto a new PTY for each command | Rejected, because it is too fragile. The app used it at first |
| Marrow owns the session, and runs each command in a fresh copy of the user's shell | Replaced on 31 December 2026. Marrow still [owns the session](session.md), but flesh runs the lines |
| If that fails, write a Marrow shell | Done, although it didn't fail |
| Marrow draws its own prompt, and carries over only the folder and exported variables | The prompt is built, and is the only one. Everything in the session carries over now |
| Marrow runs the lines too, in a small language modelled on fish's | Built as [flesh](flesh-shell.md), first called `flesh-shell`, and in daily use since 31 December 2026 |
| Support only flesh, then called `flesh-shell`. Remove the zsh prompt and the version that ran lines in fish | Decided and done on 31 December 2026, before its trial ended. We are confident that we won't need them, and they would constrain the design. They are in git's history, last present in `4feffc0` |
| Marrow owns the session, and flesh runs a line. flesh stands for Fish-Like Embedded SHell | The name is decided. The split is how it works today: see [the layers](architecture.md#the-layers-today) |
| Keep that language in this repo for now | Decided. It changes together with the window, and nothing else uses it |
| Give that language its own package, and perhaps later its own repo | To evaluate, if it survives the trial. The package would sit beside `lang` and hold the code that runs lines, now in `app/engine`. A repo makes sense only if another program wants it, or people want to run its scripts without Marrow |
| Separate the session engine from the window, first in one process | Done. See [the layers today](architecture.md#the-layers-today) and [the layers we want](architecture.md#the-layers-we-want) |
| Let agents run commands through Marrow | Proposed. [Start with the history as data](agents.md#what-wed-build-in-order) |
| Save command output to disk by default, on this machine only | Decided |
| Native protocol uses a separate channel | Proposed |
| [MIT licence](../LICENSE), the same as Blood's | Decided. We can't copy code from projects under stricter licences, such as most of Warp |
