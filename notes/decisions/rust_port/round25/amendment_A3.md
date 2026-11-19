# shop25 amendment A3 (PROPOSED, 19 Nov 2026): Linux takes chunks while the Mac cannot run

Status: **PROPOSED**, revision r2. Changes only A2 items 2, 4 and 5 (who may take an unstarted chunk, the no-answer
default on battery, and one watcher rule). Everything else in A1 and A2 stays: the dispatcher, its pause, the battery permission, the chunk
command, the manifest and the checks. Takes effect from the campaign-log row `amendment` that names this file's sha256,
after the council (Sol + Opus) passes it or after 3 rounds as the more conservative option.

## Why
The thread asked the owner (12:20 SGT): "While the Mac is away after about 16:00 SGT, should Linux work on chunks?
A (default): Linux takes nothing; the leftover work waits for the Mac on charge. B (recommended): Linux takes one whole
chunk at a time from the top (B25 down) only while the Mac is unplugged; the Mac resumes from the bottom on AC."
Owner, 19 Nov 2026 about 12:35 SGT (voice-typed, verbatim): "Yeah, the MacBook is away and connected to the AC power
then use Linux and let's say that the MacBook is available but not on charge to see my permission first before running
on my MacBook." The thread reads this as option B plus the standing ask-first rule: when the Mac is away, Linux works;
when the Mac is at hand but not on charge, ask the owner before it runs on battery. Which machine works is the owner's
decision; the council reviews only whether the mechanics keep Stage B valid and follow the standing rules.

## Facts (12:40 SGT, 04:40Z)
- Done and checked: B01-B06 (Mac, pulled, sha256 OK, spot checks clean) and B26 (Linux). B07 running on the Mac under
  `dispatcher.sh` (on AC). Unstarted: B08-B25, all in the Mac queue `logs/queue_mac_A2.tsv`, all owner `mac` in
  `round25/chunks.tsv`.
- Speed: Mac (W=12) about 44 min per 50-deal chunk; Linux (W=8) 3 h 07 min for B26.
- The dispatcher reads its queue file again before each launch and runs the first row whose out folder does not exist.
  On battery without a permission it pauses its running chunk (SIGSTOP to the group) or holds between chunks; it never
  moves a chunk. The Linux job copy is at the launch head (d02654fca) that played B26; `runner.sh` is unchanged.
- The watcher (`watch3.sh`) wakes the thread on a BATTERY event, MAC UNREACHABLE (3 failed probes, suppressed while
  `logs/mac_away` exists) and MAC BACK.

## Change
1. **When Linux may start a chunk (eligibility, checked fresh at each start).** Linux starts a chunk only when, at that
   moment, one of these holds, and the start's launch row records which one and its evidence:
   (a) the owner has said the Mac is away (the thread keeps `logs/mac_away` on Linux, with the owner's words, until
   the owner says it is back or the Mac answers on AC at home);
   (b) the Mac is unreachable: `logs/mac_unreach` exists (written by the watcher after 3 failed probes) and a fresh
   `ssh mac true` (timeout 60 s) fails;
   (c) the Mac is on battery: a fresh `pmset -g batt` sample shows battery, the dispatcher's current episode has no
   accepted `PERMIT_BATTERY`, and the owner has said no or has not answered when the 5-minute timer fires. The thread
   asks first, as the MacBook power rule says; the log row records the owner's no or the timer expiry. A yes gives
   the Mac a `PERMIT_BATTERY` for that episode (A2 item 4) and Linux starts nothing new; a yes that comes after a
   Linux start still gives the Mac its permission for that episode, and the Linux chunk runs on.
   The Mac on AC keeps running its queue as under A2, wherever it is.
2. **Claims (the fence).** Linux runs only chunks it has claimed. A claim takes the highest-numbered row still in the
   Mac queue `logs/queue_mac_A2.tsv` and is made only while the Mac answers ssh:
   1. Precondition: at least one other row below it in the queue has never started on the Mac (no `chunk B<j> start`
      line in `runner_mac.log`, no `logs/chunk_B<j>.log`, no out folder; the out folder alone is not enough, since the
      panel creates it only at its first checkpoint, Opus r1 B1). The dispatcher scans only between chunks and launches
      the first row (lowest number) whose out folder is missing, so a scan of the old queue file can never pick the
      claimed row.
   2. Remove the row: write the new queue file next to it, then `mv` over it (a reader sees the old file or the new
      one, never a mix).
   3. Wait more than one dispatcher pass (30 s), then verify on the Mac: the row is absent from the queue; no
      `chunk B<k> start` line in `runner_mac.log`, no `logs/chunk_B<k>.log`, no `out/B<k>_mac_<start>`. If any check fails, the row goes back to the Mac (a started
      chunk never moves, A1 and A2) and the claim is void.
   4. Manifest: that row's owner becomes `linux`, out `out/B<k>_linux_<start>`; commit and push.
   Only then does Linux own the row. The Mac can no longer start a claimed row, so the two machines never play the
   same chunk, and no started chunk ever moves (no exception to A1 is needed).
