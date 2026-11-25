# shop26 Stage C1 result and route (25 Nov 2026, run thread)

Interim until the fresh Sol review of this file (`advisor/shop26_stageC_c1_result_sol.md`) agrees.

## Sources
- Frozen prereg `shop26/stageC_prereg.md` (sha256 d2e8fd03...), sections 5.1 (route), 5.3, 5.4.
- Cohort receipt `jobs/shop26c/out/c1/official/c1_cohort.json` on the Mac, sha256
  `c2e4bdc148fecdb71c464521440c99bea22064be70041cddb8d15e384921e5b8` (second copy, sha256 checked:
  Linux `~/balatro_backup/from_mac/shop26c/c1_official/`). Complete; all nine cells 2,000 deals (1,000 per block),
  valid; O and OT "counted"; `ao_check` PASS on each shard and on the union.
- Readout `c1/readout/c1_readout.txt` and `.json` (script `stageC/readout/c1_readout.py`, 98a58ed65).
- Probes `c1/probes/{took,stayed}_s{1,2,3}.json` (identical when re-run in the official venv).
- Recorded rows `data/jackdaw_0.2.3/shop26c/C1/` (record route from the cohort receipt; large CSVs gzipped).

## The lines

| Line | O | OT |
|---|---|---|
| Cohort (route 1) | counted | counted |
| (no collapse), arm mean blinds minus P's, pooled | +0.434: PASS | +0.101: PASS |
| (games), per lineage s1 / s2 / s3 | fail / fail / pass: **FAIL** | pass / pass / pass: **PASS** |
| (took), median at update 195 >= 0.05 | n/a | 0.0086 / 0.0135 / 0.0337: FAIL |
| (stayed), final >= 0.01 and >= 10 x P | n/a | 9.5e-5 / 1.2e-5 / 1.6e-4: FAIL (10x passes, 0.01 fails) |
| (kept): Blueprint acquisitions, pooled | 21: under 30 | 50 |
| (kept): sold within one blind <= 25% | 1 of 21 (4.8%) | 14 of 50 (28.0%): fails |
| (kept): live share of Blueprint blind entries >= 50% | 151/158 (95.6%) | 174/188 (92.6%) |

(games) detail, acquisitions per 1,000 games and live Blueprint blind entries per 1,000 games, candidate vs matched P:
- O: s1 4.0 vs 4.5 and 19.0 vs 16.0 (fails on acquisitions); s2 1.5 vs 1.5 and 18.5 vs 18.0 (fails: equal is not more);
  s3 5.0 vs 2.0 and 38.0 vs 11.5 (passes).
- OT: s1 8.5 vs 4.5 and 30.5 vs 16.0; s2 6.5 vs 1.5 and 20.5 vs 18.0; s3 10.0 vs 2.0 and 36.0 vs 11.5 (all pass).

## The route (prereg 5.1, in order)

**O.**
1. Cohort counted.
2. (no collapse) passes: no HARM.
3. (games) fails: **NO BUYING CHANGE.** The next step is plan section 4's diagnosis order: training exposure, then the
   implementation, then the feature. Training exposure was low: O bought 1.3 and picked 1.7 Blueprints per 100k training
   steps, against P's 1.6 and 1.6.
4. Teacher lines: not applicable.
5. Keeping: not reached. Descriptively, 21 acquisitions is under 30, so it would be HOLD.

O gets no conditional C2. **C2-O is eligible** (prereg 5.4: a complete, valid O and P cohort whose measured
(no collapse) line passes, whatever O's mechanism verdict). The O blinds reading is in 5.4 below.

**OT.**
1. Cohort counted.
2. (no collapse) passes: no HARM.
3. (games) passes in all three lineages. That pass is OT's buying result: **OT buys more Blueprints and enters more blinds
   with a live Blueprint than P.**
4. (took) fails in all three lineages: the teacher claim is **"did not take"** (plan section 4's diagnosis). This blocks
   conditional C2 for OT. OT's (games) result stands as reported.
5. Keeping: the route reads step 5 only "with the applicable lines above passed". Step 4 failed, so the keeping route,
   including BOUGHT, NOT KEPT and a K1 arm, is not triggered by the rule. Descriptively, (kept) was measured (50
   acquisitions) and its sale line fails, at 28.0% against at most 25%; the live-entry line passes.
   - Of the 14 sales within one blind, 13 sold a Blueprint whose target on the actual order was nothing, so it copied no
     joker at the moment of sale. 8 of the 14 would have had a live target under an immediate AO1 exit.
   - That fits the owner's R2-2 habit: sell a Blueprint that copies nothing, keep one that copies a strong joker. It is
     descriptive, not a gate.

**Joint.** No arm reaches PASS, so there is **no conditional C2**. The scheduled family is **C2-O alone**, tested at alpha
0.05 (prereg 5.4 joint rule). It is recorded here, and in the log, before the first C2 lane.

## Blinds (prereg 5.4, descriptive for the trained copies)

Equal-lineage mean of per-lineage paired differences on the 2,000 fixed deals, with a paired deal-cluster bootstrap 95%
interval (deals resampled jointly across lineages, copies fixed):

| Contrast | s1 | s2 | s3 | Mean [95%] |
|---|---|---|---|---|
| O - P | +0.372 | +0.151 | +0.778 | **+0.434 [+0.307, +0.561]** |
| OT - P | -0.080 | +0.066 | +0.316 | +0.101 [-0.022, +0.224] |
| OT - O | -0.452 | -0.086 | -0.463 | -0.333 [-0.457, -0.206] |

Wins, 6,000 games per arm (descriptive): P 103 (1.72%), O 139 (2.32%), OT 131 (2.18%).

What this does and does not mean:
- These are three trained copies per arm on fixed deals. The interval counts deal noise only and treats the copies as
  fixed. Copy-to-copy spread at +1M steps has been large in this project (shop19 copy sd about 0.14-0.24). So O's
  +0.43 is a strong hint, not a verdict.
- C2-O is the pre-registered verdict for O's blinds: 30 new copies, 2,000 new ordinary deals, copies as the unit.
- O does not buy more Blueprints, so its gain, if real, must come from elsewhere. That is in line with AO1 reordering
  every board from Ante 1 during training, which changes what PPO sees in every game, not only copier games.
- OT - O is negative in every lineage. The teacher bought more Blueprints and cost blinds against O. This is descriptive
  (one copy per lineage), and it does not isolate why.

## Opportunity readout (prereg 5.3, descriptive)

First eligible Blueprint offer per copy-deal, buy share with Wilson 95%, all "adequate" (100 or more per arm):

| Arm | Opportunities | Bought | Share [95%] |
|---|---|---|---|
| P | 406 | 12 | 0.030 [0.017, 0.051] |
| O | 473 | 19 | 0.040 [0.026, 0.062] |
| OT | 413 | 42 | 0.102 [0.076, 0.135] |

## Engine-build check (descriptive)

The first evaluation ran on the local `scoreapi` jackdaw build, and the close refused it (log 23:24:30Z). Compared per
deal after the official close, all 18,000 games are identical on both builds: blinds, wins, steps and every recorder
stream.
