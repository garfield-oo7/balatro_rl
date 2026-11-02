# shop01b: independent review of the result (fresh Fable advisor, 2 Nov 2026)

Reviewer: a fresh Claude Fable sub-agent that did not build or run the experiment. Read-only on the repo; diagnostics
under `/tmp/shop01b_result/` (`diag.py` panel events per ante and the four lost seeds; `check_verdict.py` raw-row
cross-check and event-prefix comparison; `diag2.py`, `diag3.py`, `diag5.py`, `diag6.py`, `diag7.py` score
`runs/shop01b_s1/final.zip` on its 597 held-out label games through the G0b review's symlink folder
`/tmp/g0b_review/held`; 2 cores pinned, under 1.5 GB, about 20 s each). The advisor tool was consulted once on the
plan and once on the draft. Pre-registration checked: `notes/decisions/shop01b_preregistration.md` hashes to
dc23bfec2e953e67c5aa1e7dd4c4af708be7550b55f20f2f95596de2303d610b, last changed in commit 67e19b1, the frozen values.

## Short answer

1. **NO MEASURED READING is the correct verdict** and it recomputes from the raw rows, not only from `per_seed.csv`:
   copies-mean -0.758, CI -1.048 to -0.467. Every seed mean is above -1.0 (-0.79, -0.80, -0.68); the CI's lower edge
   misses the bar by 0.05. The three predictions were met; the clone gained +0.30 to +0.61 blinds over shop01 on the
   same seeds. No loophole: summed over the 900 arm A rows, masked actions taken 0, dead ends 0, unexplained score
   mismatches 0 (53 of the known "view" kind); all but 13 of the 420 sells are followed by a purchase in the same visit.
2. **Where the 0.76 blinds go.** The clone makes 52 to 73 percent of C's sells (116 / 182 / 122 vs 222 / 240 / 248
   per 300 games) and the shortfall grows with the ante: at Ante 4 it sells 15 / 20 / 15 times against C's 38 / 52 / 54,
   at Ante 5 0 / 2 / 0 against 12 / 10 / 10. Offline the head's argmax recall on C's sell states falls 0.50, 0.42,
   0.20, 0.00 from Ante 2 to Ante 5 while the AUC stays 0.93 to 0.97: the ranking is good at every ante, the operating
   point is not. The same holds along money: recall 0.11 when the clone holds under 5 dollars (C sells there because
   the sale funds the buy), 0.51 at 5 to 10 dollars. The sells it does make look like C's (sold joker about 4.5 dollars,
   bought about 5.3, same as C; 1 of 116 sells not followed by a buy). It sells the same cheap set C sells (Joker,
   Crazy, Photograph, Zany, Wily, Droll, Wrathful Joker); C's list adds Scholar, Clever, Odd Todd and Lusty Joker. Buy errors are the other half of the gap and
   were there in shop01 too: per held-out game the head makes 0.74 sell errors and 1.03 buy errors (0.47 missed buys,
   0.20 wrong item, 0.36 buys where C rerolls or leaves). Three of the four seeds C wins are lost on an Ante-2 buy or
   pack pick, not on a sell.
3. **The clone does not drift into states the labels never covered.** The r1 and r2 students never sold, so those
   rounds already hold stale boards; C's swap rate at Ante 4 is 3.8 / 4.3 / 3.6 percent of full-slot states in rounds
   0 / 1 / 2 and the full-slot share of decisions is 0.51 / 0.48 / 0.50. A DAgger round r3 would add labels where the
   head already has them. The problem is a threshold at a 4 percent base rate, not missing coverage.
4. **Ceiling of this route.** At Ante 4 (base rate 3.9 percent, AUC 0.934) any operating point that recovers more than
   about half of C's sells makes more false sells than true ones (at recall 0.56: 81 false vs 52 true, held-out). BC
   with greedy argmax cannot reach C's late swap rate without paying that price, and whether a false sell is cheap or
   dear is unmeasured. That is why the ranking below puts a 40-minute decision-rule panel first (it measures the price)
   and shop02 PPO second (outcomes can set the threshold; labels cannot).

