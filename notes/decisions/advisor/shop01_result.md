# shop01 stage 2: independent review of the result (fresh Fable advisor, 1 Nov 2026)

Reviewer: a fresh Claude Fable sub-agent that did not build or run the experiment. Read-only; one diagnostic of
about 5 CPU-seconds on 2 threads (`/tmp/shop01_review/diag.py`, scoring `runs/shop01_s1/final.zip` on its own
held-out label games). Pre-registration checked: `notes/decisions/shop01_preregistration.md` hashes to
4feb6fd790fe91d6b219c082743b07373ecc7573ecd931e873dd72c593c915a8 (commit 9375ef7), the frozen value.

## Short answer

1. **The verdict NO MEASURED READING is correct** under the frozen rule. Recomputed from `per_seed.csv`: s1 -1.23,
   s2 -1.41, s3 -0.99; copies-mean -1.21, CI -1.54 to -0.88. The CI straddles -1.0, so neither REACHES C nor FAILS.
   State it without softening: the point estimate and two of three seed means sit on the FAILS side; the upper edge
   of the CI (-0.88) is the only thing that keeps the verdict out of FAILS.
2. **The win on 100281 is a real game, not a loophole**: 155 steps, 24 blinds, Ante 9, 0 masked actions, 0 dead ends,
   47 of 47 score checks match, and the shop decisions follow C's rules in form (two buys, one reroll per visit then
   leave). No other row on 42404f6 (143 rows at that seed) reaches 24 there. But it came from **deviating** from C,
   not from copying it: C with the same hand player buys Scholar and Smiley and dies at 14 blinds; the clone bought
   Space Joker and Card Sharp instead. shop01_s3 built the identical five-joker board and lost the Ante 8 boss at 23.
   One copy won one panel seed and the other two won none (the wins readout is not pooled); it is the project's
   first own-shop win in the corrected simulator and nothing more. The lost wins point the other way: C sells three
   jokers in every one of its won games (Antes 3 to 8), and the clones, which never sell, reach 8 to 17 blinds there.
3. **The failure analysis is right in substance and should be sharpened**: at full slots jackdaw's action table has
   **no BuyCard row for the offered joker at all** (0 of 7,526 held-out full-slot states have one, masked or legal),
   so the offer is absent from `obs["shop_actions"]`, not merely hidden from the SellJoker row. The only path to the
   offer is `obs["shop_item"]` (10 x 9, the joker's identity as one normalised float) through the frozen hand-play
   trunk. The head still gets a weak signal (AUC 0.76 for swap_sell vs other full-slot states, label ranked 2nd in
   60% of swap_sell states, correct joker to sell 69% of the time), so class imbalance alone is not the cause and
   re-weighting alone would sell wrongly far more often than rightly (measured: a threshold that recovers half the
   swap_sells, 247 of 493, fires on 1,376 of the 7,033 other full-slot states). Money is not the cause: own-shop games hold
   equal or more dollars at every ante from 3 on. The recorded `c_value` is NaN at every swap_sell state, so the
   fallback shop01v as recorded could not have fixed this.
4. **DAgger +0.004 and the r1 epoch cap do not change the reading.** The final clones chose epochs 57, 45 and 50 (not
   cap-bound); r1's cap only shaped round 2's state distribution; the full-slot share of decisions barely moved across
   rounds (0.49, 0.46, 0.47). The clone's deviation (not selling) leaves it in states C also visits, so there was
   little covariate shift for DAgger to repair.
5. **Next experiment (recommended): shop01b, the offer in the head's context.** Feed the offered shop items (key
   embedding from `obs["shop_item"][:, 0] * NUM_CENTER_KEYS`, cost, affordability, has_slot) into the head's
   context, pooled, so a SellJoker row can be scored against what is on sale. Same frozen trunk, same 6,000 recorded
   games, no new collection; gate offline first (held-out swap_sell agreement and full-slot AUC) before any panel.
   Hypothesis: SellJoker held-out agreement rises from 0.00 to at least 0.3, own-shop Ante-4 deaths fall toward C's,
   and the copies-mean difference to ft01_sK@1M + C moves above -1.0. How it moves the win rate: a learned shop at
   C's level is the precondition for shop02 (PPO on the shop), the first experiment that could exceed C's 1%.

