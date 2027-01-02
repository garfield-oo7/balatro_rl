# Does the gamma 0.997 result stand?

**Yes. No blocker.** Run A won 234 more games than 0.995. Both gains clear the frozen bars. The 53% V3_DEV gate is met. A held-out check still needs the owner's decision (`next_two/prereg.md:26-47`).

## Corrections and limits

No numerical correction to `next_two/readout_gamma997.txt`. Two qualifications matter.

- Zero hand-card moves applies to evaluation. All six new copies moved cards during training. Training also recorded forced exits, move cap hits and 56 dead ends, against 17 old dead ends. All dead ends occurred while opening packs.
- The verdict uses the six-copy means. Every new copy beat the old mean, but s26 matters. Without its 617 wins, the other five average 55.80%, a gain of 2.92 points. The plan counts all six. The interval allows a gain below three points.

I checked saved records without replaying games. They cannot establish performance on fresh deals or prove that every observation hid all private information.

## Independent recount

The plan at `cc261836` matches the SHA-256 in `launch_log.tsv:9`. A separate script read the game records and training logs. Every copy played V3_DEV game seeds 1,100,000 through 1,100,999 exactly once. All four merged results matched their per-game records.

| Training seeds, in order | Wins per 1,000 | Training win rates after 190M, % |
|---|---|---|
| 0.995 s19 to s24 | 535, 555, 516, 516, 525, 526 | 52.20, 53.54, 52.44, 50.48, 49.91, 50.40 |
| 0.997 s25 to s30 | 560, 617, 553, 576, 560, 541 | 54.85, 59.17, 56.21, 56.44, 56.76, 53.22 |

| Measure | 0.995 | 0.997 | Gain in points | 95% t interval | Bar |
|---|---:|---:|---:|---:|---:|
| V3_DEV | 3,173/6,000 = 52.88% | 3,407/6,000 = 56.78% | +3.90 | +1.13 to +6.67 | +3 |
| Training | 51.4932% | 56.1075% | +4.61 | +2.38 to +6.85 | +2 |

I averaged logged win rates strictly after 190M steps within each copy, then weighted copies equally. The two groups contributed 789 and 785 rows. The intervals use pooled variation across independent training copies and 10 degrees of freedom.

## Did the agents earn the wins?

Every win reached Ante 9 with eight beaten bosses and 24 blind positions including skips. Every loss ended in game over below target with no hands left. Hand totals matched the chips recorded in all 239,059 fights.

| Evaluation check | 0.995 | 0.997 |
|---|---:|---:|
| Truncations, forced exits, dead ends, masked actions, move cap hits | All zero | All zero |
| Longest game in decisions | 360 | 386 |
| Below-target wins with Mr. Bones on the last hand, at least 25% of target and no hands left | 255 | 200 |
| Score predictions outside bounds with The Hook or a face-down card flagged | 525/90,024 | 489/83,778 |
| Unexplained score mismatches, failed joker-order self-checks, scripted reorders | All zero | All zero |

The visibility flags identify possible causes (`obscompat.rs:793-843`). The evaluator skipped alternative orders on 52 old hands and no new hands. It verified the played order on all 530,419 hands and passed the policy's action through unchanged (`scripts/joker_order_check.py:147-163,265-285`).

## What changed?

All 12 final models passed 200M steps. Their hashes matched the ledgers, evaluation pins and game records. All 68 comparison files checked against the archive manifest matched. Every logged training deal followed its copy's TRAIN sequence, separate from panel deals.

Across 207 manifest settings, only gamma and its use in reward scaling changed beyond names, training seeds and commit IDs. Move discounts stayed at 0.997. The engine hashes matched. Git shows no changes in `scripts/` or `native/` between `43fbfda2` and `cc261836`.

| Per game unless marked | 0.995 | 0.997 |
|---|---:|---:|
| Skips | 2.47 | 0.73 |
| Shop visits | 18.00 | 19.84 |
| Packs opened | 12.05 | 16.17 |
| Jokers sold | 4.85 | 5.28 |
| Joker moves | 3.01 | 3.04 |
| Hand-card moves per copy, in order | 0, 0, 729, 0, 79, 0 | 0, 0, 0, 0, 0, 0 |

All four hand-move fields were present in every game. Move starts, swap actions and completed moves agreed. Every decision reconciled with actions, movement and targeting (`scripts/v3_eval.py:181-191,263-288`).

After beating the Ante 6 boss, the mean of the six copy rates rose from 66.53% to 70.12%, up 3.59 points (95% interval +1.45 to +5.73). Pooling games gives 3,173/4,769 and 3,407/4,857. The readout correctly averages copies (`next_two/readout.py:40-41,68-80`).
