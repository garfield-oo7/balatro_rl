# v3.1 deep dive: how v3.1 plays compared with A2

Goal: find how v3.1 plays compared with Ablation A2, and where and why it loses more often. This part covers game
behaviour only. Training dynamics and the code audit are separate parts of the deep dive.

Data: the two V3_DEV evaluations (deals 1,100,000-1,100,999, 1,000 per copy, greedy, arm V3AO1) and the six curve
points per recipe (first 200 deals x 3 copies). Twins share a copy name and a training seed: v3.1 `v3_1_sK` against
A2 `v3_0_short_sK`. Every comparison pairs games by deal where it can. Labels: (measured) means read from the saved
game records by the scripts here; (inferred) means a reading of measured numbers; (guess) means a hypothesis that
these files cannot test.

## Summary

1. **v3.1 loses at the same walls as A2, earlier and more often.** The killers are the same Bosses (The Needle,
   The Wall, The Water, The Mouth, The Serpent, The Eye). The loss rate per Boss played is about twice A2's from
   Ante 2 on. Ante 4 is 10.5% against 4.4%, Ante 5 is 28.5% against 12.0%, Ante 6 is 41.2% against 20.8% (measured).
   Nothing new kills it (measured). Its deaths peak at Ante 5, A2's at Ante 7 (measured).
2. **Basic hand selection is the same.** On 601 paired deals where both twins played their first hand of Ante 1
   from the same eight cards, they chose the same hand type in 565 and scored 264.2 against 263.7 on average
   (measured).
3. **The build falls behind, through less shop work, not through a smaller board.** Both recipes hold about 5
   jokers at the Ante 4 Boss (5.01 against 5.06). v3.1's board is weaker. It holds 0.92 uncommon or rare jokers
   against 1.18, and 0.94 jokers with an edition against 1.54 (measured). From Ante 4 on it buys 24-46% fewer
   jokers per shop visit, and it rerolls 35-45% less. At Antes 4-5 it sells about half as many jokers (measured). It
   carries the unspent money instead. At the Ante 7 Boss it holds $40.7 against A2's $27.2 (measured).
4. **Late Bosses are harder for v3.1 even with a board of the same size and quality.** Take Ante 5 Bosses entered
   with 5 or more jokers, 1 uncommon or rare joker and 1 joker with an edition. v3.1 clears 72.8% of them and A2
   clears 86.5% (measured). That gap comes from late hand play or from board strength that these counts miss, such
   as joker synergy or a scaling joker's built-up value. The saved records cannot separate the two (inferred).
5. **Each copy has its own fixed habit.** s1 almost never sells a joker: 0.015 sells per shop visit against A2's
   0.30-0.37 in the final evaluation, and 0.016-0.054 at each curve point from 5M to 30M. s2 never skips a blind: 0 skips in 1,000 games, and 0 at every
   curve point (measured).
6. **The skip watch flags v3.1.** Late edition tags whose free joker was never taken: s1 86%, s3 50%, against the
   30% threshold. s2 has no skips (measured). The other two flags are clear. The cause is shop behaviour, not too
   much skipping. The board is full at 92% of these skips, and s1 never sells to make room (inferred).
7. **v3.1 learned the shop slowly, and its shop habits barely moved over training.** At 30M its shop numbers
   (rerolls 0.41 per visit, sells 0.21, 1.03 jokers with an edition at the Ante 4 Boss) are still below A2's at 5M
   (0.47, 0.23, 1.36) (measured). Its mean top Boss ante of 4.64 at 30M lies between A2's 10M and 15M points
   (4.39, 4.87) (measured). v3.1 was still rising
   at 30M: 16 then 20 wins per 600 curve games, and top Boss ante 4.44 then 4.64 (measured).

The cause, as far as the behaviour shows it (inferred): v3.1 is a slower learner of the economy and the shop. Its
weaker boards explain most of the early-to-mid loss. A remaining late gap exists at equal board counts. Some copies
locked into one habit early (s1 never sells, s2 never skips), and training never undid it. Why the entity network
learns the shop more slowly is a question for the training-dynamics and code-audit parts (guess: lower entropy, or
a weaker gradient, on the shop and skip action heads).

## 1. The readout numbers

Per twin, 1,000 deals each (measured; `tables/q1_readout.csv`, `numbers.json` `q1_paired`).

