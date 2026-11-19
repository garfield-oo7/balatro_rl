# shop25 amendment A3 (ADOPTED, 19 Nov 2026): Linux takes chunks while the Mac cannot run

Status: **ADOPTED**, revision r3 (council PASS: Sol r3 AGREE, Opus r3 AGREE; `advisor/shop25_A3_{sol,opus}_r3.md`;
Opus r3 script notes R1-R4 taken in `stageB_scripts/claim.sh` and `watch4.sh`). Changes only A2 items 2, 4 and 5 (who may take an unstarted chunk, the no-answer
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
   the owner says the Mac is back, or a probe succeeds and the Mac reports `AC Power`);
   (b) the Mac is unreachable: `logs/mac_unreach` exists (written by the watcher after 3 failed probes) and a fresh
   `ssh mac true` (timeout 60 s) fails;
   (c) the Mac is on battery: the thread's question names the battery episode (its BATTERY event id); at the start, a
   fresh `pmset -g batt` sample shows battery, `power_events.log` shows the same episode still open (no AC event after
   it), no `PERMIT_BATTERY` for it, and the owner has said no or has not answered when the 5-minute timer fires. The thread
   asks first, as the MacBook power rule says; the log row records the owner's no or the timer expiry. A yes gives
   the Mac a `PERMIT_BATTERY` for that episode (A2 item 4) and Linux starts nothing new; a yes received before the
   Linux launch cancels that launch; a yes that comes after a Linux start still gives the Mac its permission for that episode, and the Linux chunk runs on.
   The Mac on AC keeps running its queue as under A2, wherever it is.
2. **Claims (the fence).** Linux runs only chunks it has claimed. A claim takes C = the highest-numbered row in the
   Mac queue `logs/queue_mac_A2.tsv` whose chunk has no Mac start evidence (so never a `mac2` rerun row, Opus r2 N1),
   and is made only while the Mac answers ssh. Only the thread edits that queue, one
   edit at a time, under `mkdir logs/queue_edit.lock` on the Mac. "Start evidence" for a row is any of: a
   `chunk B<j> start` line in `runner_mac.log`, `logs/chunk_B<j>.log`, or its out folder (the out folder alone is not
   enough: the panel creates it only at its first checkpoint, Opus r1 B1). The dispatcher writes the launch line right
   after it selects a row and before the panel starts, and it selects the first line of the queue file whose out
   folder is missing (line order, not chunk number; Opus r2 C1).
   1. Precondition (Opus r2 C1): in the current Mac queue file, the first line whose out folder is missing is not the
      claimed row, and that line's chunk (the witness W) has never started on the Mac (no `chunk B<j> start` line in
      `runner_mac.log`, no `logs/chunk_B<j>.log`, no out folder). The precondition check and the `mv` of step 2 run in
      one ssh command, chained with `&&`.
   2. Remove C: write the new queue file next to the old one, then `mv` over it (a reader sees the old file or the new
      one, never a mix).
   3. Re-check W after the `mv`: still no start evidence (Sol r2). Then W's out folder did not exist at any moment up
      to the `mv`, so any scan that read the old file stopped at W's line or an earlier one, never at C, however long
      it took to launch; every later scan reads the new file, which has no C. No timing assumption is needed.
   4. Wait more than one dispatcher pass (30 s) and check C: absent from the queue, no start evidence.
   5. Any failed or inconclusive check (including an ssh error) voids the claim: C goes back into the queue at its place
      (write-then-`mv`) and the manifest is unchanged.
   6. Manifest: C's owner becomes `linux`, out `out/B<k>_linux_<start>`; commit and push.
   Only then does Linux own C. The last unstarted row can never meet the precondition, so it always waits for the Mac. The Mac can never start a claimed row, so the two machines never play the same chunk,
   and no started chunk ever moves (no exception to A1 or A2 item 7 is needed).
