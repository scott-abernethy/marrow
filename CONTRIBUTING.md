# Contributing to Marrow

Start with the [goals](docs/goals.md). Their order settles most design questions.

## Build and test

[Set up Marrow](docs/install.md) lists what you need. [mise](https://mise.jdx.dev) installs the right version of [Blood](https://blood-lang.org), the language Marrow is written in, and runs every task:

| Command | What it does |
|---|---|
| `mise run build` | Builds into `app/build` |
| `mise run start` | Builds and opens the app, without changing an installed one |
| `mise run test` | Runs every test, with no window. It needs Python 3 |
| `mise run lint` | Looks for likely mistakes and dead code. Run it before you finish a change |
| `mise run speed` | Times Marrow against other terminals. It opens real windows and types into them: see [speed tests](docs/speed.md) |
| `mise run install-pretend` | Installs `pretend`, which behaves like other programs, for testing terminals |

To see how Marrow treats each kind of program, run `mise run install-pretend`, and then `pretend --help`. For example, `pretend --brew` behaves like `brew upgrade`, and `pretend --part --wait 5` looks like a question but isn't one. It is a program of its own, so you can run the same thing in another terminal and compare.

[AGENTS.md](AGENTS.md) describes how the code is laid out, the rules each part keeps to, and how to upgrade Blood. It is written for coding agents, but applies to people too.

**Never read or copy fish's source.** flesh follows fish's public documentation. fish is under the GPL, and Marrow is under the MIT licence. See [what we didn't take](docs/flesh-shell.md#credit-and-what-we-didnt-take).

## Design documents

| Document | Question it answers |
|---|---|
| [Goals](docs/goals.md) | What is Marrow for, and what wins when goals conflict? |
| [Feasibility](docs/feasibility.md) | Can the rethink work, and what could stop it? |
| [Experience](docs/experience.md) | What will make people switch? |
| [Architecture](docs/architecture.md) | What are the layers, and how do native programs and VT guests fit together? |
| [Agents](docs/agents.md) | What could Marrow give coding agents? |
| [Prior art](docs/prior-art.md) | What did Arcan, TermKit, Warp and others teach us? |
| [Roadmap](docs/roadmap.md) | What do we build first, and when do we change course? |
| [Step 0 results](docs/step-0.md) | Is Blood ready to build on? |
| [Blood's speed](docs/blood-speed.md) | Why was Blood slower than Ghostty, and how do we avoid it? |
| [Speed tests](docs/speed.md) | How fast is Marrow next to Ghostty and `bterm`, and how do I check? |
| [Step 1 results](docs/step-1.md) | Can each command have its own terminal? |
| [Session prototype](docs/session.md) | Can Marrow own the session and keep your shell? Replaced |
| [A simpler design](docs/own-prompt.md) | Why does Marrow draw its own prompt? The proposal, now built |
| [flesh](docs/flesh-shell.md) | How does a line run, and what can you type? |
| [Step 2: the first app](docs/step-2.md) | Does treating commands as objects feel better? |

To add a built-in theme, see [themes](docs/themes.md#add-a-built-in-theme).

## Logo

The logo and icon are in [`brand`](brand). Python draws them, so change [`draw.py`](brand/draw.py) and run `brand/export.sh`, not the SVGs. `icon-stylized` is an alternative icon that the app does not use.