| Copy | A2 wins (Wilson 95%) | v3.1 wins (Wilson 95%) | Difference | v3.1 only / A2 only | Sign test p | Mean blinds, distinct (A2 / v3.1) | Mean top Boss ante (A2 / v3.1) |
|---|---|---|---:|---|---:|---|---|
| s1 | 133 (11.3-15.6%) | 13 (0.8-2.2%) | -12.0 pts | 8 / 128 | 6e-29 | 14.27 / 10.95 | 5.58 / 4.23 |
| s2 | 149 (12.8-17.2%) | 36 (2.6-4.9%) | -11.3 pts | 23 / 136 | 1e-20 | 13.06 / 15.48 | 5.54 / 4.62 |
| s3 | 126 (10.7-14.8%) | 31 (2.2-4.4%) | -9.5 pts | 21 / 116 | 4e-17 | 12.51 / 12.22 | 5.49 / 4.67 |
| Pooled | 408, 13.6% (12.4-14.9%) | 80, 2.7% (2.2-3.3%) | -10.9 pts | 52 / 380 | | 13.28 / 12.88 | 5.54 / 4.51 |

- **These six models on these deals.** The pooled difference is -10.9 points. Its deal-clustered 95% bootstrap
  interval is -12.5 to -9.5 points. The method is `paired.py`'s: resample the 1,000 deals with all copies of a deal
  together, 4,000 resamples, seed 20261215.
- **The recipe on new training seeds.** The three twin differences are -12.0, -11.3 and -9.5 points: mean -10.9,
  sample sd 1.3. The paired t is -14.7 on 2 degrees of freedom. The 95% interval is -14.1 to -7.7 points. All three
  copies lost by a similar margin, so no single bad copy drives this result.
- **Mean blinds does not rank these copies.** A skipped blind is never "beaten". v3.1 s2 never skips, so it has the
  highest mean blinds of all six copies (15.48) with a quarter of A2's wins. Compare on wins, Boss clears per ante
  and top Boss ante.
- **A note on the brief.** It lists A2 per seed as 126 / 149 / 133. The files say s1 133, s2 149, s3 126, and the
  table above uses the files.
- **One flag differs between the evaluations.** v3.1's copies run with `hand_cap` 32, and A2's with the default 8.
  All other flags match (`v3_eval.json`). This is part of v3.1's design, which lets the network see more than 8
  cards in hand. Section 4 shows those games.

## 2. Where runs end

Share of games that beat each ante's Boss, pooled (measured; `tables/q2_boss_clears_by_ante.csv`, per copy there):

| | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | 97.1% | 95.0% | 93.3% | 88.6% | 75.7% | 56.7% | 33.7% | 13.6% |
| v3.1 | 97.5% | 93.5% | 90.7% | 79.4% | 51.5% | 25.5% | 10.0% | 2.7% |

Loss rate per blind played, by ante (measured; `tables/q2_loss_rate_per_blind_played.csv`):

| Ante | Boss, A2 | Boss, v3.1 | Big, A2 | Big, v3.1 |
|---:|---:|---:|---:|---:|
| 2 | 1.7% | 3.0% | 0.5% | 1.0% |
| 3 | 1.6% | 2.2% | 0.5% | 0.8% |
| 4 | 4.4% | 10.5% | 0.8% | 1.9% |
| 5 | 12.0% | 28.5% | 3.1% | 8.1% |
| 6 | 20.8% | 41.2% | 5.0% | 13.5% |
| 7 | 32.7% | 50.3% | 10.4% | 18.2% |
| 8 | 56.3% | 68.1% | 7.3% | 13.2% |

- **Where deaths fall (measured; `tables/q2_death_ante_slot.csv`).** v3.1's deaths peak at Ante 5: 27.9% of its
  games end there, and 26.0% at Ante 6. A2's peak is at Ante 7 (22.9%) and Ante 8 (20.1%). The Boss is the
  killer in 78% of A2's deaths and 72% of v3.1's. Small blinds cause 4% and 6%.