## 1. The verdict

`logs/shop01_primary.py` implements the frozen rule as written (per seed paired difference, 1.96 sd / sqrt(300);
copies-mean over the per-panel-seed mean of the three differences; REACHES C needs every seed above -1.0 and the
copies-mean CI above -1.0; FAILS needs the CI below -1.0). Re-run, it prints the same numbers as `data/shop01/primary.txt`:

| seed | own | + C | d | CI | better / worse / same |
|---|---|---|---|---|---|
| 1 | 9.83 | 11.06 | -1.23 | -1.65 to -0.81 | 43 / 129 / 128 |
| 2 | 9.83 | 11.24 | -1.41 | -1.84 to -0.97 | 49 / 147 / 104 |
| 3 | 10.31 | 11.29 | -0.99 | -1.42 to -0.56 | 61 / 130 / 109 |
| copies-mean | | | -1.21 | -1.54 to -0.88 | |

Predictions: per seed -1.5 to -0.3 met; copies-mean about -0.8 missed (worse); own-shop rows 9.5 to 11.0 met.

Two caveats for the write-up. First, the copies-mean CI treats the three copies as independent, but they share every
label (the pre-registration's "Known limits" says so); the CI is on the panel-seed axis and is honest for that, but
"three copies" is not three independent clones of the recipe. Second, gate G2 held (300 of 300 identical games per
seed with C in the shop), so the gap is entirely the head's shop decisions, not a phase-switch bug.

## 2. The win on panel seed 100281 (shop01_s2)

Checked in `runs/shop01_s2_panel/results.json` (arm A, seed 100281) and `per_seed.csv`:

- Row: blinds 24, ante 9, won 1, steps 155, dead_end 0, masked_taken 0, hand_decisions 60, shop_visits 23,
  jokers at end Green Joker, Splash, Space Joker, Card Sharp, Ramen; score_checks 47, matches 47, mismatches 0.
  Dollars at shop entry climb 9, 8, 10, 5, 6, 7, 7, 8, 11, 13, 15, 19, ... 74: money accumulates unspent from Ante 3.
- Events: 5 BuyCard (Ante 1 Green Joker 4$, Splash 3$; Ante 2 Space Joker 5$, Card Sharp 6$; Ante 3 Ramen 6$), then
  from Ante 3 visit 2 the same pattern every visit: one Reroll, then NextRound. That is C's rule 5 ("one reroll above
  the reserve, then leave"), copied faithfully; it wastes 5$ per visit but is not a stall and not a loophole.
- 155 steps for 24 blinds is short, as expected for a board whose Space Joker levels hands every fourth play. No
  evidence of stalling (the stall failure needs the step cap) or of reward hacking (greedy evaluation, no reward).
- No other row on jackdaw 42404f6 reaches 24 at seed 100281: 143 rows at that seed, max elsewhere 23 (run07_s2@2M own
  shop and shop01_s3 own shop). ft01_s2@1M + C scores 14 there, ft01_s1 + C 17, ft01_s3 + C 13.
- The lost wins (s1 and s3: 100079, 100230, 100276, 100279; s2: 100079, 100279): in every one of those + C games C
  makes three swap_sell sales (100079 in Antes 5, 5, 6; 100230 in 3, 5, 5; 100276 in 3, 3, 4; 100279 in 4, 4, 8),
  the same for all three hand players. The own shop reaches 12 / 8 / 14 / 17 (s1), 11 / 11 / 8 / 17 (s2) and
  11 / 14 / 14 / 17 (s3) on those seeds. C's wins are swap-built boards; the clones never sell.
- Across the whole own-shop panel for s2: 0 rows with masked actions taken, 0 dead ends, 0 unexplained score
  mismatches (24 "view" mismatches, a known category also present in the s1 and s3 rows).

What produced it. C with the same hand player (ft01_s2) bought Green Joker, Splash, Scholar, Ramen and a pack pick
Smiley, and died in Ante 5 at 14 blinds. The clone diverged at Ante 2 visit 1: C rerolled with 10$, the clone bought
Space Joker; later it bought Card Sharp where C had left. shop01_s3 made the same purchases on this seed (identical
five jokers) and reached 23 blinds, losing the Ante 8 boss with ft01_s3's hand play; shop01_s1 bought Scholar as well
as Space Joker and reached 17. So the win is a deviation from C that happened to be good on this seed, repeated by
two of three clones, plus ft01_s2's hand play on the last boss. It is not evidence that the clone copies C well
(it does not: SellJoker 0.00) and not evidence that the clone is a better shop than C (C beats it by 1.2 blinds on
average).

What can be claimed. "First own-shop win in the corrected simulator" is accurate: on ca0c061 and 42404f6 no own-shop
row has a win (`eval_summary.csv` in both folders, all non-shop rows win_rate 0, max_blinds under 24). The older
`data/eval_summary.csv` has run05_s3 greedy with one win on e66de78, but README line 67 records that run05 trained and
was first evaluated in a mutated game and that its "first win" does not reproduce; AGENTS.md line 44 ("one win in any
network's own shop") refers to that row and should be reconciled. What cannot be claimed: any win rate above noise
(one copy won one panel seed, 1 of 300; the other two won none; the wins readout is per copy, not pooled).

## 3. The failure analysis

The thread's numbers reproduce from `runs/shop01_sK_panel/results.json` arm A and the recorded + C rows:

| | s1 own | s1 + C | s2 own | s2 + C | s3 own | s3 + C |
|---|---|---|---|---|---|---|
| BuyCard by ante 1-5 | 403 / 526 / 160 / 37 / 3 | 398 / 578 / 311 / 95 / 27 | 405 / 534 / 142 / 29 / 3 | 409 / 569 / 317 / 105 / 29 | 405 / 558 / 151 / 22 / 2 | 411 / 599 / 315 / 105 / 26 |
| SellJoker, whole panel | 1 | 222 | 1 | 240 | 13 | 248 |
| jokers held at Ante-4 death | 4.93 (n 124) | 4.74 (n 69) | 4.80 (n 113) | 4.51 (n 74) | 4.85 (n 124) | 4.62 (n 72) |
| games ending with 5 jokers | 0.74 | 0.63 | 0.67 | 0.59 | 0.72 | 0.63 |
| games reaching Ante 4 / Ante 5 | 210 / 86 | 204 / 135 | 204 / 91 | 218 / 144 | 223 / 99 | 215 / 143 |
| mean dollars at shop entry, Ante 3 / 4 / 5 | 10.7 / 14.9 / 21.5 | 10.0 / 13.3 / 18.4 | 10.9 / 15.6 / 22.2 | 10.0 / 13.5 / 18.8 | 11.0 / 16.4 / 24.7 | 10.0 / 13.5 / 19.3 |

Reading: the own shop reaches Ante 4 as often as C does and then loses about half of those games where C loses a
third. Buying stops from Ante 3 because the slots fill and the clone never sells. Money is not the limiter: the clone
holds more money than C at every ante from 3 on, because it buys nothing.

The code (`scripts/shop_head.py`, `shop_logits`). Each row's logit is `shop_out(tanh(shop_mid(tanh(shop_row(row) +
shop_ctx(ctx)))))`, where `row` is that index's own 61 features plus its key embedding and `ctx` is the latent (64),
`global` (235), the five held-joker rows, the two consumable rows and the sum of the held jokers' key embeddings.
No term reads another row. The thread's statement is correct as far as it goes, but the data say something stronger.

Diagnostic (shop01_s1's saved head on its 15,804 held-out decisions across rounds 0 to 2):
- 7,526 decisions (48%) are shop-phase states with five jokers held and a SellJoker row legal. Labels there: leave
  3,680, reroll 3,187, swap_sell 493 (6.5%), planet 87, planet_use 68, buy 11. Head predictions: NextRound 3,926,
  Reroll 3,475, UseConsumable 81, BuyCard 43, SellJoker 1.
- On the 493 swap_sell states the head predicts Reroll 265, NextRound 226, SellJoker 1. The label's row ranks 2nd
  among legal rows in 295 of 493 (60%), 3rd in 98. Mean P(any SellJoker row) 0.090 on swap_sell states vs 0.039
  elsewhere; AUC 0.759. On swap_sell states the head's best SellJoker row is the label's joker 69% of the time
  (chance about 20%): which joker to sell is learnable from the held-joker encodings; whether to sell is not.
- **In no full-slot state does `obs["shop_actions"]` contain a BuyCard row for an offered joker** (masked 0.000, legal
  0.002: 29 rows, all with has_slot 1 while five jokers are held, so a negative-edition offer or an extra slot from a
  held negative joker; the edition flag is 1.0 on some and 0 on others, the rest is inferred). jackdaw's action table
  drops Buy when there is no slot. So the offer is
  not in the rows at all; "the SellJoker row cannot see the other rows" is true but not the operative fact, since no
  row carries the offer. Attention or pooling over `shop_actions` rows cannot recover it.
- The offer is present only in `obs["shop_item"]` (10 x 9: key id as one float, set, cost, affordable, has_slot,
  edition, eternal, perishable, rental), which reaches the head only through the frozen 64-dim latent of a trunk
  trained for hand play while C ran the shop. That is the likely source of the AUC 0.76 (money, ante and some trunk
  leakage), and it is not enough.
- `c_value` is finite in 0 of 493 swap_sell states (it is recorded only for legal joker Buys and Picks), so the
  pre-registered fallback shop01v, built on the recorded `c_value`, would not have touched the swap gap.
- The second step of a swap, swap_buy (BuyCard with four jokers after a sale): 302 held-out states, agreement 0.934.
  Once a sale happens the clone would buy what C buys; the two-step plan is not the obstacle.
- jackdaw has no composite sell-then-buy action: `SwapJokersLeft/Right` (types 15, 16) reorder held jokers. A
  composite swap would be a wrapper construct (two engine steps in one env step).

Ranking the explanations. (a) Offer not observable by the head: supported by the table structure and by the AUC
sitting far below what a 6.5% base rate needs. (b) Class imbalance: contributes (the label is ranked 2nd, not last)
but with AUC 0.76 a threshold that recovers half the swap_sells (247 of 493) fires on 1,376 of the 7,033 non-swap
full-slot states (19.6%); one that recovers a quarter (124) fires on 555 (7.9%). Measured on the held-out set, not
interpolated: wrong sales outnumber right ones four or five to one at any useful threshold. (c) Two-step plan: ruled out by
swap_buy agreement 0.93. (d) Money: ruled out by the dollars table. (e) Covariate shift: small; the full-slot share of
decisions is 0.49, 0.46, 0.47 across rounds and agreement on full-slot states falls only from 0.925 (round 0) to 0.903
(round 2).

Cheap diagnostic that separates (a) from (b) further, for the thread: fit a logistic regression on the held-out
full-slot states with inputs (i) the head's P(sell) alone, (ii) plus the offered jokers' key ids and costs from the
recorded `obs_shop_item` columns 0 and 2 (the raw state is not stored, so encode_joker rows are not available offline).
If (ii) lifts AUC well above 0.9 the signal is identity and price, and the shop01b head will learn it; if it stays near
0.8 the signal is C's hidden valuation (a forward simulation of the board) and the composite action or C's swap delta
as a feature is the route. Cost: seconds, on the same loader as `/tmp/shop01_review/diag.py`.

## 4. DAgger readout and the epoch cap

- Readout 2: round-0 clone 0.908 (hard 0.747) vs final 0.913 (hard 0.766) on 3,684 round-2 held-out decisions,
  +0.004 overall, +0.019 on the hard set (the prediction was +0.05). DAgger helps when the student's own states
  differ from the teacher's; here the student's main deviation (not selling) puts it in states C also visits with full
  slots and a weak offer, which C labels leave or reroll, and the clone already gets those right. The round-1 and
  round-2 label blinds (10.37, 10.00) fell with student play, consistent with the panel gap.
- Epoch cap on r1 (60 of 60, validation NLL 0.269 at 60, 0.279 at 55): the frozen text allows saving the capped epoch.
  r1 only generated round 2's states; the three final clones chose epochs 57, 45, 50 with validation NLL minima 0.257,
  0.260, 0.255, and their held-out NLL (0.260 to 0.267) sits beside the validation NLL, so they are neither under- nor
  over-trained in a way that would move a 1.2-blind gap. Neither item changes the reading.

## 5. Next experiment, ranked

The discriminating facts: the offer is absent from the rows at full slots; `c_value` is NaN there; the second step
is already learned; money is not the limit.

1. **shop01b: the offer in the head's context (recommended).** Add to `ctx` a pooled encoding of `obs["shop_item"]`
   rows (key embedding from column 0 times NUM_CENTER_KEYS, shared with the head's existing key embedding; cost;
   affordable; has_slot) and, cheaper still, the max over offered jokers of a learned per-offer score. One change
   from shop01's recipe; the recorded 6,000 games already hold `obs_shop_item`, so no collection. Gate offline:
   held-out SellJoker agreement at least 0.3 and full-slot AUC at least 0.9 before a panel; then the same primary
   rule as shop01 on three seeds. Prediction: SellJoker agreement 0.3 to 0.6 (C's swap test is a forward simulation
   the head can only approximate from identities), Ante-4 deaths within 25 of C's, copies-mean -0.8 to -0.2. The
   lost wins support this route directly: every one of C's won games is a swap-built board (section 2).
   Risk: the held-joker rows are already in `ctx` and the head still could not use them for "sell"; if the offer
   rows lift AUC only to about 0.85, move to option 2.
2. **Composite swap action in the wrapper** (sell the weakest, buy X, one action; label = C's swap target). Removes the
   two-step plan and the sell-without-offer scoring at once, but it is a wrapper and action-space change (blast
   radius: masks, tests, scripted_shop's shadowing), and the per-row head still needs the offer in the row, which a
   composite row carries by construction. Second choice, or the follow-up if option 1's AUC stalls.
3. **Class weighting or a sell bonus**: only as an add-on to option 1. Alone it trades 1,376 wrong sales for 247 right
   ones at AUC 0.76 (measured on the held-out full-slot states).
4. **shop02 PPO from shop01**: not yet. PPO cannot discover a sale whose value it cannot observe, and a 1.2-blind
   deficit to C with 0 sells is a poor start; run it from shop01b when the clone is at C's level.
5. **shop01v (C's value as a feature)**: as recorded, dead for swaps (NaN at every swap_sell state). It would need C's
   swap delta per offered joker recorded as well; at that point option 1 with the swap delta as an extra context
   feature is the same experiment with a stronger hint, worth keeping as the fallback if option 1's offline gate fails.

## Claims to check

1. sha256 of `notes/decisions/shop01_preregistration.md` is 4feb6fd7...915a8; `git log` shows commit 9375ef7.
2. `logs/shop01_primary.py` run without `--out` prints s1 -1.23 (CI -1.65 to -0.81), s2 -1.41 (-1.84 to -0.97),
   s3 -0.99 (-1.42 to -0.56), copies-mean -1.21 (-1.54 to -0.88), verdict NO MEASURED READING.
3. `per_seed.csv` has 143 rows at seed 100281; only shop01_s2 greedy has blinds 24; next highest 23 (run07_s2@2M,
   shop01_s3); ft01_s1/s2/s3@1M+shopC score 17 / 14 / 13 there.
4. `runs/shop01_s2_panel/results.json` arm A seed 100281: steps 155, masked_taken 0, dead_end 0, score_checks 47 =
   score_matches 47, 23 shop visits, events NextRound 23, Reroll 20, BuyCard 5 (Green Joker, Splash, Space Joker,
   Card Sharp, Ramen), one Reroll then NextRound every visit from Ante 3 visit 2.
5. `data/jackdaw_42404f6/shop_baseline/ft01_s2@1M+shopC/events.csv` seed 100281: buys Green Joker, Splash, Scholar,
   Ramen, pack pick Smiley; runs.csv row blinds 14, ante 5.
6. shop01_s3 arm A seed 100281: blinds 23, ante 8, jokers at end identical to s2's five. shop01_s1: 17 blinds,
   jokers Green Joker, Splash, Scholar, Space Joker, Ramen, Wily (six jokers listed; check whether Wily is a negative
   edition, otherwise a slot-count question).
7. `eval_summary.csv` on 42404f6 and ca0c061: no non-shop row with win_rate above 0 or max_blinds 24. `data/eval_summary.csv`
   row run05_s3 greedy: max_blinds 24, win_rate 0.0033, evaluated in the mutated game (README line 67). AGENTS.md line 44
   "one win in any network's own shop" refers to it.
8. `scripts/shop_head.py` `shop_logits`: per-row term `shop_row(rows)` plus a shared `shop_ctx(ctx)`; ctx = latent,
   global, joker rows, consumable rows, pooled held-key embedding; no cross-row term.
9. jackdaw `encode_observation` passes `shop_cards + shop_vouchers + shop_boosters` as `shop_item` (9 features, key id
   as a normalised float in column 0); `ShopFreeExtractor` keeps every key but `shop_actions`, so the frozen trunk sees it.
10. Diagnostic on shop01_s1's held-out games (15,804 decisions): 7,526 full-slot shop states with a legal SellJoker
    row; 493 swap_sell labels; head predicts SellJoker once; label ranked 2nd in 295; AUC 0.759; best SellJoker row =
    label's row 69.4%; masked BuyCard-joker rows present in 0.000 of full-slot states, legal ones in 0.002 (29 rows,
    has_slot 1 in all, edition flag 0 or 1.0); c_value finite in 0.000 of swap_sell states; swap_buy agreement 0.934
    (n 302). Threshold on P(sell) recovering 247 of 493 swap_sells (0.0712) fires on 1,376 of 7,033 other full-slot
    states; recovering 124 (0.1263) fires on 555. Scripts: `/tmp/shop01_review/diag.py`, `diag2.py` (not in the repo).
11. Per-ante BuyCard, SellJoker, jokers-at-Ante-4-death, five-joker share, Ante 4 and 5 reach counts and dollars by
    ante as in the section 3 table (from results.json arm A rows and events, and the + C runs.csv, events.csv,
    visits.csv).
12. bc_log.json best epochs: r0 58, r1 60 (cap), s1 57, s2 45, s3 50; final held-out SellJoker 0.002 / 0.000 / 0.006
    (n 495 / 506 / 502); train SellJoker agreement at the chosen epoch 0.0003 to 0.010.
13. Readout 2: full-slot share by round 0.487 / 0.457 / 0.471; agreement on full-slot states 0.925 / 0.920 / 0.903
    (shop01_s1 head, held-out games).
14. jackdaw ActionType 15 and 16 are SwapJokersLeft/Right (reordering); there is no sell-and-buy composite action.
15. C's rule 5 in `scripts/scripted_shop.py` (lines 626 to 632): one reroll per visit if spendable money minus the
    cost stays above the reserve, then leave.
16. `ft01_sK@1M+shopC/events.csv` for K = 1, 2, 3 at seeds 100079, 100230, 100276, 100279: exactly three SellJoker
    events (rule swap_sell) per game, in Antes 5/5/6, 3/5/5, 3/3/4 and 4/4/8; 8 or 9 BuyCard plus PickPackCard events
    per game. `per_seed.csv` own-shop blinds on those seeds: shop01_s1 12 / 8 / 14 / 17, shop01_s2 11 / 11 / 8 / 17,
    shop01_s3 11 / 14 / 14 / 17.
