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
Two views of the gap for Ante 5-6 boss losses. The realized gap (target / chips scored - 1) conditions on the bad
draws of that one attempt, so it overstates what a better board needs; the demonstrated gap uses what the same board
had already shown earlier in the ante (columns from the "earlier record" table in `records_facts.out`):

| Boss | Lost / encounters | Lost chips / target, median | Best single hand earlier this ante / target, median: lost vs beaten | Big hands played: lost vs beaten |
|---|---|---|---|---|
| Needle | 38 / 69 | 0.51 | 0.81 vs 1.02 | 3.16 vs 2.39 |
| Water | 58 / 83 | 0.58 | 0.41 vs 0.56 | 3.22 vs 2.24 |
| Wall | 27 / 37 | 0.47 | 0.20 vs 0.44 | 3.30 vs 1.40 |

Needle losers were close on demonstrated power (a quarter had already shown a hand within 7% of the target); Water
losers are between; Wall losers are far (Wall's target is twice a normal boss's).

Against that, the best one-hand gain `r` that R logged for any eligible pair at that ante's three scored exits (R's own
metric: one hand on a neutral Small Blind), **excluding antes where R swapped** (there the losing board already holds
the swap; counting them double-counts the gain):

| Boss / group | Losses, no swap that ante | With an eligible pair | Best r: median / q75 / q90 | Best r >= realized need | >= half of it |
|---|---|---|---|---|---|
| Needle | 33 | 26 | -7% / -1% / +7% | 0 | 0 |
| Water | 49 | 37 | -6% / -4% / +4% | 0 | 1 |
| Wall | 22 | 14 | -5% / +2% / +6% | 0 | 0 |
| One-hand | 164 | 133 | -6% / 0% / +10% | 3 | 7 |
| Face-down | 117 | 98 | -5% / +4% / +12% | 4 | 7 |

When R did not swap, the eligible pairs it saw offered almost no one-hand gain (q90 +4% to +12%), far below even the
demonstrated Needle gap. R's 455 executed swaps had r median +31% (q90 +74%), so large gains exist but are rare.
Caveats: r is a one-hand power proxy, not a clear probability; a clear-the-target scorer could value a joker that
scores without discards (Water) or a single big hand (Needle, where r is close to the right measure) differently. And R's
pair set is narrow: of 51,222 legal pairs at scored exits, 25,846 were excluded by key class and 2,427 by the $25
reserve, leaving 22,699 eligible (about 5 per exit that had any).

## F3. Opportunity at the exits before a boss (R arm, Antes 4-6, joined by seed and ante)
Every boss encounter has its three exits logged (after the previous Boss, after Small, after Big).

| Boss group, outcome | Encounters | Any exit with an eligible pair | Eligible pair at the exit right before the boss | R swapped in that ante | A free joker slot at some exit |
|---|---|---|---|---|---|
| Resource, lost | 160 | 124 (78%) | 84 (53%) | 20 | 20 |
| Resource, beaten | 207 | 177 (86%) | 109 (53%) | 43 | 19 |
| One-hand, lost | 209 | 171 | 116 | 22 | 22 |
| Face-down, lost | 178 | 141 | 82 | 26 | 18 |

An eligible pair existed before most losses, but with R's pair set its gain was small (F2). How much a wider pair set
(other key classes, a free slot, a reroll) would offer is not in the records.

## F4. How often a boss-targeted choice must first survive a Small or Big Blind
From the shop after the previous Boss (exit position 0), the game reaches this ante's Boss in 97.5% (Ante 4), 93.5%
(Ante 5), 84.3% (Ante 6) of cases; from the shop after Small, 98.0 / 94.4 / 85.3%. A choice aimed at the Boss and made
two exits early is tested on the Boss in 84-98% of games; in Ante 6, about 1 in 6 such choices meets a Big (106 Big
losses in Ante 6) before it meets its boss.

## F5. Can a shop-time estimate predict the boss clear? From the records, yes, for every boss group
What is public at the exit right before a boss: the boss key, the ante's Small and Big record (best single hand, hands
played at Big, Big chips). A three-feature logistic model per boss (m = log(best single hand / boss target), h = hands
played at Big, c = log(Big chips / boss target)), fitted on two thirds of the deals and tested on the rest (3 folds by
deal, `seed mod 3`; the copies share deals, so all copies of a deal stay in one fold), Antes 4-6:

| Boss / group | n | Cleared | AUC of m alone | AUC of h alone | Held-out AUC | Held-out Brier (base rate's) |
|---|---|---|---|---|---|---|
| Needle | 117 | 0.64 | 0.84 | 0.82 | 0.84 | 0.165 (0.239) |
| Wall | 117 | 0.58 | 0.88 | 0.90 | 0.89 | 0.132 (0.258) |
| Water | 133 | 0.48 | 0.82 | 0.83 | 0.82 | 0.171 (0.251) |
| Face-down | 566 | 0.69 | 0.81 | 0.81 | 0.84 | 0.144 (0.216) |
| One-hand | 1,500 | 0.86 | 0.80 | 0.80 | 0.83 | 0.092 (0.120) |

Every boss encounter of Antes 4-6 is in the table (Needle 48 + 69, Wall 80 + 37, Water 50 + 83); none was dropped. One
sample of 1,350 games; no confidence intervals on the AUCs (with about 120 games per resource boss, expect roughly
+/- 0.07).
(AUC: the chance a cleared boss got a higher prediction than a lost one, 0.5 is chance, 1 is perfect. Brier: mean
squared error of a probability, lower is better; the base rate's Brier is what "always predict the average" scores.)
So the boss outcome is largely predictable at the shop from the board's own recent play. This predicts the outcome of
the board the agent has; it does not say which candidate board clears more often (a candidate has no play record).

The in-round estimate also exists: LH (the lookahead hand player, Ante 4+) computes at each hand decision the chance of
clearing the blind from the visible hand, the deck's composition, hands and discards left (Monte Carlo, 8 draws, depth
2, then greedy play). Its first-decision estimate against the outcome, R arm, Antes 4-8: AUC 0.93 over 9,415 blinds;
Needle and Wall (268) AUC 0.97. It **discriminates** well but is not calibrated below the top bin: estimates under 0.25
cleared 29% of the time, 0.25-0.5 cleared 68%, so it runs low there. Under Water it never searches (no discard to plan),
so the 146 Water blinds, the largest resource loser, have no estimate.

## F6. Cost per exit
Measured: R's scorer 0.262 s mean per scored firing (4,510 firings with an eligible pair; median 0.24 s, q90 0.40 s,
max 0.56 s; 32 sampled hands x about 5 pairs, one hand each); LH 4.0 s
mean per hand decision (q90 10.5 s). Not measured: a shop-time clear estimate. Rough bound by construction: greedy
play of a whole round (4 hands, no discard search) costs about 4 one-hand scorings per sample, so about 0.5-1.5 s per
exit at R's sample and pair counts; an LH-quality round (discard search) at 4 s per decision x 4-8 decisions x 32
samples x 5 pairs would be hours per exit and is not practical. A timing probe is needed before any plan freezes.

## F7. Where the R arm's games end (1,350 games, 44 wins)
Resource-boss losses: Ante 4 37, Ante 5 68, Ante 6 55 (160 in R's Antes 4-6 scope, 12% of the 1,306 losses); Antes
2-3 38, Ante 7 33. Ante 8 ends 84 games at its final boss (Vessel 30/30 lost). Big Blind losses grow late: Ante 6 106,
Ante 7 70.

## Not measured here (needs exit states)
The committed and archived records (`ckpt/*.jsonl.gz` checked in `archive/shop22/stageA_games_A_961100`: blinds, hands,
events, rao_log, no deck or snapshot) hold boards at blind entry and exit, money, hands and discards, but not the deck at
the shop. So these need the exit states rebuilt by replaying spent deals (or new games):
- whether a shop-time clear estimate ranks candidate boards differently from R at the same exits;
- the gain a wider pair set (more key classes, free slots, rerolls) would offer before resource bosses;
- the real per-exit cost of a clear estimate (F6 is a bound).
Replay cost from the handoff: about 280 worker-s per LH game and 15 per AO game. Replaying shop21's R arm (1,350 LH
games) is about 13 h on Linux's 8 workers; replaying shop22's Stage A RAO games (450 AO games, deals 961100-961249)
about 15 min, but those games use the AO hand player, not LH.
