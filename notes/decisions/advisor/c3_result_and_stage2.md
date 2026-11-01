# Advisor round: the C3 v1 result and what shop01 stage 2 must now fix (1 Nov 2026)

Fresh Claude Fable advisor (Fable 5.1), read-only; did not build or review the C3 work. Campaign protocol step 6
after the seed-1 panel. Read: AGENTS.md, `campaign_protocol.md`, `shop01_plan.md`, `c3_preregistration.md` (frozen,
sha256 e421580e...), `shop01_campaign.tsv` (all 28 rows), `data/shop01/c3_primary_s1.txt`, the
`ft01_s1@1M+shopC3` and `+shopC` rows (runs, events, visits), `per_seed.csv`, `eval_summary.csv`,
`runs/shop01_c3_s1_panel/`, `logs/shop01_c3_primary.py`, `advisor/c3_preregistration_review.md`,
`advisor/shop01_plan.md` (sections B-C, E, G, H), `shop01_facts.md`. Diagnostics: about 2 CPU-minutes of one core
(`logs/shop01_c3_primary.py` re-run, paired tallies from the CSVs). No panel, no training, no edits except this file.

## 1. The verdict checks out

Recomputed from `data/jackdaw_42404f6/per_seed.csv` (greedy rows) and cross-checked against the two `runs.csv` files
(every per-seed blind count matches):

| Quantity | Verdict row | Recomputed |
|---|---|---|
| C3 mean / C mean | 11.24 / 11.06 | 11.240 / 11.063 |
| Paired d, 95% CI (1.96 sd ddof 1 / sqrt 300) | +0.18 +/- 0.27, (-0.09, +0.44) | +0.1767 +/- 0.2652, sd 2.343 |
| Better / worse / same | 53 / 32 / 215 | 53 / 32 / 215 |
| Wins C3 / C | same four seeds | 100079, 100230, 100276, 100279 both; 0 new, 0 lost |
| Rule applied | NO MEASURED DIFFERENCE | mean < +0.5 and CI lower end < 0: NO MEASURED DIFFERENCE. Not BELOW THE BAR (that needs the lower end > 0). Correct. |

Readouts, each recomputed from `events.csv` / `visits.csv` / `runs.csv`:
(1) Arcana opens 238 = 0.79 per game, Tarot picks 238 = 0.79: right. (2) Justice 32, Magician 28, Hierophant 26,
Empress 23, Hanged Man 20; World 17 (joint 7th): right, "3 of 4 named" is right. (3) Joker BuyCard including swap buys
1319 vs 1331 = 4.40 vs 4.44: right. (4) Dollars entering Ante 1-4 shops 9.67 vs 9.96: right. (5) Stone Joker 2 (C:
0 gated jokers): right. (6) Jokers at end 4.247 vs 4.220: right. (7) `enhanced_at_end` mean 0.733, 140 of 300 games
with an `arcana` open event: right. (8) Steel played 19, held 32: right. (9) 37.09 s per game from the ckpt jsonl:
right. (10) `first_arcana_visit` median over the 140 opened games is 3 (55 at visit <= 2, 74 at <= 3): right.
Panel 300 of 300, `eval_summary.csv` row 11.24 (0.55), win rate 0.0133. The frozen rule was applied as written; no
confirmation panel is due.

One evidence line the verdict row should carry: **all 160 games in which rule 4b never fired are bit-identical to C**
(blinds, steps, `jokers_at_end`; 161 fully identical games = those 160 plus one opened game whose pick changed
nothing). That is the off-path identity holding on the panel itself, not only in the 2-seed test, and it rules out an
rng leak from the valuation into the live game.

## 2. What the result means, and what it does not

**The pack changed 140 runs; the blind count changed in 85.** The 215 "same" games split into 160 that never opened a
pack (identical by construction) and 55 that opened one, diverged (53 of them differ in steps), and ended on the same
blind anyway. So the experiment's effective sample is 140 games, and the paired CI on those is +0.38 +/- 0.57.

