# Patches to Blood

For Blood `v0.0.26`. Both touch only the `bterm` app, so **Marrow doesn't need them**. They prove the causes described in [blood-speed](../../docs/blood-speed.md).

| Patch | Effect |
|---|---|
| `0001-bterm-retry-before-sleeping.patch` | Prints about 25–45% faster |
| `0002-bterm-one-frame-per-key.patch` | Shows a typed letter about 15 ms sooner |

Apply them to a copy of Blood's source with `git apply`. All 158 `bterm` tests pass with both. Neither patch adds a test of its own.

[`docs/blood/issues`](../../docs/blood/issues) holds drafts for Blood's issue tracker. The first line of each says whether it has been posted.

The patches, and [`latency-probe.patch`](../../spikes/bench/latency-probe.patch), include parts of Blood's source, which is under its own [MIT licence](LICENSE).
