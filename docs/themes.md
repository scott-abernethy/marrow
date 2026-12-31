# Themes

Choose a theme in `~/.config/marrow/config.toml`, then open a new window:

```toml
theme = "tokyo-night"
```

| Dark | Light |
|---|---|
| `catppuccin-mocha` (or `dark`, the default), `catppuccin-macchiato`, `catppuccin-frappe` | `catppuccin-latte` (or `light`) |
| `dracula` | `alucard` |
| `tokyo-night` | `tokyo-night-day` |
| `gruvbox-dark` | `gruvbox-light` |
| `solarized-dark` | `solarized-light` |
| `one-dark` | `one-light` |
| `nord` | |
| `monokai` | |

![The built-in themes, each with its name](themes.png)

## Use another theme

Put a theme file in `~/.config/marrow/themes`, and use its file name, exactly, as the theme:

```toml
theme = "Kanagawa Wave"
```

Marrow reads the format that Ghostty uses, so themes made for Ghostty work as they are. [iTerm2-Color-Schemes](https://github.com/mbadolato/iTerm2-Color-Schemes/tree/master/ghostty) has hundreds. If you have Ghostty on a Mac, they are also in `/Applications/Ghostty.app/Contents/Resources/ghostty/themes`.

To write your own, give it a background, a foreground and all 16 palette colours. The cursor and selection are optional:

```
background = #1f1f28
foreground = #dcd7ba
cursor-color = #c8c093
selection-background = #2d4f67
palette = 0=#16161d
palette = 1=#c34043
```

and so on, up to `palette = 15=`. Marrow ignores any other settings in the file. A file with the same name as a built-in theme replaces it. If a theme is missing or has a mistake, Marrow says so in the terminal you started it from, and uses the dark one.

## What a theme changes

A theme sets the 16 colours that programs ask for by name, and the text, background, cursor and selection. It can't change exact colours that a program picks itself.

Marrow works out the colours of its own text and lines from those. Where a theme's colours are too faint to read as small text, Marrow makes its own text darker or lighter until it has a contrast of at least 4.5 to 1. What programs print keeps the theme's colours. If a theme's selection would be hard to see or to read, Marrow uses a mix of the background and the text instead.

## Credits and licences

The built-in themes are other people's work. Only the colours are used, with no code. The MIT licence has the same terms as [Marrow's own](../LICENSE).

| Theme | From | Licence |
|---|---|---|
| Catppuccin | [catppuccin/catppuccin](https://github.com/catppuccin/catppuccin) | MIT, copyright (c) 2021 Catppuccin |
| Dracula and Alucard | [the Dracula specification](https://draculatheme.com/spec) | MIT, copyright (c) 2023 Dracula Theme |
| Tokyo Night | [folke/tokyonight.nvim](https://github.com/folke/tokyonight.nvim) | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| Gruvbox | [morhetz/gruvbox](https://github.com/morhetz/gruvbox) | MIT/X11, by its README |
| Nord | [nordtheme/nord](https://github.com/nordtheme/nord) | MIT, copyright (c) 2016-present Sven Greb |
| Solarized | [altercation/solarized](https://github.com/altercation/solarized) | MIT, copyright (c) 2011 Ethan Schoonover |
| One Dark and One Light | [atom/atom](https://github.com/atom/atom) | MIT, copyright (c) 2011-2022 GitHub Inc. |
| Monokai | [VS Code's version](https://github.com/microsoft/vscode/tree/main/extensions/theme-monokai) of Wimer Hazenberg's original | MIT, copyright (c) 2015-present Microsoft Corporation |

Monokai Pro, and its light version, are a paid product whose licence doesn't allow copies, so Marrow doesn't include them.

Two differ slightly from their source. Solarized's bright black is the same as its dark background, so `solarized-dark` uses the next grey. Atom's themes name no black or white, so `one-dark` and `one-light` use their greys.

## Add a built-in theme

Add it to `app/marrow/themes.blood` and to the tables above. Then run `mise run build` and `swift tools/themes.swift`, which draws the picture again. That script needs a Mac.
