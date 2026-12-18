# bu_bc_ppo: teacher development log (19 Dec 2026, Opus 5.5 build thread)

What the offline Balatro University teacher (`scripts/bu_teacher.py`, runner `scripts/bu_teacher_run.py`) scores
during development, and what limits it. Scratch deals only: numeric game seeds 1450000-1450599, outside every
evaluation block (panel 100000-100299, V3_DEV 1100000+, V3_CONF_1/2 1200000+/1300000+, V3_SMOKE 1400000-1400999) and
outside the Gate 1 block 1401000-1401999, which no version has played. Every run: one process, one core, jackdaw
1.3.0 native route at `21e50f2d`, the No-AO recipe's env flags (obs v3, 2,304 actions, discard menu, shop actions,
reward v3, shop-visit cap 30, max steps 1,000, hand cap 8). Raw summaries: `teacher_dev/*.json`.

## Teacher versions

| Version | Change | Deals | Wins | Blinds/game | Skips/game | Arcana/game |
|---|---|---|---|---|---|---|
| v1b | menu hand play, static joker table, interest floor | 1450000-199 | 1 (0.5%) | 9.7 | 0 | 2.4 |
| v2 | main-hand commitment, face-down discards, spend when unsafe | 1450000-499 | 0 (0%) | 9.6 | 0 | 1.3 |
| v4 | scorer: joker and planet value = mean log2 score ratio on recent hands (H4); voucher and reroll discipline | 1450000-199 | 0 (0%) | 9.9 | 0 | 2.1 |
| v5 | **fix:** value every joker on the shelf, so a full board sells its weakest joker to upgrade | 1450000-199 | 20 (10.0%) | 12.5 | 0 | 3.1 |
| v5 | same | 1450200-599 | 25 (6.25%) | 12.7 | 0 | 3.1 |
| v6 | more planets; skip Small/Big for strong tags on a safe board | 1450200-599 | 31 (7.75%) | 10.9 | 1.84 | 2.5 |

v6 minus v5 on the same 400 deals: +1.5 win points, standard error 1.5 (paired by deal): no detectable change.
"Blinds/game" counts blinds beaten, so a skipped blind lowers it. 0 dead ends, 0 truncations, 0 visit-cap hits in
every run.

## Where the gap is: the split diagnostic

`teacher_dev/split_diag.py` gives each phase to either A2's network (`v3_0_short_s1/final.zip`, trained with AO on
jackdaw 0.2.3; played here greedy, no AO, on jackdaw 1.3.0, so a diagnostic only, never a result) or the teacher (v4,
before the sell fix), on scratch deals 1450000-1450199:

| Hands played by | Shop, packs and blind choice by | Wins | Blinds/game |
|---|---|---|---|
| A2 | A2 | 41 (20.5%) | 13.3 |
| teacher | A2 | 31 (15.5%) | 12.0 |
| A2 | teacher v4 (A2 chose blinds) | 0 (0%) | 7.7 |
| A2 (hands only) | teacher v4 | 3 (1.5%) | 10.3 |
| teacher v4 | teacher v4 | 0 (0%) | 9.9 |

Reading: the teacher's hand play costs about 5 win points against A2's; its shop cost all of the rest. Per game, A2
bought 7.2 jokers and sold 4.5, bought and used 4.5 planets, rerolled 9.5 times and skipped 3.8 blinds; teacher v4
bought 4.0, sold none, used 1.2 planets and rerolled 6.5 times (`split_*.txt`). The sell gap was a teacher bug (a
masked BuyCard hid every offer once the joker slots were full), fixed in v5.

## What this says about Gate 1 (at least 30% wins)

- Measured: the teacher is at about 7-8% wins after six versions (v5/v6 on 400 fresh deals). A2, no AO, on these
  engines and scratch deals: 20.5% (200 deals). The best scripted bot in the survey claims 7%.
- Inferred: 30% needs a teacher clearly stronger than A2's learned play. The remaining levers in view (hand play
  about 5 points, planet volume, Wall/Water/Mouth/face-down bosses, ×Mult targeting) are each a few points.
- So Gate 1 as drafted will not pass in the near term; the owner decides what happens next (reply of 19 Dec).