- **Same walls (measured; `tables/q2_boss_death_rate.csv`).** The deadliest Bosses are the same for both. Deaths per
  encounter, Antes 5-7, A2 against v3.1: The Wall 55% and 67%, The Needle 43% and 72%, The Water 28% and 49%, The
  Mouth 27% and 48%, The Serpent 17% and 45%, The Eye 23% and 41%. In Antes 1-4 The Needle kills v3.1 in 20% of
  encounters against A2's 6%. The Mouth is 12% against 4%, and The Wall 12% against 4%. At Ante 8 every final Boss
  is harder for v3.1. Crimson Heart kills 76% of v3.1's encounters against 49% of A2's.
- **Reading (inferred).** The Needle (one hand only), The Wall (a much larger target) and The Mouth (one hand type
  only) all test how much one hand can score. That is mostly board power. The Eye (no repeated hand type) and The
  Serpent (always draw 3 after a play or discard) also punish v3.1's habits from Section 4. It plays Two Pair far
  more often, and it discards more.

## 3. Economy and shop

All rates are per shop visit, because A2's games last longer and have more shops
(measured; `tables/q3_shop_by_ante.csv`, `tables/q3_shop_per_copy.csv`).

| Ante | Money at shop, median (A2 / v3.1) | Joker buys (A2 / v3.1) | Joker sells | Rerolls | Packs opened | Interest at cap $5 |
|---:|---|---|---|---|---|---|
| 1 | $9 / $9 | 0.65 / 0.62 | 0.00 / 0.03 | 0.05 / 0.07 | 0.74 / 0.72 | 0% / 0% |
| 2 | $14 / $12 | 0.71 / 0.64 | 0.06 / 0.08 | 0.32 / 0.18 | 0.27 / 0.38 | 1% / 1% |
| 3 | $22 / $19 | 0.68 / 0.55 | 0.35 / 0.22 | 0.60 / 0.32 | 0.40 / 0.41 | 12% / 16% |
| 4 | $31 / $29 | 0.66 / 0.41 | 0.57 / 0.29 | 0.92 / 0.51 | 0.49 / 0.47 | 37% / 38% |
| 5 | $36 / $35 | 0.59 / 0.32 | 0.57 / 0.30 | 1.13 / 0.62 | 0.61 / 0.53 | 52% / 50% |
| 6 | $36 / $39 | 0.46 / 0.28 | 0.45 / 0.28 | 1.15 / 0.64 | 0.67 / 0.54 | 54% / 56% |
| 7 | $35 / $43 | 0.33 / 0.23 | 0.31 / 0.26 | 1.13 / 0.73 | 0.71 / 0.54 | 51% / 59% |
| 8 | $32 / $47 | 0.25 / 0.19 | 0.23 / 0.19 | 1.08 / 0.67 | 0.71 / 0.52 | 46% / 60% |

Board at the Boss entry (measured; `tables/q3_board_at_boss_entry.csv`):

| Ante | Jokers (A2 / v3.1) | Uncommon per board | Rare per board | Jokers with an edition | Money at entry |
|---:|---|---|---|---|---|
| 3 | 4.70 / 4.63 | 0.78 / 0.66 | 0.18 / 0.15 | 1.13 / 0.76 | $19.6 / $17.4 |
| 4 | 5.06 / 5.01 | 0.94 / 0.74 | 0.24 / 0.18 | 1.54 / 0.94 | $25.9 / $25.4 |
| 5 | 5.21 / 5.12 | 1.01 / 0.76 | 0.28 / 0.20 | 1.87 / 1.09 | $28.3 / $30.7 |
| 6 | 5.32 / 5.20 | 1.06 / 0.82 | 0.33 / 0.26 | 2.14 / 1.28 | $28.1 / $35.8 |
| 7 | 5.40 / 5.24 | 1.13 / 0.90 | 0.38 / 0.35 | 2.36 / 1.50 | $27.2 / $40.7 |

- **The board fills as fast but improves less (measured).** Both recipes fill five joker slots by Ante 4, in about
  91-92% of games. After that, A2 keeps trading up. At Antes 4-5 it makes 0.57 joker sells per shop visit and
  0.9-1.1 rerolls. v3.1 makes 0.29-0.30 sells and 0.5-0.6 rerolls. A2's most-sold jokers are early
  commons it replaces: Ice Cream, Raised Fist, Half Joker, Odd Todd, Sly, Misprint (`numbers.json` `q3_jokers`).
- **Which jokers (measured).** The two recipes want the same jokers. The top jokers held at the Ante 5 Boss are
  Abstract, Swashbuckler, Blue Joker, Banner, Green Joker, Misprint and Raised Fist for both. v3.1 differs in how
  often it upgrades, not in what it picks.
