# flesh

flesh is the **F**ish-**L**ike **E**mbedded **SH**ell. *Embedded* means that Marrow's engine runs it and keeps the state between lines.

**Status:** Marrow's only shell, [since 31 December 2026](roadmap.md#decisions). It is still young, and on trial in daily use. Until then it was called `flesh-shell`, and `flesh` was [an earlier version](own-prompt.md) that ran lines in fish.

Marrow draws the prompt, flesh runs the line, and Marrow keeps the state between lines. The language is modelled on fish's, so there is little new to learn.

## What it starts with

- **Your aliases and exported variables** are read from your usual shell when a window opens. An alias that isn't valid here is left out. Functions from zsh and bash aren't brought over.
- **Your own fish functions**, in `~/.config/fish/functions`, are read when you first use one. `config.fish` isn't read.
- **Settings of its own** go in `~/.config/marrow/config.flesh`, which also runs when a window opens.

If your shell takes more than 8 seconds or fails, or if `config.flesh` prints anything, a card at the top of the list says so. It isn't saved.

`marrow flesh FILE` runs a script, and `marrow flesh -c 'LINE'` runs one line. Their state lasts only until they end.

## The idea

Other shells are one long-lived program, and their state is whatever is in its memory. Nobody else can copy it, so Marrow had to imitate it. Here **the shell state is a value that Marrow owns**: variables, functions, abbreviations, folders, umask and the last statuses.

1. A line starts in its own process and terminal, with a copy of the shell state.
2. When it ends, it sends back only what it changed.
3. If it crashes, is stopped with Ctrl-C, or calls `exit`, it changes nothing.
4. Lines can run side by side. If two change the same thing, the one that ends later wins. Only the latest line can move you to another folder.
5. A paused line (Ctrl-Z) changes nothing until it is resumed and ends.

**What it doesn't understand, it refuses.** It says why, points at the place and runs none of the line. For what bash and zsh do differently, such as `${x}`, `[[ ]]`, `$?` and `<<`, it says what to write instead.

## What it can do because it runs the line

### It knows what ran

Each saved command lists the programs that ran, how each ended, and what the line changed:

- If part of a pipe fails, its card says so: `make: exit 2` for `make | tee log`.
- `set -gx EDITOR vim; cd -` says "set EDITOR · moved to ~/x".
- A view depends on the program that ran, so an alias for `git status` gets one too.

Only names of variables are saved, not their values. An argument that came from a variable or another command is saved as `…` unless the line shows it too, because it may be a password. At most 50 programs are listed.

### Lines can see each other

