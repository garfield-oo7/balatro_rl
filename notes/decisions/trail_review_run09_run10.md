# Independent trail review: run09 and run10 campaign (24 Oct 2026)

Reviewer: a sub-agent that did not do the work. It read the log, the three pre-registrations, data/,
entries 30 to 32, the README rows and the advisor notes. It grepped both transcripts (cb35796b, 81114895)
and recomputed the paired numbers from `data/jackdaw_ca0c061/per_seed.csv`. It ran one read-only checkpoint
comparison. It did no edits apart from this file and ran no training or panels.

## Attention

1. **Entry 31 and the README run09m row claim something the data contradict.** They say that at 2M arm B is "already at run07's final level with C (no measured difference on any of the five pairs)". In fact run09m_s2@2M+C minus run07_s2+C is -0.61 +/- 0.39, with the interval [-1.00, -0.22] wholly below zero. The entry's own table prints -0.61.
2. **"A true effect above about +0.3 is unlikely" is too strong** (row 2026-10-23T21:27:19Z, entry 32, README). The +0.07 +/- 0.23 interval covers only panel-seed noise for these eight particular copies. Across copies, sd is 0.25 (run10, 5 copies) and 0.27 (run07, 3 copies), which gives a recipe-level SE of about 0.19, so the interval is roughly +/-0.38, and wider with so few copies. The frozen rule needs every one of five intervals of about 0.4 on one side of zero, so "no measured difference" cannot be read as "no effect".
3. **Pre-registered readouts that were never reported, and no row says they were dropped.**
   - run10 readout 4 (run10 against run09's arms) is missing, although the owner's "run all" decision (2026-10-23T15:53:59Z) names it. run10_s4 minus run09m_s4 is -0.43 +/- 0.39.
   - run09 readout 1 (arm B against arm A) appears only in an advisor note.
   - Arm A's readouts 3, 4 and 6 (board-matched, failure bands, 2M + C) never ran. Amendment 2 (2026-10-20T15:11:02Z) does not say they are dropped.
4. **The published copies are stale.** Rows 2026-10-23T23:55:24Z and 2026-10-24T11:29:50Z recorded the remaining readouts, but commit 661d911 updated only data and the log. As a result:
   - Entry 32 is still titled "Interim" and says the failure bands and the overflow count are "still running".
   - The README run10 row says "mechanism readouts running".
   - The README run09m row says "board-matched readout pending".
5. **Amendment 1 (2026-10-20T01:06:38Z, arm A at lr 1e-4) changed the recipe without the owner's approval.** The transcript holds only passive "yours to veto" notes (02:33Z, 07:50Z, 12:48Z). There was no question and no owner reply, unlike amendments 2 to 4, which each have an AskUserQuestion answer. AGENTS.md says "ask before an experiment decision". The learning rate was also chosen on seed 1, which then became the arm's only seed.
6. **run10's secondary readouts all lean slightly negative, and a skim of entry 32 will miss it.**
   - Own shop, greedy, paired: -0.17 / -0.01 / -0.28 / +0.10 / -0.14. Entry 32 does not report these.
   - Sampled: 4 of 5 negative.
   - 2M + C: 4 of 5 negative.
   - Board-matched, sampled: -1.0 +/- 0.9, which excludes zero.

   Each one was explained away on its own (row 2026-10-24T07:18:11Z: "mostly run07_s2"). None is a result, but taken together the data say "no gain, with a small lean down", not just "no difference".
7. **An agent session from another project relaunched the campaign** after the T3 kill and restarted run09m_s3 from step 0, instead of the pre-registered resume (2026-10-20T05:42:25Z). The thread logged "no amendment needed" and supported it only with a determinism claim it had not checked. I checked it: the killed run and the restarted run have identical tensors at 100k, 150k and 200k (13 of 13 equal), so the claim holds. The owner should still know that an outside agent acted on the box.
8. **The box sat idle for 29 h after the 22 Oct reboot** before anyone noticed (2026-10-23T15:47:25Z). Amendment 5 was written about a minute after the resume took effect.

## Supporting detail

**Checked and confirmed (no flag).**
- Every verdict number in rows 2026-10-20T14:58:36Z (arm B), 16:58:11Z (arm A) and 2026-10-23T21:25:06Z (run10), and in run10_verdict.txt, recomputes exactly from per_seed.csv.
- These also recompute exactly: the step 0 gaps (+1.88/+1.35/+1.71), run10@2M+C, the sampled pairs, the copies-mean (+0.068 +/- 0.232), the lookahead lead (+1.58), the Ante 5+ ranges and the menu weights in data/training_curves.csv.
- The speed-up bit-identity (2026-10-21T01:37:42Z) is shown in the transcript: the fixture checks at 01:22Z to 01:35Z print "IDENTICAL: all 248 states", including under SCORE_GUARD and the independent rng. At 01:31Z: "13 policy tensors; 0 differ". The training check used `--n-envs 2`, not 8.
- Also shown in the transcript:
  - The merge check: "identical after merge: True" on all three CSVs at 20:53Z.
  - The sampled-row count: 124 greedy rows before and after, confirmed by me in git (b9a091b against bdeda0e).
  - "50 of 50" against per_seed.csv (23:57Z).
  - The test suite: 115 passed and 120 passed.
  - The "3870 of 3870" summary line.
- Amendments 2, 3 and 4 have owner answers in AskUserQuestion: 2026-10-20T15:10Z, 2026-10-21T01:08Z, and 09:25Z to 09:30Z. Amendment 4 was approved before any run10 panel result existed.
- The shop C threshold note `econ_discount 0.5` on the new +C rows is used only by stage 2 (scripts/scripted_shop.py:479), as row 2026-10-20T17:07:16Z says.

**Item 1.** For run09m@2M+C minus the paired run07+C:

| Seed | Difference | Interval |
|---|---|---|
| s1 | +0.13 | +/-0.44 |
| s2 | -0.61 | +/-0.39 |
| s3 | -0.26 | +/-0.40 |
| s4 | +0.05 | +/-0.48 |
| s5 | -0.38 | +/-0.42 |

The pre-registered rule still gives "no measured difference", because not all five intervals fall on one side. The fault is the sentence "on any of the five pairs". "The last 3M added +0.13 to +0.48" is correct.

**Item 2.** Per-copy +C means:

| Recipe | Copy means | sd |
|---|---|---|
| run10 | 11.38 / 11.76 / 11.14 / 11.71 / 11.56 | 0.25 |
| run07 | 11.21 / 11.74 / 11.38 | 0.27 |
| run09m | 11.52 / 11.53 / 11.60 / 11.56 / 11.49 | 0.04 |

The SE of the recipe-level difference is sqrt(0.25²/5 + 0.27²/3), about 0.19.

Entry 32's claim that "the two no-ops did not widen the spread (0.25 against 0.27)" rests on 5 copies against 3. run09m, with no seed prefix, spread only 0.04, so the spread comparison cannot be read either way.

**Item 3.** On the same pairing, run10+C minus run09m+C is:
- run10_s1: -0.13 +/- 0.39
- run10_s3: +0.16 +/- 0.40
- run10_s4: -0.43 +/- 0.39
- run10_s5: +0.22 +/- 0.39
- run10_s6 (against run09m_s5): +0.08 +/- 0.34

run10_s1 minus run09_s1 (arm A) is +0.97 +/- 0.50. Neither result is in the notebook. Arm B minus arm A on seed 1 (-1.10) appears only in advisor/run09_armA_s1.md.

**Item 5.** The pick rule for amendment 1 was stated before the diagnosis runs (row 2026-10-20T00:51:47Z), which is good. But the change itself is a recipe change, and the owner was never asked about it.

**Board-matched gate arithmetic (minor).** 3870 = 3 x 893 + 595 + 596. run10_s1 and run10_s3 skip the fatal blinds of run07_s1 and run07_s3. This carries over run07's "other two seeds" self-exclusion, keyed on the seed number, and has no reason in a cross-recipe pass. About 300 blinds are missing for each of those two players. The pooled share is still paired per blind, so the gate is real, but the missing blinds are not documented.

**Pairing (minor).** Entry 32 notes that seeds sharing a run07 partner correlate at 0.54 to 0.56. The same caveat applies to run09m (s4 and s5 share s1 and s2) but is not stated in entry 31.

**Process rows the owner already knows about.** The readouts were not scheduled (2026-10-23T15:52:29Z), and the notebook went four days without an entry (15:53:43Z). Both are disclosed as post-mortems, with protocol fixes.
