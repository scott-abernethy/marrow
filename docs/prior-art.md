# Prior art

What each project tried and what Marrow takes from it. Checked on 30 December 2026. "Our reading" marks a conclusion of ours rather than a claim by the project.

| Project | Relationship to VT | Marrow takes |
|---|---|---|
| [Arcan](#arcan) | Replaces it, keeps an emulator for old programs | VT as a guest, a separate event channel |
| [TermKit](#termkit) | Replaces it | Separate data from its view |
| [Warp](#warp) | Keeps it, but splits it by command | Commands as the unit, a low cost of entry |
| [Kitty and Ghostty](#kitty-and-ghostty) | Extend it | The bar for speed, and opt-in features |
| [DomTerm](#domterm) | Extends it with HTML | Rich output, but not HTML |
| [Wave](#wave) | Extends it with JSON | Typed messages |
| [Docker](#docker) | Not related | The container analogy, and its limits |

## Arcan

The closest match to Marrow's goal, and the most complete attempt.

- **The argument:** terminals mix data and control in one stream, can't tell typing from pasting, have no way to synchronise drawing, and make every job share one set of inputs and outputs. ([2017](https://arcan-fe.com/2017/07/12/the-dawn-of-a-new-command-line-interface/), [2022](https://arcan-fe.com/2022/04/02/the-day-of-a-new-command-line-interface-shell/))
- **The replacement:** programs use a text interface library that talks to the display server directly. Events travel separately, so [stdin and stdout are left alone](https://arcan-fe.com/2025/01/27/sunsetting-cursed-terminal-emulation/).
- **Old programs:** in the [Cat9](https://github.com/letoram/cat9) shell, commands run without a terminal by default. The user adds a prefix to get one: `!vim` opens a terminal window, and `p!` runs a job in an embedded one.
- **Cost of entry:** Cat9's own README says setup is "not for the faint of heart".

**Our reading:** the architecture is right, and we should copy it. Two choices limit its reach. It asks people to adopt a whole display system, and it makes the user say which programs need a terminal. Marrow should reverse the default: every program gets a terminal unless it asks for something better.

## TermKit

A 2011 graphical terminal by Steven Wittens, described in [On TermKit](https://acko.net/blog/on-termkit/).

- **Two kinds of pipe:** data pipes carry content with a type label, and view pipes carry what the user sees. `cat` on an image could show the image while still passing on the raw bytes.
- **Its own tools:** it shipped its own `ls`, `cat` and `grep`. Others could be wrapped over time.
- **Not covered:** the post doesn't say how full-screen programs such as `vim` would run.
- **Outcome:** the author called it a rough alpha. The [repository](https://github.com/unconed/TermKit) was last updated in December 2011. We found no explanation from the author of why it stopped.

**Our reading:** separating data from view was right. Rebuilding the basic tools was a trap, because the list never ends. Adapters over existing tools get much of the benefit for far less work.

## Warp

The best evidence that people will accept a new model.

- **Blocks:** shell hooks report when a command starts and ends, using an escape sequence that carries JSON. Each command and each output [gets its own grid](https://www.warp.dev/blog/how-warp-works).
- **The list:** the main view is a [list of typed blocks](https://www.warp.dev/blog/block-model-behind-warps-agentic-development-environment), not one grid. Finished output moves to compact storage.
- **Full-screen programs:** they use a separate screen outside the list.
- **Remote shells:** they need [extra setup](https://docs.warp.dev/terminal/warpify/subshells.md), and only bash, zsh and fish are supported.

**Our reading:** Warp changed the model without asking users to change tools, and that is why it spread. But its blocks are cut from one shell stream, so it depends on hooks working. Marrow wants to go further, with a separate guest per command and a native channel.

Warp's [client code](https://github.com/warpdotdev/warp) is public. The files to study are `blocks.rs`, `dcs_hooks.rs` and `flat_storage`. **Most of it is under AGPL v3**, so learn from the design and don't copy or translate the code unless Marrow accepts that licence.

## Kitty and Ghostty

- Kitty's [keyboard protocol](https://sw.kovidgoyal.net/kitty/keyboard-protocol/) is backward compatible and opt-in. Ghostty, WezTerm, Alacritty and others support it.
- Ghostty's terminal engine is available [as a library](https://github.com/ghostty-org/ghostty), `libghostty-vt`, usable from C. It has had [1.x releases](https://github.com/ghostty-org/ghostty/tags) since November 2026, though the README still says the API is changing.

**Our reading:** extensions spread when a program can ask for a feature and carry on without it. Marrow's protocol needs that property too. `libghostty-vt` is our fallback if Blood's emulator isn't good enough.

## DomTerm

Programs can send [HTML inside an escape sequence](https://github.com/PerBothner/DomTerm/blob/master/doc/DomTerm.texi), and the terminal displays it.

**Our reading:** rich output inside a normal terminal works. But HTML brings a browser engine, its security problems and its weight, and it says how things look rather than what they are. Marrow should send meaning instead.

## Wave

- Wave proposed [JSON escape sequences](https://github.com/wavetermdev/jte) for new features. Its author says replacing the existing ANSI sequences is neither possible nor desirable.
- Its [shell integration](https://github.com/wavetermdev/waveterm/blob/main/aiprompts/wave-osc-16162.md) uses JSON in a private sequence, and is turned off inside `tmux` and `screen`.

**Our reading:** the author is right about old programs and right that new messages should be typed. Marrow differs on one point: new messages don't have to travel inside the old stream.

## Docker

The analogy is useful: wrap something old and messy in a standard boundary, and the outside only deals with the boundary.

It also misleads in two ways. Docker containers are separate, but shell commands share state on purpose, which is why `cd` works. And people expect containers to isolate for security, which Marrow's guests don't do.

## Still to study

- Arcan's `arcan_tui.h`, for the exact set of events and operations.
- Arcan's network protocol, A12, for remote use.
- Nushell and PowerShell, which pass structured data between commands.
- Jupyter, which has the most widely used model of inputs with stored, rich outputs.