- **Money (measured, then inferred).** Up to Ante 4 v3.1 has slightly less money. From Ante 6 it has more, $47
  median at the Ante 8 shop against $32. Both reach the $5 interest cap about equally often through Ante 6, and v3.1
  more often after that. v3.1's extra money is unspent rerolls and joker trades (inferred).
- **Editions (measured).** A2 has 1.54 jokers with an edition at the Ante 4 Boss, and v3.1 has 0.94. s2, which never
  skips, has only 0.48. Most editions come from the Polychrome, Holographic and Foil skip tags, which make the next
  shop joker free with that edition. Section 5 shows how often v3.1 wastes them.
- **Per copy (measured; `tables/q3_shop_per_copy.csv`, `tables/q3_board_quality_per_copy.csv`).** Sells per visit
  are s1 0.015, s2 0.26, s3 0.32 against A2's 0.30-0.37. Rerolls per visit are 0.28, 0.50 and 0.43 against
  0.76-0.86. Clear rate at the Ante 5 Boss with 5 or more jokers is 64%, 76% and 77% against A2's 88-89%.
- **Vouchers, packs, consumables (measured).** These are about the same per visit. Vouchers run at 0.02-0.03 per
  visit, against A2's 0.00-0.04, and Grabber leads for both. v3.1 uses slightly more planets before the Ante 5 Boss,
  4.1 against 3.6 per game, so hand levels are not the shortfall. Both level Two Pair (Uranus) most (`q3_planets.csv`).

## 4. Hand play

- **Same opening hand, same choice (measured; `numbers.json` `q4_ante1_small_paired`).** Take Ante 1 Small blinds
  that both twins played with no jokers. That gives 2,244 paired deals, all starting from the same shuffle. Both
  twins clear 99.3-99.5% of them. On the 601 deals where both played their first hand at once from the same eight
  cards, they chose the same hand type in 565. v3.1 scored higher in 42 and A2 in 51, and the means were 264.2
  against 263.7. Over all 2,244, v3.1 used 0.1 more hand per blind: 1.71 against 1.60.
- **Hands and discards per blind (measured; `tables/q4_blinds.csv`).** On beaten Bosses, v3.1 uses about the same
  number of hands. In Antes 1-6 it uses 0.2-0.5 more discards: 0.98 against 0.52 at Ante 4, and 1.08 against 0.69
  at Ante 5. At Ante 8 the two are level. It
  clears on its last hand slightly more often, 26% against 23% at the Ante 5 Boss. Beaten blinds end at the same
  median score against target, about 1.17 times the target at Ante 5. Lost Bosses end at the same fraction,
  0.73-0.75 of the target.
- **Hand types (measured; `tables/q4_hand_types.csv`).** v3.1 plays Two Pair far more and High Card less. Two Pair
  is 34% of its hands in Antes 1-2 against A2's 22%, and 40% in Antes 5-8 against 30%. On the first play of an
  identical deal the type rarely differs, so this comes from what it keeps when it discards (inferred).
- **Equal boards, still worse late (measured; `tables/q4_boss_clear_by_board_quality.csv`).** The table groups Boss
  entries with 5 or more jokers by number of uncommon or rare jokers and number of jokers with an edition. Antes 4-6 give 35
  groups with 30 or more entries per recipe, and v3.1 clears fewer in 33 of them. At Ante 5 the gap is 2-23 points.
  At Ante 6 it is 3-20 points. The gap is smallest in the groups with 3 or more jokers with an edition. This gap is either late hand play or board strength the counts miss. The saved records do not hold
  enough to tell which (inferred). A cross-play test would settle it: replay A2's saved Ante 5-6 Boss states with
  v3.1's network choosing the hands. That needs a replay tool and is outside this read-only pass.
- **More than 8 cards in hand (measured; `tables/q4_hand_over_8.csv`).** v3.1 made 2,266 hand decisions with more
  than 8 cards (mech count; the row field says 2,104), in 265 games, with a maximum of 14 cards. Those games won
  2.6%, the same as the rest (2.7%). A2's rows record 502 such decisions in 73 games, but A2's network saw only 8
  cards (`hand_cap` 8). Descriptive only. Hand size above 8 shows no sign of hurting or helping v3.1.