**Direction positive, size inside the predicted band, not measured.** Among the 85 changed games the mean is
+0.62 +/- 0.93 (sd 4.39). 53 better against 32 worse gives a two-sided sign test p of about 0.03, but that is
exploratory (not pre-registered, ties dropped, the subset defined by C3's own decision), and the losses are the bigger
tail (-11, -10, -8, -8 against +9, +9, +8). The honest reading is the frozen one: the prediction "d between -0.5 and
+0.5" was met, and a true effect of +0.2 to +0.4 blinds would look exactly like this. A real but small gain is not ruled
out; nothing here supports changing the teacher. Deaths by ante shifted a little from Antes 2-3 (C 34 / 44, C3 29 / 39)
into Ante 5 (73 -> 87), with fewer Ante 7 deaths (13 -> 8): more runs got a blind or two further, none got through.

**The missed predictions have mechanisms, not mysteries.**
- *Joker buys not displaced (4.40 vs 4.44, predicted 0.1-0.6 fewer).* Rule 4b sits after C's buys and before the
  reroll, so the $3.62 per game spent on Arcana packs came out of rerolls (reroll spend $38.33 vs $40.43 per game,
  rerolls 7.68 vs 8.10), a little Planet and swap money (-$0.09, -$0.27) and 0.18 extra shop visits of income. The
  pilot's -0.3 jokers was 30-seed noise. For the deck-building idea this is the good news: the packs were nearly free
  in joker terms.
- *Enhanced cards at end 0.73 (predicted >= 1).* Three reasons. 160 games never opened a pack (among games with a
  pick the mean is 1.59). 101 of the 238 picks were Tarots that change suit, rank or count rather than enhance (Moon
  18, Strength 17, World 17, Death 13, Hanged Man 20, Star 8, Sun 8), so the tally cannot see them. Glass breaks: 32
  Justice picks (two cards each) left 22 glass cards at the end. The prediction assumed one enhancing pick per game;
  the readout should count "cards changed by a Tarot" if it is reused.
- *World not in the top five.* Justice led instead. Under a one-hand score test X2 Glass beats everything else a $4
  pack can give; the stage-0 per-Tarot ranking (Magician, Hierophant, Empress, Tower) was from a different estimator
  and peeked contents, so it was never a prediction of pick frequency.
- *37 s per game (predicted 25-35).* The valuation runs on the 6-worker panel beside five others; the pilot's 30 s
  was measured the same way but on 30 games. Infrastructure, not a result.

**For the owner's deck-building idea, bounded.** What the panel says: C's one-hand score test, pointed at Arcana
Tarots, with ft01's hand play, picks a Tarot in about one game in two, almost always in Antes 1-3 (216 of 238 opens),
pays for it out of rerolls, and gains something between -0.1 and +0.4 blinds. What it does not say: anything about
deck building as a strategy. The teacher cannot see past the next boss target (every value is divided by it, so a
one-card gain drops below `buy_bar` as targets grow: 14 opens in Ante 4, 8 after), never plans a second card toward
a theme, never sees the X-mult jokers an enhanced deck unlocks (Stone Joker bought twice, Steel / Glass / Lucky Cat
never), and hands the enhanced cards to a hand player that was never trained on them (Steel held 32 times, played 19;
it does not know Steel pays while held). A tie under those conditions was the likeliest outcome before the panel, and
it is what came out. "Not measured here" is the whole claim.

**Protocol items owed for this verdict (step 6.1):** the lab-notebook entry 38 and the results page rebuild are not
in the last commit; `eval_summary.csv` already cites "entry 38". The heartbeat stays armed until close-out.

## 3. Stage 2 with teacher C: what the pre-registration must now fix

Context: none of P1-P6 (`shop_view.py`, `shop_head.py`, `record_shop_labels.py`, `train_bc` flags, registration,
`shop01_lanes.sh`) exists in `scripts/` yet, although the plan said the teacher-independent parts would be built
during stages 0-1. The build order in `advisor/shop01_plan.md` section D stands; the pre-registration follows the
300-game round-0 smoke, as planned. Items the C3 result and the logged corrections change or settle:

1. **The `shop_actions` row cap.** The 6-game diagnostic (max 20, p95 19) saw shop tables and Buffoon packs only.
   With teacher C the student still lands in `pack_opening` for tag-awarded packs the frozen hand player's SkipBlind
   earns, and a jumbo Arcana pack is 198 rows (facts section 13). They are rare: of the 47 `skip_pack` events in the
   `ft01_s1@1M+shopC` row, 45 follow C's own Buffoon open with no joker worth picking (`_decide_pack` lines 689-690,
   710); only 2 are packs C did not open (C3 row: 3 of 54), about one game in 150. C's label there is always SkipPack,
   which is index 0 (type 7 precedes SellJoker 9 and PickPackCard 14), so the label is inside any cap. Recommendation: keep 32 for the shop phase, and (a) make the
   wrapper count overflow rows per phase (`shop/table_over_cap`), (b) add a test that every recorded label index is
   below the cap, (c) reword readout 6 from "table_over_cap 0" to "label or chosen action at or beyond the cap: 0;
   overflow tables counted and reported", (d) measure the per-phase maximum on the round-0 smoke and set the cap from
   it before the freeze. Rows beyond the cap get the large negative logit, so the clone can never pick a Tarot in a tag
   pack, which is C's behaviour anyway.
