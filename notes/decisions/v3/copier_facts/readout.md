# Copier facts: readout

1 Jan 2027. Six finished 200M copies trained 50M steps more with the copier facts switched on, each compared with its own low-rate-tail
run without them. Plan: `prereg.md`, frozen at `b56617a6`, which is also the run code. Both panels valid, no stop rule fired, no crash, no
amendment. 22:50 SGT on 1 Jan to 00:07 SGT on 2 Jan.

**Verdict by the frozen rule: not learned from these copies.** Neither measure passed. The win-rate guardrail held.

| Measure | Without facts | With facts | Mean change per copy | 95% t interval | Needed |
|---|---:|---:|---:|---|---|
| A. Copiers taken, when affordable in Antes 1 to 5 with a slot free | 166 / 533, 31% | 131 / 525, 25% | **-6.4 points** | -14.4 to +1.6 | +15, interval above 0 |
| B. Held copiers copying nothing at boss blinds | 148 / 723, 20% | 133 / 670, 20% | **-0.2 points** | -7.1 to +6.8 | interval below 0 |
| Guardrail: win rate on V3_DEV | 45.2% | 46.2% | **+1.1 points** | -1.4 to +3.5 | better than -2 |

| Copy | Copiers taken | Copying nothing | Win rate |
|---|---|---|---|
| s1 | 36% to 22% | 17% to 17% | 44.9 to 48.5% |
| s2 | 37% to 38% | 17% to 12% | 42.9 to 46.4% |
| s3 | 18% to 18% | 27% to 21% | 45.7 to 46.1% |
| s7 | 32% to 31% | 25% to 21% | 47.4 to 44.8% |
| s8 | 30% to 21% | 14% to 26% | 43.7 to 44.2% |
| s9 | 36% to 20% | 24% to 28% | 46.5 to 47.4% |

## What it does and does not show

- **Shown what a copier would copy, these copies did not buy more of them and did not place them better.** If anything they took fewer, but
  that interval includes zero.
- **The win rate did not clearly change.** +1.1 points on V3_DEV has an interval that includes zero, and the training win rate moved the other way
  (-0.4, interval -1.5 to +0.7). s1's 48.5% is one copy of six and is not a record to claim.
- **The input was used in training, not ignored by a fault.** All three new weight tables moved away from zero in all six copies, and the trainer matched
  PyTorch before launch. The network had the facts and did not change its choices in the way we measured.
- **It does not show that fresh copies would not learn it.** The plan named this limit: these copies already explore little and learn at the
  smallest rate.

## Where copiers were taken (looked at after the result; `where_taken.py`)

| Antes 1 to 5, affordable | Without facts | With facts |
|---|---:|---:|
| From an opened pack, slot free (the choice costs no more money) | 67 / 137, 49% | 65 / 131, 50% |
| From the shop, slot free | 99 / 396, 25% | 66 / 394, 17% |
| Games that ever held a copier at a blind | 255 / 6,000, 4% | 203 / 6,000, 3% |
| Win rate of those games | 50% | 51% |

The size of the prize comes from what the game offers, not from what the agent holds, which is its own choice. An affordable copier appears by
Ante 5 in about 14% of games (`prereg.md`). Even 10 points more wins in all of those games would be about 1.4 points overall.

## Next

By the plan: the facts may still help fresh copies, and testing that needs the owner. Recommendation: leave them switched off and do not spend
a six-copy run on them now, because the possible gain is about 1.4 points, less than six copies can detect. The code stays on `main`, off by default. The longer-horizon test runs next.

Full output: `readout.txt`. Networks, panels and logs: `archive/v3_copier_facts/`. The champion is unchanged; a 250M score never counts
towards the bar. V3_CONF_1 and V3_CONF_2 were not played.
