# Shop25 A2 council review, Opus round 1

Reviewer: Opus 5.5 (claude-opus-5-5), read-only, 19 Nov 2026. Reviewed `round25/amendment_A2.md` r3 at `850e522c6`
(sha256 `1cfc10c6...`, checked) and the job scripts in `jobs/shop25/logs/` (local copies, said to be identical to the
Mac's; I could not ssh, so **nothing about the Mac's live state is verified here**). The owner's decision (the Mac runs
every unstarted chunk, Linux takes none) is not under review.

Summary: the whole-chunk move keeps Stage B valid, the launch gate and the pause answer Sol r1 B2, and the watcher
answers Sol r1 B3. One gap defeats the power rule's purpose after the first owner "yes": `PERMIT_BATTERY` never
expires. That blocks. The rest are should-fixes.

## Checked and sound
- **Validity (items 2, 3, 6).** B11-B25 move whole with new out paths (`out/B<k>_mac_<start>`), which never collide with
  the never-created Linux folders. `runner2.sh` runs the same chunk command as `runner.sh`: `diff` of the command
  lines shows only the log path spelled `$L/` instead of `$J/logs/`, which is the same folder. `manifest_failures`
  (`scripts/shop25_check.py:352`) matches a `from_mac/` out by folder name, demands exact deals per chunk and exact
  block coverage, and `read_manifest` refuses `planned` rows, so the reconciled manifest still gates validity. B26
  stays on Linux and is not moved.
- **Pause changes no game.** A full grep for `timeout|time.time|monotonic|deadline|perf_counter` over
  `rust_shop_panel.py`, `rust_scripted_shop.py`, `replacement_rule.py` and the modules they import
  (`joker_order_rule`, `lookahead_hand_rule`, `owner_habits_rule`, `public_view`, `rust_score`, `rust_shop_state`,
  `rust_view`, `fading_ban_rule`, `shop_search_rule`, `voucher_rule`, `hand_combos`) finds only `perf_counter()`
  differences stored as `seconds` / `decision_seconds` / the LH player's timing note; none is compared with a limit
  or steers a choice (`fire_rr` uses `t0`/`t1` only at `replacement_rule.py:1479` and `:1496`). The pool is
  `ProcessPoolExecutor(...).map(...)` with no timeout (`rust_shop_panel.py:682-683`). The cross-machine identity
  check also matched every stream between machines about 3-4x apart in speed. A pause inflates the recorded
  `seconds` (and so `worker_seconds_per_game`, `shop25_check.py:904`), nothing else; worth one sentence in the
  readout for a paused chunk.
- **The no / no-answer default (item 4).** Waiting for AC instead of AGENTS.md step 3's Linux fallback is sound for
  these chunks only: it rests on the owner's two quoted messages, it is narrower than the standing rule (it never
  runs on battery without a yes), and A2 says it is logged when it happens. The ask-and-5-minute-timer flow is
  reachable in both states: mid-chunk the guard suspends and writes `ON_BATTERY`; between chunks the guard still
  writes `ON_BATTERY` (with nothing or only a `sleep` to suspend) while the gate holds, so the watcher wakes the
  thread either way. The timer itself is the thread's job (a background `sleep 300` with `run_in_background`), not
  a script's; the handover row should say it is armed on each `ON_BATTERY` wake.
- **Launch gate (item 4).** `runner2.sh` reads `pmset -g batt` right before each launch, fails closed (empty or
  unreadable output is not `AC Power`), holds and rechecks every 15 s, and writes the power line (and the permission)
  into the launch line. This meets the AGENTS.md rule step 1 for every chunk, not only the first.
- **One dispatcher.** `handover.sh` waits on `pgrep -f "logs/runner\.sh"`, which does not match `runner2.sh` or
  itself. `runner2.sh` has its own stop file. Condition below on the evidence.
- **Watcher (item 5).** `watch2.sh` no longer exits when the Linux unit goes inactive (gated by `linux_ended_ack`),
  sees `ON_BATTERY`/`AC_BACK`, distinguishes a deliberate hold (runner2 alive in its hold loop) from `RUNNER_GONE`,
  and retires the 13:50 SGT cutoff wake on `A2_adopted`. The `pgrep` patterns in the ssh command do not match the
  remote shell's own command line.
- **Projection.** 220 + 780 = 1,000 deals x 44/50 min = 14 h 40 min from about 10:26 SGT, about 01:06 SGT 20 Nov
  before holds. Matches Sol r1's correction.

## Blocking

**B1. `PERMIT_BATTERY` has no scope and never expires (item 4).** Trace it: the owner says yes once; the thread
writes `logs/PERMIT_BATTERY`; from then on `power_guard.sh` computes `ok=1` on every poll whatever `pmset` says, and
`runner2.sh`'s `allowed()` returns true. Later the Mac goes back on AC, then is unplugged again: the guard sees no
transition, writes no `ON_BATTERY`, the watcher wakes nobody, and the gate launches the next chunks on battery. That
is a battery run without a yes for that occasion, the thing the rule exists to prevent and the purpose item 4 says
it keeps. No permission file exists yet, so this is cheap to fix before it can happen:
- A2 states the permission's scope: it lasts until the Mac is next seen on AC (or a time the owner names, written
  in the file).
