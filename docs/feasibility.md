# Feasibility

**Can Marrow achieve the rethink? Yes, if VT is contained rather than abolished, and if Marrow is useful before any program adopts its protocol.**

Two versions of the idea need separate answers:

| Version | Verdict |
|---|---|
| A terminal whose own model is not VT, with old programs running as contained guests | **Achievable.** Arcan has built the architecture, and Warp has shipped per-command grids to many users. |
| A terminal world without VT | **Not achievable by us.** Too many programs, servers and habits depend on it. Marrow must never need this to happen. |

## Why clean breaks stay niche

The pattern in the [prior art](prior-art.md) is real, but "compatible wins, clean loses" is too simple. Three separate choices get mixed together:

1. **Is the internal model new?** Warp's is: a list of blocks, not one grid. Users accepted that.
2. **Do old programs still work?** Warp says yes from day one. TermKit's design post doesn't mention full-screen programs at all.
3. **What must people replace to try it?** Warp is an app to install. Arcan is a display server, with its own shell and window managers.

Our reading is that the second and third choices decide adoption, and the first is much freer than it looks. This is an inference from a few projects, not a proven rule.

So Marrow's position is **Arcan's architecture with Warp's cost of entry**: a clean core, delivered as an ordinary app that runs your existing tools, and your existing shell if we can.

## What can break, and what can't

| Part | Can we break it? | Why |
|---|---|---|
| One shared grid | Yes | It is internal to the terminal. |
| Scrollback as lines of text | Yes | Also internal. |
| Prompt and line editing | Mostly | Marrow can own the editor, but completions, key bindings and history live in the user's shell. |
| Protocol for new programs | Yes | There are no existing users to break. |
| Shell as the thing that starts commands | **Yes**. Marrow's own shell, [flesh](flesh-shell.md), does it | See the first hard problem below. |
| PTY and VT for old programs | No | They check for a terminal and change behaviour, or fail, without one. |
| The protocol over `ssh` to an ordinary server | No | The other end only offers a byte stream. |

## The hard problems

### 1. The shell (highest risk)

Putting each command in its own container, Docker-style, needs Marrow to start each command. Today the shell does that, and the shell also holds the state: current folder, variables, aliases, functions and jobs.

| Option | Gain | Cost |
|---|---|---|
| **A. Mark boundaries.** Run the user's shell in one PTY and cut its output into commands using shell hooks. This is Warp's approach. | Works with existing shells. | Commands still share one PTY, so a background job can write into the wrong block. |
| **B. Give each command its own PTY.** Keep the user's shell, and fork it onto a new PTY for each command. | Real containment with existing shells. | [Works with zsh on macOS](step-1.md). Marrow has to handle `jobs` and `fg` itself, and it needs a small module for each shell. |
| **C. Own the shell.** Marrow parses and starts commands itself. This is the approach of Arcan's Cat9. | The cleanest model, and room for a much better experience. | People must leave their interactive shell, which raises the cost of switching. |

