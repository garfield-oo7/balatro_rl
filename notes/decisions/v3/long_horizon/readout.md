# Longer horizon: readout

2 Jan 2027. Six new copies x 200M steps at `gamma` 0.995 instead of 0.99. Plan: `prereg.md`, frozen at `43fbfda2`, which is also the run code.
Both panels valid, all six recipes as planned, no stop rule fired, no crash, no amendment. 00:30 to 05:02 SGT.

**Verdict by the frozen rule: works, both bars met.**

| Mean of six copies | 0.99 (old) | 0.995 (new) | Difference | 95% t interval | Bar |
|---|---:|---:|---:|---|---:|
| V3_DEV win rate | 44.0% | **52.9%** (3,173 / 6,000) | **+8.87** | +5.66 to +12.07 | +4 |
| Training win rate, last 10M steps | 43.2% | 51.5% | **+8.29** | +6.29 to +10.28 | +3 |

| Copy | V3_DEV | Training, last 10M | Learned to sell jokers at |
|---|---:|---:|---:|
| old s1 / s2 / s3 (no sell floor) | 48.1 / 42.9 / 43.4% | 44.8 / 43.4 / 42.8% | 14M / 12M / 9M |
| old s7 / s8 / s9 (same recipe as the new copies) | 44.1 / 39.2 / 46.4% | 43.9 / 40.3 / 43.9% | 11M / 8M / 9M |
| new s19 / s20 / s21 | 53.5 / 55.5 / 51.6% | 52.2 / 53.5 / 52.4% | 6M / 3M / 8M |
| new s22 / s23 / s24 | 51.6 / 52.5 / 52.6% | 50.5 / 49.9 / 50.4% | 4M / 5M / 2M |

- Against s7-s9 alone, where `gamma` is the only difference in the recipe: **+9.65** on V3_DEV (+5.76 to +13.54), +8.77 on training.
- The worst new copy (51.6%) beats the best old one (48.1%).
- The new copies differ less from each other: standard deviation 1.5 points, against about 3 for the old ones.

## Is it real play?

Yes, by every check we have, and by an independent recount from the raw games (GPT-6.3-Astra,
`../../advisor/v3_long_horizon_readout_astra.md`: "both frozen bars pass", no blocker). Truncated games, dead ends, forced exits and masked actions are zero in all 6,000 games, and no script touched the
joker order. The same code, on the same evening, scored the old s7-s9 at exactly their December wins. Training and V3_DEV agree.

## What changed in how it plays (`behaviour.py`; looked at after the verdict)

| Per game | Old | New |
|---|---:|---:|
| Blinds skipped | 5.8 | 2.5 |
| Shops visited | 14.4 | 18.0 |
| Packs opened | 6.9 | 12.0 |
| Jokers sold | 4.2 | 4.8 |
| Multiplying jokers held at the Ante 5 boss | 1.37 | 1.36 |
| Games past Ante 6 that win | 57.2% | 66.5% |
| Games lost to Violet Vessel, of those that met it | 59.0% | 57.3% |

- **It skips less and shops more.** That fits the audit's guess: with a short horizon, the cost of a skipped shop falls due too late to count. It is not proof.
  Skips range from 0.9 to 4.4 per game among the new copies, and the wins do not follow them closely.
- **It loses less in every ante from 5 on** (337 against 401 in Ante 5, 965 against 1,177 in Ante 8), as the plan predicted.
- **It does not hold more multiplying jokers, and it still loses to Violet Vessel more than half the time.** Both are still open weaknesses. The two Vessel
  rates come from different games, so they do not show that the fight is equally hard for both.
- **Two copies now move cards in their hand** (s21 729 moves and s23 79 in 1,000 games each; the old copies none). Few of those moves helped: 4 plays
  scored more because of them. The four copies that never do it won 2,132 of 4,000, so the gain does not come from there.

## Training win rate at equal steps

Mean of the 5M steps before each mark (`curves.py`).

| Copies | 50M | 100M | 150M | 200M |
|---|---:|---:|---:|---:|
| Old, mean of six | 13.0% | 31.4% | 37.8% | 43.4% |
| New, mean of six | 15.5% | 36.1% | 45.4% | 51.9% |

The lead grows with training. Both recipes were still rising at 200M, when the learning rate reached its floor.

## How to read it

- **The audit's own test for this step also passes:** the Ante 7 x Ante 8 pass rate had to rise above 57%, and it is 66.5%. The verdict bars were this
  thread's default, so it helps that both yardsticks agree.
- **It is not the 50% bar.** That needs the 300-seed panel and two evaluations in a row, each with six fresh copies, the first also on V3_CONF_2
  (`../decisions.md`, 1 Jan). The start rule is in the audit, section 6, item 4, option (b), which the owner accepted that day with "agree with all of
  [the recommendations]"; `decisions.md` does not repeat it. It starts an attempt only when a recipe shows at least 53% on V3_DEV. This one shows
  52.88%, so by the letter it falls just short.
- **The held-out check passed** (next section). V3_DEV has been used for more than 20 recipes, so fresh deals were needed before calling it champion.
- **0.995 need not be the best value.** 0.997 is untested.
- The reward scaling uses `gamma` too, so the gain belongs to the setting as a whole.

## Held-out check, 2 Jan 2027, 19:43 to 19:52 SGT

Rule frozen before the first game (`conf1.md`), approved by the owner. The six copies played V3_CONF_1 once, 1,000 deals each. Panel valid.

| | s19 | s20 | s21 | s22 | s23 | s24 | Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3_DEV | 53.5% | 55.5% | 51.6% | 51.6% | 52.5% | 52.6% | 52.88% |
| **V3_CONF_1, held out** | 53.9% | 56.4% | 50.1% | 51.3% | 52.8% | 52.7% | **52.87%** |

**+8.33 points over the old champion on the same deals** (3,172 of 6,000 against 1,336 of 3,000, 44.53%; 95% t interval +4.50 to +12.16; bar +4). The
recipe is the new champion. The score did not shrink on fresh deals. They replay the same six networks, so they test new deals, not new training luck.
Judged over the six copies, the recipe's win rate is 50.6% to 55.2%. Three of six copies skip three or more blinds in over half of their games.

## Next

`gamma` 0.995 is the base recipe. The owner approved two runs on it, back to back: `gamma` 0.997, then the copier facts (`../next_two/prereg.md`).

Full output: `readout.txt`, `behaviour.txt`, `curves.txt`. Networks, panels and logs: `archive/v3_long_horizon/`.