2. **The deck tally feature.** Not needed with C: C never changes the deck, so a deck-wide enhancement and seal count
   is near-constant in the labels (Marble Joker and bosses are the only sources) and would teach nothing. Drop it from
   stage 2; name it in the hand-off as the first observation change a deck teacher needs (section 4).
3. **The card-target scoring for Arcana picks** (plan: "if the teacher is C3"). Drop it with the deck tally. The shop
   head covers entity-indexed actions only; the pre-registration states this and notes that a deck teacher needs it.
4. **The label prefix.** `SHOP0`, `SHOP1`, `SHOP2` with numeric seeds from 0 as the design says, written into each
   round's `config.json` so `train_bc.load_games`' EVAL refusal keeps meaning. One fact the pre-registration should
   state so nobody re-derives it: in jackdaw 42404f6 an explicit `reset(seed=k)` deals the plain string `str(k)` and
   the prefix is used only for unseeded resets (`f"{prefix}_{episode_count}"`, `balatro_env.py:100`,
   `gymnasium_wrapper.py:257`). So the prefix in `config.json` is a label for the refusal check, not the deal; what
   keeps label games off the panel is the seed range: labels 0-4999 (or the design's per-round ranges), panel
   100000-100299, pilot 200000-200029, training `TRAIN<K>x<worker>_<n>`. The recorder should refuse any seed in
   100000-100299 outright.
5. **Epochs and learning rate.** Fixed from the 300-game round-0 smoke, `--keep-best` off, stated as numbers in the
   frozen document. The smoke must also measure what is still unverified: BC speed with cached latents, the head's
   parameter count, and the design's E.1 check (BuyCard agreement under 0.3 on the smoke makes shop01v the main arm).
   The smoke's seeds are label seeds, never panel seeds.
6. **The gates.** G0 (held-out hard-set agreement below 0.40 after round 0), G1 (seed-1 own-shop panel below 8.0) and
   G2 (identity) stand; nothing in the C3 result argues for moving them. G2 should pair on the three fields the C
   replay used (blinds, steps, `jokers_at_end`), against the recorded `ft01_sK@1M+shopC` rows; the replay tooling
   proved 300 of 300 is achievable (`runs/shop01_c_replay_s1`), so any difference is a bug, as the design says. The
   gates are computed by the lane script, not by an agent.
7. **The wins readout.** Per the superseding log row: panel seeds won per copy, paired against the `ft01_sK@1M+shopC`
   row, with the seed list, in the form `logs/shop01_c3_primary.py` already prints (new / lost / ever-won). No pooled
   Wilson interval over 900 games. The sharpest single check: 100079 and 100279 are won by every C arm with every hand
   player (15 of 15 each); a clone that drops either has lost C's shop on that seed. Prediction to state: each copy
   re-wins a subset of its teacher row's seeds (s1: 100079, 100230, 100276, 100279; s2: 100079, 100279; s3: all four),
   0 new. A win on any seed is the project's first win without a script and goes in the notebook as such.
8. **Readout 9's paired number, now available.** Popcorn + Ice Cream share of joker acquisitions in the ft01 + C rows:
   s1 7.4% (121 of 1629), s2 7.3%, s3 7.3% (BuyCard only: 7.7 / 7.4 / 7.5%). The "within 3 points" prediction has its
   baseline.
9. **Cost line.** Collection with C at the measured 8 s per game per worker: 3,000 + 1,500 + 1,500 games about 2.5 h
   at 6 workers; panels 3-9 min each. The C3 estimates (6 h, 11-14 h) come out of the plan.
10. **Baseline rows.** `ft01_sK@1M+shopC`, K = 1, 2, 3, as recorded (11.06 / 11.24 / 11.29). The C3 row stays in
    `data/` as a recorded arm but is not a baseline for anything in stage 2.

Nothing in the approved plan's stage-2 verdict rule (-1.0 non-inferiority, copies-mean) changes. What the C3 result
changes is only the branch: the teacher is C, so the two C3-conditional observation pieces are dropped and the cap
question becomes a tag-pack question rather than an Arcana-pick question.

## 4. Is C3 worth keeping, and what a deck teacher would need

**Keep the C3 arm and its tooling, not as a shop01 teacher.** `deck_value.py` (an unbiased conditional before/after
estimator, tested), the C3 arm, the deck readouts in `play_seed`, and the recorded `ft01_s1@1M+shopC3` row are all
reusable. The row is the first teacher in the project that puts enhanced cards into a deck, which makes it the natural
data source for two later things: a hand-play check on enhanced decks (does ft01 play Steel and Glass sensibly; the
19 played / 32 held readout says it does not know the difference), and a teacher variant to re-clone after shop02 if
PPO on the shop ever starts valuing the deck.

**What would have to change for a deck teacher to have a real chance**, in the order the evidence suggests:
1. *A horizon past the next boss.* Divide by a later target, or value the change over the remaining run, so Ante 4-8
   packs can clear the bar at all (14 of 238 opens in Ante 4, 8 later). This is the same change the fading-joker problem
   needs; C2s's one-ante horizon measured nothing, so it is a hypothesis, not a plan.
2. *A plan, not a one-card test.* A second Steel card is worth more than the first only to a valuation that scores
   held cards together with the gated joker it unlocks; the one-hand test values each pick alone. The gated jokers
   were bought twice in 300 games.
3. *A hand player that has seen enhanced cards.* ft01 was trained on 52 plain cards; it played 19 of 51 Steel
   encounters instead of holding them. A deck teacher measured through this hand player is capped by the hand player.
   The fix is training with the deck teacher in the loop (as run08 trained with C), which is a new recipe.
4. *Money.* The packs here cost rerolls, not jokers, which is cheap; a plan with two or three Tarots per run in Antes
   1-4 would start competing with $4-6 jokers, where entries 24-25 measured a blind of loss per reserve rule.
5. *The deck tally and card-target scoring in the observation* (items 2-3 above), before any clone of such a teacher.

Each is its own pre-registration. None belongs in shop01, and none should be built until shop01 has answered whether
the network can hold a shop at all.

## Claims to check

- `per_seed.csv` greedy rows `ft01_s1@1M+shopC3` vs `+shopC`: d mean 0.1767, sd 2.3432, half-width 0.2652; 53 / 32 /
  215; per-seed blinds equal the two `runs.csv` files.
- 160 games with no `rule == arcana` event in C3's `events.csv`; all 160 have identical blinds, steps and
  `jokers_at_end` to the C row; 161 games identical on all three fields in total.
- 140 games with an `arcana` open; among them d mean 0.379, half-width 0.567, 53 / 32 / 55; among the 85 games with
  d != 0 mean 0.624, sd 4.389; two-sided sign test on 53 of 85 about 0.03; d histogram tails -11, -10, -8, -8 and
  +9, +9, +8.
- Arcana opens by ante 58 / 91 / 67 / 14 / 6 / 1 / 1; cost $4 x 176, $6 x 57, $8 x 5; 86 games with one open, 54 with
  more; 4 picks beyond opens (tag packs or mega second picks), 4 opens without a pick.
- Tarot picks: Justice 32, Magician 28, Hierophant 26, Empress 23, Hanged Man 20, Moon 18, Strength 17, World 17,
  Death 13, Chariot 13, Tower 9, Star 8, Sun 8, Lovers 6; non-enhancing picks 101 of 238.
- `enhanced_at_end` mean 0.733; 212 games at 0; mean 1.59 over the 138 games with a pick; `enhancements_at_end`
  glass in 22 games; Steel played 19, held 32; Stone Joker bought 2 (C 0; no Steel Joker, Glass Joker, Lucky Cat).
- Money: reroll spend per game 38.33 (C3) vs 40.43 (C); rerolls 7.68 vs 8.10; Arcana spend 3.62 per game; joker
  BuyCard spend 17.37 + 3.70 swap vs 17.31 + 3.97; Planet 0.79 vs 0.88; visits 11.23 vs 11.05 per game; dollars
  entering Ante 1-4 shops 9.67 vs 9.96.
- Deaths by ante C3 18 / 29 / 39 / 67 / 87 / 44 / 8 / 4 (+4 wins) vs C 18 / 34 / 44 / 69 / 73 / 41 / 13 / 4 (+4).
- `runs/shop01_c3_s1_panel/ckpt/*.jsonl`: 300 rows, mean `seconds` 37.09.
- `ft01_s1@1M+shopC` `skip_pack` events 47 (C3 54); by event adjacency 45 (C3 51) directly follow an `OpenBooster`
  by C itself (a Buffoon pack with no joker worth picking), 2 (C3 3) do not and are tag-awarded packs. `_decide_pack`
  returns SkipPack for any pack without a Joker (and without a Tarot under C3) and for a Buffoon pack with no positive
  pick or swap, `scripted_shop.py:685-710`; pack_opening action order SkipPack, SellJoker, PickPackCard (facts
  section 13, type ids 7 / 9 / 14).
- Fading-joker share (Popcorn + Ice Cream of all joker acquisitions): ft01_s1/s2/s3 + C 7.4 / 7.3 / 7.3%; C3 7.1%.
- `scripts/` holds no `shop_view.py`, `shop_head.py`, `record_shop_labels.py` or `shop01_lanes.sh`; `train_bc.py`
  has no `--init` / `--train-only` / `--phases` flags (facts section 8 still holds).
- `evaluate.py` seed prefix `EVAL`; `scripted_shop.py:816` uses `make_env`'s default prefix `TRAIN`; both deal the
  plain seed string because jackdaw's `reset(seed=k)` passes `str(k)` (`gymnasium_wrapper.py:257-258`) and
  `balatro_env.py:100` applies the prefix only when no seed is given. `record_teacher.py` refuses `--prefix EVAL`
  without `--student`; `train_bc.py` refuses folders whose `config.json` prefix is `EVAL`.
- Last commit 6e6213e carries data, log and `c3_primary_s1.txt` only: no notebook entry, no results page rebuild.
