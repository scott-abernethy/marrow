# Architecture

A proposed shape, to be tested by the [roadmap](roadmap.md) experiments. Nothing here is built.

```
┌───────────────────────── Marrow ─────────────────────────┐
│  Interface:  input editor · command list · views         │
├──────────────────────────────────────────────────────────┤
│  Core:       commands · results · layout · history       │
│              (knows nothing about VT)                    │
├───────────────────┬───────────────────┬──────────────────┤
│  Native channel   │  Adapters         │  VT guest        │
│  new programs     │  known tools      │  everything else │
└───────────────────┴───────────────────┴──────────────────┘
```

## The core

The core stores **commands**. Each one has:

- **Input:** what was run, the folder and the start time.
- **Source:** who ran it, such as you, a script or an agent, and the command it ran under, if any.
- **State:** running, finished with an exit code, or stopped by a signal.
- **Result:** the output, kept exactly as it arrived.
- **View:** how the result is shown. One result can have several views.

Keeping result and view apart is TermKit's best idea. It lets you pipe a table as data while you look at it as a table.

Commands and results go into a **store** that outlives the window, so that yesterday's result can be found by text, folder, time or exit code. It holds sensitive output, so the rules in [experience](experience.md#principles) apply.

**Rule:** the core can't import the VT package. The build should enforce this, because it is what keeps "VT is a guest" true over time.

## Three ways to run a program

### VT guest: the default

The program gets a real PTY and its own emulator. The core sees a surface that has a size, accepts input, and shows either flowing lines or a full screen. When a program switches to the alternate screen, as `vim` does, its view grows to fill the space.

We plan to use Blood's `pkg/vt` and `pkg/pty`. Shell hooks supply command boundaries through OSC 133, an existing convention that `pkg/vt` already understands.

### Adapter: structure for existing tools

An adapter recognises a command and builds a structured view from output the tool already offers. If it fails, or doesn't recognise the version, the user sees the ordinary output.

### Native: for new programs

A native program sends structured content, such as text, tables, progress and forms, and receives events such as keys, clicks and resizes. Marrow decides how to draw it.

## The native protocol

Requirements first. The format comes after we've written two or three real programs against it.

1. **A separate channel.** Protocol messages never travel through stdin or stdout, so pipes keep working and stray output can't corrupt the display. On macOS and Linux this would be a local socket, found through an environment variable.
2. **Meaning, not pixels.** Programs send "a table with these rows". Marrow handles fonts, colour, layout and accessibility.
3. **Whole updates.** Changes apply together, so half-drawn screens never appear.
4. **Backpressure.** A fast program can't flood the interface.
5. **Versioned from the first message.** Both sides say what they support, and unknown content has a text fallback.
6. **Works without Marrow.** With no Marrow present, the program prints ordinary text. Otherwise nobody will adopt it.
7. **Untrusted by default.** A program can draw only in its own area. Clipboard, files, links and notifications need permission.

### Does this extend VT, or break it?

It breaks it. Kitty, DomTerm and Wave add features inside the VT stream, which works with today's tools but keeps the stream as the foundation. Marrow's channel sits beside it.

There is one exception. Over plain `ssh`, the VT stream may be the only path available. We might wrap native messages in an escape sequence there, purely as **transport**. The messages would be identical, so the design stays clean.

## Speed

Ghostty on the same machine is the baseline, because absolute numbers depend on hardware.

| Measure | Target |
|---|---|
| Key press to screen | No slower than Ghostty |
| Printing a large file | No slower than Ghostty |
| New window to usable prompt | No slower than Ghostty, not counting shell startup |
| Idle | No redraws and close to no CPU use |
| 10,000 commands in the list | Scrolling never drops a frame |
| Memory | Limited by a setting, with old output compressed or dropped |

The last two are specific to Marrow. Thousands of guests could be slow and heavy, so a finished command should become compact stored text and give up its emulator. Warp does something similar, with separate storage for active and finished output.

## Platforms

| Platform | PTY | Native channel | Notes |
|---|---|---|---|
| macOS | Standard | Local socket | First target. Blood needs macOS 15 or later on Apple Silicon |
| Linux | Standard | Local socket | Blood's `ui` needs Vulkan and `wgpu-native` |
| Windows | ConPTY | Named pipe | Blood's Windows support is experimental |

Platform code stays below the core. A Linux build of the core and its tests, with no window, should run from the start.

## Open questions

1. Can each command have its own PTY while the user's shell keeps its state, or should Marrow own the shell? See [feasibility](feasibility.md#1-the-shell-highest-risk).
2. Who owns line editing? If Marrow does, how do existing shell completions still work?
3. How do interactive prompts, such as `sudo` or `[y/N]`, fit in a list of commands?
4. What happens when `tmux` runs inside Marrow, with its own windows and history?
5. Do sessions survive Marrow closing? If so, a background process must own them, and that affects the design early.
6. How much output do we save, and for how long? Should it be encrypted, and can we reliably spot secrets?
7. How does an agent report its commands, and how do we show hundreds of them without burying yours?
8. Do we use `pkg/ui` as it is, or draw the command list ourselves?
