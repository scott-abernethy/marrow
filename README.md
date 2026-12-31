# marrow

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/logo-dark.svg">
  <img src="brand/logo-light.svg" alt="Marrow: a slice of bone, its thick shell packed with small round cells, on a slate blue tile" width="420">
</picture>

Marrow is a terminal built around commands and their results, not one long stream of text. Each command gets its own card, with its output, how long it took and whether it worked. You can search it, reuse it or run it again later.

Your usual programs still work, including full-screen ones such as `vim`, `htop` and `ssh`.

**Status:** an early, experimental version for macOS, with newer and less tested support for Linux. Keep your usual terminal installed.

## What you can do

- **Use a result again.** `out | grep error` searches what the last command printed, without running it again.
- **Find it tomorrow.** Search past commands by what they printed, with the folder, time and exit code of each.
- **Output never mixes.** A background job prints to its own result, not over your prompt.
- **Keep typing.** A slow command carries on in its own card while you run something else, or line up what comes next.
- **Run it again, or watch it,** in the same card, with what changed marked.
- **A line that fails can't break your session.** [flesh](docs/flesh-shell.md) runs each one with a copy of your variables, functions and folder, and hands back only what changed.
- **See what a line did.** `make | tee log` says that `make` failed, and `cd` or `set` says what it changed.

## Before you try it

- **Marrow saves your commands and their output** on your computer, unencrypted, for up to 30 days. Output can contain passwords and keys. Start a command with a space to leave it out, or [turn saving off](docs/install.md#keep-things-private).
- **It has its own shell**, called [flesh](docs/flesh-shell.md), with a language like [fish](https://fishshell.com)'s. It picks up the aliases and exported variables from your usual shell, but not your zsh or bash functions, plugins or prompt. If you type something from bash that works differently, it says what to write instead. Your existing scripts run as before.
- **Some things are missing**, such as tabs and clickable links. See [what is missing](docs/using-marrow.md#what-is-missing).

## Install

There is no download yet, so you build Marrow from source. On a Mac, you need Apple Silicon, macOS 15 or later, Apple's command line tools (`xcode-select --install`) and [mise](https://mise.jdx.dev/getting-started.html) (`brew install mise`). For Linux, see [the setup guide](docs/install.md#before-you-start).

```bash
git clone https://github.com/scott-abernethy/marrow.git
cd marrow
mise trust
mise install
mise run install
```

`mise install` downloads [Blood](https://blood-lang.org), the language Marrow is written in. The first build is slower than later ones.

Then open Marrow from Spotlight, or from your app launcher on Linux. To try it without installing it, use `mise run start` as the last step instead.

The [setup guide](docs/install.md) also covers updating, fixing problems and removing it.

## First steps

Type a command and press Return, as in any terminal. Then try these:

| Mac | Linux | What it does |
|---|---|---|
| Cmd-K | Ctrl-Shift-K | List everything you can do, with the key for each |
| Cmd-Up, Cmd-Down | Ctrl-Up, Ctrl-Down | Select a command. If it is running, what you type goes to it |
| Esc | Esc | Go back to the prompt |
| Cmd-F | Ctrl-Shift-F | Search past commands and their output |
| Cmd-P | Ctrl-Shift-P | Pipe the selected result into a new command |
| Cmd-R | Ctrl-Shift-R | Put the selected command back on the prompt |

## Themes

![The 16 built-in themes, each with its name](docs/themes.png)

To choose one, put its name in `~/.config/marrow/config.toml`, then open a new window:

```toml
theme = "tokyo-night"
```

Without that you get `catppuccin-mocha`, which you can also call `dark`. `light` is `catppuccin-latte`.

For any other theme, put a file in `~/.config/marrow/themes` and use its file name. Marrow reads the format Ghostty uses, so [hundreds of published themes](https://github.com/mbadolato/iTerm2-Color-Schemes/tree/master/ghostty) should work as they are. See [themes](docs/themes.md) for how to write your own, and for credits and licences.

## Learn more

- [Using Marrow](docs/using-marrow.md): every key, running several commands at once, search and settings
- [flesh](docs/flesh-shell.md): what you can type, and how it differs from fish
- [Themes](docs/themes.md): use another theme, or write your own
- [Goals](docs/goals.md): why Marrow exists, and where it is going
- [Contributing](CONTRIBUTING.md): build it, test it, and read the design documents

## Licence

[MIT](LICENSE). The patches in [`patches/blood`](patches/blood) include parts of Blood, which is also under the MIT licence.

## Thanks

The authors of the [built-in themes](docs/themes.md#credits-and-licences).

[fish](https://github.com/fish-shell/fish-shell), by Axel Liljencrantz and the fish-shell contributors. The language of [flesh](docs/flesh-shell.md) is modelled on fish's, and Marrow asks fish itself for completions if it is installed. Marrow contains no code from fish, which is under the GPL, version 2. The fish project has no part in Marrow and hasn't endorsed it.
