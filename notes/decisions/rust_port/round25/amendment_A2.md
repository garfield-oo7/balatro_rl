# shop25 amendment A2 (ADOPTED 19 Nov 2026 as the more conservative option after 3 council rounds, NOT a council pass; campaign-log row 2026-11-19T02:35:26Z `amendment`, sha256 65f28192 of the r5 text before this header line changed): the Mac runs all unstarted Stage B chunks

Status: **ADOPTED as the conservative option (see the heading; this line said PROPOSED until 20 Nov)**, revision r5. r2: the owner's second message settles the battery case. r3: Sol r1. r4: Sol r2 and
Opus r1. r5: Sol r3 (`advisor/shop25_A2_sol_r3.md`, DISAGREE, B1-B5): the gate and the pause move into one process
(`dispatcher.sh`) so they share one power sample sequence; a battery permission is tied to one battery episode; the new
chunks go into a queue file the retired runner never reads; one dispatcher by exclusive lock only; a watchdog kills a
chunk left without its dispatcher; the transfer script fails hard. Sol's three rounds are used up; under AGENTS.md
"Autonomy" the council's more conservative option applies, which Sol r3 names: unstarted chunks run only under guarded
Mac dispatch. r5 is that option. Opus r2 (`shop25_A2_opus_r2.md`, on r4) AGREEs on condition C1 (the old runner must
be stopped before any new chunk is published where it can see it) and C2 (never restart a dispatcher while a chunk
group is alive); r5 meets both (item 8: the new chunks go only into `queue_mac_A2.tsv`; item 4: the dispatcher refuses
to start while an earlier chunk group lives) and takes its should-fixes S2-S8 that apply (S6: a FAILED chunk stops the
dispatcher; S8: transfer lists named per chunk folder; S5: `$HOME` paths). Neither reviewer has read `dispatcher.sh` or `watchdog.sh` (Sol r3 reviewed r4's `runner2.sh`/`power_guard.sh`;
Opus r2 limits its AGREE to r4, or an r5 that changes only item 8's order). So this is **not a council pass**: the
council did not pass in 3 rounds, and r5 is adopted as the more conservative option under AGENTS.md "Autonomy",
stricter than r4 on every point either reviewer raised; the evidence for the new scripts is the thread's Mac dry tests
(item 4) and a real-path check (10:40 SGT: the setpgid wrapper exec'd the real `scripts/rust_shop_panel.py --help`
from `jobs/shop25/run` on the Mac, rc 0). Owner, about 10:30 SGT: the Mac may be home
until about 16:00 SGT today. Takes effect from the campaign-log row `amendment` that names this file's sha256.
Scripts: `round25/stageB_scripts/` (identical to `jobs/shop25/logs/` on both machines). `runner2.sh` and
`power_guard.sh` there are r4's, superseded and never run in production.

## Why
Owner, 19 Nov 2026 about 09:55 SGT, in the shop25 thread: "don't pass any chunk to Linux, since the Mac can run all so much
faster than Linux". This is the owner's decision; the council reviews only the mechanics below (whether they keep
Stage B valid and follow the standing rules), not whether the Mac runs the work.
Owner, 19 Nov 2026 about 10:15 SGT, after the thread offered to keep Linux taking chunks from the top in parallel:
"that is wasting time to send chunks to Linux when the Mac is available". So Linux takes no Stage B chunk at all.

## Facts
- A1 (`round25/amendment_A1.md`, ADOPTED, sha256 ce7488af) item 4: the Mac plays B01-B10 (964000-964419) before
  14:00 SGT; at the cutoff unfinished Mac chunks move whole to Linux; "The running Mac job stops at 14:00 SGT even if
  the Mac is on charge"; after the cutoff the Mac takes only whole chunks Linux has not started, under the power rule.
  Linux plays B26 down to B11 (965249 down to 964420).
- Measured speed (Stage B so far, 50-deal chunks = 300 LH games): Mac (W=12) B01 44 min, B02 44 min, B03 43 min;
  Linux (W=8) about 3 h per chunk (B26 started 07:31 SGT, still running). The Mac is about 4x faster.
- State at 10:00 SGT: Mac B01-B03 DONE, B04 running (since 09:42 SGT); Linux B26 running. B05-B25 not started.
- The Mac is on AC ("Now drawing from 'AC Power'", 09:57 SGT); its runner runs under `caffeinate -i`, and
  `pmset -g` shows `SleepDisabled 1`, so a closed lid does not stop it.
