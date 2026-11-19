# shop25 amendment A2 (PROPOSED, 19 Nov 2026): the Mac runs all unstarted Stage B chunks

Status: **PROPOSED**, revision r1. Takes effect from the campaign-log row `amendment` that names this file's sha256,
after the council (Sol + Opus) passes it.

## Why
Owner, 19 Nov 2026 09:5x SGT, in the shop25 thread: "don't pass any chunk to Linux, since the Mac can run all so much
faster than Linux". This is the owner's decision; the council reviews only the mechanics below (whether they keep
Stage B valid and follow the standing rules), not whether the Mac runs the work.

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
4. **Power rule unchanged (AGENTS.md):** every Mac chunk launch needs the Mac on AC. A guard on the Mac checks
   `pmset -g batt` every 15 s and records it at each chunk start (`logs/power_mac.log`). On battery it creates
   `STOP_queue_mac` (no new chunk starts; the running chunk finishes) and an `ON_BATTERY` marker that wakes the thread at
   once. The thread asks the owner and starts the 5-minute timer. If the owner says yes, the Mac continues. If the
   owner says no or does not answer: the two owner rules collide (power rule: "run the work on the Linux box";
   this request: no chunk to Linux). Default: Linux takes the **next whole unstarted chunk from the top of the
   block** (B25, then down) only while the Mac is on battery; the Mac resumes from the bottom when back on AC. Each such
   move is committed in the manifest before its launch and logged. A started chunk never moves.
5. **Watching:** a new watcher wakes the thread on: a FAILED marker on either machine, the `ON_BATTERY` marker, the
   Mac runner or guard gone, three ssh failures in a row (about 6 min), or the Linux runner ending (once, to record
   B26).
6. Unchanged: dispatch uses only completion, timing and availability, never game results; every Mac chunk is
   finalized, copied with sha256 and spot-checked on Linux; validity reads the reconciled manifest (`--manifest`).

## Projection
Mac remaining after B04: B05-B10 (320 deals) + B11-B25 (780 deals) = 1,100 deals, about 16 h at 44 min per 50 deals:
Stage B ends about 02:30-03:30 SGT 20 Nov. Under A1 it would have ended after about 58 h of Linux time (about
17:00 SGT 21 Nov).

## Question for the council
Q1: Are the mechanics in Change 1-6 sound and complete for the owner's decision (validity, manifest, power rule,
the collision default in 4, watching)?