| Command | What it does |
|---|---|
| `jobs` | Lists the other lines that are running, paused or have left something running. It never waits its turn |
| `wait` | Waits for the lines before this one. `wait %1` waits for one, and ends as it did |
| `fg %1`, `bg %1` | Goes on with one, with or without the keyboard. In a longer line, `fg` also waits for it |
| `out` | Prints an earlier result: see [using a result again](using-marrow.md#use-a-result-again) |

`%1` stays the same until that line has ended.

### Pipes instead of a terminal

Every command has a terminal, so programs add colour, draw progress bars and open pagers. Put `piped` in front to stop that for one command:

```
piped git log
piped make
out --errors
```

The program gets pipes, and nothing to read. What it prints still appears, and its errors are kept apart: `out --errors` prints only those, and `out --output` the rest. The two arrive separately, so lines printed at nearly the same moment can swap places. `piped` also works before a function, but not before a block.

### It follows a folder's tools

`mise` and `direnv` change your variables when you enter or leave a folder, within a line too. Marrow asks them only when a file they read has changed, so other lines aren't slower.

- **`direnv`** is asked if it is installed and there is an `.envrc`.
- **`mise`** is asked if your usual shell runs `mise activate`. If not, put `set -gx MISE_SHELL fish` in `config.flesh`. Its shims work without this.

### Tab

If fish is installed, Tab asks it. Otherwise Marrow offers programs, builtins, functions, variables, files, git's commands and branches, and words you used before with the same command. It never runs a program to find out.

## How close is it to fish?

[`fish_lines.txt`](../app/fish_lines.txt) has over 400 lines that must print the same and end with the same status as in fish 4. They cover expansion, lists, pipes, redirects, blocks, scopes, functions and the usual builtins. The tests run both and compare. Error messages are our own.

**Not here yet:**

| Missing | Instead |
|---|---|
| In a regular expression: looking ahead or behind, `\1`, `\K`, and groups such as `(?>a)`. In a replacement: `${1:-x}` | Match more and put what you want in a group, or use `perl` |
| `printf "%'d"` | |
| Universal variables (`set -U`) | `set -gx` in `config.flesh` |
| `argparse`, `set_color`, events, `bind`, `complete`, `ulimit` | |
| `&` after a block, function or builtin. An alias counts as a function | Works after a program |
| File descriptors other than 0, 1 and 2 | |

**Different on purpose:**

- A block that pipes into a program stops when the program does. In fish 4.10, `while true; echo a; end | head -2` never ends.
- `string match -ri É é` matches, and `string replace -r é '\U$0'` gives É. fish leaves the case of accented letters alone there.
- `disown` isn't needed. A program started with `&` keeps going after its line, until the window closes or you stop its line by force. Start it with `nohup` to keep it after that.

**Known weaknesses:**

- A block that pipes into another block runs to its end before the second one starts, and Ctrl-Z can't pause a block that is only running builtins.
- So `tail -f log | string match '*error*'` shows each line as it comes, but nothing if another builtin follows it, as in `… | string upper`.
- `**` doesn't look inside linked folders, and `s**t` matches only within one name.
- `mise activate` and `direnv hook` don't work in `config.flesh`, because they need events. Marrow does that part itself.
- Completion without fish doesn't know a program's options until you have used them.

## Speed

`/usr/bin/true` takes about 10 ms from Return to its recorded end, on one Mac with almost empty startup files and no real window. It was 39 ms until 31 December 2026. Most of that was the disk: each line wrote several small files, and waited for every one to be stored safely, although none of them needed it. These are 50 runs each.

`test` and `printf` run inside flesh, so 300 of them in a loop take under 10 ms. When they were programs it was 640 ms. What a substitution prints goes to a file with no name, which is used again. It isn't a pipe, because a builtin that fills one would wait for ever, and a program left running with `&` would hold it open. 20,000 of `(math …)` take 0.17 s, and 0.38 s in fish 4.10.

Checking a folder for `mise` and `direnv` files takes about 0.2 ms.

## How it is built

| Part | What it does |
|---|---|
| [`syntax.blood`](../app/lang/syntax.blood) | Reads a line into statements, or says what is wrong |
| [`session.blood`](../app/lang/session.blood) | The shell state, and working out what changed |
| [`regular.blood`](../app/lang/regular.blood) | Regular expressions: rewrites them for Blood's `regex`, or says what isn't here |
| [`shell.blood`](../app/engine/shell.blood) | Expands words, and runs pipes, blocks and functions |
| [`builtins.blood`](../app/engine/builtins.blood) | `set`, `math`, `read`, `cd` and the rest |
| [`strings.blood`](../app/engine/strings.blood), [`printf.blood`](../app/engine/printf.blood), [`checks.blood`](../app/engine/checks.blood) | `string`, `printf`, and `test` with `[` |
| [`folder.blood`](../app/engine/folder.blood) | `mise` and `direnv` |
| [`actions.blood`](../app/engine/actions.blood) | Marrow's side: `jobs`, `wait`, `fg` and `out` |
| [`shell.c`](../app/engine/shell.c) | Starting programs, and job control |

The first three are in a package that can't touch files or start programs.

A window keeps running after you update Marrow, but the processes it starts are then the new version's. Each says which version of the exchange it uses before it is given anything. If that differs, nothing runs, and the window says to open a new one. Raise `FORMAT` in [`marks.blood`](../app/core/marks.blood) whenever the exchange changes.

## Credit, and what we didn't take

The language, the names of the commands and how they behave follow [fish](https://github.com/fish-shell/fish-shell), by Axel Liljencrantz and the fish-shell contributors. Its design is the reason this is pleasant to use.

**No fish code is in Marrow.** fish is under the GPL, version 2, and Marrow is under the MIT licence. So this was written from fish's public documentation, and by running fish and comparing results. Please keep it that way: don't read fish's source to work on this, and don't copy its messages or documentation.

## How to decide

The danger is slowly rebuilding all of fish. A new feature should be something people type at a prompt. Scripts can run in the shell they were written for.

- **Go on if** a fortnight of ordinary use needs few of the missing parts.
- **Stop if** lines often have to be run in another shell, or the language keeps growing. The older modes are in git's history.

[`history-check.py`](../tools/history-check.py) counts the syntax that your own history uses, and prints no commands. In the one history checked so far, nearly every line was a plain command.

## Not checked

- Linux, and a real window. The tests drive the app without one.
- The real `direnv`. The tests use a stand-in. `mise` was tried for real on one Mac.
- Real work, and more than one person's aliases.
- Very large output held between two blocks. It goes to a temporary file.
