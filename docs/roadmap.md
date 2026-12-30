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

## Step 3: Test the protocol

**Question:** is a native program clearly better than its VT version?

- Write two or three real programs, such as a file picker, a process viewer and a log viewer.
- Write the protocol down only after they work.
- Check that each still prints sensible text in another terminal.

**Continue if** they are better to use and no harder to write.

## Step 4: Daily use on macOS

More settings, tabs and splits, accessibility, crash recovery, more adapters, SSH with remote hooks, and a signed release. Meet every speed target in [architecture](architecture.md#speed).

## Step 5: Linux, then Windows

Linux comes first because its PTYs work the same way as on macOS. Windows waits until Blood's support is no longer experimental.

## Decisions

| Decision | Status |
|---|---|
| Written in Blood, from [`anomalyco/blood`](https://github.com/anomalyco/blood), accepting pre-alpha pain | Decided |
| macOS first, then Linux and Windows | Decided |
| VT is a contained guest, not the foundation | Proposed |
| Reuse Blood's `vt`, `pty` and `ui` packages | Supported by step 0 |
| Every command has its own terminal. Never split a shared one, even as a fallback | Decided. It is [a goal](../README.md#goals) |
| Keep the user's shell if possible, replace it if needed or clearly better | Decided. Step 1 shows we can keep zsh |
| Fork the shell onto a new PTY for each command | Rejected, because it is too fragile. The app used it at first |
| Marrow owns the session, and runs each command in a fresh copy of the user's shell | Decided. [In use for zsh](session.md#in-the-app). The prototype also works for bash and fish, and [`flesh`](own-prompt.md) uses fish |
| If that fails, write a Marrow shell | Decided |
| Marrow draws its own prompt, and carries over only the folder and exported variables | Built as [`flesh`](own-prompt.md), which is off by default |
| Marrow runs the lines too, in a small language modelled on fish's | [On trial](flesh-shell.md) as `flesh-shell` since 31 December 2026, off by default |
| Keep that language in this repo for now | Decided. It changes together with the window, and nothing else uses it |
| Give that language its own package, and perhaps later its own repo | To evaluate, if it survives the trial. The package would sit beside `lang` and hold the code that runs lines, now in `app/marrow`. A repo makes sense only if another program wants it, or people want to run its scripts without Marrow |
| Separate the session engine from the window, first in one process | Done. See [the layers today](architecture.md#the-layers-today) and [the layers we want](architecture.md#the-layers-we-want) |
| Let agents run commands through Marrow | Proposed. [Start with the history as data](agents.md#what-wed-build-in-order) |
| Save command output to disk by default, on this machine only | Decided |
| Native protocol uses a separate channel | Proposed |
| [MIT licence](../LICENSE), the same as Blood's | Decided. We can't copy code from projects under stricter licences, such as most of Warp |
