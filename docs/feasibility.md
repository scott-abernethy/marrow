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
| Shell as the thing that starts commands | **Unknown** | See the first hard problem below. |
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

**Plan:** use B. [Step 1](step-1.md) showed that it works with an unmodified zsh and a real user's setup, so Marrow gets real isolation without asking anyone to change shell. A is the fallback where B isn't available.

**C is a real option, not a last resort.** We choose it if either is true:

- **We have to:** B turns out not to work on a platform we need, and containing whole sessions (A) gives up too much of the idea.
- **It's worth it:** owning the shell allows something people would gladly switch for.

C replaces the *interactive* shell. Scripts keep running in bash or zsh as they do now. The cost is people's aliases, prompts, plugins and habits, so C needs a way to bring the important ones across.

"Contained" here means separate terminal state: a crashed program can't corrupt the rest of the screen. It is **not** a security sandbox. Commands keep the user's full permissions.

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

There is one gap: `pkg/pty` can only open a terminal by starting a program in it. Step 1's design needs an empty terminal to hand to the shell, so we wrote [our own small function](../app/marrow/native.c) for macOS. Linux should need little change, and Windows needs another approach.

We have since built and measured them. They are good enough to build on: see [step 0](step-0.md).

## What would change the verdict

| Finding | What we'd do |
|---|---|
| Per-command PTYs break normal shell use on another shell or platform | Choose between owning the shell and containing whole sessions |
| People who try it like it but go back to their old terminal | Rework the experience before building more protocol |
| Blood can't meet the latency goal | Find the cause and fix or work around it, including with native code. Ordinary pre-alpha breakage doesn't count |
| Nobody but us writes a native program | Keep the protocol internal, for adapters and Marrow's own views |
