# marrow

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/logo-dark.svg">
  <img src="brand/logo-light.svg" alt="Marrow: a slice of bone, its thick shell packed with small round cells, on a slate blue tile" width="420">
</picture>

Marrow is a fast, experimental terminal built around commands and their results, not a stream of characters. Written in Blood, for macOS first.

Programs written for older terminals still run, each inside its own contained VT emulator.

**Status:** a rough first app for macOS, with early support for Linux. [Set it up](docs/install.md). [Step 2](docs/step-2.md) covers how to use it and what is missing.

## The idea

A traditional terminal has one grid of characters, and everything writes to it. The terminal doesn't know where a command starts, what its output means, or whether it worked.

In Marrow, the basic unit is a **command**. It has an input, a state, a result and a view, and it stays usable after it finishes. Old programs see an ordinary terminal. New programs can skip VT and talk to Marrow directly.

> **VT is a guest, never the host.**
> Remove the VT emulator and Marrow should still start, take input, run native programs and show their results.

## Marrow and flesh

- **Marrow** is the terminal. Its engine owns the session: what is running, what has finished, and the variables, functions and folder that the next line starts with. Its window shows that session and gives you a prompt.
- **flesh**, the Fish-Like Embedded SHell, runs one line, using a copy of the session's variables, functions and folder, and hands back what changed.

So Marrow remembers, and flesh runs. If Marrow runs without a window, it is still Marrow. For now, each is only useful with the other.

## What that gives you

These work today:

- **Use a result again.** `out | grep error` searches what the last command printed, without running it again.
- **Find it tomorrow.** Search past commands by what they printed, with the folder, time and exit code of each.
- **Output never mixes.** A background job prints to its own result, not over your prompt.
- **Keep typing.** A slow command carries on in its own card while you run something else, or line up what comes next.
- **Run it again, or watch it,** in the same card, with what changed marked.
- **A line that fails can't break your session.** [flesh](docs/flesh-shell.md) runs each one with a copy of your variables, functions and folder, and hands back only what changed.
- **See what a line did.** `make | tee log` says that `make` failed, and `cd` or `set` says what it changed.

The same things could help coding agents, which mostly get text back and lose the rest. That needs Marrow to run without a window, which it can't do yet. See [agents](docs/agents.md).

## Can it be done?

Yes, with one limit: Marrow can replace VT as its own foundation, but it can't remove VT from the world. `vim`, `htop`, `ssh` and thousands of other programs will keep expecting it.

- **We can break** the single grid, the scrollback, line editing, and the protocol between Marrow and new programs.
- **We must keep** a very good VT emulator for everything else, from the first day.

The biggest unknown was the shell, not `vim`. Aliases, `cd`, variables and job control all live in the shell process, and that makes it hard to contain each command separately. [Marrow owns the session](docs/session.md) instead, and [flesh](docs/flesh-shell.md) runs the lines. Whether people will want the result is now the bigger question. See [feasibility](docs/feasibility.md).

## Goals