- `power_guard.sh` retires it: when `pmset` says `AC Power` and `PERMIT_BATTERY` exists, move it into
  `logs/power_events.log` with a timestamp (or the thread does this, but then something must wake the thread on
  that AC return, and today nothing does while the permission holds).
- If the guard is changed, the change lands (and is logged) before the thread ever writes `PERMIT_BATTERY`.

## Should-fix

**S1. Guard latch (item 4).** `power_guard.sh` acts only on the transition (`susp` 0 -> 1). Any process started after
that single SIGSTOP runs on battery unpaused until the next allowed/not-allowed cycle. The window is small (an
`allowed()` true a few milliseconds before the cable is pulled, a stale or missing `runner2.pid`, a pool worker
spawned between `desc` and `kill`), but the fix is one line: while not allowed, re-send SIGSTOP to all current
descendants on every poll (SIGSTOP to a stopped process is harmless; SIGCONT on resume already re-lists).

**S2. No rule for a Mac chunk that dies (items 4, 6).** With the Linux fallback gone, A2 has no route for a Mac chunk
that ends `FAILED` or dies without `DONE` (crash, reboot, OS update). A paused Mac under `caffeinate -i` with
`SleepDisabled 1` never sleeps, so a long battery hold with no answer (overnight) can drain it flat and kill the
paused chunk. `runner2.sh` would then skip that folder, since it exists. Add, in A1's own terms: the partial output
is kept and marked not counted (`excluded`) in the manifest, and the chunk reruns whole on the Mac under a new out
path (`B<k>_mac2_<start>`), the manifest row committed and pushed before the queue gets it. Dispatch still uses no
game results.

**S3. Queue empties before adoption (around 13:40 SGT).** If B11-B25 are not yet in `queue_mac.tsv` when B10 ends,
`runner2.sh` exits "queue empty" and the watcher reports `RUNNER_GONE` (expected, not a fault). A2 should say the
runner is restarted the same way (`caffeinate -i bash logs/runner2.sh ...`, through the same gate, one instance), and
that the guard either exits when `runner2` is gone or checks that `runner2.pid` still names a `runner2.sh` process:
today it keeps reading a stale pid, and a reused pid would get an unrelated process's children stopped.

**S4. Order of records after the council passes.** Spell it out as A1 item 5 did: the A2 adoption row (with the final
sha256), the manifest (owner and out of B11-B25) committed and pushed, the atomic queue append on the Mac (write new,
then `mv`), then `logs/A2_adopted` on Linux. The watcher's cutoff wake stays armed until the last step.

**S5. Handover wording.** "This only adds the power gate to A1's own Mac chunks" understates it. Before adoption, A1
and plan section 6 route a battery event on the Mac to "stop the Mac job, move each unfinished chunk whole to Linux".
`runner2.sh` plus the guard instead pause and wait. That is conservative for the data (no partial output, nothing
moved) and matches the owner's instruction, but A2 and the handover row should say that it also changes A1's
battery behaviour for B05-B10, on the owner's word.

**S6. Minor.** `watch2.sh` can report `RUNNER_GONE` in the ~10 s between `runner.sh` exiting and `handover.sh`
starting `runner2.sh` (one false wake). The guard overwrites `ON_BATTERY`/`AC_BACK` with `>`, so a second event
before the thread acknowledges replaces the first; `power_mac.log` keeps both, so the thread should read that log
when acknowledging. Make sure the old `watch.sh` is no longer running.

## The two actions taken before adoption

- **Linux STOP after B26 (09:57 SGT).** Acceptable. It is an availability decision, logged in its own row before any
  A2 row, B26 keeps running and B25 never started. It moves no chunk and touches no data. If A2 failed, a restart of
  the Linux runner reverses it; the only cost is Linux idle time. Before adoption, confirm `runner_linux.log` shows
  no chunk after B26.
- **Mac runner handover (about 10:05 SGT).** Acceptable as a strictly more cautious dispatcher on A1's own chunks:
  same queue, same chunk command, an added fail-closed power gate and pause (S5 for the wording). One condition I
  cannot check from here: the launch row (`2026-11-18T23:30:49Z`) records "runner over queue_mac.tsv" but not the
  exact command, and `handover.sh`'s wait only works if the Mac's `runner.sh` command line contains
  `logs/runner.sh` (plan section 6's form, `... caffeinate -i bash .../logs/runner.sh ...`, would). The adoption row
  should cite `runner_mac.log` showing `runner.sh`'s "STOP file: exiting" line after B04 ended and before the
  handover line, and `pgrep -fl runner` on the Mac showing exactly one `runner2.sh` and no `runner.sh`. If two
  dispatchers ever ran at once, say so in the log; the chunks would still be valid (seeded, separate outs), but
  the one-dispatcher claim would not hold.

## Answer to Q1
The mechanics keep Stage B valid and the gate, pause, handover and watcher are sound, with B1 open: the permission
file must be scoped and retired on the next AC, or the power rule's purpose is not kept. With B1 fixed in the text
(and in the guard, before any permission is written) I would agree; S1-S6 can land with it or right after.

VERDICT: DISAGREE