## 1. Verdict check

- `logs/shop01_primary.py --run shop01b` prints the lines in `data/shop01b/primary.txt` unchanged (s1 -0.79 CI -1.19
  to -0.39; s2 -0.80, -1.20 to -0.40; s3 -0.68, -1.10 to -0.27; copies-mean -0.76 +/- 0.29, CI -1.05 to -0.47).
- Raw cross-check (`check_verdict.py`): `per_seed.csv` shop01b_sK greedy equals `runs/shop01b_sK_panel/results.json`
  arm A `blinds` on 300 of 300 seeds for each K; arm C equals `ft01_sK@1M+shopC/runs.csv` on blinds, steps and
  jokers at end, 300 of 300 for each K (gate G2 as recorded); recomputed from those rows the per-seed differences are
  -0.790 +/- 0.399, -0.800 +/- 0.400, -0.683 +/- 0.412 and the copies-mean -0.758 +/- 0.291 (CI -1.048 to -0.467).
  Wins: own s2 100281 only; C s1 and s3 100079, 100230, 100276, 100279, s2 100079, 100279. As printed.
- Readouts spot-checked from arm A events and rows (`diag.py`): deaths by ante s1 own [19, 37, 30, 98, 86, 27, 3, 0]
  and C [18, 34, 44, 69, 73, 41, 13, 4]; SellJoker per game 116 / 300 = 0.39, 182 / 300 = 0.61, 122 / 300 = 0.41;
  BuyCard per game s1 1,255 / 300 = 4.18; readout 9 s1 10.27 - 9.83 = +0.44. All as in `data/shop01b/readouts.txt`.
