# Round 24 facts: a clear-the-target shop scorer (gathered 18 Nov 2026, Linux, before any plan)

No games were played and the engine was not called. Source: shop21's committed Stage B records
(`data/shop21_rao_952000/shop_baseline/`, deals 952000-952449, 3 copies of shop13c, R arm = LH2RAOa4, control =
LH2AOa4). Script `records_facts.py` (stdlib only, 3 s), output `records_facts.out`; every number below is in that output.
"Resource bosses" = Water (0 discards), Needle (1 hand), Wall (target x2): the bosses no one-hand score can see
(shop22 facts F3).

## F1. How far short the boss losses are, by boss (R arm, Antes 5-6)

| Group | Encounters | Lost | Loss % | Lost chips / target, q25 / median / q75 | Losses within 25% of the target |
|---|---|---|---|---|---|
| One-hand visible (13 bosses) | 867 | 184 | 21 | 0.58 / 0.72 / 0.82 | 41% |
| Resource (Water, Needle, Wall) | 189 | 123 | 65 | 0.37 / 0.53 / 0.77 | 27% |
| Face-down (House, Fish, Wheel, Mark) | 323 | 141 | 44 | 0.58 / 0.74 / 0.87 | 50% |
| Other (Mouth, Eye, Serpent) | 235 | 57 | 24 | 0.42 / 0.66 / 0.82 | 39% |

Per boss: Water 58/83 lost (median 0.58 of target), Needle 38/69 (0.51), Wall 27/37 (0.47). The control arm is the
same within noise (resource 122/181, 0.54). Resource losses use their resources: Water and Wall losses play all 4
hands, Needle its 1; Wall losses use only 0.33 discards on average (the agent rarely discards there).
**Resource losses are far misses**: the median losing board scored about half the target. Small and Big losses in
Antes 5-6 (19 and 165) are closer (median 0.81 and 0.74).

## F2. Could one joker swap have closed the gap?
For each Ante 5-6 boss loss, the gain it needed (target / chips - 1) against the best one-hand gain `r` that R logged
for any eligible pair at the three scored exits of that ante (R's own metric: one hand on a neutral Small Blind).

| Group | Losses | With an eligible pair | Needed gain, median (q25-q75) | Best r, median (q75 / q90) | Best r >= needed | >= half the need |
|---|---|---|---|---|---|---|
| Resource | 123 | 96 | +90% (+30% to +168%) | -4% (+8% / +37%) | 7 | 10 |
| One-hand | 184 | 153 | +39% | -5% (+9% / +24%) | 10 | 21 |
| Face-down | 141 | 122 | +34% | -1% (+13% / +33%) | 21 | 28 |
| Other | 57 | 46 | +52% | -2% (+11% / +34%) | 4 | 7 |

R's 455 executed swaps had r median +31% (q90 +74%). **With the offers R could legally take, one swap reached the
needed gain in 7 of 123 resource losses.** Caveats: r is a one-hand power proxy, not a clear probability; it cannot
see that Water favours boards that score without discards or that Needle favours one big hand (that is what a
clear-the-target scorer would add); and R's pair set is narrow: of 51,222 legal pairs at scored exits, 25,846 were
excluded by key class and 2,427 by the $25 reserve, leaving 22,699 eligible (about 5 per exit that had any).

## F3. Opportunity at the exits before a boss (R arm, Antes 4-6, joined by seed and ante)
Every boss encounter has its three exits logged (after the previous Boss, after Small, after Big).

| Boss group, outcome | Encounters | Any exit with an eligible pair | Eligible pair at the exit right before the boss | R swapped in that ante | A free joker slot at some exit |
|---|---|---|---|---|---|
| Resource, lost | 160 | 124 (78%) | 84 (53%) | 20 | 20 |
| Resource, beaten | 207 | 177 (86%) | 109 (53%) | 43 | 19 |
| One-hand, lost | 209 | 171 | 116 | 22 | 22 |
| Face-down, lost | 178 | 141 | 82 | 26 | 18 |

So an eligible pair existed before most losses; the limit is the size of the gain (F2), not the presence of an offer.

## F4. How often a boss-targeted choice must first survive a Small or Big Blind
From the shop after the previous Boss (exit position 0), the game reaches this ante's Boss in 97.5% (Ante 4), 93.5%
(Ante 5), 84.3% (Ante 6) of cases; from the shop after Small, 98.0 / 94.4 / 85.3%. A choice aimed at the Boss and made
two exits early is tested on the Boss in 84-98% of games; in Ante 6, about 1 in 6 such choices meets a Big (106 Big
losses in Ante 6) before it meets its boss.

## F5. A public-information clear estimate already exists in the hand player, and it is well calibrated
LH (the lookahead hand player, Ante 4+) computes, at each hand decision, the estimated chance of clearing the blind
from the visible hand, the deck's composition, hands and discards left (Monte Carlo, 8 draws, depth 2, then greedy
play). Its first-decision estimate (`best_value`) against the blind's outcome, R arm, Antes 4-8:

| Blinds | n | Cleared | Mean estimate | Brier | AUC |
|---|---|---|---|---|---|
| All | 9,415 | 0.909 | 0.886 | 0.053 | 0.929 |
| Resource bosses | 268 | 0.575 | 0.562 | 0.062 | 0.974 |
| One-hand bosses | 1,657 | 0.832 | 0.788 | 0.095 | 0.913 |

(Brier: mean squared error of a probability, 0 is perfect; AUC: chance a cleared blind got a higher estimate than a
lost one, 0.5 is chance.) Under Water the LH never searches (no discard to plan), so 146 Water blinds have no estimate.
**Caveat:** this is a within-round estimate after the hand is dealt, not a shop-time estimate over unknown deals; it
shows the estimator machinery predicts clears from public information, not that a shop-time version ranks boards well.

## F6. Cost per exit
Measured: R's scorer 0.136 s mean per firing (q90 0.30 s; 32 sampled hands x about 5 pairs, one hand each); LH 4.0 s
mean per hand decision (q90 10.5 s). Not measured: a shop-time clear estimate. Rough bound by construction: greedy
play of a whole round (4 hands, no discard search) costs about 4 one-hand scorings per sample, so about 0.5-1.5 s per
exit at R's sample and pair counts; an LH-quality round (discard search) at 4 s per decision x 4-8 decisions x 32
samples x 5 pairs would be hours per exit and is not practical. A timing probe is needed before any plan freezes.

## F7. Where the R arm's games end (1,350 games, 44 wins)
Resource-boss losses: Ante 4 37, Ante 5 68, Ante 6 55 (160 in R's Antes 4-6 scope, 12% of the 1,306 losses); Antes
2-3 38, Ante 7 33. Ante 8 ends 84 games at its final boss (Vessel 30/30 lost). Big Blind losses grow late: Ante 6 106,
Ante 7 70.

## Not measured here (needs exit states, i.e. replaying spent deals or new games)
- Whether a shop-time clear estimate ranks boards differently from R at the same exits.
- Its held-out prediction of boss clears from the shop (F5 is the in-round proxy).
- Its real per-exit cost (F6 is a bound).
The committed records hold the boards at blind entry and exit (`entry_board`, `end_board`), money, hands and
discards, but not the deck at the shop, so these need the exit states rebuilt.
