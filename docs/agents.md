# Agents

**Status:** an opportunity, not a commitment. `marrow hook` records what an agent ran. Nothing else here is built.

Coding agents such as Claude Code run shell commands all day, mostly through a tool that takes a line and returns text. Marrow already keeps what that throws away: each command as a record, with its output, and a session that lasts. So Marrow without a window could be the terminal an agent uses.

This is a different idea from [seeing what an agent did](experience.md#seeing-what-an-agent-did), where the agent runs commands itself and reports them. Here the agent runs them **through** Marrow.

## What an agent would gain

- **A session that lasts.** Folders, variables and functions carry over from one command to the next. A line that crashes changes nothing.
- **Output it can come back to.** It runs the tests once, then searches that result several ways, without running them again or filling its context with all of it.
- **A history it can search.** What ran, where, how long it took, how it ended and what it printed.
- **Programs that ask something.** Each command has a real terminal, so the agent can answer a question instead of hanging.
- **The same list you see.** You can watch, search and reuse what the agent ran, and it can use a result that you point it to.

## How that compares

This is one harness, Claude Code's desktop app on 31 December 2026, seen from inside. Others differ, and we haven't checked them.

| | That harness | Marrow |
|---|---|---|
| Folder carries over | Yes | Yes |
| Variables and functions carry over | No | Yes, in [`flesh-shell`](flesh-shell.md) and zsh. `flesh` with fish keeps only exported variables |
| Use earlier output again | Partly. Very large output goes to a file | Every saved command, by ID, up to 16 MiB |
| Search past commands and their output | Not built in | Yes, but only in the window |
| Exit code, times and folder as data | Not as a record it can look up | Yes, in the saved record |
| Programs that need a terminal | Poorly | Each has its own, but nothing lets an agent type into it yet |

So the advantage is lasting state, output with an address, and a shared history. It is **not** structured output: the record is structured, but what a program prints is still text, apart from the one `git status` adapter.

## What stands in the way

1. **Agents write bash.** `flesh-shell` refuses `<<`, `[[ ]]` and `${x}`, which agents use constantly. A caller must be able to choose the shell for each command, and be told plainly which one it has.
2. **A real terminal can get in the way.** Programs add colour and progress bars, and open pagers that wait for a key. A terminal also mixes stdout with stderr. Agents need a way to run a command through pipes instead.
3. **Saved output can hold secrets.** By default an agent should see only its own session's commands, and more only if you say so.
4. **Many commands.** Hundreds of an agent's commands mustn't bury yours.
5. **Marrow must run without a window.** The engine can, but nothing lets an agent use it yet. See [the layers](architecture.md#the-layers-we-want).

## What we'd build, in order

1. **Read the history as data.** Commands that list, search and print saved results as JSON, for an agent to use from the shell it has now. This is cheap, and needs no change to the layers. It tests whether agents make use of the history, but not whether a lasting session helps.
2. **Run a line without a window.** Submit a line to a session, wait for it, and get its record back.
3. **A tool agents can call**, probably over MCP, with the same few actions: submit, wait, read, search, type and stop.

**Go on if** agents given step 1 use it unprompted, and repeat fewer commands. **Stop if** they ignore it, or if a file of saved output does the job as well.