- Honest framing for the write-up: the point estimate and all three seed means are on the REACHES side of -1.0 and
  the verdict is a CI miss of 0.05; the shop01 verdict had the same label with the point estimate on the FAILS side.
  The two results are not the same reading, and the entry should say so. The CI still treats three copies trained on
  the same 6,000 label games as independent along the panel axis only (shop01's caveat, unchanged).

## 2. Failure analysis (numbers with sources)

### 2a. Per ante, own shop vs C (arm A vs arm C of `runs/shop01b_sK_panel/results.json`; `diag.py`)

| | s1 own | s1 C | s2 own | s2 C | s3 own | s3 C |
|---|---|---|---|---|---|---|
| SellJoker, Antes 2 / 3 / 4 / 5 | 30 / 71 / 15 / 0 | 45 / 124 / 38 / 12 | 54 / 106 / 20 / 2 | 47 / 129 / 52 / 10 | 42 / 65 / 15 / 0 | 51 / 131 / 54 / 10 |
| BuyCard, Antes 3 / 4 / 5 | 245 / 57 / 8 | 311 / 95 / 27 | 278 / 64 / 15 | 317 / 105 / 29 | 219 / 53 / 5 | 315 / 105 / 26 |
| UseConsumable, Antes 2 / 3 / 4 | 17 / 16 / 3 | 28 / 29 / 14 | 16 / 17 / 6 | 28 / 23 / 10 | 9 / 3 / 1 | 33 / 28 / 8 |
| games reaching Ante 4 / 5 / 6 | 214 / 116 / 30 | 204 / 135 / 62 | 216 / 119 / 31 | 218 / 144 / 58 | 224 / 116 / 36 | 215 / 143 / 69 |
| deaths in Ante 4 | 98 | 69 | 97 | 74 | 108 | 72 |
| jokers held at Ante-4 death | 4.82 | 4.74 | 4.62 | 4.51 | 4.78 | 4.62 |
| mean dollars at shop entry, Antes 3 / 4 / 5 | 10.3 / 13.9 / 20.4 | 10.0 / 13.3 / 18.4 | 10.2 / 13.8 / 19.8 | 10.0 / 13.5 / 18.8 | 10.6 / 15.3 / 23.5 | 10.0 / 13.5 / 19.3 |
| sells followed by a joker buy in the same visit | 115 of 116 | 221 of 222 | 176 of 182 | 239 of 240 | 116 of 122 | 247 of 248 |
| swap pairs: sold cost / bought cost (mean dollars) | 4.48 / 5.08 | 4.62 / 5.38 | 4.60 / 5.23 | 4.50 / 5.41 | 4.62 / 5.34 | 4.51 / 5.36 |
| shop visits holding 50 dollars or more, Antes 4 / 5 | 6 / 7 | 6 / 8 | 9 / 10 | 9 / 6 | 9 / 9 | 6 / 7 |

Reading. The clone reaches Ante 4 as often as C and then dies there 45 to 48 percent of the time against C's 33 to
34 percent (shop01: 56 to 59 percent). It arrives with the board Ante 2 and 3 shopping built, where it made 59 to 91
percent of C's swaps (s2 the most), and then almost stops swapping. Reroll and leave counts match C's per visit; planet use is about
half of C's (readout 3's UseConsumable 0.16 vs 0.30). Money is not the limiter (the clone holds slightly more at every
ante, as in shop01, but the difference is now under 1 dollar through Ante 4) and money hoards are not widespread (the
50-dollar visit counts match C's; seed 100079, where all three copies sit on 109 to 174 dollars from Ante 4, is one
seed, and C's own game there also holds 134 to 185 dollars). In form the swaps the clone makes are C's: the same cheap
joker out, a slightly dearer one in, a purchase right after.

### 2b. Why the sells stop: the operating point falls with ante and with money (held-out, shop01b_s1 head; `diag2.py`, `diag3.py`)

Full-slot held-out states (7,526; 493 swap_sell), argmax decision:

| by ante | states | C sells | base rate | argmax recall | false sells | AUC |
|---|---|---|---|---|---|---|
| 2 | 872 | 126 | 14.4 % | 0.50 | 3.1 % | 0.942 |
| 3 | 2,465 | 258 | 10.5 % | 0.42 | 1.3 % | 0.957 |
| 4 | 2,415 | 93 | 3.9 % | 0.20 | 0.9 % | 0.934 |
| 5 | 1,268 | 14 | 1.1 % | 0.00 | 0.1 % | 0.966 |

| by dollars held | states | C sells | base rate | argmax recall |
|---|---|---|---|---|
| 0 to 4 | 1,933 | 96 | 5.0 % | 0.11 |
| 5 to 9 | 2,450 | 235 | 9.6 % | 0.51 |
| 10 to 14 | 1,496 | 111 | 7.4 % | 0.40 |
| 15 to 29 | 1,188 | 45 | 3.8 % | 0.29 |

At Ante 4 and above with under 5 dollars (622 states, 6 C sells) recall is 0.00. The median total SellJoker mass on
C's sell states is 0.61 at Ante 2, 0.55 at Ante 3, 0.36 at Ante 4, 0.17 at Ante 5: the head's belief tracks the base
rate, so at Ante 4 a Reroll or NextRound row wins the argmax even when the head ranks the state as a likely swap.

Is the Ante-4 conservatism a learned ante prior? Partly. Shuffling `global[10:12]` (ante and round) across the
full-slot states moves Ante-4 recall from 0.20 to 0.29 and Ante-2 from 0.50 to 0.40 (`diag6.py`); the rest is not
attributable to the ante feature itself (correlates such as reroll cost, offer rarity and hand levels stay in place). Shuffling the dollars feature lifts
the under-5-dollars recall from 0.11 to 0.32 but raises Ante-2 false sells from 3.1 to 13.4 percent: the money feature
is doing C's affordability test, not acting as a bare prior. A per-ante bias alone is therefore not the fix.

The trade available by moving the operating point on this head (same 7,526 states; per-game counts on the 299 r0
held-out games, where C sells 0.82 per game; `diag3.py`):

| decision rule | recall | false-sell rate | recall A2 / A3 / A4 / A5 | true sells per game | false sells per game |
|---|---|---|---|---|---|
| argmax (the recipe) | 0.385 | 1.04 % | 0.50 / 0.42 / 0.20 / 0.00 | 0.29 | 0.11 |
| total SellJoker mass vs best other row | 0.517 | 1.83 % | 0.61 / 0.57 / 0.34 / 0.00 | 0.40 | 0.22 |
| SellJoker logits + ln 2 | 0.584 | 2.35 % | 0.66 / 0.63 / 0.43 / 0.14 | 0.45 | 0.28 |
| SellJoker logits + ln 3 | 0.651 | 3.44 % | 0.71 / 0.71 / 0.51 / 0.14 | 0.52 | 0.43 |
| SellJoker logits + ln 5 | 0.742 | 4.79 % | 0.81 / 0.79 / 0.59 / 0.36 | 0.60 | 0.60 |

Beyond the argmax point every extra true sell costs about one false sell (a state where C rerolls or leaves; the
clone would then buy the offer, swap_buy agreement 0.96). The right-joker rate stays 0.68 to 0.72 under every rule.
These are static counts on C's trajectories; in own play the clone visits more full-slot states, so both columns scale
up together. The G0b review's "about 11 points of recall lost to mass splitting" is the second row: recovering it
costs 0.11 false sells per game.

### 2c. Buy and pick errors are the other half (held-out r0 games, 299; `diag7.py`)

2.01 disagreements per game with C's label. Sell side 0.74: missed sell 0.52 (SellJoker labelled, head rerolls 0.26 or
leaves 0.25), wrong joker 0.11, false sell 0.11. Buy side 1.03: missed buy 0.47 (BuyCard labelled, head rerolls 0.28,
leaves 0.10, opens a pack 0.09), wrong item 0.20, false buy 0.36 (head buys where C rerolls 0.20 or leaves 0.12).
Pick errors 0.08. By ante the sell errors peak at Ante 3 (0.37 per game) and the buy errors at Ante 2 (0.39). The
shop01 to shop01b change touched only the sell side (BuyCard agreement 0.86 before and after) and bought +0.30 to
+0.61 blinds; the buy side is untouched and of the same size. Whether more label games would move it is unmeasured
(no learning curve exists; see experiment 3 below).

