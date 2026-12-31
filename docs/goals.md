# Goals

What Marrow is trying to be, and what wins when two goals conflict. For what it does today, see the [README](../README.md).

## The idea

A traditional terminal has one grid of characters, and everything writes to it. The terminal doesn't know where a command starts, what its output means, or whether it worked.

In Marrow, the basic unit is a **command**. It has an input, a state, a result and a view, and it stays usable after it finishes. Old programs see an ordinary terminal. New programs will be able to skip VT and talk to Marrow directly.

> **VT is a guest, never the host.**
> Remove the VT emulator and Marrow should still start, take input, run native programs and show their results.

## Goals

1. **Fast enough that nobody thinks about it.** Match or beat Ghostty on the same machine for input latency, throughput and startup. This is the price of entry, not the selling point.
2. **An experience worth switching for.** Marrow must do useful things that a character grid can't, with the tools people already have.
3. **Output never mixes.** Everything a command prints goes to that command's result and nowhere else, including from background jobs. So every command has its own terminal. Cutting one shared terminal into pieces is ruled out, even as a fallback.
4. **Simple rules, not tricks.** Marrow's behaviour comes from a few rules that a person can say in one sentence, such as "what you type goes to the selected command". It uses what shells and systems document, and doesn't patch a shell or rely on undocumented details. Guessing may add a convenience, but nothing may depend on a guess being right. If something needs a trick, change the design.
5. **A clean native protocol.** Structured, versioned and documented, with no VT escape codes in its data model.
6. **Old programs just work.** `vim`, `htop`, `tmux`, `ssh` and existing shell scripts need no changes and no setup. Your interactive shell is the exception: see [why Marrow has its own](#why-marrow-has-its-own-shell).
7. **Written in [Blood](https://blood-lang.org).** Use its libraries where they fit, and write our own where Marrow is different.
8. **macOS, then Linux, then Windows.** Only macOS is built at first, but no design may rule out the others.

Goal 3 is never traded away. When the others conflict, the order is: old programs work, then speed, then new experience, then protocol purity.

## Not goals

- Asking existing programs to change before Marrow is useful.
- Extending VT with another set of private escape codes as the main design.
- Being a web browser, or using one to draw the interface.
- Requiring an account or a network connection.

## Marrow and flesh

- **Marrow** is the terminal. Its engine owns the session: what is running, what has finished, and the variables, functions and folder that the next line starts with. Its window shows that session and gives you a prompt.
- **flesh**, the Fish-Like Embedded SHell, runs one line, using a copy of the session's variables, functions and folder, and hands back what changed.

So Marrow remembers, and flesh runs. If Marrow runs without a window, it is still Marrow. For now, each is only useful with the other.

## Why Marrow has its own shell

We wanted Marrow to work with the bash, zsh or fish you already use, unless replacing it made Marrow much better. We tried both, and it does. So Marrow has its own shell, [flesh](flesh-shell.md), with a language modelled on fish's, and it is the only one. It reads your aliases and exported variables from your usual shell. Existing scripts still run in the shell they were written for.

## Can it be done?

Yes, with one limit: Marrow can replace VT as its own foundation, but it can't remove VT from the world. `vim`, `htop`, `ssh` and thousands of other programs will keep expecting it.

- **We can break** the single grid, the scrollback, line editing, and the protocol between Marrow and new programs.
- **We must keep** a very good VT emulator for everything else, from the first day.

The biggest unknown was the shell, not `vim`. Aliases, `cd`, variables and job control all live in the shell process, and that makes it hard to contain each command separately. [Marrow owns the session](session.md) instead, and [flesh](flesh-shell.md) runs the lines. Whether people will want the result is now the bigger question. See [feasibility](feasibility.md).