3. **Reserve.** While A3 is in effect Linux holds exactly one claimed, unstarted row in reserve (first B25), so it has
   a fenced chunk to start even when the Mac is unreachable. When Linux starts its reserve row and the Mac answers,
   it claims the next highest row as the new reserve (item 2). Linux starts only claimed rows; with the Mac
   unreachable and no reserve left, Linux waits. A reserve row returns to the Mac (appended to its queue with
   write-then-`mv`; manifest owner back to `mac`, committed first) when the Mac is allowed to run and has no other
   unstarted row left; if the dispatcher has already exited (queue empty after `QUEUE_FINAL`), it is restarted by
   A2's launch steps (fresh `pmset` check, one dispatcher, lock).
4. **Launch on Linux.** `systemd-run --user --unit shop25-<chunk>-linux` running the unchanged `runner.sh` (W=8) over a
   one-row queue `logs/queue_linux_<chunk>.tsv`, so the chunk command is B26's (a rerun uses its own unit name,
   `shop25-<chunk>-linux2`). A background wait wakes the thread
   when that unit stops being active (finished, failed or killed). The launch row in the campaign log records which case of item 1 allowed it and
   its evidence (the `mac_away` words, the failed probe, or the `pmset` line and the owner's no or the timer), the
   manifest commit of the claim, and the time of the last Mac check. One Linux
   chunk at a time. A started Linux chunk always finishes on Linux. When it ends, Linux starts the next only if item
   1 holds then (fresh check).
5. **A failed or dead Linux chunk** (FAILED, or the unit gone without DONE): after confirming the unit is gone, the
   attempt is kept and recorded as its own manifest row with status `excluded`, and the chunk reruns whole on Linux
   as `out/B<k>_linux2_<start>` (its own row first), as A2 item 7 does for the Mac.
6. **Watcher.** `watch3.sh` keeps its wake rules, with one change so recovery survives watcher restarts: after 3
   failed probes it writes `logs/mac_unreach` (and wakes MAC UNREACHABLE unless `logs/mac_away` exists); a successful
   probe while `logs/mac_unreach` exists moves it to `logs/mac_unreach_cleared_<epoch>` and wakes MAC BACK. On MAC
   BACK the thread runs item 1's checks before Linux starts anything new.
7. **Checks unchanged.** Linux outputs stay on Linux under `out/`, finalized with `finalize_panel.py` and spot-checked
   as B26 was. Validity reads the reconciled manifest (`shop25_check.py validity --manifest round25/chunks.tsv`): one
   `done` row per chunk, every superseded attempt its own `excluded` row with its own out path, every deal
   964000-965249 exactly once; the results list is built from the `done` rows, with the A1 sizing record and its
   `--council-confirmed` reference. Dispatch uses only availability, power and completion, never game results.

## Revisions
- r2 (after Sol r1, DISAGREE, `advisor/shop25_A3_sol_r1.md`): B1, the claim is now exclusive before any reassignment
  (item 2: removal from the Mac queue under a precondition that the dispatcher cannot pick the row, verified, and the
  manifest only after) and the outage case uses only a row fenced in advance (item 3, reserve); the collision rule
  is gone. B2, eligibility is checked fresh at every start and logged (item 1), and MAC BACK survives watcher
  restarts (item 6). Should-fixes: item 7 (superseded attempts, results list), item 4/5 (wake on the unit stopping).
- r2 also takes Opus r1 (DISAGREE, `advisor/shop25_A3_opus_r1.md`): B1, the queue row is removed and checked (after a
  wait longer than a dispatcher pass, by launch line, chunk log and out folder) before the manifest changes or Linux
  launches (item 2); with that fence a Mac duplicate cannot occur, so no exception to "a started chunk never moves" is
  needed and a failed check voids the claim. S1 item 6; S2 items 4-5 (unit stop wakes, rerun unit name); S3 moot under
  the fence; S4 the launch row's evidence (item 4); S5 a late yes (item 1c).

## Questions for the council
- Q1: Do items 1-7 keep Stage B valid and follow the MacBook power rule and A1/A2?
- Q2: Is the claim in item 2 exclusive (the Mac can never start a claimed row), and does the reserve in item 3 keep
  Linux useful during an outage without breaking it?
