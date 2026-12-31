# Working on Marrow

A terminal built around commands, written in Blood. Start with [README.md](README.md): its goals and their order settle most design questions.

## Tools

We use [mise](https://mise.jdx.dev). `mise.toml` pins Blood and has every task, so run `blood` through mise, not another copy.

- `mise run build` builds into `app/build`
- `mise run test` runs every test, with no window. Some end-to-end tests: `cd app && python3 test.py saves pipes`, after a build
- `mise run lint` looks for likely mistakes and dead code. Run it before you finish a change: warnings fail it, advice doesn't
- `mise run start` builds and opens the app
- `mise run speed` opens real windows and types into them, so ask first. See [docs/speed.md](docs/speed.md)

For Blood itself, use `blood guide` and `blood check`. It changes often and breaks things between releases, so don't rely on memory.

## Layout

Marrow owns the session, and flesh runs a line. flesh gets a copy of the shell state, hands back what changed, and remembers nothing. See [the layers](docs/architecture.md#the-layers-today).

- `app/core`: commands and their results. No VT and no access to the machine: keep `caps: []`
- `app/lang`: flesh's language, also `caps: []`. It follows fish's documentation. Never read or copy fish's source, which is GPL
- `app/engine`: sessions: running commands, their terminals and the saved list. No window: never add `ui` to its `deps`. If you change what a window and its runners say to each other, raise `FORMAT` in `app/core/marks.blood`
- `app/marrow`: the window
- `spikes`: old experiments. `docs`: designs and results

## Upgrading Blood

1. Read the release notes and `UPGRADE.md` for every version in between.
2. Change the version in `mise.toml`, `app/workspace.blood`, `spikes/guests/package.blood` and `BLOOD_TAG` in `tools/speed/base.py`.
3. Run `mise install`, then `blood pkg update` in `app` and in `spikes/guests`.
4. Run the tests. They don't cover real windows or Linux, so read what changed in `pkg/ui` too.

Versions in `docs` and `patches` say what was measured. Leave them alone.