**Answer to "hands, build or both" (inferred).** Building is the main gap. Early hand selection is equal. The
gap opens at Ante 4, exactly when A2 starts trading jokers up and v3.1 mostly stops. A smaller residual gap at equal
board counts remains in Antes 5-8. It may be late hand play, and the discard and Two Pair habits fit that reading,
but the records cannot exclude board strength the counts miss.

## 5. Skips

Skip rate, skipped over reached, Antes 1-8 Small and Big (measured; `tables/q5_skip_rate_by_ante.csv`):

- **v3.1 s1 and s3 skip as much as A2 early and much less late.** Ante 2-3 Small skip rate: 62-68% for v3.1
  s1 and s3, and 56-71% for A2's copies. Late (Antes 5-8) Small skip rate: s1 11%, s3 12%, against A2's 27%, 33% and 52%.
- **s2 never skips.** It skipped 0 of its 1,000 games' blinds, and 0 at every curve point from 5M.
- **Skips per game:** v3.1 3.38, 0.00 and 3.40, against A2's 4.00, 5.01 and 5.50.
- **Tags taken:** polychrome, holographic and foil lead for both (`tables/q5_skip_tags.csv`).
- **Win rate by skips:** `tables/q5_win_rate_by_skips.csv`. This is descriptive only, because a longer game has
  more blinds to skip. For v3.1, 0 skips wins 0% in s1 and s3, and s2's 1,000 zero-skip games win 3.6%.

**Skip-watch row** (`skip_watch.py` from `origin/v3-skip-watch` at 2312ce1a, run per copy by
`skip_watch_copies.py`; `tables/q5_skip_watch_row.csv`; the pooled report is in `tables/q5_skip_watch_v31_pooled.txt`).
The flag rule compares each copy with A2's worst copy. My A2 rows reproduce the published A2 row exactly, which
checks the per-copy wrapper.

| Run | Games | Skips per game | Late Small skip rate (flag > 52%) | Late edition-tag skips | Board full at those | Free joker never taken (flag > 30%) | Ante 8 skips that cannot pay off (flag > 25 per 1,000) |
|---|---|---|---|---|---|---|---|
| A2 | 3,000 | 4.84 (4.00, 5.01, 5.50) | 27%, 33%, 52% | 1,129 | 93% | 22%, 30%, 24% | 0, 2, 25 |
| v3.1 | 3,000 | 2.26 (3.38, 0.00, 3.40) | 11%, 0%, 12% | 173 (66, 0, 107) | 92% | **86%, n/a, 50%** | 0, 0, 0 |

- **Flag: late edition tags unused, s1 and s3 (measured).** Of s1's 66 late edition-tag skips, it never bought the
  free joker in 57. It never sold a joker first to make room. A2's copies did that in about half of their late edition-tag
  skips. s3 left 50% unused, and sold first in 23 of its 107.
- **Early edition tags (Antes 1-4) are also wasted more (measured).** The watch does not cover them. s1 left 28%
  unused and s3 17%, against A2's 6-8%. Most early tags arrive with a free slot ("taken, slot was open"), so the
  late waste is about selling (inferred).
- **The other two flags are clear.** v3.1 skips too little late, not too much.

## 6. Paired deals

Pooled over the three twin pairs (measured; `numbers.json` `q6`, `tables/q6_v31_death_on_A2_only_wins.csv`):

- **A2 won and v3.1 lost: 380 games. v3.1 won and A2 lost: 52 games. Both won: 28.**
- **Where v3.1 ended on A2's 380 extra wins.** Mostly a Boss at Ante 4-7. The counts are Ante 4 Boss 38, Ante 5
  Boss 66, Ante 6 Boss 79, Ante 7 Boss 43, Ante 8 Boss 38. Mid-ante Big blinds add 13 at Ante 5, 24 at Ante 6 and 25
  at Ante 7. The Bosses are the same as in Section 2: Needle 28, Wall 20, Water 19, Serpent 18. On the 350 of these
  deals where both reached the Ante 4 Boss, both held about 5 jokers (5.15 against 5.07). v3.1 held less money,
  $27.1 against $31.8.
- **Where A2 ended on v3.1's 52 wins.** Mostly near the end: Ante 8 Boss 18, Ante 7 Boss 15. These are close calls,
  as expected from noise on a few deals (inferred).