### 2d. The four seeds C wins (`check_verdict.py` event-prefix comparison, `diag.py` traces)

| seed | copy | identical event prefix | first divergence (own vs C) | own blinds (shop01 in brackets) |
|---|---|---|---|---|
| 100276 | s3 | 30 of 43 own / 57 C, through Ante 4 visit 1 | Ante 4, 4 dollars: own NextRound; C sells Scary Face (4 $) and buys Cavendish (4 $) | 17 (14) |
| 100276 | s1, s2 | 15 / 19: Ante 3 sell order (Joker vs Scholar, both sold that visit); same board by Ante 4 | at Ante 4 C again swaps Scary Face for Cavendish; neither copy sells | 18, 13 (14, 8) |
| 100079 | all | 8: Ante 2 at 24 dollars, own buys Devious; C rerolls | own reaches C's identical five-joker board by two swaps; C then swaps three times in Antes 5 to 6 (Ramen, Bootstraps, Stuntman); own sells 0 / 1 / 0 times after Ante 2 with 109 to 174 dollars | 16, 17, 16 (12, 11, 11) |
| 100230 | s1, s3 | 14: Ante 2 pack pick, own Ramen; C Stuntman | different boards from then on; C swaps Crazy, Mad, Joker in Antes 3 to 5 | 10, 11 (8, 14) |
| 100230 | s2 | 11: Ante 2 at 8 dollars, own buys Droll; C rerolls | | 8 (11) |
| 100279 | all | 7: Ante 2 at 5 dollars, own buys Hanging Chad; C leaves | C builds Green Joker, Misprint, Card Sharp, Abstract, Cavendish by swaps in Antes 4 to 8 | 17, 20, 19 (17, 17, 17) |

