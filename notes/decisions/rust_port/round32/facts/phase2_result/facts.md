# Round 32 Phase 2 result: coordinator facts (26 Nov 2026)

Gathered after the run, before the fresh Sol result review. None of these numbers enters a gate; the statuses come
only from the frozen stage 2b estimator. Advisor round: the built-in advisor tool (Fable), after the run.

## 1. The run and the scoring

- Mac scoring run, launched 23:12 SGT 25 Nov, exit 0 at 01:33 SGT 26 Nov, status complete: 1,075 finished, 0 missing,
  5 refused work units (the 5 prepare refusals: 4 private history, 1 reconstruction gap). D 128 at the full caps (600
  loss and 600 clear slots on 1,080 positions). About 2 h 21 min charged of the 6 h cap (timing 61 s included).
- Outputs copied to Linux by explicit file list (1,100 files, 125 MB), sha256 all OK
  (`results/phase2_mac_b.SHA256SUMS`).
- Scored with the frozen stage 2b (`scripts/` identical to `46544e0ba` in the working tree and at HEAD). A rerun from a
  clean `git archive 46544e0ba` export gives the same estimate, sha256 `fa5603e5c2ec...fd4a7e`
  (`results/phase2_estimate.json.gz` is its gzip).

## 2. Statuses

All 8 late rules (K1, K2, K4, K5, K7, K9, K11, K12) are **unresolved**, reason "unvalidated horizon": no target cell
validated, so E is unavailable and no direct pilot is eligible. Mid and early rows stay unresolved; K3, K6, K8, K10
stay failed (Phase 1). Table: `results/phase2_rule_table.md`, `data/round32_phase2_rule_table.tsv`.

## 3. Why no cell validated: two causes

Pooled AUC per cell (identical for every rule; bounds are A7 item 7's, the point over scored pairs only):

| Cell | Pooled AUC point | Bounds | Observed / possible support (clear, loss) | Best-case lower bound |
|---|---:|---|---|---:|
| A7-Small | 1.000 | [0.009, 1.000] | 7/633, 3/16 | 0.009 |
| A7-Big | 0.885 | [0.008, 0.999] | 30/517, 30/75 | 0.009 |
| A7-Boss | 0.961 | [0.011, 1.000] | 24/363, 50/103 | 0.011 |
| A8-Small | 0.777 | [0.006, 0.998] | 12/359, 1/4 | 0.007 |
| A8-Big | 0.655 | [0.014, 0.993] | 27/341, 11/17 | 0.022 |
| A8-Boss | 0.756 | [0.640, 0.830] | 105/105, 126/130 | 0.954 |

"Best-case lower bound" (`best_case.py`, a diagnostic that replaces the frozen concordance with 1 for every non-missing
pair) is the most the lower bound could have been at this allocation with perfect separation. The gate is 0.70.

- **Five cells could never validate at the frozen allocation.** Their possible clears are mostly in zero-allocation
  strata (the saturated winner reserves of K2, K4, K5, K7 and K11 took every clear slot at the Ante 8 Boss, as the
  roster warned). Zero-allocation units are missing comparisons in [0, 1], so even perfect separation leaves the
  lower bound at 0.007-0.022. This outcome was fixed before launch; see the post-mortem below.
- **A8-Boss was the only live cell, and it missed.** Its point AUC is 0.756 (bootstrap 0.677-0.822), but its lower
  bound is 0.640. About 4.6% of the pair weight is missing units (best case 0.954); the rest of the gap comes from the
  within-unit score ends: control draws that ended "unreconstructable preview" (about 5% of control cell results) or
  "private history" (1-10%, rule-dependent) leave each unit's score a range, and A7 item 7 takes the worst end. So
  A8-Boss failed the 0.70 gate on missing-draw width, not on a weak signal.

## 4. Did the treatment act?

Per rule, over all 128-draw pairs (bank A and B): the share of pairs whose cell results differ between arms, and the
treatment's recorded refusals (the rule's action refused at the anchor, RR78 or first action).

| Rule | Pairs | Results differ | Treatment refusals |
|---|---:|---:|---:|
| K1 | 29,696 | 7.4% | 5,016 RR78 (16.9%) |
| K2 | 40,960 | 3.1% | 256 first action (0.6%) |
| K4 | 40,960 | 1.5% | 4,479 RR78 (10.9%) |
| K5 | 40,960 | 2.6% | 768 first action (1.9%) |
| K7 | 40,960 | 2.0% | 768 first action (1.9%) |
| K9 | 34,048 | 5.1% | 256 first action (0.8%) |
| K11 | 40,192 | 4.6% | 14,344 RR78 (35.7%) |
| K12 | 7,424 | 9.0% | none |

The rules acted, but their actions changed a blind's outcome in only 1.5-9% of paired draws. Small per-cell changes
are therefore expected, and they are not measured effects: with no validated cell, every per-cell change and every W
bound is a readout only. The W bounds (0.10-3.47 win-rate points) are large because the Ante 8 Boss did not validate,
so every triggered winner counts as a full loss; the scored-only W is 0.0008-0.06.

## 5. Post-mortem: the five-cell outcome was knowable before launch

The frozen roster said the saturated winner reserves "supply clear observations only at the Ante 8 Boss. Their other
target cells cannot validate at this allocation." The design still spent its budget there, and nobody computed the
best-case lower bound per cell before the freeze. A pre-launch check of that number would have shown that only A8-Boss
could validate, so Phase 2 could at best resolve the Ante 8 Boss reach of each rule. Lesson for the next same-state
design: compute each cell's best-case AUC lower bound at the frozen allocation before the freeze, and either
re-allocate or narrow the targets to cells that can validate.