- **Deals won by any copy:** A2 266 of 1,000, v3.1 70. 28 deals were won by some v3.1 copy and by no A2 copy. No
  deal was won by all three v3.1 copies. A2 won 31 deals with all three copies.

## 7. Over training (curve points, 600 games each)

Pooled; per copy in `tables/q7_curves.csv` (measured). The 30M point equals the first 200 deals of the final
evaluation, game for game, for both recipes (checked by `curves.py`).

| Steps | Wins (A2 / v3.1) | Top Boss ante | Skips per game | Late Small skip | Joker buys per visit | Sells per visit | Rerolls per visit | Edition jokers at A4 Boss |
|---|---|---|---|---|---|---|---|---|
| 5M | 2 / 1 | 3.96 / 3.77 | 3.29 / 1.05 | 17% / 4% | 0.54 / 0.40 | 0.23 / 0.16 | 0.47 / 0.31 | 1.36 / 0.52 |
| 10M | 8 / 2 | 4.39 / 3.93 | 4.54 / 2.10 | 34% / 11% | 0.67 / 0.45 | 0.38 / 0.18 | 0.64 / 0.34 | 1.64 / 0.75 |
| 15M | 37 / 9 | 4.87 / 4.16 | 4.37 / 2.12 | 33% / 10% | 0.61 / 0.44 | 0.37 / 0.18 | 0.64 / 0.39 | 1.61 / 0.87 |
| 20M | 60 / 3 | 5.18 / 4.26 | 4.54 / 2.45 | 32% / 13% | 0.57 / 0.46 | 0.34 / 0.20 | 0.67 / 0.40 | 1.67 / 0.90 |
| 25M | 84 / 16 | 5.54 / 4.44 | 4.17 / 2.45 | 29% / 10% | 0.53 / 0.44 | 0.30 / 0.19 | 0.67 / 0.42 | 1.69 / 0.99 |
| 30M | 94 / 20 | 5.61 / 4.64 | 4.92 / 2.40 | 38% / 9% | 0.57 / 0.46 | 0.33 / 0.21 | 0.76 / 0.41 | 1.70 / 1.03 |

- **A2 found its shop habits by 10M, and v3.1's barely moved (measured).** A2's sells and rerolls per visit reached
  about their final level at 10M. v3.1's rerolls went from 0.31 to 0.41 per visit and its sells from 0.16 to 0.21
  over 25M steps. It never reached A2's 5M level of selling.
- **Locked habits per copy (measured).** s1's sells per visit are 0.054, 0.030, 0.016, 0.025, 0.020 and 0.020
  across the six points: it stopped selling by 10M. s2 shows 0 skips at all six points. s3 behaves most like A2. It
  sells 0.29-0.32 per visit, and it is the best v3.1 copy at 30M (9 of 200).
- **v3.1 was still improving (measured).** Top Boss ante rose at each of the last three points: 4.26, 4.44, 4.64.
  The 20M dip in wins (3) is within 600-game noise (inferred). On top Boss ante, v3.1 at 30M (4.64) lies between A2's
  10M and 15M points.

## Limits

- Board quality here means rarity and edition counts. Joker synergy, scaling jokers' built-up values and hand levels
  per hand type are not in the saved records. Planets with keys are counted only from packs. Shop `BuyAndUse`
  events carry no key.
- Win rates by skips, by hand size and by edition-tag use are descriptive. Longer games have more of everything.
- The A2 reference is one recipe with three copies. Its copies differ too. Late Small skip rate ranges from 27% to
  52%.

## Files and how to rerun

All read-only on `jobs/`, plain `python3`, a few seconds each:

```bash
cd notes/decisions/v3/v31/deep_dive/behaviour
python3 behaviour.py            # Q1-Q6: tables/q1_* .. q6_*, numbers.json
python3 curves.py               # Q7: tables/q7_curves.csv, and the 30M = final check
git show 2312ce1a:scripts/skip_watch.py > /tmp/skip_watch.py
python3 skip_watch_copies.py /tmp/skip_watch.py     # Q5 watch row per copy
```

- `games.py` loads one results.json into one record per game. It checks out against both `summary.json` files:
  wins and Boss-clear shares match for all six copies.
- `joker_rarity.json` is the rarity table, dumped from `scripts/rust_shop_state._centers()` so the scripts run
  without the project venv.
