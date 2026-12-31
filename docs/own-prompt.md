# A simpler design: Marrow's own prompt

> **Built, then replaced.** Marrow's own prompt is now the only one, and lines run in [Marrow's own shell](flesh-shell.md), not in fish. That shell is now what `flesh` means. The fish version described here was removed on 31 December 2026, and was last present in `4feffc0`. Starship is no longer used either: the prompt is always Marrow's `❯`, with the folder and git branch under it. This page is kept as a record. Its table of keys is still right.

**Status:** proposed on 30 December 2026, and a first version built the same day. It is called **`flesh`**, it is off by default, and it runs lines in **fish**. Nobody has used it for real work yet. The rest of this page is the proposal, which covers zsh and bash too.

## Try it

It needs fish 4, but fish doesn't have to be your usual shell. From this repository:

```sh
mise run build
MARROW_PROMPT=flesh app/build/marrow
```

This doesn't change your installed Marrow, but the two share saved commands. To use it in every window, see [settings](using-marrow.md#settings).

There is also a prototype that runs lines [in a shell of Marrow's own](flesh-shell.md), without fish.

**Lines are fish, not zsh.** They use fish's syntax and your fish startup files, so aliases and functions from `.zshrc` aren't there.

| Key | What it does |
|---|---|
| Return, Shift-Return | Run the line, or add another line to it |
| Up, Down | Go through earlier lines that start with what you typed |
| Right, or End | Take the grey suggestion. With Option (Ctrl on Linux), one word of it |
| Tab, Shift-Tab, arrows | Complete, and move through the choices. Return takes one, Esc closes them |
| Click, drag, Shift-arrows | Place the cursor, or select |
| Cmd-Z, Cmd-Shift-Z, Cmd-A, Cmd-X | Undo, redo, select all, cut. On Linux, add Ctrl-Shift, and redo is Ctrl-Shift-Y |
| Ctrl-A, E, B, F, U, K, W, H, D, P, N, C | As in most shells |
| Ctrl-R | Marrow's search |

## How the first version works

- **The editor** is in [`line.blood`](../app/core/line.blood), and knows nothing about shells or terminals. The prompt is in [`flesh.blood`](../app/marrow/flesh.blood), and running its lines in [`lines.blood`](../app/engine/lines.blood).
- **Three fish shells wait**, with your startup files read. Each runs one line, then leaves. `flesh.fish` is all the shell code: about 50 lines, against about 490 for zsh.
- **Marrow compares the exported variables** before and after a line, and gives the changes to the next one.
- **Completion** asks fish, with `complete -C`. Typing never waits for it.
- **Suggestions and history** come from Marrow's saved commands, best from this folder first.
- **Starship** is run directly if it is installed. Otherwise the prompt is a plain `❯`.
- **If your startup files change,** the waiting shells are replaced.

**Why fish first?** It answers completion questions without tricks, and what it suggests is what will run. The zsh and bash script also worked in a test, apart from Ctrl-C in bash 3.2, so either could be added.

**Not done yet:** colouring the line, vi mode, and suggestions while you type from anything but history.

**The proposal:** Marrow draws the prompt and edits the line itself. Your shell only runs lines, one shell for each. Between lines, Marrow keeps the folder and the exported variables, and nothing else.

This would meet the goal of [simple rules, not tricks](goals.md#goals), which [today's design](session.md) doesn't. The price is zsh's line editor: its plugins, completion and key bindings.

## The rules

1. **Marrow owns the prompt.** No shell is involved until you press Return.
2. **Each line runs in a fresh copy of your shell**, with your own startup files loaded.
3. **The folder and exported variables carry over to the next line.** Everything else belongs in your startup files.
4. **A line that doesn't finish changes nothing.** This covers Ctrl-C, `exit` and crashes.
5. **Return runs the line. Shift-Return adds another line to it.** Marrow never has to work out whether a command is complete.

To get a whole ordinary shell, type `zsh`. It runs in a card like any other program, with all your plugins, but what you do inside it is one card.

## Why today's design is complicated

It borrows zsh's editor, so it needs a live zsh that must never run anything, and must always agree with the shells that do.

| Today | With Marrow's prompt |
|---|---|
| A `DEBUG` trap stops the prompt shell from running the line | Not needed. There is no prompt shell |
| Hooks and key bindings are wrapped, to know when the prompt is ready | Not needed |
| About 1,800 functions and 200 variables are compared before and after a line | Marrow reads the exported variables when the line ends |
| Keys are held back while the prompt shell is busy | Not needed. The prompt is always ready |
| Changes are passed back to the prompt shell while you type | Not needed |
| About 490 lines of zsh, and more for each other shell | About one line for each shell |

## What we checked

A throwaway script followed rules 2, 3 and 4. It used Apple's zsh 5.9 and bash 3.2, and Homebrew's bash 5.3 and fish 4.10, with this Mac's real startup files. Only zsh has a heavy setup here.

| Check | Result |
|---|---|
| `cd`, `cd -` and exported variables carry over | Yes, in all four |
| Aliases and functions from startup files work, such as `z marrow` | Yes, in zsh |
| `mise` picks the project's tools after `cd` | Yes, in zsh and fish. bash isn't set up for it here |
| Ctrl-Z, and then carrying on | Yes, in all four |
| Exit codes, and errors in the shell's own words | Yes, in all four |
| A Python virtual environment stays active on the next line | Yes, in zsh and bash. `deactivate` is lost, because it is a function |
| Plain variables and functions typed at the prompt | Lost, as rule 3 says |
| Ctrl-C during `sleep 5; echo no` | Stops the whole line, except in bash 3.2, which goes on to `echo no` |

**Speed**, from handing over the line to having its results, with nothing tuned:

| | zsh, heavy setup | bash | fish |
|---|---|---|---|
| `true` | 37 to 50 ms | 15 ms | 50 ms |
| `cd` | 54 to 74 ms | 15 ms | 68 ms |

**`cd` itself would not be faster.** Today it takes about 55 ms to reach the same point. The difference is the prompt: today you wait about 100 ms after `cd` before you can edit the next line, and with Marrow's own prompt you wouldn't wait at all.

**Starting shells early matters.** This zsh setup takes about 330 ms to start. Because waiting shells are all alike, Marrow can keep several ready, at about 6 MB each. With one ready, eight lines entered at once took 2.6 seconds. With five, they took 0.6.

## What you would lose

| Lost | How much it matters | What Marrow could do |
|---|---|---|
| **zsh's completion** | The most. People notice within a minute | See below |
| Suggestions and highlighting plugins | High, but both can be replaced | Suggest from Marrow's own history, which also knows the folder and whether the line worked. Colour the line itself |
| Your key bindings, and vi mode | High for people who use them | Provide the usual Emacs keys first, and vi mode later |
| Editor plugins, such as `fzf` on Ctrl-R | Medium | Marrow already has search. Others are gone |
| Your zsh prompt | Low with Starship, which Marrow can run directly. It took 11 ms | Draw a simple prompt for everyone else. Themes made only for zsh, such as Powerlevel10k, are gone |
| Variables, functions and aliases typed at the prompt | Low to medium | Put them in your startup files, or `export` the variable |
| `setopt`, `pushd` and `source` for functions | Low | The same |
| Tools that only act before each prompt | Unknown. `z` learns folders this way, and `direnv` uses it too | Check each. We could support well-known ones directly |

Your startup files would also run for every line. That uses more power, and files that print something or start programs would do it every time.

### Completion

This decides whether the design is good enough, so it needs its own test. The choices:

- **Marrow's own:** files, folders, commands, `git` branches and earlier lines. Simple, and covers much of daily use, but doesn't know most programs' options.
- **Ask fish.** `fish -c 'complete -C "git ch"'` is documented, prints plain text and includes descriptions. It answered in 9 to 128 ms here, including starting fish. It needs fish installed, but not used as your shell.
- **Ask zsh.** We know of no documented way to do this. It would mean driving a hidden editor, which is the kind of trick we want to stop using.

**Suggestion:** Marrow's own for everyone, plus fish's if it is installed.

## What you would gain

- **The prompt never waits**, and a broken plugin can't stop you typing.
- **Editing like a normal text field:** click to place the cursor, select, undo, and write several lines. Blood already has a text field with selection, undo and input methods.
- **bash and fish for little extra work.** Today only zsh works in the app.
- **Changes to aliases and functions in your startup files reach new lines** without opening a new window.
- **One language for how Marrow behaves.** Most of today's hardest bugs were in the zsh code, not in Blood.

## Other choices

| | Rules | Keeps your zsh prompt and plugins | Verdict |
|---|---|---|---|
| Today's design | Many | Yes | Works and is well tested, but each fix makes it harder to follow |
| Half way: keep the zsh prompt, and carry over only the folder and exported variables | Fewer | Yes | Removes the state comparison and most of the `cd` delay. Keeps the trap, the wrapped hooks and the held keys |
| **Marrow's own prompt** | Five | No | **Recommended**, if completion is good enough |

## How this relates to a full Marrow shell

A shell does two jobs: the part you type into, and the part that understands and runs the line. This design moves the first to Marrow and leaves the second to your shell.

| | Prompt, editing, completion, history | Remembers things between lines | Understands and runs the line |
|---|---|---|---|
| Today | Your zsh | Your zsh and Marrow, kept in step | Your zsh |
| **This design** | Marrow | Marrow | Your zsh, bash or fish |
| A full Marrow shell | Marrow | Marrow | Marrow |

**It can be a stopping point or a step.** A full shell would keep everything built here and change only the last column. That column is the most work and gains the least, because existing shells already do it well and commands copied from the web expect them. We would go further only for something they can't do, such as passing tables between commands.

**Update, 30 December 2026:** using `flesh` showed a reason sooner than expected. `set FOO bar` on one line is gone by the next, because no shell will hand over its whole session. So there is now [a prototype of the last row](flesh-shell.md).

## How to decide

Build the smallest version that can be used for real work, beside today's design and chosen by a setting:

1. **Built.** The five rules, with a text field, history, a simple prompt and Starship.
2. **Built**, with fish's only.
3. Use it for two weeks. This can be the same two weeks that [step 2](step-2.md) needs.

**Then delete one of them.** Keeping both would be less simple than either.

- **Choose Marrow's prompt if** we stop missing zsh's.
- **Keep today's design if** we keep switching back for completion or a plugin.

## Not checked

- Linux, and startup files that are slow or print things.
- `direnv`, `conda`, `nvm` and `ssh-agent`.
- What it feels like to use.
- Input methods, such as for Japanese. The code is there, but no test covers it.
