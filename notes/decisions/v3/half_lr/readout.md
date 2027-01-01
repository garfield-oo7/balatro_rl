# Half the starting learning rate: readout

1 Jan 2027. Six new copies x 200M steps, starting at 1.5e-4 instead of 3e-4. Plan: `prereg.md`, frozen at `d50b1fdc`, which is
also the run code. Both panels valid, no stop rule fired, no crash, no amendment. 16:42 to 21:46 SGT.

**Verdict by the frozen rule: failed, neither bar met.** The starting rate stays at 3e-4.

| Mean of six copies | 3e-4 (old) | 1.5e-4 (new) | Difference | 95% t interval | Bar |
|---|---:|---:|---:|---|---:|
| V3_DEV win rate | 44.0% | 38.1% | **-5.90** | -14.70 to +2.90 | +4 |
| Training win rate, last 10M steps | 43.2% | 36.8% | **-6.41** | -13.85 to +1.02 | +3 |

| Copy | V3_DEV | Training, last 10M | Learned to sell jokers at |
|---|---:|---:|---:|
| old s1 / s2 / s3 (no sell floor) | 48.1 / 42.9 / 43.4% | 44.8 / 43.4 / 42.8% | 14M / 12M / 9M |
| old s7 / s8 / s9 (fading sell floor) | 44.1 / 39.2 / 46.4% | 43.9 / 40.3 / 43.9% | 11M / 8M / 9M |
| new s13 (no sell floor) | 40.3% | 39.9% | 7M |
| **new s14 (no sell floor)** | **20.4%** | **21.6%** | **never** |
| new s15 (no sell floor) | 42.9% | 40.3% | 11M |
| new s16 (fading sell floor) | 40.9% | 41.0% | 13M |
| new s17 (fading sell floor) | 41.0% | 36.9% | 56M |
| new s18 (fading sell floor) | 43.2% | 41.1% | 8M |

"Learned to sell" is the first block of 1M steps, after 2M, with more than one sale per training game
(`selling_trace.py`, looked at after the result).

By recipe: no sell floor -10.27 on V3_DEV and -9.75 on training; fading sell floor -1.53 and -3.07.

## What it does and does not show

- **It rules out the gain we hoped for, as tested.** The top of the V3_DEV interval is +2.9 points, under the 4-point bar.
- **It does not show that the lower rate is worse.** Both intervals include zero, because one copy (s14) is so far from the rest.
- **s14 accounts for over half of the gap.** It sells 0.07 jokers per game; the other eleven copies sell 3.35 to 4.53. Without it, the other five
  average 41.7%, still 2.4 points under the old mean. That second number was worked out after the result and decides nothing.
- **s14's failure was known before this run.** One of six earlier copies without a sell floor did the same (300M, s4: 24.1%). It is now
  two of nine without a floor and none of six with the fading one. That is too few to show that the floor prevents it.
- **Slower learning to sell may be part of the cost.** All six old copies learned by 14M steps. Two of the six new ones did not.
  Every copy nearly stops selling in its first 5M steps and then has to find it again. Smaller steps could make that
  slower. This is a guess from two copies, not a finding.
- **It cannot separate "smaller steps do not help" from "smaller steps need longer".** The plan named this limit. At 200M the
  healthy new copies were not catching up: their last 50M steps added 0.3 to 4.8 points, against 3.2 to 7.7 for the old ones.

## Training win rate at equal steps

| Copies | 50M | 100M | 150M | 200M |
|---|---:|---:|---:|---:|
| Old, mean of six | 12.9% | 31.4% | 37.8% | 42.9% |
| New, mean of six | 7.5% | 27.2% | 34.2% | 36.7% |
| New without s14 | 8.3% | 29.7% | 37.3% | 39.7% |

## Other readouts (they do not change the verdict)

| | Old, six copies | New, five copies without s14 | s14 |
|---|---:|---:|---:|
| Lost to Violet Vessel, of games that met it | 458 / 776, 59.0% | 389 / 638, 61.0% | 62 / 75, 82.7% |
| Multiplying jokers held at the Ante 5 boss | 1.37 | 1.36 | 1.12 |
| Blinds skipped per game | 5.82 | 6.15 | 4.92 |
| Joker sales per game | 4.23 | 3.93 | 0.07 |
| Joker moves per game | 3.38 | 4.82 | 4.35 |

The champion stays `v3_synergy_compact` at 200M. V3_CONF_1 and V3_CONF_2 were not played.

## Next

The plan says: go to the next item in the audit's list. That is the **longer horizon**: raise the discount `gamma` from 0.99 to one value
between 0.995 and 0.997 fixed beforehand, nothing else changed, six copies, about 5 to 6 hours. The audit also puts the scored-menu
ablation after this run. The copier-facts test is built and costs about 1.5 hours. The owner chooses; none is approved.

Full output: `readout.txt`, `selling_trace.txt`. Networks, panels and logs: `archive/v3_half_lr/`.
