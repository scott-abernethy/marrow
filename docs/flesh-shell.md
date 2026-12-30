# flesh's own shell

**Status:** a prototype, built on 30 December 2026. It is off by default, and on trial in daily use since 31 December 2026.

[`flesh`](own-prompt.md) runs each line in a fresh fish, so `set FOO bar` is forgotten by the next line. Here Marrow runs the lines itself. The language is modelled on fish's, so there is little new to learn.

## Try it

```sh
mise run build
MARROW_PROMPT=flesh-shell app/build/marrow
```

It doesn't need fish. If fish is installed, Tab asks it for completions. For every window, use the [`prompt` setting](step-2.md#settings).

- **Your aliases and exported variables** are read from your usual shell when a window opens. An alias that isn't valid here is left out. Functions from zsh and bash aren't brought over.
- **Your own fish functions**, in `~/.config/fish/functions`, are read when you first use one. `config.fish` isn't read.
- **Settings of its own** go in `~/.config/marrow/config.flesh`, which also runs when a window opens.

`marrow flesh FILE` runs a script, and `marrow flesh -c 'LINE'` runs one line.

## The idea

Other shells are one long-lived program, and the session is whatever is in its memory. Nobody else can copy it, so Marrow had to imitate it. Here **the session is a value that Marrow owns**: variables, functions, abbreviations, folders, umask and the last statuses.

1. A line starts in its own process and terminal, with a copy of the session.
2. When it ends, it sends back only what it changed.
3. If it crashes, is stopped with Ctrl-C, or calls `exit`, it changes nothing.
4. Lines can run side by side. If two change the same thing, the one that ends later wins. Only the latest line can move you to another folder.
5. A paused line (Ctrl-Z) changes nothing until it is resumed and ends.

**What it doesn't understand, it refuses.** It says why, points at the place and runs none of the line. For what bash and zsh do differently, such as `${x}`, `[[ ]]`, `$?` and `<<`, it says what to write instead.

## How close is it to fish?

[`fish_lines.txt`](../app/fish_lines.txt) has over 300 lines that must print the same and end with the same status as in fish 4. They cover expansion, lists, pipes, redirects, blocks, scopes, functions and the usual builtins. The tests run both and compare. Error messages are our own.

**Not here yet:**

| Missing | Instead |
|---|---|
| Regular expressions in `string match -r` and `string replace -r` | `grep`, `sed`, or a pattern with `*` |
| Universal variables (`set -U`) | `set -gx` in `config.flesh` |
| `argparse`, `set_color`, events, `bind`, `complete`, `ulimit` | |
| `&` after a block, function or builtin. An alias counts as a function | Works after a program |
| File descriptors other than 0, 1 and 2 | |

**Different on purpose:**

- A block that pipes into a program stops when the program does. In fish 4.10, `while true; echo a; end | head -2` never ends.
- `disown` isn't needed. A program started with `&` keeps going after its line, until the window closes.

**Known weaknesses:**

- A block that pipes into another block runs to its end before the second one starts, and Ctrl-Z can't pause a block that is only running builtins.
- If your usual shell takes more than 10 seconds to start, or `config.flesh` crashes, the window opens without your aliases and doesn't say so.

## Speed

From Return to the result of `/usr/bin/true`, on one Mac with almost empty startup files: about 45 ms, against about 75 ms with fish. These are 12 runs each, so take them as rough.

## How it is built

| Part | What it does |
|---|---|
| [`syntax.blood`](../app/lang/syntax.blood) | Reads a line into statements, or says what is wrong |
| [`session.blood`](../app/lang/session.blood) | The session, and working out what changed |
| [`shell.blood`](../app/marrow/shell.blood) | Expands words, and runs pipes, blocks and functions |
| [`builtins.blood`](../app/marrow/builtins.blood) | `set`, `string`, `math`, `read`, `cd` and the rest |
| [`shell.c`](../app/marrow/shell.c) | Starting programs, and job control |

The first two are in a package that can't touch files or start programs.

## Credit, and what we didn't take

The language, the names of the commands and how they behave follow [fish](https://github.com/fish-shell/fish-shell), by Axel Liljencrantz and the fish-shell contributors. Its design is the reason this is pleasant to use.

**No fish code is in Marrow.** fish is under the GPL, version 2, and Marrow is under the MIT licence. So this was written from fish's public documentation, and by running fish and comparing results. Please keep it that way: don't read fish's source to work on this, and don't copy its messages or documentation.

## How to decide

The danger is slowly rebuilding all of fish. A new feature should be something people type at a prompt. Scripts can run in the shell they were written for.

- **Go on if** a fortnight of ordinary use needs few of the missing parts.
- **Stop if** lines often have to be run in another shell, or the language keeps growing. The fish version of `flesh` stays until then.

[`history-check.py`](../tools/history-check.py) counts the syntax that your own history uses, and prints no commands. In the one history checked so far, nearly every line was a plain command.

## Not checked

- Linux, and a real window. The tests drive the app without one.
- Real work, and more than one person's aliases.
- Very large output held between two blocks. It goes to a temporary file.
