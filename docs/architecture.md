# Architecture

How the app is built today, and the shape we want. The [roadmap](roadmap.md) experiments test it.

## The layers today

```
┌─────────────────────── app/marrow ───────────────────────┐
│  Window:     input · command list · search · palette     │
├─────────────────────── app/engine ───────────────────────┤
│  Session:    queue · running lines · saved list          │
│  Terminals:  one PTY and one emulator per command        │
│  Shell:      flesh                                       │
│              (each line runs in a process of its own)    │
├────────────────────────────┬─────────────────────────────┤
│  app/core                  │  app/lang                   │
│  records · line editing ·  │  flesh's syntax ·           │
│  `git status` adapter      │  shell state as a value     │
└────────────────────────────┴─────────────────────────────┘
```

**Marrow owns the session, and flesh runs a line.** The session is the queue, the running lines and their terminals, the saved commands, and the shell state that carries from line to line. flesh gets a copy of that state, hands back what the line changed, and remembers nothing. The code that runs a line is flesh, although it sits in `app/engine` today: `shell.blood`, `builtins.blood` and `shell.c`. The prompt belongs to the window.

The build keeps these apart. `core` and `lang` can't touch the machine, a window or VT. `engine` can't use the UI, because its [`package.blood`](../app/engine/package.blood) doesn't list it.

The engine doesn't choose an emulator. Whoever opens a session supplies one: the window gives the emulator it draws, so nothing is emulated twice, and a session with no window uses [a plain one](../app/engine/plain.blood). `marrow headless FILE` runs a file of lines that way and prints each command's record. It is there for the tests, and isn't the session API below.

