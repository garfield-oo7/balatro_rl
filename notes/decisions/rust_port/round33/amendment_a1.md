# Round 33 Step 1 amendment A1 v2: one scoped verification round after build review r3 (DRAFT, 26 Nov 2026)

**v2 (about 08:10 SGT 26 Nov).** Folds in council round 1: `advisor/round33_a1_sol.md` (DISAGREE, points 2, 4, 5) and
`advisor/round33_a1_opus.md` (DISAGREE, points 1, 2; notes 3, 6, 7, 8, 10). Where the seats differed on what follows a
failed r4, the more conservative text is taken (AGENTS.md Autonomy): no launch route after a failed r4 (Sol), and the
arms' status comes through section 7's 72 h clause (Opus).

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
- under this severity rule: blocking if it can admit wrong evidence, move a gate, certify a capped or failed run,
  let a run exceed its frozen cap undetected, or refuse, cap or leave unresolved a run or arm that v3 admits.

It does not re-review code that r3 found sound. A defect r4 finds outside this scope that meets the severity rule is
still blocking under A1.2. r4 records the exact reviewed head and which arms each finding blocks. Evidence launches only
at the r4 head, or at a head whose `scripts/`, `native/` and `tests/` equal it. The Sol settings (high, normal speed)
follow the owner's 24 Nov 2026 global rule, which supersedes the project AGENTS.md's 12 Nov xhigh/priority text.

**A1.2 Disposition after r4.** If r4 reports a blocking finding, it is logged, and no evidence arm that depends
on the affected path launches under A1. Those arms cannot start within section 7's 72 h clause, so they are unresolved
under it (an unresolved (a) or (b1) stops the teacher, Q4); the council cannot authorise a launch on that code. An
unaffected arm may proceed only if its own prerequisites, the section 8 order and the original start deadline permit it.
The disposition is reported to the owner. There is no fifth round. Non-blocking findings are logged, and launch
proceeds under the frozen launch checks.

**A1.3 Clock trigger.** If r4 has not passed by 27 Nov 2026 12:00 SGT (04:00Z), the coordinator brings the state to the
owner at once, because (a) should start by about 23:30 SGT 28 Nov to leave room for (b1) and (b2) (a planning time, not a new limit; the only
limit is section 7's 72 h clause, 29 Nov 2026 03:37:48 SGT). Actual slack is computed after I0 pricing, leaving room
for section 8's between-arm checks. Timing pressure grants no launch authority.

**A1.4 Not changed.** Gate values, allocations, arms, caps, host rule, identity rules and the 72 h start limit stay as
frozen. The fixes implement the frozen text; where a fix chooses an interpretation, `build_design.md` records it.

## Interpretations the r3 fixes adopt (for the council to judge against v3)

- **Mac active time vs Linux wall time (section 7).** Mac caps count elapsed time while the run's processes run,
  summed over resumed segments, excluding verified process-group pauses and system sleep. The watchdog records planned
  pauses (its pause command). If an out-of-band pause is discovered, it is reconciled from reliable timing evidence or
  certification is refused; the build charges any stop the watchdog did not itself perform as active time and logs it.
  Linux caps count elapsed wall time from launch through the final write, including pauses and sleep.
- **Crash recovery.** The active total and the recovery timestamp are persisted from the same sample before any delayed
  ledger write. After confirming the old process group is gone, the elapsed interval from the last trustworthy sample
  to resume is charged using a clock that bounds elapsed time across the interval, including sleep (Mac
  `clock_gettime(CLOCK_MONOTONIC)`, Linux `CLOCK_BOOTTIME`, both within one boot, identified by `kern.boottime` or
  `/proc/sys/kernel/random/boot_id`). Wall timestamps are used only with evidence that their difference is an upper
  bound. The charge is rounded up. If a bound cannot be established (for example a reboot between the last sample and
  resume, or a clock reading that went backwards within that interval), certification is refused.
- **Linux eligibility.** "The Mac, at I0's Mac price and worker count, would finish the arm within its own cap"
  (section 7) is tested with the Mac fit formula including the final write: `games x price / W + games x
  finish / priced games <= Mac cap`. The Linux cap is `floor(Mac cap x Mac games/s / Linux games/s)` and the Linux fit
  must hold under it. The cap is floored to whole seconds. The Mac fit test applies when a Mac I0 price exists;
  with no Mac report, (a)'s pinned route (section 7, r2 F8) is unchanged and the Linux fit carries the final write.
- **C2-O provenance.** Every C2-O shard file a formal check reads is hashed (decompressed bytes) and matched against
  `notes/decisions/disk/backup/shop26c/mac_archive_shop26c.sha256.gz` (the Stage C close-out inventory of the Mac
  archive), on either host, by the canonical inventory path without a compression suffix. The inventory's own sha256
  (fff2b88a...) is pinned in `round33_step1.py`, and the files read for each copy must be exactly the inventory's set
  for that copy. The coverage is formal I0 selection and comparison, I1, I2, I4 and gate 3, with the same-bytes binding
  kept.
