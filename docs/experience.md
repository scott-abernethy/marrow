# Experience

The goal is for people to say "why didn't someone think of this before?" That reaction comes from fixing an annoyance people had stopped noticing. So we start from the annoyances.

**These are candidates, not commitments.** We should prototype several, keep the two or three that change how people work, and drop the rest.

## Candidates

| Today | In Marrow | Needs |
|---|---|---|
| You forgot to pipe a slow command, so you run it again. | Pipe the result you already have into the next command. | Boundaries, stored output |
| A long build scrolls away the thing you were reading. | Each command has its own space. Running ones stay visible, and finished ones fold up. | Boundaries |
| You select columns by hand to copy one value. | Tables are tables: sort them, filter them, copy a cell. | An adapter |
| You leave `vim` to check something, or open another tab. | A full-screen program is one item among others, and can sit beside them. | A guest per command |
| A background job prints over your prompt. | Its output goes to its own item. | A guest per command |
| `cat` on a binary file wrecks the screen. | Only that command's view is affected, and it can be reset. | A guest per command |
| "It worked an hour ago." What changed? | Compare two runs of the same command. | Stored output |
| You ran something yesterday and need the result. Shell history kept the command, not the output. | Search past commands and open the result as it was, with its folder, time and exit code. | Output saved to disk |
| Your agent (Claude Code or similar) just tried to run something. What happened? | See each command the agent ran as a normal item: what it ran, where, the full output, and whether it failed. | The agent reports its commands |
| Over `ssh`, typing lags. | Editing is local, and the finished command is sent. | Remote hooks |

**Our bet is that output is a value you can keep.** Use it in the next command, find it again tomorrow, compare it with the last run. It needs no cooperation from any program, it is easy to explain, and it follows directly from treating commands as objects. Arcan's Cat9 already caches and reuses job results, so the idea is proven, but few people have seen it.

## Seeing what an agent did

Agents run many commands, and people see a shortened summary or nothing. Marrow already treats commands as objects, so an agent's commands can be objects too, marked with who ran them.

**The catch:** an agent usually starts commands itself and captures the output. They never reach the terminal, so Marrow sees only the agent's own interface. The agent has to tell us, in one of these ways:

1. **Hooks.** Claude Code can run a [hook](https://code.claude.com/docs/en/hooks) before each tool call and after it succeeds or fails, which could report the command and its result to Marrow. This needs no change to the agent, so we try it first.
2. **A wrapper.** The agent runs commands through a small Marrow program.
3. **The native protocol.** The agent reports directly. Agents could be the protocol's first real users.

An agent could also run its commands through Marrow, and gain a lasting session and output it can search. See [agents](agents.md).

Useful questions to answer: what is it running now, what failed, what changed files, and can I rerun this myself? Marrow shows only what is reported to it, so this is a convenience and **not** an audit log.

## Principles

- **Familiar in the first minute.** Type a command, press Enter, see the output. Nothing to learn first.
- **Never lie about what ran.** If an adapter adds a flag or runs a second command, show it. Never rerun a command without being asked, because commands have side effects.
- **The raw text is always one key away.** Structured views are a layer on top and can be wrong.
- **Keyboard first.** Everything a mouse can do has a key.
- **Stored output is sensitive.** It can contain passwords and tokens. Marrow saves output to disk by default, because you rarely know in advance which result you'll want tomorrow. So it must stay on this machine, readable only by the user, with limits on size and age. Tell people about it on first run, and make it easy to pause, exclude commands, delete anything or turn it off.
- **Accessible by design.** A screen reader should hear "command failed, 14 lines", not a grid of cells.

## How we'll know

One test matters: **after two weeks, does someone still open Marrow by choice?** Start with ourselves, then five people who live in Ghostty, Kitty or Warp. Ask what they missed when they went back. If the answer is "nothing", the experience isn't there yet.
