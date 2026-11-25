# Round 33 Step 1 plan council: brief round 2 (both seats)

Written 26 Nov 2026 by the Round 33 thread. Rules as in `round33/plan_brief.md` (same limits, same conservative-text
rule: the text that stops the teacher or leaves a readout unresolved sooner). Round 1 notes:
`advisor/round33_plan_{sol,opus}_r1.md` (both DISAGREE; compatible).

## What changed

`notes/decisions/rust_port/round33/step1_prereg.md` is now **v2 DRAFT**; its changelog at the top lists each change and
its source seat. `facts/step1_facts.md` has an appended "Corrections after plan council r1" section. A fresh Opus child
applied both seats' blocked items (stricter text where both spoke): I3 exact; I2/I4 prefix at the first scripted
event; Sol's Q1/Q2/Q5/Q6/Q7/Q9/Q10/Q11 texts; caps enforced by a watchdog on the run host through the final write;
non-chosen-pair readout dropped; b1 repriced from the end-to-end RAO minus AO time.

Done since: host ids read (coordinator, 26 Nov about 03:25 SGT): Mac `IOPlatformUUID` 0C954A82-D967-5DA6-9D85-A6A71A8941BC;
Linux `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8. The Mac was on AC power and idle.

## Open points for this round

1. **The Linux route cannot finish (b1) or (b2) with the pinned Q5 references.** Sol's conversion gives the Linux
   run (Mac cap x Mac games/s) games: about 14,560 for b1 (needs 15,000) and about 7,330 for b2 (needs 7,500). v2
   section 9 says so. Proposed text (coordinator): **the Mac is the launch host for (a), (b1) and (b2). I0 measures the
   Mac's games/s at the launch worker count for each arm, and those measured values replace the pinned references in
   the cap conversion; they are logged before launch. If the power rule keeps the Mac unavailable, an arm may run on
   Linux only when the converted cap covers its full game count at I0's measured Linux rate; otherwise it waits for the
   Mac, and an arm not started within 72 h of the freeze is unresolved.** Accept, or give your text.
2. **Q5's b1 reference (11/6.8 games/s) is no longer the conservative end** after the reprice (upper about 7.2
   worker-s per game). Under point 1 it is only a fallback. Say whether it should change.
3. **A chosen-pair mask rejection stops the run** (v2 makes it a run-stopping assertion; stricter than either seat's
   words; Sol's Q1 clause about a mask-rejected chosen pair is kept but cannot arise in a resolved run). Accept or
   change.

## What each seat writes

Check v2 against your round 1 note: is each of your blocked items applied as you meant it? Then points 1-3. Note
anything in v2 or the facts corrections you checked and found wrong. Short: a vote.

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_plan_sol_r2.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_plan_opus_r2.md`

End with exactly one line `VERDICT: AGREE` (v2 plus points 1-3 as proposed, or with only non-blocking notes) or
`VERDICT: DISAGREE` (replacement text for each blocked item).
