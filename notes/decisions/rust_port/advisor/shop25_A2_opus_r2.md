# Shop25 A2 council review, Opus round 2

Reviewer: Opus 5.5 (claude-opus-5-5), read-only, 19 Nov 2026 about 10:30 SGT. Reviewed `round25/amendment_A2.md` r4 at
`5898dbdd5` (sha256 `f4835147...`, checked) and the scripts in `round25/stageB_scripts/`, read fresh. All six pass
`bash -n` (GNU bash 5.3 here, not macOS 3.2) and are byte-identical to `jobs/shop25/logs/` on Linux. I could not ssh,
so **nothing about the Mac's live state or the Mac's copies is verified here**; the dry test is taken as reported.

Summary: my B1 and Sol r2's four blockers are resolved in the scripts. Two execution conditions must hold (C1, the
order of the adoption steps in item 8; C2, no runner2 restart over a live panel). With them, I agree. In normal
operation the only battery exposure is the guard's 10 s poll after an unplug. A guard or runner2 death is caught by the
watcher and bounded by the thread's response (S2, S3). S1 (no power monitoring on the chunks `runner.sh` runs now)
predates A2, and A2 shortens it. None of the should-fixes can make Stage B invalid.

## Prior blockers, checked against the scripts

| Blocker | Resolved by | Status |
|---|---|---|
| Opus r1 B1: `PERMIT_BATTERY` never expires | `power_guard.sh:25-26` retires the file into `power_events.log` on the first AC sample; `permit()` (`runner2.sh:26`, `power_guard.sh:12`) also needs line 1 (expiry epoch) to be in the future, and a malformed line 1 fails closed (the `[ -lt ]` error is false). A2 item 4 states the scope (owner's time, else 12 h, or next AC). A later unplug writes a fresh `BATTERY` event and pauses. | Resolved |
| Sol r2 B1: gate decides on one sample, logs another | `runner2.sh:40-49`: one `power()` sample `p` decides (`ok`) and is the text logged at launch; the stop file is checked again at `:47` after the decision. | Resolved |
| Sol r2 B2: pause coverage and guard readiness | Panel in its own process group (`runner2.sh:50`, `setpgid(0,0)` then `execv`; `$!` is that pid, written to `chunk.pgid`). Guard sends SIGSTOP to the whole group on every pass while not allowed (`power_guard.sh:32-36`), so workers spawned late are caught within 10 s; checks state `T` per member before `PAUSE CONFIRMED`. Gate requires `guard.alive` fresh within 45 s and `guard.state = running` (`runner2.sh:27,43`), so a dead or paused guard shuts dispatch. `handover.sh:11` waits for guard readiness, and runner2 fails closed if it is still not ready. | Resolved (should-fix S2, S4 below) |
| Sol r2 B3: queue drain, one dispatcher | `runner2.sh:18-23` lock with live-pid check; `:17` refuses while `runner.sh` runs; `:36-38` idles on an empty queue and exits only on `QUEUE_FINAL` or its stop file; `handover.sh:6` lock against a second handover. | Resolved (C1, S3 below) |
| Sol r2 B4: durable events, bounded watcher | Append-only `power_events.log` with sequential ids from a single writer (guard lock); `watch2.sh` wakes on every id above `power_ack`, gathers every reason in one pass before exiting, and uses one `timeout 60` probe with the log tail inside it (no second ssh). | Resolved |

Also resolved from my r1: S1 (re-STOP every pass), S2 (item 7), S3 (idle queue; the guard's `ps -o command= | grep
panel` check ignores a stale or reused pgid), S4 (item 8 order), S5 (item 4 wording). S6 partly: event overwrite is
gone; a `RUNNER_GONE` false wake in the up-to-65 s handover gap remains (harmless). The old `watch.sh` is not running
on Linux; `watch2.sh` (pid 2055872) has run since 10:20 SGT without exiting.

## Checked and sound

- **Validity (items 2, 3, 6, 7, 9).** B11-B25 move whole with new out paths that cannot collide with the
  never-created Linux folders. The chunk command in `runner2.sh:50-52` is `runner.sh:21-22`'s command, wrapped only
  by a `python -c` that calls `setpgid` and then `execv` on the same interpreter, with the same arguments, from the same
  working directory. `read_manifest` (`shop25_check.py:338`) refuses `planned` rows; `excluded` is a not-counted status
  (`:150`); `manifest_failures` (`:352`) refuses a not-counted chunk whose output is given, needs exact deals per
  counted chunk and exact block coverage, and matches `from_mac/` folders by name. A `B<k>_mac2_` rerun (item 7) is a
  new counted row while the partial is excluded, and `pull_chunk.sh` only pulls a folder with `DONE`, so a partial is
  never given. Validity still rests on the reconciled manifest.
- **A pause changes no game.** My r1 grep stands: no time limit in the game path, and the pool waits with no
  deadline. In `shop25_check.py` the timing fields (`seconds`, `worker_seconds_per_game`, lines 278, 904, 1363,
  1443) are reported only; identity comparisons strip timing (`strip_timing`, `R_COMPARE` excludes `seconds`). No
  pass/fail threshold reads them. bash's `wait` without job control does not return on a stopped child, which matches
  the dry test's resume to rc 0.
- **Power rule.** Each launch has a synchronous, fail-closed `pmset` check with the line logged (rule step 1). A
  battery sample without a valid permission holds; a running chunk is paused within 10 s; every `BATTERY` and
  `RESUMED` is an event that wakes the thread, which asks the owner and arms the 5-minute timer. A no or no answer
  waits for AC (the owner's override, logged), so the Mac never runs on battery without a yes. The remaining exposure
  is the guard's 10 s poll after an unplug, which cannot be closed by polling and is well inside the rule's purpose.
- **BSD tools.** `stat -f %m`, `pgrep -g <pgrp>` (process group on macOS), `ps -o stat=` (`T` when stopped),
  `kill -STOP -- -pgid` and `seq` behave as the scripts assume on macOS. Tilde in `${SHOP25_J:-~/...}` expands under
  bash 5.3 here; under the Mac's bash 3.2 it is unverified (see S5).
- **Projection.** 220 + 780 = 1,000 deals x 44/50 min = 14 h 40 min from about 10:26 SGT, about 01:06-01:10 SGT
  20 Nov before any hold. Matches.
- **Indirect evidence on my r1 condition.** `watch2.sh` has probed the Mac every minute since 10:20 SGT without
  exiting. Its probe prints `RUNNER_GONE` unless `pgrep -f "logs/runner\.sh"` (or `runner2`) matches. That is
  consistent with the live `runner.sh` command line containing `logs/runner.sh`, the pattern `handover.sh:7` and
  `runner2.sh:17` rely on.
  Indirect only; the handover row should still cite `pgrep -fl runner`.

## Execution condition (must hold; I agree on this basis)

**C1. Close the old runner before B11-B25 enter the queue (item 8).** Item 8 appends B11-B25 to `queue_mac.tsv`
before `logs/STOP_queue_mac` is touched. Until that file exists, the retired `runner.sh` re-reads the queue after each
chunk and would dispatch B11 onwards itself: no launch gate, no guard, no `chunk.pgid`, no power events. If the
thread stalls between the append and the stop, all fifteen chunks could run that way overnight. Validity is untouched
(same command, manifest-owned out paths), so this does not make Stage B invalid. It could run the Mac on battery
without a yes, so I make it a condition rather than a should-fix. Order the adoption steps like this:
1. the adoption row, then the manifest committed and pushed (as item 8 says);
2. `touch logs/STOP_queue_mac` on the Mac and start `handover.sh` (it waits for `runner.sh` to finish its current chunk);
3. only then append B11-B25 (write new, then `mv`) and write `QUEUE_FINAL`;
4. `logs/A2_adopted` on Linux.
This order is safe because `runner2.sh` idles on an empty queue (item 6) and holds while the guard is not ready. The
adoption or handover row records the order. Before step 2, check that `logs/handover.lock` is absent on the Mac:
`handover.sh` has no trap, so the handover disarmed at about 10:06 SGT may have left it, and then the new arm exits
"handover already armed", `runner.sh` stops on STOP, and nothing starts `runner2.sh` (liveness only).

**C2. No runner2 restart over a live panel.** On `RUNNER_GONE` (or any restart), the thread does not start
`runner2.sh` while `logs/chunk.pgid` names a live panel group (`pgrep -g $(cat logs/chunk.pgid)` non-empty). Reason in
S3: a restart would orphan that panel from the guard, so it could run on battery without a yes. This is a procedure
step and needs no script change; the script-side refusal stays a should-fix (S3).

**Which sha this AGREE covers.** r4 (sha256 `f4835147...`) executed in the C1 and C2 order, with the adoption row
recording that order, or an r5 whose only change is writing that order (and C2) into item 8. Neither needs another
Opus round. If the council prefers item 8's order as written, this becomes DISAGREE.

## Should-fix (liveness and records; none blocks)

**S1. Chunks under `runner.sh` have no power monitoring now.** From 10:26 SGT until the handover, B05+ run under the
retired runner: no gate between chunks and no guard. `watch2.sh` reports `GUARD_STALE` only once `guard.alive`
exists, so an unplug now wakes nobody. This was true before A2 and is not A2's doing. Do the handover (C1 step 2) as
soon as adoption allows. Before adoption, consider starting `power_guard.sh` alone on the Mac: with no `chunk.pgid` it
only writes events, so an unplug wakes the thread. It does not pause `runner.sh` chunks; the thread would act by hand.
`handover.sh` stays compatible: its guard start refuses on the lock, and the readiness wait sees the running guard.

**S2. A restarted guard never resumes a group the previous guard stopped.** `power_guard.sh:18` starts with `susp=0`.
If the guard dies while paused (the watcher reports `GUARD_STALE`) and the thread restarts it while the Mac is on AC,
the `elif [ $susp = 1 ]` resume branch never runs. The chunk stays stopped, `runner2.sh` waits on it, and no check
wakes anyone: runner2 is alive and running, and the guard is fresh. Fix: at start, if `chunk.pgid` names a live panel
group with any member in state `T`, set `susp=1` so the first allowed pass sends SIGCONT and logs `RESUMED`. (Or always
send SIGCONT to a valid group when allowed; it does nothing to a group that is not stopped.) A2 should also say what the
thread does on `GUARD_STALE`: restart the guard the same way (its lock), then recheck `pmset`. The other case: if the
guard dies while the Mac is on AC and the Mac is then unplugged, the chunk runs on battery until the thread handles the
`GUARD_STALE` wake (about 1-2 min of watcher latency plus the thread's response).

**S3. An orphaned panel loses its guard if `runner2.sh` is restarted.** If `runner2.sh` dies mid-chunk (it is under
`nohup`, so this is unlikely), its panel lives on in its own group. A restart skips that folder, because it exists, and
overwrites `chunk.pgid` with the next chunk's group. The orphan then runs unguarded, so it would not be paused on
battery. The procedure half is condition C2. The script half: `runner2.sh` refuses to start while `chunk.pgid` names
a live panel group. The orphan's folder is then handled under item 7.

**S4. A false `PAUSE CONFIRMED: 0 processes`.** In the moment between runner2 writing `chunk.pgid` and the child's
`setpgid`, `kill -0 -- -$g` fails, `n=0`, and the guard records a confirmed pause with nothing stopped. The next pass
(at most 10 s later) stops the group, but the record is wrong. Confirm only when `n > 0`, or when there is no chunk at
all (`pgid none`).

**S5. The production path has never run on the Mac.** The dry test set `SHOP25_J`, `SHOP25_POWER_CMD` and
`SHOP25_PANEL`, so it skipped all of these: the `runner.sh` refusal (`runner2.sh:17`), the default job path, the real
`pmset` text, and the real panel behind the `setpgid`/`execv` wrapper. Prefer `$HOME/...` to `~` in the defaults:
tilde expansion in `${VAR:-~/...}` is checked here on bash 5.3 only, not on the Mac's bash 3.2. If it does not expand,
the failure is closed: `runner2.sh` exits at `cd $J/run`, and the guard never touches the real `guard.alive`, so the
gate stays shut. The handover row cites the first real launch: the logged `pmset` line, `chunk.pgid`'s leader being
`rust_shop_panel.py`, and `pgrep -g $(cat logs/chunk.pgid)` listing the leader plus its helper and worker processes.

**S6. A start-up failure cascades.** If the panel fails at once (a bad path, an import error), `runner2.sh:57` marks
`FAILED` and moves on, so each later chunk fails within seconds. Every out path is used up and needs a `mac2` rerun
under item 7. Fix: `runner2.sh` stops (writes its state and exits, or holds) after a `FAILED` chunk. The watcher
already wakes on `FAILED`.

**S7. A silent hold.** If `runner2.sh` holds on "guard not ready" and the guard never started, `guard.alive` does not
exist. No event fires and there is no `GUARD_STALE`. The watcher should report `runner2.state = hold` when no
unacknowledged `BATTERY` event explains it.

**S8. Minor.** `pull_chunk.sh` names its lists `from_mac_B<k>.*` (`T=${C%%_*}`), so a `B<k>_mac2_` rerun overwrites
the first attempt's list and sha256 files. Name them after the full chunk folder. A paused chunk's readout notes its
inflated `worker_seconds_per_game` (item 4 already says so).

## Answer to Q1

Yes, provided C1 and C2 hold. Items 1-9 keep Stage B valid: whole chunks, new out paths, the manifest committed first,
the same command, validity on the reconciled manifest, and a pause that changes no game. The scripts keep the power
rule's purpose: a fail-closed, logged gate at every launch, a group pause within 10 s that is re-sent and confirmed, a
permission scoped to the owner's time and retired on the next AC, and a durable event for every transition that wakes
the thread. My B1 and Sol r2's B1-B4 are resolved. S1-S8 can land after adoption. S2 and S3 should land before the
first guard restart or runner2 restart, and S1 matters most in the hours before the handover.

VERDICT: AGREE
