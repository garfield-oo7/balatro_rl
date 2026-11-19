# shop25 amendment A2 (PROPOSED, 19 Nov 2026): the Mac runs all unstarted Stage B chunks

Status: **PROPOSED**, revision r4. r2: the owner's second message settles the battery case. r3: Sol r1
(`advisor/shop25_A2_sol_r1.md`, DISAGREE). r4: Sol r2 (`shop25_A2_sol_r2.md`, DISAGREE, B1-B4 on the scripts) and
Opus r1 (`shop25_A2_opus_r1.md`, on r3, DISAGREE, B1 permission scope, S1-S6). Takes effect from the campaign-log row
`amendment` that names this file's sha256, after the council (Sol + Opus) passes it. The job scripts are copied in
`round25/stageB_scripts/` (identical to `jobs/shop25/logs/` on both machines).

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
4. **Power rule for the Mac: a launch gate and a pause; no Linux fallback** (scripts `runner2.sh`, `power_guard.sh`).
   - **One dispatcher:** `runner2.sh` holds the lock `logs/runner2.lock` (a second start refuses while the holder
     lives) and refuses while the retired `runner.sh` runs. Same queue format and chunk command as `runner.sh`.
   - **Gate:** at each dispatch decision `runner2.sh` takes **one** `pmset -g batt` sample; it launches only if that
     sample says `AC Power`, or a valid permission exists (below), **and** the guard is ready (`guard.alive` touched
     within 45 s, `guard.state` = running). Otherwise it holds and rechecks every 15 s (logged once per hold); the stop
     file is checked again just before launch. The launch line logs that same sample and the permission text.
   - **Pause:** each panel runs in its own process group (`setpgid` before `exec`; pgid in `logs/chunk.pgid`).
     `power_guard.sh` reads `pmset` every 10 s. When neither AC nor a valid permission holds, it sets `guard.state`
     = paused (the gate shuts) and sends SIGSTOP to the whole group **on every pass while paused** (late children
     are caught), checks every member shows state T and records `PAUSE CONFIRMED: n processes` once. Allowed again:
     SIGCONT to the group, `guard.state` = running. A pgid whose leader is not a panel process is ignored (stale or
     reused). Games are seeded and nothing in the game path compares time with a limit (Opus r1: only recorded
     `seconds`, so a paused chunk's worker-seconds are inflated; the readout says so for a paused chunk). A paused
     chunk stays on the Mac and is resumed, never restarted.
   - **Permission (Opus r1 B1):** after the owner's yes the thread writes `logs/PERMIT_BATTERY` (line 1 an expiry
     epoch, at most the time the owner names, else 12 h; line 2 the owner's words and time). It lasts until that
     expiry **or until the Mac is next seen on AC**, whichever is first: on AC the guard retires the file into the
     events log, so a later unplug needs a new yes.
   - **Owner's answer:** each `BATTERY` event wakes the thread (item 5); it asks the owner and arms a 5-minute wake
     timer (background `sleep 300`). Yes: permission as above. No, or no answer: the Mac stays paused or held and
     **the work waits for AC**; it does not go to Linux. This overrides the AGENTS.md power rule's "run the work on
     the Linux box instead" for shop25 Stage B chunks only, on the owner's two messages above, logged when it happens;
     the rule's purpose (no Mac running on battery without a yes) is kept. It also replaces A1's and plan section 6's
     battery route for the Mac's own chunks B05-B10 ("stop, move unfinished chunks to Linux") with pause-and-wait, on
     the owner's word (Opus r1 S5).
   - Dry test on the Mac (fake panel with a 3-worker spawn pool, fake power reader; 19 Nov 10:12-10:19 SGT): pause
     confirmed 5 of 5 processes stopped (leader + spawn helper + 3 workers) and resumed to rc 0; a second runner2
     refused on the lock; a battery sample held the next launch; a permission launched it with the text logged;
     removing the permission paused it; the permission was retired on AC and the next unplug paused again; an empty
     queue idled, `QUEUE_FINAL` ended it.
5. **Events and watching (Sol r2 B4):** every guard transition is one line in the append-only
   `logs/power_events.log` with a sequential id (GUARD START, BATTERY, PAUSE CONFIRMED, RESUMED, PERMIT RETIRED).
   `watch2.sh` on Linux (run in the background by the thread, re-armed every heartbeat) makes one bounded Mac probe
   per minute (`timeout 60`, ssh keep-alive) and one pass of Linux checks, and exits with **every** reason found in
   that pass: FAILED markers on either machine; Mac events with an id above `logs/power_ack` (the thread writes the
   last handled id there after reading all of them, and rechecks `pmset` before asking or logging a resume); no
   dispatcher on the Mac (`RUNNER_GONE` with `runner2.state`: done, exited); the dispatcher idle on an empty queue
   (`STATE idle`, until `idle_ack`); `GUARD_STALE`; three failed probes in a row; the Linux runner ending (until
   `linux_ended_ack`); A1's 13:50 SGT cutoff window while A2 is not adopted (until `A2_adopted`). Wake delivery: the
   thread runs it with `run_in_background`, whose exit re-invokes the thread (this is how every shop25 wake so far
   arrived).
6. **Queue end:** `runner2.sh` does not exit on an empty queue; it idles until chunks are appended (write new, then
   `mv`), and exits only when `logs/QUEUE_FINAL` exists (written after the last chunk is queued) or on its stop file.
7. **A Mac chunk that dies (Opus r1 S2):** if a Mac chunk ends FAILED or without DONE (crash, reboot, a drained
   battery), its partial output is kept and marked `excluded` in the manifest, and the chunk reruns whole on the Mac
   under a new out path `B<k>_mac2_<start>`, its manifest row committed and pushed before the queue gets it. A started
   chunk never moves machine. Dispatch uses only completion, timing and availability, never game results.
8. **Order (Opus r1 S4):** after the council passes: the A2 adoption row (this file's final sha256) -> the manifest
   (owner and out of B11-B25) committed and pushed -> the queue append on the Mac (write new, then `mv`), then
   `QUEUE_FINAL` -> `logs/A2_adopted` on Linux (the cutoff wake stays armed until here) -> the handover at the next
   Mac chunk boundary: `touch logs/STOP_queue_mac`, then the one-shot `handover.sh` waits for `runner.sh` to exit,
   starts the guard, waits for it to be ready, then starts `runner2.sh` under `caffeinate -i` -> the handover row,
   citing `runner_mac.log` (runner.sh "STOP file: exiting", then the handover lines) and `pgrep -fl runner` showing
   one `runner2.sh` and no `runner.sh`. The earlier handover armed at about 10:05 SGT was disarmed at about 10:06 SGT
   before it fired (logged); `runner.sh` kept running B04 and goes on to B05+ until the handover.
9. Unchanged: every Mac chunk is finalized, copied with sha256 and spot-checked on Linux (`pull_chunk.sh`); validity
   reads the reconciled manifest (`--manifest`) with the A1 sizing confirmation reference.

## Projection (corrected, Sol r1)
Mac remaining after B04: B05-B10 (220 deals) + B11-B25 (780 deals) = 1,000 deals, about 14 h 40 min of chunk time at
44 min per 50 deals from the end of B04 (about 10:26 SGT), so Stage B ends about 01:10 SGT 20 Nov plus any power hold.
Under A1 it would have ended after about 58 h of Linux time (about 17:00 SGT 21 Nov).

## Question for the council
Q1: Are the mechanics in Change 1-9 sound and complete for the owner's decision (validity, manifest, power rule,
the collision default in 4, watching)?