1. **Fast enough that nobody thinks about it.** Match or beat Ghostty on the same machine for input latency, throughput and startup. This is the price of entry, not the selling point.
2. **An experience worth switching for.** Marrow must do useful things that a character grid can't, with the tools people already have.
3. **Output never mixes.** Everything a command prints goes to that command's result and nowhere else, including from background jobs. So every command has its own terminal. Cutting one shared terminal into pieces is ruled out, even as a fallback.
4. **Simple rules, not tricks.** Marrow's behaviour comes from a few rules that a person can say in one sentence, such as "what you type goes to the selected command". It uses what shells and systems document, and doesn't patch a shell or rely on undocumented details. Guessing may add a convenience, but nothing may depend on a guess being right. If something needs a trick, change the design.
5. **A clean native protocol.** Structured, versioned and documented, with no VT escape codes in its data model.
6. **Old programs just work.** `vim`, `htop`, `tmux`, `ssh` and existing shell scripts need no changes and no setup. Your interactive shell is the exception: see below.
7. **Written in [Blood](https://blood-lang.org).** Use its libraries where they fit, and write our own where Marrow is different.
8. **macOS, then Linux, then Windows.** Only macOS is built at first, but no design may rule out the others.

Goal 3 is never traded away. When the others conflict, the order is: old programs work, then speed, then new experience, then protocol purity.

## Not goals

- Asking existing programs to change before Marrow is useful.
- Extending VT with another set of private escape codes as the main design.
- Being a web browser, or using one to draw the interface.
- Requiring an account or a network connection.

## The shell: flesh

We wanted Marrow to work with the bash, zsh or fish you already use, unless replacing it made Marrow much better. We tried both, and it does. So Marrow has its own shell, [flesh](docs/flesh-shell.md), with a language modelled on fish's, and it is the only one. It reads your aliases and exported variables from your usual shell. Existing scripts still run in the shell they were written for.

## Themes

![The 16 built-in themes, each with its name](docs/themes.png)

To choose one, put its name in `~/.config/marrow/config.toml`, then open a new window:

```toml
theme = "tokyo-night"
```

Without that you get `catppuccin-mocha`, which you can also call `dark`. `light` is `catppuccin-latte`.

For any other theme, put a file in `~/.config/marrow/themes` and use its file name. Marrow reads the format Ghostty uses, so [hundreds of published themes](https://github.com/mbadolato/iTerm2-Color-Schemes/tree/master/ghostty) should work as they are. See [themes](docs/themes.md) for how to write your own, and for credits and licences.

## Documents

| Document | Question it answers |
|---|---|
| [Feasibility](docs/feasibility.md) | Can the rethink work, and what could stop it? |
| [Experience](docs/experience.md) | What will make people switch? |
| [Architecture](docs/architecture.md) | What are the layers, and how do native programs and VT guests fit together? |
| [Agents](docs/agents.md) | What could Marrow give coding agents? |
| [Prior art](docs/prior-art.md) | What did Arcan, TermKit, Warp and others teach us? |
| [Roadmap](docs/roadmap.md) | What do we build first, and when do we change course? |
| [Set up Marrow](docs/install.md) | How do I run it on my computer? |
| [Step 0 results](docs/step-0.md) | Is Blood ready to build on? |
| [Blood's speed](docs/blood-speed.md) | Why was Blood slower than Ghostty, and how do we avoid it? |
| [Speed tests](docs/speed.md) | How fast is Marrow next to Ghostty and `bterm`, and how do I check? |
| [Step 1 results](docs/step-1.md) | Can each command have its own terminal? |
| [Session prototype](docs/session.md) | Can Marrow own the session and keep your shell? Replaced |
| [A simpler design](docs/own-prompt.md) | Why does Marrow draw its own prompt? The proposal, now built |
| [Themes](docs/themes.md) | How do I change the colours, or add a theme? |
| [flesh](docs/flesh-shell.md) | How does a line run, and what can you type? |
| [Step 2: the first app](docs/step-2.md) | Does treating commands as objects feel better? |

## Logo

The logo and icon are in [`brand`](brand). Python draws them, so change [`draw.py`](brand/draw.py) and run `brand/export.sh`, not the SVGs. `icon-stylized` is an alternative icon that the app does not use.

## Licence

[MIT](LICENSE). The patches in [`patches/blood`](patches/blood) include parts of Blood, which is also under the MIT licence.

## Thanks

The authors of the [built-in themes](docs/themes.md#credits-and-licences).

[fish](https://github.com/fish-shell/fish-shell), by Axel Liljencrantz and the fish-shell contributors. The language of [flesh](docs/flesh-shell.md) is modelled on fish's, and Marrow asks fish itself for completions if it is installed. Marrow contains no code from fish, which is under the GPL, version 2. The fish project has no part in Marrow and hasn't endorsed it.