3. **Reserve.** While A3 is in effect Linux holds exactly one claimed, unstarted row in reserve (first B25), so it has
   a fenced chunk to start even when the Mac is unreachable. When Linux starts its reserve row and the Mac answers,
   it claims the next highest row as the new reserve (item 2); an empty reserve is refilled
   when the Mac answers again, where item 2 allows the claim. Linux starts only claimed rows; with the Mac
   unreachable and no reserve left, Linux waits. A reserve row returns to the Mac (appended to its queue with
   write-then-`mv`; manifest owner back to `mac` and out back to `from_mac/B<k>_mac_<start>`, committed first) when the Mac is allowed to run and has no other
   unstarted row left; if the dispatcher has already exited (queue empty after `QUEUE_FINAL`), it is restarted by
   A2's launch steps (fresh `pmset` check, one dispatcher, lock).
4. **Launch on Linux.** `systemd-run --user --unit shop25-<chunk>-linux` running the unchanged `runner.sh` (W=8) over a
   one-row queue `logs/queue_linux_<chunk>.tsv`, so the chunk command is B26's (a rerun uses its own unit name,
   `shop25-<chunk>-linux2`, and its own queue `logs/queue_linux_<chunk>_2.tsv` naming `out/B<k>_linux2_<start>`, since
   `runner.sh` skips a row whose out exists; Opus r2 N2). A background wait wakes the thread when that unit stops
   being active (finished, failed or killed); the result is read from the DONE / FAILED markers, not the unit's exit
   code, which is 0 either way (Opus r2 N3). The launch row in the campaign log records which case of item 1 allowed it and
   its evidence (the `mac_away` words, the failed probe, or the `pmset` line and the owner's no or the timer), the
   manifest commit of the claim, and the time of the last Mac check. One Linux
   chunk at a time. A started Linux chunk always finishes on Linux. When it ends, Linux starts the next only if item
   1 holds then (fresh check).
5. **A failed or dead Linux chunk** (FAILED, or the unit gone without DONE): after confirming the unit is gone, the
   attempt is kept and recorded as its own manifest row with status `excluded`, and the chunk reruns whole on Linux
   as `out/B<k>_linux2_<start>` (its own row first), as A2 item 7 does for the Mac. The rerun starts only when item 1
   allows a Linux start; until then it waits on Linux (it stays Linux's, since it has started there).
6. **Watcher.** `watch3.sh` keeps its wake rules, with one change so recovery survives watcher restarts: after 3
   failed probes it writes `logs/mac_unreach` and wakes MAC UNREACHABLE only when it creates that file (and not while `logs/mac_away`
   exists; Opus r2 N4); a successful
   probe while `logs/mac_unreach` exists moves it to `logs/mac_unreach_cleared_<epoch>` and wakes MAC BACK. On MAC
   BACK the thread runs item 1's checks before Linux starts anything new. A FAILED marker of a recorded `excluded`
   attempt is listed in `logs/failed_ack` (one path per line), and the watcher's FAILED rule skips listed paths.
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

- r3 (after Sol r2, DISAGREE, `advisor/shop25_A3_sol_r2.md`): item 2's claim no longer rests on timing. A witness row
  below C is re-checked for start evidence after the queue replacement, which proves no scan could have selected C;
  queue edits are serialized under a lock; any inconclusive check voids the claim. Item 1(c) ties the answer, the timer
  and the fresh check to one battery episode, and a yes before launch cancels it. Item 3 refills the reserve on
  reconnect. Item 5's rerun waits for item 1.
- r3 also takes Opus r2 (AGREE on r2 with condition C1, `advisor/shop25_A3_opus_r2.md`): C1's precondition text,
  verbatim, in item 2.1 (line order; check and `mv` in one ssh command), with Sol r2's witness re-check as 2.3. N1
  target excludes rows with Mac start evidence; N2 rerun queue; N3 markers, not exit code; N4 watcher wake only on
  creating `mac_unreach`, and `failed_ack`; N5 `mac_away` clearing, returned reserve's out path, last row waits.

## Questions for the council
- Q1: Do items 1-7 keep Stage B valid and follow the MacBook power rule and A1/A2?
- Q2: Is the claim in item 2 exclusive (the Mac can never start a claimed row), and does the reserve in item 3 keep
  Linux useful during an outage without breaking it?
