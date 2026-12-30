# Set up Marrow

Marrow is an early test version, so keep your usual terminal installed. There is no download yet: you build it from source.

## Before you start

On a Mac, you need:

- a Mac with Apple Silicon, running macOS 15 or later (we have only tested macOS 27)
- zsh, the default shell on macOS
- Apple's command line tools: `xcode-select --install`
- [mise](https://mise.jdx.dev/getting-started.html): `brew install mise`

On Arch Linux, you need:

- an x86-64 PC with a Vulkan driver, running Wayland or X11
- zsh, clang and mise: `sudo pacman -S --needed zsh clang mise`
- the libraries that draw the window: `sudo pacman -S --needed wayland libxcb libxkbcommon freetype2 harfbuzz fontconfig`
- `wgpu-native` version 29, from the AUR: `paru -S wgpu-native`. It has to be in `/usr` or `/usr/local`, because Blood ignores a copy installed by mise.

Linux support is new and has had little use. Other distributions may work, but we haven't tried them.

**On a work computer:** Marrow saves your commands and their output to disk, unencrypted, for up to 30 days. Output can contain passwords, keys or customer data. Check that your employer allows this, and see [Keep things private](#keep-things-private).

## Install

```bash
git clone https://github.com/scott-abernethy/marrow.git
cd marrow
mise trust
mise install
mise run start
```

`mise install` downloads Blood, the language Marrow is written in, and `tmux`, which only our experiments use. The first build is slower than later ones.

## Open it later

Run `mise run start` in the `marrow` folder. To open it from any folder, link it once into a folder on your `PATH`, such as Homebrew's:

```bash
ln -s "$PWD/app/build/marrow" "$(brew --prefix)/bin/marrow"
```

On Linux, use a folder such as `~/.local/bin` instead of `$(brew --prefix)/bin`.

Then run `marrow`. Keep the terminal you started it from open, because there is no Dock app or menu entry yet.

The [step 2 page](step-2.md#use-it) lists the keyboard shortcuts, and how to show [Claude Code's commands](step-2.md#show-claude-codes-commands).

## Keep things private

- Start a command with a space to leave it out of Marrow's history.
- Press Cmd-Shift-S (Ctrl-Shift-S on Linux) to pause saving, and again to resume. The top right of the window shows whether saving is on.
- To start every window with saving off, put `save_output = false` in `~/.config/marrow/config.toml`. See [settings](step-2.md#settings).
- Select a command and press Cmd-Delete (Ctrl-Shift-Backspace on Linux) to delete it and its output.
- To delete everything saved, quit Marrow and delete `~/.local/share/marrow`.

Your shell still keeps its own history as usual.

## Update

```bash
git pull
mise install
mise run start
```

Earlier versions saved commands in `~/Library/Application Support/Marrow`. Marrow no longer reads that folder or clears old output from it. To keep your history, quit Marrow and run this before you open the new version:

```bash
mkdir -p ~/.local/share
mv ~/Library/Application\ Support/Marrow ~/.local/share/marrow
```

If you don't want it, delete the old folder.

## If something goes wrong

- Run `mise run test`. It needs Python 3.
- Go back to your usual terminal. Marrow doesn't change your shell's files.
- Note what you ran and what happened. Remove anything private before you share it, because this repository is public.

## Remove it

Delete the `marrow` folder, the link if you made one, any Claude Code hooks you added, `~/.config/marrow` if you made it, and `~/.local/share/marrow`. Blood also keeps a cache in `~/.cache/blood`.
