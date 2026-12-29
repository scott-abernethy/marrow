Draft, not posted. Checked for duplicates on 30 December 2026: none found. The speed table predates our final runs, so update it before posting.

# [bterm] macOS: the multiplexed PTY worker sleeps after almost every 1 KiB, which costs a fifth to a third of throughput

**Version:** 0.0.26, macOS 27.0, M1 Pro. The code is the same on `dev` today.

## What happens

`bterm` prints at about 155 MB/s whatever the content. `pkg/vt` alone handles the same data at 280 to 1,600 MB/s, so parsing isn't the limit.

On macOS, a read from a PTY returns at most 1,024 bytes. `bt_mux_worker_main` stops reading at the first `Pending`, then waits in the poller. The child is usually about to write more, so the worker sleeps and wakes about once per KiB. In a 1 ms `sample` during heavy output, the worker was in `kevent64` for 544 of 975 samples and in `read` for 156.

`dm_local_worker` already avoids this: after a full read it retries up to `dm_POSIX_RETRY_READS` times. The multiplexed worker, which normal windows use, doesn't.

## Reproduce

Run a program in `bterm` that writes 30 MB of 80-column lines, then sends `ESC[6n` and waits for the reply. Time the whole thing.

A small C program with no emulator shows the same effect. Reading a PTY and calling `poll` after each empty read gives about 190 MB/s. Allowing 8 empty reads first gives 290 MB/s or more, for no more CPU time.

## Suggested change

Give `bt_mux_worker_main` the same retry rule as `dm_local_worker`, and let one pass take up to 64 reads instead of 8.

Median of 9 runs over 3 launches, in alternating order:

| | Before | After |
|---|---|---|
| Plain text | 150 MB/s | 211 MB/s |
| 256-colour text | 155 MB/s | 220 MB/s |
| Unicode text | 152 MB/s | 205 MB/s |
| Cursor movement | 152 MB/s | 224 MB/s |

Idle CPU and the time to answer `ESC[6n` didn't measurably change.
