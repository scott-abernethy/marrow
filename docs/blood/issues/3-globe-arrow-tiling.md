Posted on 1 January 2027 as [anomalyco/blood#14323](https://github.com/anomalyco/blood/issues/14323).

# [ui] macOS: Ctrl+Globe+arrow reaches the app as Ctrl+Home, End, Page Up or Page Down instead of tiling the window

**Version**

`blood 0.0.30 (#76630ce8, store vintage #0a10e4f8)`, and `bterm 0.1.0` built with it from the `v0.0.30` tag (c28f090).

**Platform**

macOS 27.0 (26A428), arm64

**Minimal reproduction**

```sh
blood build --dev bterm.main -o /tmp/bterm
/tmp/bterm --cmd "cat -v"
```

In the window, press the shortcuts that macOS lists under Window > Move & Resize.

**Expected vs actual**

- Expected: the window moves as the menu says, and the program receives nothing.
- Actual: the window doesn't move, and the program receives a different key:

| Pressed | Window | Program receives |
|---|---|---|
| Ctrl+Globe+Left | doesn't move | `^[[1;5H` (Ctrl+Home) |
| Ctrl+Globe+Right | doesn't move | `^[[1;5F` (Ctrl+End) |
| Ctrl+Globe+Up | doesn't move | `^[[5;5~` (Ctrl+Page Up) |
| Ctrl+Globe+Down | doesn't move | `^[[6;5~` (Ctrl+Page Down) |
| Ctrl+Globe+Shift+Left (Left & Right) | doesn't move | `^[[1;6H` (Ctrl+Shift+Home) |
| Ctrl+Globe+F (Fill) | fills the screen | nothing |
| Ctrl+Globe+R (Return to Previous Size) | returns to its old size | nothing |
| Window > Move & Resize > Left, with the mouse | moves to the left half | nothing |

These were real key presses in a focused window. I didn't try the other Ctrl+Globe+Shift+arrow shortcuts.

It isn't only `bterm`: I first saw it in another app that uses `pkg/ui`.

Ctrl+arrow without Globe, and Ctrl with a real Home, End, Page Up or Page Down key, still need to reach the app, because terminal programs use them.

Related: #6046 (closed) fixed Globe with letter keys, which is why Fill works.

**Kind**

- `std/` or `pkg/` bug