100276 (s3) is the clean case: same state, same offer, the clone leaves where C sells for 4 dollars with 4 in hand,
the lowest-recall cell in section 2b, and that one decision is the game (C wins at 24, the clone dies at 17). The
other three seeds are lost first on an Ante-2 buy or pick the clone makes against C's reserve or valuation; the
boards then differ and the late swaps C makes there (Antes 4 to 8) have no counterpart because the clone sells
nothing after Ante 3 on any of them. Shop01 scored 8 to 17 on these seeds; shop01b 8 to 20; C 24 on all (s2: 23 and
20 on 100230 and 100276, which it loses with ft01_s2's hand play).

### 2e. What this rules out
- Covariate shift the labels do not cover: no (section 3 of the short answer; `diag5.py`). The post-swap states a
  selling clone reaches are round-0 states (C's own swaps) and swap_buy agreement is 0.96.
- Money: no (section 2a).
- Timing of the sells it makes: in form right (sold about 4.5 dollars, bought about 5.3, buy follows in 99 percent of
  cases). False sells are about 1 in 4 of its sells offline (0.11 of 0.40 per game); whether those cost blinds is the
  open question.
- A hand-play or phase-switch bug: no (G2 300 of 300 on each seed, cross-checked against `runs.csv`).

## 3. Ranked next experiments (this box: 8 cores, 6 workers; BC 10 min, arm A panel about 13 min per seed)

Anchor for expected gains: shop01 to shop01b added 0.39 / 0.61 / 0.41 sells per game (offline about three in four of
them sells C would make) and +0.44 / +0.61 / +0.30 blinds: roughly 1 to 1.5 blinds per true sell per game at the top of
the head's ranking; later sells are worth less and come bundled with more false ones.

1. **shop01c: a pre-registered decision rule on the existing heads, no training.** Arm A panels only, the three
   shop01b heads, shop phase decision "if the total SellJoker mass exceeds the best non-sell row, take the best
   SellJoker row; else argmax" (row 2 of the table in 2b; it is what a composite swap action would give the head for
   free). The rule lives inside the policy's shop-phase predict, so the panel mode stays greedy and the rows stay
   comparable with every earlier agent's; the pre-registration should say so. Optional second arm: the same with SellJoker logits + ln 3 (row 4), to put a second point on the
   true-vs-false curve. Cost: a small change in the shop-phase predict path (blast-radius: hand play must stay bit
   for bit; re-run G2), held-out scoring in minutes, 3 x 13 min of panels per arm, about 1 h for both arms. Expected:
   +0.0 to +0.15 blinds for the mass rule, -0.1 to +0.25 for ln 3, if a false sell costs about what a true one gains
   then about zero. **Its main value is measuring the price of a false sell**, which decides whether class weighting
   (same effect, 1.5 h retrain) and the composite action (same effect, wrapper change) are worth building. Owner's
   decision: it is a new recipe (the decision rule is part of the recipe), so a new pre-registration, not an amendment.
2. **shop02: PPO on the shop from shop01b_sK.** The only route above C, and the remaining gap is the kind outcomes
   teach: a threshold at a 4 percent base rate and 0.36 buys per game that C would not make, both value questions
   the labels cannot settle. Before anything: a steps/s smoke with the shop head acting and C out of the loop
   (ft01's 29 steps/s was C's valuation cost; the hand-play runs do about 1,300; the shop02 figure is unmeasured and
   sets the budget), then a design round for the owner (trunk frozen or not; a KL or BC term to the clone so PPO does
   not unlearn the 0.93 agreement; entropy; run10's reward unchanged; 3 seeds; step budget from the smoke). Expected
   gain: unknowable before the smoke; the first PPO run in this project to be able to exceed C. Owner's decision.
3. **Learning-curve diagnostic, then more C games if it pays (buy side).** Train BC s1 on half the label games
   (about 10 min) and read held-out BuyCard and SellJoker agreement against the full-data 0.860 / 0.263. If agreement
   rises with data, record 3,000 more round-0 games (C acting, beta 1, about 64 min) and retrain all three seeds
   (1.5 h): the first experiment that could move the 1.03 buy errors per game. If flat, buy errors are C's
   valuation being unlearnable from identity and price, and only shop02 reaches them. No owner decision for the
   diagnostic; the collection is a recipe change.
4. **Class weighting or a sell bonus in the BC loss (retrain, 1.5 h).** Same operating-point move as experiment 1's
   ln w arm but learned; only worth its cost once experiment 1 says false sells are cheap. If chosen, fix the epoch
   rule to the metric gated (the G0b review: argmax SellJoker agreement swings 0.10 to 0.58 across plateau epochs).
5. **Composite swap action (fallback 2).** Its benefit to the head is the mass-vs-best rule of experiment 1 plus a
   row that carries the offer; experiment 1 measures the first part for free, and the offer is already in the
   context. Wrapper, mask and scripted_shop shadowing change; defer until experiment 1 is read.
6. **DAgger round r3 by shop01b_s1 (beta 0), then retrain.** Not now: the states the clone reaches are covered (C's
   Ante-4 swap rate 3.8 / 4.3 / 3.6 percent in rounds 0 / 1 / 2; full-slot share 0.51 / 0.48 / 0.50), and a round
   adds about 35,000 decisions to 155,698 at the same base rate. Expected +0.0 to +0.1 for 32 min plus 1.5 h.
7. **C's swap delta per offer as a feature (fallback 1).** Drop. The delta is computed only by C's `Valuation`
   (`scripts/scripted_shop.py` lines 147 and 585 to 605: sampled hands scored on the board with and without each
   joker; about 0.6 s per visit in arm C's `valuation_seconds`). A clone that reads it needs C running in its env at
   inference: that is C with a wrapper, not a learned shop, and a shop02 built on it inherits ft01's 29 steps/s.

The diagnostics for this review are under `/tmp/shop01b_result/` and vanish on a reboot; copying them to
`logs/shop01b/result_review/` is the campaign thread's call, as for the G0b review.

Suggested order: 1 and 3's diagnostic now (together under 1.5 h, both answer questions shop02's design needs), the
shop02 smoke in parallel on the idle cores, then the owner's decision on shop02's design with those three numbers in
hand.

## 4. Claims to check

1. `sha256sum notes/decisions/shop01b_preregistration.md` = dc23bfec...610b; `git log -1 -- <file>` shows 67e19b1.
2. `logs/shop01_primary.py --run shop01b` prints copies-mean -0.76 +/- 0.29 (CI -1.05 to -0.47), NO MEASURED READING.
3. `/tmp/shop01b_result/check_verdict.py`: per_seed.csv shop01b_sK == arm A blinds 300/300 for K = 1, 2, 3; arm C ==
   `ft01_sK@1M+shopC/runs.csv` (blinds, steps, jokers_at_end) 300/300; copies-mean from raw -0.758 +/- 0.291.
4. Arm A event counts (`diag.py`): SellJoker by Antes 2 / 3 / 4 / 5 = s1 30 / 71 / 15 / 0, s2 54 / 106 / 20 / 2,
   s3 42 / 65 / 15 / 0; arm C 45 / 124 / 38 / 12, 47 / 129 / 52 / 10, 51 / 131 / 54 / 10. BuyCard Antes 3 / 4 own
   245 / 57, 278 / 64, 219 / 53; C 311 / 95, 317 / 105, 315 / 105.
5. Sells followed by a joker BuyCard or PickPackCard before the visit's NextRound: own 115 / 116, 176 / 182,
   116 / 122; C 221 / 222, 239 / 240, 247 / 248. Mean sold cost 4.48 to 4.62, bought 5.08 to 5.34 (own); C 4.50 to
   4.62, 5.36 to 5.41 (`diag4.py`).
6. Games with ante >= 5: own 116 / 119 / 116, C 135 / 144 / 143; ante >= 6: own 30 / 31 / 36, C 62 / 58 / 69.
7. Held-out shop01b_s1 (`diag2.py`): full-slot states by Ante 2 / 3 / 4 / 5 = 872 / 2,465 / 2,415 / 1,268 with
   126 / 258 / 93 / 14 swap_sell; argmax recall 0.500 / 0.419 / 0.204 / 0.000; AUC 0.942 / 0.957 / 0.934 / 0.966;
   by dollars 0-4: 1,933 states, 96 positives, recall 0.115; 5-9: 2,450 / 235 / 0.511.
8. `diag3.py` table: argmax recall 0.385, false 1.04 %, r0 per game 0.29 true / 0.11 false; mass-vs-best 0.517 /
   1.83 % / 0.40 / 0.22; + ln 3 0.651 / 3.44 % / 0.52 / 0.43; + ln 5 0.742 / 4.79 % / 0.60 / 0.60.
9. `diag5.py`: swap_sell share of Ante-4 full-slot states by round 3.8 / 4.3 / 3.6 %; full-slot share of shop
   decisions 0.508 / 0.479 / 0.496.
10. `diag6.py`: shuffling global[10:12] over full-slot states gives Ante-4 recall 0.29 (from 0.20) and Ante-2 0.40
    (from 0.50); shuffling global[12] gives recall 0.32 at 0-4 dollars (from 0.11) and Ante-2 false sells 13.4 %
    (from 3.1 %). Dollars are stored as log2(dollars + 1) in global[12].
11. `diag7.py` on r0 held-out games (299): 2.01 disagreements per game; SellJoker -> Reroll 0.26, SellJoker ->
    NextRound 0.25, BuyCard -> Reroll 0.28, Reroll -> BuyCard 0.20, NextRound -> BuyCard 0.12, BuyCard -> BuyCard 0.20.
12. Event prefixes (`check_verdict.log`): s3 100276 identical for 30 events, divergence Ante 4 own NextRound at
    4 dollars vs C SellJoker j_scary_face cost 4; s1/s2/s3 100079 identical 8, divergence Ante 2 own BuyCard
    j_devious at 24 / 24 / 26 dollars vs C Reroll; 100279 identical 7, own BuyCard j_hanging_chad at 5 dollars vs C
    NextRound; s1/s3 100230 identical 14, own PickPackCard j_ramen vs C j_stuntman.
13. `scripts/scripted_shop.py`: `best_swap_delta` is set at line 597 from `val.swap(weak, c) - val.remove(weak)`
    where `val` is a `Valuation` (line 147, sampled hands); arm C `visits[0].valuation_seconds` on seed 100000 is
    0.62 s for 6 valuations. `notes/decisions/ft01_preregistration.md` line 54: 29 steps/s with C in the loop;
    README line 138: about 1,300 steps/s for the hand-play recipe.
14. Arm A rows summed per seed: masked_taken 0 / 0 / 0, dead_end 0 / 0 / 0, score_mismatch_unexplained 0 / 0 / 0,
    score_mismatch_view 19 / 15 / 19 of 5,729 / 5,984 / 5,588 score checks. Top sold keys per copy and for C: `diag.log`.
15. `record_shop_labels.py` takes `--student` and `--beta` (lines 20, 151); label round configs give first_seed
    0 / 3000 / 4500 and games 3,000 / 1,500 / 1,500.