**A is ruled out.** Output that lands in the wrong result breaks [a goal we don't trade away](../README.md#goals), so A isn't a fallback either. The one place commands share a terminal is inside a program Marrow can't see into, such as an `ssh` session, which counts as one command.

**B is what the app did at first**, and [step 1](step-1.md) showed that it works. We replaced it with [a session that Marrow owns](session.md), because it was fragile by design: the user's only live shell had to survive being forked at every command, using code that depended on zsh's internals. If the module couldn't load, Marrow closed at the first command.

**Chosen: C.** At first it kept the user's shell: see [below](#proposal-marrow-owns-the-session). Since 31 December 2026 Marrow has only its own shell, [flesh](flesh-shell.md), because it was worth it.

**C is a real option, not a last resort.** We choose it if either is true:

- **We have to:** B turns out not to work on a platform we need, or is too fragile to trust.
- **It's worth it:** owning the shell allows something people would gladly switch for.

C replaces the *interactive* shell. Scripts keep running in bash or zsh as they do now. The cost is people's aliases, prompts, plugins and habits, so C needs a way to bring the important ones across.

"Contained" here means separate terminal state: a crashed program can't corrupt the rest of the screen. It is **not** a security sandbox. Commands keep the user's full permissions.

#### Proposal: Marrow owns the session

**Status:** proposed, and [a prototype works](session.md) for zsh, bash and fish on macOS.

Arcan's Cat9 asks people to leave their shell. We don't have to, because a shell does several jobs, and Marrow needs only some of them:

| Job | Who does it |
|---|---|
| Starting commands, terminals, jobs, history, results | Marrow |
| Current folder, variables, aliases, functions, options | Marrow keeps them as a saved **state**, written in the shell's own language |
| Understanding what was typed | The user's own zsh, bash or fish, started fresh for each command |
| Prompt, key bindings, completion | The user's own shell, in a terminal of its own that never runs commands |

For each command, Marrow starts an ordinary shell in a new terminal. It loads the state, runs the line, saves the new state and exits, or waits if it has jobs. The prompt shell then loads what changed. There is no fork, no C module and nothing private to one shell: only documented commands such as `typeset -p`, `functions` and `alias`.

**Failure is contained.** Every shell is disposable. If one crashes or saves nothing usable, Marrow keeps the last good state and the user loses one command's changes, not their session.

**First check (30 December 2026, macOS 27, Apple's zsh 5.9 and bash 3.2):**

- With a heavily customised zsh, all 1,781 aliases and functions were there after reloading, with no errors.
- A changed folder, variables, arrays, an option, `umask`, an alias and a function carried from one zsh to the next. A shorter version of the check passed in bash.
- Loading that state into a fresh zsh took 17 ms, and loading and saving took 30 ms. A full start of the same setup took 271 ms. Marrow could start the next shell early to hide the loading time.

**What it can't carry:** open file descriptors, `coproc`, `$$`, and the private memory of zsh modules. `jobs`, `fg` and `wait` need Marrow's help, as they do with B.

**Prototype:** the separate prompt shell, prompt hooks, Ctrl-Z and background jobs all work with zsh, bash and fish. A heavy setup adds 12 to 30 ms per command. Linux is still to be tried. See [the results](session.md).

**What it opens up:** a shell becomes a replaceable part with a small interface: load, run, save. PowerShell could fit it on Windows. Marrow could also split a pipeline itself, and pass typed data between the commands that support it.

### 2. Being useful with no native programs

On launch day, no program will speak Marrow's protocol. Three sources of value don't depend on it:

- Commands as objects, using only boundaries, exit codes and timing.
- **Adapters** that give common tools a structured view, using machine-readable output they already have, such as `git status --porcelain` or `docker ps --format json`.
- Full-screen programs that behave better because each has its own space.

If these aren't enough to make someone switch, the protocol won't save us.

### 3. SSH

There are three levels, and each must work without the next:

1. **Plain `ssh`:** a VT guest, the same as any terminal.
2. **Shell hooks on the remote side:** command boundaries, and nothing installed permanently.
3. **A Marrow helper on the remote side:** the full native protocol over an SSH channel.

Level 3 must always be opt-in. People often can't, or shouldn't, install software on servers.

### 4. Windows

Windows puts its own layer, ConPTY, between a terminal and its programs. It used to redraw output rather than pass it through. A [change merged in August 2024](https://github.com/microsoft/terminal/pull/17510) says VT output now reaches the terminal unmodified. We haven't checked which Windows versions include it. Native programs should use a separate channel, so they won't depend on this.

### 5. Blood is very young

As of 30 December 2026, [Blood](https://github.com/anomalyco/blood) is at v0.0.26, in a public repository created 18 days ago. Its README calls it early pre-alpha, with no backward compatibility before 1.0.

**In our favour**, its repository already has much of what we need:

| Package | What it provides |
|---|---|
| `pkg/vt` | VT emulator in pure Blood, with Kitty graphics and OSC 133 prompt marks |
| `pkg/pty` | PTYs on macOS and Linux, and ConPTY on Windows |
| `pkg/ui` | GPU-drawn native windows, text and accessibility |
| `pkg/ui/terminal` | An embeddable terminal pane |
| `apps/bterm` | A complete terminal app, with tabs, splits and themes |

**Against us:**

- Its [security policy](https://github.com/anomalyco/blood/blob/dev/.github/SECURITY.md) says the ownership checker "still accepts some unsafe programs". A terminal reads untrusted bytes all day.
- Its cryptography is unaudited. Marrow should use the system's `ssh`, never its own.
- The project doesn't take outside pull requests, so we may have to carry our own fixes.
- Windows support is experimental, and macOS needs version 15 or later on Apple Silicon.

**We accept this.** Breaking changes, missing features and compiler bugs are an expected cost of the project, not a reason to stop. We pin a version, upgrade deliberately and report what we find.

**`bterm` changes the question.** A fast, conventional terminal in Blood already exists. Building another adds nothing, so Marrow should reuse those packages for VT guests and spend its effort on the model, the protocol and the experience.

**Does using them cost us any goals?** No, as long as we use the packages and not the `bterm` app.

| Goal | Effect |
|---|---|
| Speed | Not for printing. The packages can [match or beat Ghostty](blood-speed.md); the `bterm` app was the slow part. [Typing](step-2.md#typing) takes about 27 ms to reach the screen, which we haven't been able to compare with Ghostty. |
| New experience | None from the packages. Building on the `bterm` app would cost us, because its design is tabs and splits of whole terminals, and ours is a list of commands. |
| Native protocol | None, while the core can't import `pkg/vt`. |
| Old programs | Helps. Everything we tried works. |
| Written in Blood | Helps. |
| Platforms | Follows Blood. Its Windows support is experimental. |

There is one gap: `pkg/pty` can only open a terminal by starting a program in it. Step 1's design needs an empty terminal to hand to the shell, so we wrote [our own small function](../app/engine/native.c) for macOS. Linux should need little change, and Windows needs another approach.

We have since built and measured them. They are good enough to build on: see [step 0](step-0.md).

## What would change the verdict

| Finding | What we'd do |
|---|---|
| Saved state loses things people rely on, or the prompt feels different | Write our own interactive shell. We won't go back to forking |
| People who try it like it but go back to their old terminal | Rework the experience before building more protocol |
| Blood can't meet the latency goal | Find the cause and fix or work around it, including with native code. Ordinary pre-alpha breakage doesn't count |
| Nobody but us writes a native program | Keep the protocol internal, for adapters and Marrow's own views |
