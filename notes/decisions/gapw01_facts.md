# gapw01: facts gathered before the pre-registration (28 Oct 2026)

Gathered by the gapw01 thread (owner's global instruction: facts first, with evidence, then an advisor plans). Every
figure below was measured here; the scripts are named, the rows are in `notes/decisions/gapw01_campaign.tsv`.

## 1. The training data and its value gaps (`runs/teacher01_data`, 435 TEACH games)
- 17,527 hand decisions; 11,001 searched (both `v_play` and `v_discard` recorded); 5,112 ties (4,164 with both at
  1.0); 5,889 non-ties, discard better on 73.5%. The advisor's figures (`advisor/next_after_slot01.md`) are confirmed.
- 1,529 non-ties have gap >= 0.2 and hold 64.9% of the total gap. Gap median 0.094, 90th percentile 0.344.
- Values are averages of 8 draws at depth 2 (`lookahead_shop_panel.DRAWS, DEPTH`; `baselines.Lookahead.options`), so
  they come in steps of 1/64 (65 distinct values; smallest non-zero gap 0.0156). `v_discard` is the best of several
  keep-sets, `v_play` one option: the max over noisy options favours discarding a little (winner's curse; section 3).
- The label's kind equals the higher-valued side on every non-tie (0 mismatches of 5,889; ties go to play).
- 609 non-ties (10.3%) have the slot head off (hand-size setting above 8). The draft excludes them from the term:
  the slot-to-cards map is not guaranteed there, though the label's kind still reads right on all 609.

## 2. Where slot01 loses the gap (held-out teacher games, same games per seed as slot01_sK)
`agreement_readout.py` (new by-gap table) and `/tmp/adv_next/kind_by_gap.py` agree:

| | slot01_s1 | slot01_s2 | slot01_s3 |
|---|---|---|---|
| share of gap lost on the kind | 0.330 | 0.306 | 0.328 |
| kind error, gap >= 0.4 (n) | 0.47 (40) | 0.36 (42) | 0.37 (43) |
| that bin's share of the total gap lost | 0.17 | 0.13 | 0.15 |

About half of what is lost sits in roughly one decision per game. The 0.2 to 0.4 bin is already at 0.17 kind error
(seed 1). Correct-kind discards pick the teacher's exact slot 41% of the time (seed 1).

**Mass versus argmax** (`/tmp/gapw_mass.py`). Of the wrong-kind choices, the policy's total probability already
favours the teacher's kind on only 21 of 196 / 21 of 187 / 29 of 180 (6 to 10% of the lost gap): the errors are in the
kind mass itself, which is what a loss on P(kind) moves. But where the teacher discards and the student plays
(n 149 / 151 / 127), P(discard) averages 0.24 / 0.24 / 0.30, and the median best play slot holds 0.47 / 0.48 / 0.34
against 0.09 / 0.07 / 0.08 for the best discard slot. Greedy play takes the argmax, so the discard mass must rise far
and concentrate before the choice flips; the mechanism gate measures the argmax, as it should.

## 3. How noisy the gap is (`scripts/gap_noise_check.py`, 20 of slot01_s1's held-out games, 569 searched decisions)
Each searched decision re-searched from the replayed state: rep 0 with the recording's rng reproduced the recorded
values on 569 of 569 (replay failures 0); reps 1 and 2 with fresh rngs (`data/gapw01/gap_noise.csv`).

| recorded gap | n | same sign, fresh search (reps 1 / 2) | mean re-search gap vs recorded |
|---|---|---|---|
| 0 (tie) | 239 | 0.90 / 0.90 stay zero | 0.007 vs 0 |
| (0, 0.1) | 193 | 0.69 / 0.64 | 0.063 vs 0.047 |
| [0.1, 0.2) | 61 | 0.89 / 0.85 | 0.136 vs 0.143 |
| [0.2, 0.4) | 54 | 0.98 / 1.00 | 0.25 vs 0.27 |
| [0.4, 1] | 22 | 1.00 / 1.00 | 0.58 vs 0.64 |

Correlation of recorded and fresh signed gap 0.90 / 0.89 (fresh vs fresh 0.89); one search's gap error has sd about
0.053. Reading: the decisions that carry the weight under this loss are reliable in sign, and their size is about
10% lower on a fresh search (the selection and max effects of section 1). The noisy ones are the small gaps, which the
gap weight makes small. The advisor's "weight follows noise" risk is real only below a gap of about 0.1.

## 4. Code facts the design rests on
- `train_bc.py`: the loss is label cross-entropy under the recorded mask plus `vf_coef` * critic MSE; batch 256,
  Adam, grad-norm clip 0.5; keep-best on exact held-out hand agreement. Training on a fixed seed is deterministic on
  1 thread (two runs, same parameter hash).
- `slot_head.slot_layout` gives each decision's play and discard blocks (plays first, then discards; the discard block
  absent with no discard left) and `on`.
- Cost: a slot01 clone took 38 to 56 min on 1 core with 6 analysis workers on the box (slot01 log); the idle-box
  time is not measured. A teacher game's search costs about 330 s on 1 core (the recordings' `seconds`).