- Already done before this amendment, logged as such: at 09:57 SGT `logs/STOP_queue_linux` was created on Linux, so the
  Linux runner exits after B26 instead of starting B25. That only idles Linux; it moves no chunk and touches no data.
- The game path is unchanged (launch head d02654fca on both job copies); no identity rerun is needed.

## Change (replaces the machine part of A1 item 4; nothing else in A1 or the plan changes)
1. **No cutoff.** The 14:00 SGT stop of the running Mac job and the cutoff reassignment to Linux are revoked.
2. **B11-B25 move whole to the Mac**, each with a new out path `out/B<k>_mac_<start>` on the Mac and
   `from_mac/B<k>_mac_<start>` in the manifest (owner `mac`). The Mac plays them after B10 in ascending deal order
   (B11 964420 x80, then B12 ... B25). B26 stays on Linux (a started chunk never moves). Linux starts nothing more.
3. **Manifest first:** `round25/chunks.tsv` is updated (owner and out of B11-B25) and committed and pushed before the
   Mac queue gets them.
4. **Power rule for the Mac: one dispatcher decides, launches and pauses; no Linux fallback** (`dispatcher.sh`,
   `watchdog.sh`).
   - **One process, one sample sequence (Sol r3 B4):** every 10 s the dispatcher takes one `pmset -g batt` sample and
     from it alone decides `allowed`, retires or checks the permission, pauses or resumes the running chunk, and (with
     no chunk running) launches the next one, logging that sample in the launch line. No second power reader exists.
   - **Battery episodes and permission (Opus r1 B1, Sol r3 B4):** a sample without `AC Power` opens a battery episode
     whose id is its `BATTERY` event id. `logs/PERMIT_BATTERY` (line 1 expiry epoch, at most the time the owner names,
     else 12 h; line 2 the owner's words and time; line 3 the episode id) allows that episode only. The first AC sample
     ends the episode and retires the file (`permit_retired_<ts>`). A permission naming another episode, or expired,
     is moved to `permit_rejected_<ts>` and logged; so a late yes to an earlier battery event cannot reopen the gate.
   - **Pause (Sol r3 B3):** each panel runs in its own process group (the leader `setpgid`s and writes its pid to
     `logs/chunk.pgid` before `exec`). While not allowed the dispatcher sends SIGSTOP to the group on every pass and
     records `PAUSE CONFIRMED: n processes` once every member shows state T (`PAUSE PENDING` if the group is not yet
     known). When allowed again: SIGCONT and `RESUMED`. The chunk counts as running until its leader's exit code is
     written **and** its group is empty, so pool workers that outlive the leader stay covered (killed after 120 s on AC).
   - **Lost dispatcher (Sol r3 B3):** `watchdog.sh` checks every 5 s that the dispatcher pid is alive and is still
     `dispatcher.sh`; if not, it kills the chunk's process group and logs `DISPATCHER LOST`; that chunk then reruns
     whole under item 7. The dispatcher restarts a dead watchdog. On a normal exit with a group still alive, the
     watchdog is left to kill it.
   - **One dispatcher (Sol r3 B2, Opus r2 C2):** only a successful `mkdir logs/dispatcher.lock` lets a dispatcher run;
     there is no automatic stale-lock takeover (a leftover lock is cleared by hand, logged, after checking its holder
     and chunk group are gone). It refuses while `runner.sh` runs, and while `chunk.pgid` names a live process group.
   - **A failed chunk stops dispatching (Opus r2 S6):** after a chunk ends with a non-zero code the dispatcher marks it
     FAILED and exits (state `failed`); the watcher wakes the thread, which reconciles under item 7.
   - **Owner's answer:** each `BATTERY` event wakes the thread (item 5); it asks the owner and arms a 5-minute wake
     timer. Yes: a permission for that episode. No, or no answer: the Mac stays paused or held and **the work waits
     for AC**; it does not go to Linux. This overrides the AGENTS.md power rule's "run the work on the Linux box
     instead" for shop25 Stage B chunks only, on the owner's two messages above, logged when it happens; the rule's
     purpose (no Mac running on battery without a yes) is kept. It also replaces A1's and plan section 6's battery
     route for the Mac's own chunks B05-B10 with pause-and-wait, on the owner's word.
   - **Dry test on the Mac** (fake panel with a 3-worker spawn pool, fake power reader; 19 Nov 10:25-10:28 SGT):
     battery mid-chunk: PAUSE CONFIRMED, 5 of 5 processes in state T; a second dispatcher refused on the lock; a
     permission naming another episode was rejected; the right one resumed the chunk, and the next chunk launched on
     battery with the permission text in its launch line; AC retired it; the next battery sample opened a new episode
     and held; an empty queue idled; `kill -9` of the dispatcher mid-chunk: the watchdog killed all 5 processes and
     logged DISPATCHER LOST; with `QUEUE_FINAL` and a second empty scan the dispatcher exited and released its lock.
     10:32 SGT: a panel exiting with code 3 made the dispatcher mark F1 FAILED and exit without launching F2; with a
     live process group named in `chunk.pgid` a new dispatcher refused to start.
5. **Events and watching:** the dispatcher (and the watchdog, only after the dispatcher is gone) appends every
   transition to `logs/power_events.log` with a sequential id (DISPATCHER START, BATTERY, PAUSE CONFIRMED/PENDING,
   PERMIT ACCEPTED/REJECTED/RETIRED, RESUMED, AC, ORPHANS, WATCHDOG (RE)STARTED, DISPATCHER LOST). `watch2.sh` on
   Linux (run in the background by the thread, re-armed every heartbeat) makes one bounded Mac probe per minute
   (`timeout 60`) plus the Linux checks, and exits with every reason found in that pass: FAILED markers on either
   machine; Mac events with an id above `logs/power_ack` (the thread reads all of them, writes the last handled id,
   and rechecks `pmset` before asking or logging a resume); no Mac dispatcher (`RUNNER_GONE` with `dispatcher.state`)
   unless a handover is in progress; `STATE idle` (until `idle_ack`); `DISPATCHER_STALE`; three failed probes in a
   row; the Linux runner ending (until `linux_ended_ack`); A1's 13:50 SGT cutoff window while A2 is not adopted.
6. **Queue end:** the dispatcher idles on an empty queue and exits only when `logs/QUEUE_FINAL` exists and a second
   scan after seeing it is still empty (Sol r3 should-fix), or on `logs/STOP_dispatcher` between chunks.
7. **A Mac chunk that dies** (FAILED, no DONE, DISPATCHER LOST, reboot, drained battery): its partial output is kept
   and marked `excluded` in the manifest, and the chunk reruns whole on the Mac under a new out path
   `B<k>_mac2_<start>`, its manifest row committed and pushed before the queue gets it; if the dispatcher has exited,
   it is restarted through the same lock and gate. A started chunk never moves machine. Dispatch uses only
   completion, timing and availability, never game results.
8. **Order (Sol r3 B1):** the A2 adoption row (this file's final sha256) -> the manifest (owner and out of B11-B25)
   committed and pushed -> on the Mac `touch logs/STOP_queue_mac` and the one-shot `handover.sh`: it waits until
   `runner.sh` has exited at its chunk boundary, then starts `dispatcher.sh` under `caffeinate -i` on
   **`queue_mac_A2.tsv`**, a new file that `runner.sh` never reads (all of B05-B25; rows whose out exists are skipped,
   so chunks `runner.sh` already ran or started are never rerun) -> `QUEUE_FINAL` -> the handover row, citing
   `runner_mac.log` (runner.sh "STOP file: exiting", then the handover lines and `pgrep` showing one dispatcher and no
   runner.sh) -> `logs/A2_adopted` on Linux (the cutoff wake stays armed until here). The earlier handover armed at
   about 10:05 SGT was disarmed at about 10:06 SGT before it fired (logged).
9. Unchanged: every Mac chunk is finalized, copied with sha256 and spot-checked on Linux. `pull_chunk.sh` now runs
   with `pipefail` on both ends and stops with "SHA MISMATCH: not counted" before the spot check if any checksum fails
   (Sol r3 B5); only chunks that pass reach validity, which reads the reconciled manifest (`--manifest`) with the A1
   sizing confirmation reference. A paused chunk's recorded seconds include the pause; the readout says so.

## Projection (corrected, Sol r1)
Mac remaining after B04: B05-B10 (220 deals) + B11-B25 (780 deals) = 1,000 deals, about 14 h 40 min of chunk time at
44 min per 50 deals from the end of B04 (about 10:26 SGT), so Stage B ends about 01:10 SGT 20 Nov plus any power hold.
Under A1 it would have ended after about 58 h of Linux time (about 17:00 SGT 21 Nov).

## Question for the council
Q1: Are the mechanics in Change 1-9 (r5) sound and complete for the owner's decision (validity, manifest, power rule,
the collision default in 4, watching)?
