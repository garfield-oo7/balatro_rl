# shop25 amendment A2 (PROPOSED, 19 Nov 2026): the Mac runs all unstarted Stage B chunks

Status: **PROPOSED**, revision r3 (r2: the owner's second message settles the battery case; r3: Sol r1,
`advisor/shop25_A2_sol_r1.md`, DISAGREE, items B1-B3 and the projection). Takes effect from the campaign-log row `amendment` that names this file's sha256,
after the council (Sol + Opus) passes it.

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
4. **Power rule for the Mac, as a launch gate plus a pause; no Linux fallback (Sol r1 B1-B2).**
   - **Gate:** the Mac runner is `logs/runner2.sh` (same queue format and chunk command as `runner.sh`). Immediately
     before each launch it reads `pmset -g batt` and launches only if the line says `AC Power` or `logs/PERMIT_BATTERY`
     exists (written by the thread only after the owner's yes, holding the owner's words and time). Otherwise it holds,
     rechecking every 15 s, and logs the hold. Each launch line in `runner_mac.log` carries the power line (and the
     permission, if used).
   - **Pause during a chunk:** `logs/power_guard.sh` reads `pmset` every 15 s. When neither AC nor permission holds it
     suspends the running chunk (SIGSTOP to every descendant of runner2) and writes `ON_BATTERY`; when AC or permission
     returns it resumes them (SIGCONT) and writes `AC_BACK`. Games are seeded and the panel has no wall-clock timeout
     (`grep timeout|time.time|monotonic scripts/rust_shop_panel.py`: none), so a pause changes no game. A paused chunk
     stays on the Mac and is never restarted, so no partial-output or `--fresh` question arises.
   - **The owner's answer:** on `ON_BATTERY` the thread asks the owner and arms a 5-minute wake timer. Yes: the
     thread writes `PERMIT_BATTERY` (the guard resumes, the gate opens). No, or no answer: the Mac stays paused or held
     and **the work waits for AC**; it does not go to Linux. This overrides the AGENTS.md power rule's "run the work on
     the Linux box instead" for shop25 Stage B chunks only, on the owner's two messages above, and is logged when it
     happens; the rule's purpose (no Mac running on battery without permission) is kept. `AC_BACK` wakes the thread to
     log the resume. A started chunk never moves; B26 stays on Linux.
   - **Handover (done 19 Nov, logged):** at about 10:05 SGT the retired `runner.sh` was told to stop at its chunk
     boundary (`STOP_queue_mac`), and a one-shot `logs/handover.sh` starts `runner2.sh` (under `caffeinate -i`, same
     queue) and the guard as soon as `runner.sh` exits after B04. Only one runner dispatches at any time. This only adds
     the power gate to A1's own Mac chunks (B05-B10); it moves no chunk.
5. **Watching (Sol r1 B3):** `logs/watch2.sh` on Linux (replaces `watch.sh`; run in the background by the thread,
   re-armed every heartbeat) polls every 60 s and wakes the thread on: a FAILED marker on either machine; `ON_BATTERY`
   or `AC_BACK` (acknowledged once per event by moving it into `logs/power_events.log`); the Mac runner or guard gone;
   three ssh failures in a row; the Linux runner ending (once: then `linux_ended_ack`); and, while A2 is not adopted,
   A1's 13:50 SGT cutoff window (off once `logs/A2_adopted` exists). The 2-hour heartbeat stays.
6. Unchanged: dispatch uses only completion, timing and availability, never game results; every Mac chunk is
   finalized, copied with sha256 and spot-checked on Linux; validity reads the reconciled manifest (`--manifest`), with
   the A1 sizing confirmation reference.

## Projection (corrected, Sol r1)
Mac remaining after B04: B05-B10 (220 deals) + B11-B25 (780 deals) = 1,000 deals, about 14 h 40 min of chunk time at
44 min per 50 deals from the end of B04 (about 10:26 SGT), so Stage B ends about 01:10 SGT 20 Nov plus any power hold.
Under A1 it would have ended after about 58 h of Linux time (about 17:00 SGT 21 Nov).

## Question for the council
Q1: Are the mechanics in Change 1-6 sound and complete for the owner's decision (validity, manifest, power rule,
the collision default in 4, watching)?