The [native channel](#the-native-protocol) isn't built.

## The layers we want

**Status:** the engine is separate from the window, in one process. The session API is proposed. The session should work without a window, so that it can outlive one, and so that something else, such as [an agent](agents.md), can use it.

```
   Window         Command line        Agent
      └────────────────┼────────────────┘
┌──────────────────────┴───────────────────────────────────┐
│  Session API:  submit · wait · read · search · type ·    │
│                stop · events                             │
├──────────────────────────────────────────────────────────┤
│  Engine:       sessions · queue · running lines ·        │
│                saved list                                │
├───────────────────┬───────────────────┬──────────────────┤
│  VT guest         │  Adapters         │  Native channel  │
│  the default      │  known tools      │  not built       │
├───────────────────┴───────────────────┴──────────────────┤
│  Shell:        flesh                                     │
├──────────────────────────────────────────────────────────┤
│  core + lang:  records and language, no machine access   │
└──────────────────────────────────────────────────────────┘
```

- **The engine can't import the UI.** The build enforces it.
- **The emulator belongs to the engine.** Programs ask their terminal questions and wait for the answers, and the engine has to notice when one takes over the screen. Both must work with no window.
- **The window owns only what you see:** scrolling, selection, the mouse, search marks and the theme.
- **First in one process.** Whether a background process should own sessions, so that they survive the window, is a later decision: see [open questions](#open-questions).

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

We use Blood's `pkg/vt` and `pkg/pty`, plus [our own function](../app/engine/native.c) to open an empty terminal for each command. Command boundaries arrive as private marks that carry a secret key. [flesh](flesh-shell.md) sends them. The same way, a running line can ask the engine for something, such as `jobs`. Those actions are ordinary functions of the engine, so the session API can offer them too.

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

### Proposal: one format for typed results

**Status:** the typed result is built for `git status`, in [`typed.blood`](../app/core/typed.blood). `out --json` prints the table and `out --bundle` prints every version. It is worked out from the saved text each time, so nothing else is stored. The channel is proposed and untested, and the message names below are a sketch.

Adapters, shims and native programs should all produce the same thing: a **typed result**. It holds one or more versions of the same content, each labelled with its type, and always includes plain text. Marrow shows the richest version it understands. The program's raw output is still saved separately, exactly as it arrived.

A native program would send typed results over the separate channel, beside stdout and stderr:

```
program → {"hello": {"protocol": "marrow", "versions": [1],
                     "features": [{"name": "table"}, {"name": "stream"}]}}
marrow  → {"hello": {"protocol": "marrow", "version": 1,
                     "features": [{"name": "table"}, {"name": "stream"}]}}

program → {"put": {"id": "files", "stream": true, "data": {
             "application/vnd.dataresource+json": {
               "schema": {"fields": [{"name": "path", "type": "string", "role": "path"},
                                     {"name": "size", "type": "integer", "unit": "byte"}],
                          "primaryKey": "path"},
               "data": [{"path": "README.md", "size": 4300}]},
             "text/plain": "README.md  4300\n"}}}
program → {"append": {"id": "files", "seq": 1, "rows": […], "text": "…"}}
marrow  → {"ack": {"id": "files", "seq": 1}}
program → {"end": {"id": "files"}}
marrow  → {"event": {"id": "files", "type": "activate", "key": "README.md"}}
```

Most of this comes from [Jupyter](prior-art.md#jupyter) and [Nushell](prior-art.md#nushell):

- **Results:** a set of versions labelled by MIME type, always with `text/plain`. Sending `put` again with the same `id` replaces the content. The `id` is for live use and isn't saved.
- **Tables:** use the existing Table Schema type. It allows extra properties on a field, so `unit` and `role` are our additions.
- **Values, not formatted text:** a size is a number of bytes and a time is a timestamp. Marrow formats them, so sorting works.
- **Rows have keys:** events name a row by its key, because its position changes when the user sorts.
- **Streams:** Marrow acknowledges each `append`. A program that gets too far ahead must wait, and Marrow can say it wants no more.
- **Growth:** unknown messages, fields and types are ignored. A feature is used only if both sides listed it. The version belongs to the protocol, not to a Marrow release.
- **Encoding:** one JSON message per line to begin with. A binary encoding can come later if measurements show we need it.
- **Finding the channel:** environment variables give the socket and a token for this command.
- **When to use it:** a tool sends a view only when its stdout is the command's own terminal, so pipes and redirects behave as usual.
- **Child processes:** they inherit those variables and often the terminal too, so `git` inside `make` passes that test. Its result must not replace the view of the whole command. How to show results from several processes in one command is an open question.
- **Exit status:** this comes from the shell, never from the program's claim.
- **Order:** a separate channel doesn't record where a result falls among ordinary printed lines. A program that mixes the two needs a way to say, which is another open question. Jupyter avoids this by sending both on one channel.

**Order of work:** define the typed result first, and make the `git status` adapter produce it. That tests the format without a socket or any outside tool. The channel waits for [step 4](roadmap.md#step-4-test-the-protocol), and the format isn't final until real programs have used it.

### Proposal: supporting existing tools

`ls` and `git` shouldn't have to change. In order of preference:

1. **Adapter on saved output.** Nothing extra runs, but it is fragile. Ours expects git's English wording.
2. **Adapter on output that is already structured**, such as when the user runs `docker ps --format json`.
3. **Shim.** A wrapper runs the real tool in its machine-readable mode, sends the structure to Marrow and prints ordinary text.
4. **Native support**, for new tools, agents and programs that need interaction.

A shim must:

- Be opt-in, and apply only to commands typed at the prompt, never to scripts.
- Pass straight through to the real tool when its output is piped or it sees a flag it doesn't know.
- Keep the tool's exit code, and show what really ran.

Shims should stay few. The text they print is recreated, so it may differ from the original, which strains the rule that [the raw text is always one key away](experience.md#principles). They also need a machine-readable mode to call. On macOS 27, `df`, `du`, `w`, `wc` and a few others have one through [libxo](prior-art.md#libxo), but `ls` and `ps` don't. libxo's HTML output keeps the original text as well as the data, so for those tools a shim may not need to recreate the text. A shim that reimplements `ls` would repeat [TermKit's trap](prior-art.md#termkit).

### Proposal: conventions to reuse

We found no complete standard to adopt, but these parts are worth using.

| Convention | What we'd do |
|---|---|
| Kitty keyboard protocol, OSC 8 links | Support them in VT guests |
| OSC 133 prompt marks | Use them for remote shells. Local shells keep Marrow's private marks, whose secret key stops programs forging them |
| [Jupyter's MIME bundles](https://jupyter-client.readthedocs.io/en/latest/messaging.html) | Copy several typed versions of one result, with an ID for live updates, but not the transport |
| [Nushell's plugin protocol](https://www.nushell.sh/contributor-book/plugin_protocol_reference.html) | Copy the opening `Hello`, acknowledged streams and typed values, but not its version rule |
| [Table Schema](https://specs.frictionlessdata.io/table-schema/) | Use it for tables, with the MIME type pandas already publishes |
| Arcan's text interface library | Copy the separate event channel, but not the API |
| [OSC 3008](https://uapi-group.org/specifications/specs/) | Watch it. It marks context changes, such as entering a container or gaining privileges |
| Warp, Wave and DomTerm sequences | Don't adopt them. They are tied to one product or to HTML |

We have now studied Jupyter and Nushell. What remains is to try the format on real output, starting with `git status`.

## Speed

Ghostty on the same machine is the baseline, because absolute numbers depend on hardware. The [speed tests](speed.md) compare them.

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

1. What does [flesh](flesh-shell.md) need on Windows, which has no process groups or terminals like these?
2. Marrow owns line editing. Can it have good completions without asking fish?
3. How do interactive prompts, such as `sudo` or `[y/N]`, fit in a list of commands?
4. What happens when `tmux` runs inside Marrow, with its own windows and history?
5. Do sessions survive Marrow closing? If so, a background process must own them, and that affects the design early.
6. How much output do we save, and for how long? Should it be encrypted, and can we reliably spot secrets?
7. How do we show hundreds of an agent's commands without burying yours? See [agents](agents.md).
8. Do we use `pkg/ui` as it is, or draw the command list ourselves?
