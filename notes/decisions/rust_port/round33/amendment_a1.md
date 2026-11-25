# Round 33 Step 1 amendment A1: one scoped verification round after build review r3 (DRAFT, 26 Nov 2026)

Drafted about 07:30 SGT 26 Nov 2026 by the Step 1 build-and-runs thread. It takes effect only when the Sol + Opus
council passes it (AGENTS.md "Autonomy": amendments go to the council), and its pass row is logged before the
verification round starts.

## What it changes

Pre-registration v3 section 12 allows a full fresh-Sol review of the high-impact code in **at most 3 rounds**. Round 3
(`advisor/round33_build_review_sol_r3.md`, review head 07ea191d0) returned FIX with five blocking findings:
1. a no-op restart can certify a failed output;
2. crash recovery can undercount active time (the ledger timestamp and the active total come from different moments);
3. admission trusts an I0 report's summary fields instead of its measured records;
4. the Linux cap is rounded up, Linux pauses are excluded from a wall-clock cap, the Linux eligibility test omits the
   Mac final write, and W may exceed the games;
5. the C2-O control shards are not authenticated against the recorded Stage C inventory.

Section 12 does not say what happens after a third FIX. This amendment adds exactly one more look, and fixes in advance
what follows from it.

**A1.1 One verification round (r4).** A fresh Sol (gpt-6.2-sol, high, normal speed) checks only:
- whether the code meets each of the five r3 properties, re-running r3's probes;
- any defect introduced by the r3-fix diff (`git diff 07ea191d0 <r4 head> -- scripts tests`);
- under r3's severity rule: blocking only if it can admit wrong evidence, move a gate, certify a capped or failed run,
  or let a run exceed its frozen cap undetected.
It does not re-review code that r3 found sound.

**A1.2 What a failed r4 leads to, fixed now.** If r4 reports any blocking finding, no evidence arm whose path the
finding touches launches on that code. The coordinator takes the finding, its proposed fix and the clock to the owner,
who chooses between (i) launching with the fix verified by its red test and the coordinator's check only, or (ii) leaving
the touched arms unresolved under prereg sections 4 and 7 (an unresolved (a) or (b1) stops the teacher). There is no
fifth round. A non-blocking r4 finding is logged and does not delay launch.

**A1.3 Clock trigger.** If r4 has not passed by 27 Nov 2026 12:00 SGT (04:00Z), the coordinator brings the state to the
owner at once, because (a) must start by about 23:30 SGT 28 Nov to leave room for (b1) and (b2) before the 72 h limit
(29 Nov 03:37 SGT).

**A1.4 Not changed.** Gate values, allocations, arms, caps, host rule, identity rules and the 72 h start limit stay as
frozen. The fixes implement the frozen text; where a fix chooses an interpretation, `build_design.md` records it.

## Interpretations the r3 fixes adopt (for the council to judge against v3)

- **Mac active time vs Linux wall time (section 7).** Mac caps count active Mac hours: monotonic time while the run's
  processes run, with explicit pauses (the watchdog's pause command) and system sleep excluded. Linux caps are in
  Linux wall hours: every second from launch to the final write counts, pauses included.
- **Crash recovery.** After a crashed watchdog segment, the unrecorded tail is charged as the resume wall time minus
  the last recorded tick's wall time (an upper bound: the old process group is confirmed gone at resume). A late resume
  therefore charges the downtime. A wall clock that went backwards refuses certification.
- **Linux eligibility.** "The Mac, at I0's Mac price and worker count, would finish the arm within its own cap"
  (section 7) is tested with the Mac fit formula including the final write: `games x price / W + games x
  finish / priced games <= Mac cap`. The Linux cap is `floor(Mac cap x Mac games/s / Linux games/s)` and the Linux fit
  must hold under it.
- **C2-O provenance.** Every C2-O shard file a formal check reads is hashed (decompressed bytes) and matched against
  `notes/decisions/disk/backup/shop26c/mac_archive_shop26c.sha256.gz` (the Stage C close-out inventory of the Mac
  archive), on either host.
