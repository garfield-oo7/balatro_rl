# Low-rate tail: readout

1 Jan 2027. Six finished 200M copies trained 50M steps more at the final learning rate (3e-5). Plan: `prereg.md`, frozen at
`330dd649`. Run code `8d1d9a21`. Both panels valid, no stop rule fired, no amendment.

**Verdict by the frozen rule: the recipe has plateaued at this rate** (mean gain under 2 points). Next by the same rule:
half the starting learning rate.

| Copy | 200M | 250M | Gain (points) | Training win rate, 190-200M to 240-250M |
|---|---:|---:|---:|---|
| s1 | 48.1% | 44.9% | -3.2 | 44.8% to 46.3% |
| s2 | 42.9% | 42.9% | 0.0 | 43.4% to 44.4% |
| s3 | 43.4% | 45.7% | +2.3 | 42.8% to 46.0% |
| s7 | 44.1% | 47.4% | +3.3 | 43.9% to 46.2% |
| s8 | 39.2% | 43.7% | +4.5 | 40.3% to 41.2% |
| s9 | 46.4% | 46.5% | +0.1 | 43.9% to 46.6% |
| **Mean** | **44.0%** | **45.2%** | **+1.17** (95% t interval -1.75 to +4.08) | 43.2% to 45.1% |

## What it does and does not show

- It does not show that the extra steps did nothing. The interval still allows a gain of up to 4 points, and the training
  win rate rose in all six copies, by 1.9 on average. Training games are sampled and use other deals, and the plan fixed
  that they do not change the verdict. A gain of about 1 to 2 points fits everything here.
- It shows that 50M more steps at this rate do not close the gap to 50%.
- **The two groups differ:** s1-s3 -0.30, s7-s9 +2.63. s1-s3 were chosen for their high scores, so the plan named s7-s9 the
  fairer reading. Three copies are too few to settle it: their own interval is about -3 to +8.
- No copy reached 50%. The best is s7 at 47.4%. The champion stays `v3_synergy_compact` at 200M: a 250M score never counts
  towards the bar, and these copies have not played held-out deals.

## Other readouts (they do not change the verdict)

| | 200M | 250M |
|---|---:|---:|
| Lost to Violet Vessel, of games that met it | 458 / 776, 59.0% | 451 / 778, 58.0% |
| Multiplying jokers held at the Ante 5 boss | 1.37 | 1.37 |
| Blinds skipped per game | 5.82 | 6.33 |
| Joker sales per game | 4.23 | 4.46 |
| Joker moves per game | 3.38 | 4.24 |
| Affordable multiplying jokers taken, Antes 1-5 (200M: s1-s3 only) | 42.7% | 43.1% |

Training longer did not change how often it takes multiplying jokers. Full output: `tail_readout.txt`,
`analysis/training_curves.txt`, `offers_s1-3.txt`,
`offers_s7-9.txt`. Networks and panels: `archive/v3_low_rate_tail/`.
