# v3.1 deep dive: how v3.1 plays compared with A2

Goal: find how v3.1 plays compared with Ablation A2, and where and why it loses more often. This part covers game
behaviour only. Training dynamics and the code audit are separate parts of the deep dive.

Data: the two V3_DEV evaluations (deals 1,100,000-1,100,999, 1,000 per copy, greedy, arm V3AO1) and the six curve
points per recipe (first 200 deals x 3 copies). Twins share a copy name and a training seed: v3.1 `v3_1_sK` against
A2 `v3_0_short_sK`. Every comparison pairs games by deal where it can. Labels: (measured) means read from the saved
game records by the scripts here; (inferred) means a reading of measured numbers; (guess) means a hypothesis that
these files cannot test.

All behaviour here is the greedy policy, which always takes its most likely action. "Never skips" means skipping is
never the top choice. Training samples actions, so a copy may still skip or sell there.

## Summary

1. **v3.1 loses at the same walls as A2, earlier and more often.** The killers are the same Bosses: The Needle,
   The Wall, The Water, The Mouth, The Serpent and The Eye. The loss rate per Boss played is about 2.4 times A2's at
   Antes 4 and 5 (10.5% against 4.4%, 28.5% against 12.0%) and twice at Ante 6 (41.2% against 20.8%). At Antes 2,
   3, 7 and 8 it is 1.2 to 1.8 times (measured). Nothing new kills it. Its deaths peak at Ante 5, A2's at Ante 7
   (measured).
2. **Most of the late gap remains at equal board counts.** Take each recipe's Boss clear rate per board stratum
   (joker count, uncommon or rare count, edition count) and apply it to the other recipe's mix of boards. At the
   Ante 5 Boss the gap is 16.5 points. The board mix explains 5-6 of them, and 10-12 remain at the same mix. At
   Ante 6 the gap is 20.4 points, and 14 remain (measured).
3. **At equal board counts, v3.1's hands of the same type score less.** At Ante 5-6 Bosses entered with a full
   board, matched by stratum, v3.1's made hands score 8-14% less than A2's hands of the same type. Pairs score 0.04
   of the target less, Two Pairs 0.03 and Straights 0.05 (measured). The cause is board strength the counts miss, or
   worse card choice within a hand type. The records cannot tell these apart (inferred).
4. **v3.1 fails The Needle in a specific way.** The Needle gives one hand. A2 discards 1.3 times first to dig for a
   better hand. v3.1 discards 0.25 times and plays at once (measured). It dies there with 3.7 of about 4 discards
   unused in 99% of its Needle deaths, against A2's 1.6 unused in 54% (measured). At every other Boss that allows
   discards, v3.1 discards more than A2, by 0.3-1.1 per blind (measured). Its Needle clear rate at Antes 4-5 is 55%
   against A2's 80% (measured).
5. **The shop gap is real but smaller than per-visit rates suggest, and it differs by copy.** v3.1 skips fewer
   blinds, so it has more shop visits per ante. Per game at Antes 4-6, it makes 22-37% fewer joker buys, sells and
   rerolls (measured). The deficit sits mostly in s1. It sells 0.07 jokers per game per ante against A2's 0.99-1.39,
   and buys 0.37 against 1.18-1.37. s2 and s3 buy and sell inside A2's range (measured). v3.1's boards hold fewer
   editions: 0.94 jokers with an edition at the Ante 4 Boss against 1.54, and s2 only 0.48 (measured).
6. **Each copy has its own fixed habit.** s1 almost never sells a joker. s2 never skips a blind: 0 skips in 1,000
   games, and 0 at every curve point. s1 also had 0 skips at 5M before it started skipping (measured). Both habits
   are in place by 10M, the second curve point (measured).
7. **The skip watch flags v3.1, as a symptom of not selling.** s1 left 57 of its 66 late edition-tag skips unused
   (86%), and s3 54 of 107 (50%), against the 30% threshold (measured). The board was full at 92% of those skips,
   and s1 never sold a joker to make room (measured). The other two flags are clear. v3.1 skips less than A2 late,
   not more (measured).
8. **v3.1 learned slowly and was still improving at 30M.** At 30M its rerolls (0.41 per visit), sells (0.21) and
   jokers with an edition at the Ante 4 Boss (1.03) are still below A2's 5M values (0.47, 0.23, 1.36) (measured).
   Its mean top Boss ante, 4.64 at 30M, lies between A2's 10M and 15M points (measured). It rose at each of the last
   three curve points (measured).

**The cause, as far as the behaviour shows it (inferred).** Two failures stack:

- **Weaker builds.** About a third of the late Boss gap comes from boards with fewer rare jokers and fewer
  editions. The shop side has a different reason in each copy. s1 stopped selling. s2 never skips, so it gets no
  edition tags. s3 rerolls less.
- **Weaker scoring from a board with the same counts.** The larger share of the gap holds at equal board counts.
  Made hands of the same type score 8-14% less. v3.1 also does not fit its discards to the Boss. It does not discard
  before The Needle's single hand, and it discards heavily against The Serpent, which refills only 3 cards after
  each discard.

Hand-type choice from identical cards is the same as A2's (section 4). The weakness is in what v3.1 keeps and
discards, in reading the Boss's rule, and in how strong its board is. Why the entity network learned these more
slowly belongs to the training-dynamics and code-audit parts. Two leads for them (guess): whether v3.1's observation
shows the Boss's rule and the hands left as clearly as A2's does, and whether the shop and skip action heads got
enough gradient early.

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
  games end there, and 26.0% at Ante 6. A2's peak is at Ante 7 (22.9%) and Ante 8 (20.1%). The Boss is the killer
  in 78% of A2's deaths and 72% of v3.1's. Small blinds cause 4% and 6%.
- **Same walls (measured; `tables/q2_boss_death_rate.csv`).** The deadliest Bosses are the same for both. Deaths per
  encounter, Antes 5-7, A2 against v3.1: The Wall 55% and 67%, The Needle 43% and 72%, The Water 28% and 49%, The
  Mouth 27% and 48%, The Serpent 17% and 45%, The Eye 23% and 41%. In Antes 1-4 The Needle kills v3.1 in 20% of
  encounters against A2's 6%. The Mouth is 12% against 4%, and The Wall 12% against 4%. At Ante 8 every final Boss
  is harder for v3.1. Crimson Heart kills 76% of v3.1's encounters against 49% of A2's.
- **Reading (inferred).** The Wall (a much larger target) and The Mouth (one hand type only) test how much a hand
  can score. The Needle (one hand only) also tests whether the agent discards before that hand (section 4). The
  Serpent (always draw 3 after a play or discard) punishes heavy discarding, and v3.1 discards twice as much there
  (2.04 against 0.92 per blind). The Eye (no repeated hand type) punishes v3.1's heavy use of Two Pair.

## 3. Economy and shop

v3.1 skips fewer blinds, so it has more shop visits per ante: 2.58 against 2.06 at Ante 4. The table gives each
rate per game with a shop at that ante (measured; `tables/q3_shop_by_ante.csv` also has per-visit rates).

| Ante | Shops per game (A2 / v3.1) | Money at shop, median | Joker buys | Joker sells | Rerolls | Packs opened |
|---:|---|---|---|---|---|---|
| 2 | 1.90 / 2.24 | $14 / $12 | 1.36 / 1.43 | 0.11 / 0.19 | 0.60 / 0.40 | 0.52 / 0.84 |
| 3 | 1.85 / 2.31 | $22 / $19 | 1.26 / 1.28 | 0.65 / 0.51 | 1.11 / 0.74 | 0.74 / 0.95 |
| 4 | 2.06 / 2.58 | $31 / $29 | 1.36 / 1.06 | 1.18 / 0.76 | 1.90 / 1.31 | 1.01 / 1.22 |
| 5 | 2.28 / 2.75 | $36 / $35 | 1.34 / 0.89 | 1.30 / 0.82 | 2.59 / 1.71 | 1.38 / 1.45 |
| 6 | 2.45 / 2.76 | $36 / $39 | 1.13 / 0.77 | 1.10 / 0.77 | 2.82 / 1.77 | 1.65 / 1.49 |
| 7 | 2.55 / 2.74 | $35 / $43 | 0.84 / 0.63 | 0.79 / 0.70 | 2.87 / 1.98 | 1.82 / 1.49 |
| 8 | 2.69 / 2.80 | $32 / $47 | 0.67 / 0.53 | 0.63 / 0.52 | 2.90 / 1.88 | 1.91 / 1.45 |

Per copy, per game with a shop, Antes 4-6 (measured; `tables/q3_shop_per_copy.csv`):

| Copy | Joker buys (A2 / v3.1) | Joker sells | Rerolls |
|---|---|---|---|
| s1 | 1.37 / 0.37 | 1.39 / 0.07 | 2.54 / 0.97 |
| s2 | 1.31 / 1.16 | 1.20 / 1.10 | 2.30 / 2.22 |
| s3 | 1.18 / 1.23 | 0.99 / 1.12 | 2.37 / 1.45 |

Board at the Boss entry (measured; `tables/q3_board_at_boss_entry.csv`, per copy in
`tables/q3_board_quality_per_copy.csv`):

| Ante | Jokers (A2 / v3.1) | Uncommon per board | Rare per board | Jokers with an edition | Money at entry |
|---:|---|---|---|---|---|
| 3 | 4.70 / 4.63 | 0.78 / 0.66 | 0.18 / 0.15 | 1.13 / 0.76 | $19.6 / $17.4 |
| 4 | 5.06 / 5.01 | 0.94 / 0.74 | 0.24 / 0.18 | 1.54 / 0.94 | $25.9 / $25.4 |
| 5 | 5.21 / 5.12 | 1.01 / 0.76 | 0.28 / 0.20 | 1.87 / 1.09 | $28.3 / $30.7 |
| 6 | 5.32 / 5.20 | 1.06 / 0.82 | 0.33 / 0.26 | 2.14 / 1.28 | $28.1 / $35.8 |
| 7 | 5.40 / 5.24 | 1.13 / 0.90 | 0.38 / 0.35 | 2.36 / 1.50 | $27.2 / $40.7 |

- **The board fills as fast but improves less (measured).** Both recipes fill five joker slots by Ante 4, in 91-92%
  of games. From Ante 4 to Ante 6, v3.1 makes 22-37% fewer joker buys, sells and rerolls per game. s1 causes most
  of that deficit. s2 and s3 buy and sell at A2's rate, and s3 rerolls less.
- **Which jokers (measured; `numbers.json` `q3_jokers`).** Both recipes want the same jokers. The top jokers held at
  the Ante 5 Boss are Abstract, Swashbuckler, Blue Joker, Banner, Green Joker, Misprint and Raised Fist for both.
  A2's most-sold jokers are early commons it replaces: Ice Cream, Raised Fist, Half Joker, Odd Todd, Sly, Misprint.
- **Editions (measured).** At the Ante 4 Boss, A2 has 1.54 jokers with an edition per board. v3.1 has 0.94: s1 1.11,
  s2 0.48, s3 1.23. Most editions come from the Polychrome, Holographic and Foil skip tags. Each makes the next
  shop joker free and gives it that edition. s2 never skips, so it gets none. Section 5 shows how often s1 and s3
  waste these tags.
- **Money (measured, then inferred).** Up to Ante 4 v3.1 has slightly less money. From Ante 6 it has more: a median
  of $47 at the Ante 8 shop against $32. Part of the extra money is unspent rerolls and trades. Part is cash-outs
  from blinds that v3.1 plays and A2 skips (inferred).
- **Vouchers, packs, consumables (measured).** These are about the same. Vouchers run at 0.02-0.03 per visit,
  against A2's 0.00-0.04, and Grabber leads for both. v3.1 uses slightly more planets before the Ante 5 Boss: 4.1
  against 3.6 per game, counting celestial pack picks and shop buy-and-use. Both level Two Pair (Uranus) most
  (`tables/q3_planets.csv`).

## 4. Hand play

- **Same eight cards, same choice (measured; `numbers.json` `q4_ante1_small_paired`).** Take Ante 1 Small blinds
  that both twins played with no jokers. That gives 2,244 paired deals, all from the same shuffle. Both clear
  99.3-99.5%. On 601 of these deals both twins played their first hand at once, from the same eight cards. They
  chose the same hand type in 565, and the mean scores were 264.2 and 263.7. On the other deals at least one twin
  discarded first, so the hands they played came from different cards. Over all 2,244 deals, v3.1's first hand was
  Two Pair 688 times against A2's 333, and a Flush 299 times against 472. v3.1 used more hands in 535 pairs and A2
  in 397. Hand-type choice is the same, and the discard policy differs.
- **Discards depend on the Boss (measured; `tables/q4_boss_discards_A4_6.csv`).** At Antes 4-6, v3.1 discards more
  than A2 at every Boss that allows discards, except one. The difference is 0.3-1.1 discards per blind, for example
  2.04 against 0.92 at The Serpent and 1.81 against 1.04 at The Eye. The exception is The Needle, which gives one
  hand. There A2 discards 1.34 times before its hand, and v3.1 0.25 times.
- **The Needle (measured; `tables/q4_needle.csv`, `tables/q4_unused_discards_at_death.csv`).** v3.1 clears The
  Needle in 87% of Antes 1-3 encounters, 55% at Antes 4-5 and 15% at Antes 6-8. A2 clears 99%, 80% and 45%. Both
  enter with the same number of jokers. In 99% of v3.1's 220 Needle deaths it still had discards, 3.7 on average.
  A2 had discards left in 54% of its 144, with 1.6 on average. In all other lost blinds except The Water's, both
  recipes die with about 1.0 discard unused, in 37-38% of losses.
- **Equal boards, still worse (measured; `tables/q4_boss_clear_standardised.csv`).** Direct standardisation applies
  one recipe's Boss clear rate per board stratum to the other recipe's mix of boards. Strata are joker count (0-2,
  3-4, 5+), uncommon or rare count (0, 1, 2+) and jokers with an edition (0, 1, 2, 3+).

  | Ante | A2 clear | v3.1 clear | Gap | From board mix | At the same mix |
  |---:|---:|---:|---:|---|---|
  | 4 | 95.6% | 89.6% | 6.0 pts | 1.0-2.4 pts | 3.6-5.0 pts |
  | 5 | 88.1% | 71.6% | 16.5 pts | 4.9-6.4 pts | 10.1-11.5 pts |
  | 6 | 79.3% | 59.0% | 20.4 pts | 5.8-6.3 pts | 14.1-14.6 pts |
  | 7 | 67.7% | 49.7% | 18.0 pts | 3.3-5.3 pts | 12.7-14.7 pts |

  The two numbers in each range come from using A2's mix or v3.1's mix. Fewer than 1% of Boss entries fall in a
  stratum only one recipe reached, and those are left out. The finer table `tables/q4_boss_clear_by_board_quality.csv`
  agrees: v3.1 clears fewer in 33 of the 35 Ante 4-6 groups with 30 or more entries per recipe.
- **Same hand type, lower score (measured; `tables/q4_same_type_score_A5_6_boss.csv`).** At Ante 5-6 Bosses entered
  with 5 or more jokers, each hand's score as a share of the target was compared within matched strata. v3.1's
  hands score less for every common hand type: High Card -0.10, Pair -0.04, Two Pair -0.03, Three of a Kind -0.03,
  Straight -0.05 and Full House -0.03, against A2 medians of 0.24-0.42. Flushes are too few to compare. The cause
  is either board strength the counts miss or worse card choice within a hand type (inferred). Board strength the
  counts miss includes joker synergy, scaling jokers' built-up values, hand levels and card enhancements. Card
  choice includes, for example, which pair to keep for a face-card or even-card joker. A cross-play test would
  settle it: replay A2's saved Boss states with v3.1's network choosing the cards. That needs a replay tool and is
  outside this read-only pass.
- **Hands and discards per blind (measured; `tables/q4_blinds.csv`).** On beaten Bosses, v3.1 uses about the same
  number of hands. It clears on its last hand slightly more often, 26% against 23% at the Ante 5 Boss. Beaten blinds
  end near the same median score, about 1.17 times the target at Ante 5. Lost Bosses end at the same share of the
  target, 0.73-0.75.
- **Hand types (measured; `tables/q4_hand_types.csv`).** v3.1 plays Two Pair far more and High Card less. Two Pair
  is 34% of its hands in Antes 1-2 against A2's 22%, and 40% in Antes 5-8 against 30%. On identical first plays the
  type rarely differs, so this comes from what v3.1 keeps when it discards (inferred).
- **More than 8 cards in hand (measured; `tables/q4_hand_over_8.csv`).** v3.1 made 2,266 hand decisions with more
  than 8 cards in 265 games, with a maximum of 14 cards. That is the mech count; the row field says 2,104. Those
  games won 2.6%, the same as the rest (2.7%). A2's rows record 502 such decisions in 73 games, but A2's network saw
  only 8 cards (`hand_cap` 8). Descriptive only. Hand size above 8 shows no sign of hurting or helping v3.1.

**Answer to "hands, build or both" (inferred).** Both, and the board counts are the smaller share. Hand-type
choice from identical cards is the same. The board mix explains about a third of the late Boss gap. The rest holds
at equal board counts. It shows as lower scores for the same hand type, discards that ignore the Boss's rule (The
Needle, The Serpent), and a Two Pair habit that The Eye punishes.

## 5. Skips

Skip rate, skipped over reached (measured; `tables/q5_skip_rate_by_ante.csv`):

- **v3.1 s1 and s3 skip as much as A2 early and much less late.** The Ante 2-3 Small skip rate is 62-68% for v3.1
  s1 and s3, and 56-71% for A2's copies. The late (Antes 5-8) Small skip rate is s1 11% and s3 12%, against A2's
  27%, 33% and 52%.
- **s2 never skips.** It skipped no blind in 1,000 games, and none at any curve point from 5M.
- **Skips per game:** v3.1 3.38, 0.00 and 3.40, against A2's 4.00, 5.01 and 5.50.
- **Tags taken:** Polychrome, Holographic and Foil lead for both (`tables/q5_skip_tags.csv`).
- **Win rate by skips:** `tables/q5_win_rate_by_skips.csv`. This is descriptive only, because a longer game has
  more blinds to skip. For v3.1, 0 skips wins 0% in s1 and s3, and s2's 1,000 zero-skip games win 3.6%.

**Skip-watch row.** `skip_watch.py` from `origin/v3-skip-watch` at 2312ce1a, run per copy by
`skip_watch_copies.py` (`tables/q5_skip_watch_row.csv`; the pooled report is `tables/q5_skip_watch_v31_pooled.txt`).
The flag rule compares each copy with A2's worst copy. The A2 rows here reproduce the published A2 row exactly,
which checks the per-copy wrapper.

| Run | Games | Skips per game | Late Small skip rate (flag above 52%) | Late edition-tag skips | Board full at those | Free joker never taken (flag above 30%) | Ante 8 skips that cannot pay off (flag above 25 per 1,000) |
|---|---|---|---|---|---|---|---|
| A2 | 3,000 | 4.84 (4.00, 5.01, 5.50) | 27%, 33%, 52% | 1,129 | 93% | 22%, 30%, 24% | 0, 2, 25 |
| v3.1 | 3,000 | 2.26 (3.38, 0.00, 3.40) | 11%, 0%, 12% | 173 (66, 0, 107) | 92% | **86%, n/a, 50%** | 0, 0, 0 |

- **Flag: late edition tags unused, s1 and s3 (measured).** s1 never bought the free joker in 57 of its 66 late
  edition-tag skips, and it never sold a joker first to make room. A2's copies sold first in about half of their
  late edition-tag skips. s3 left 54 of 107 unused, and sold first in 23.
- **Early edition tags (Antes 1-4), which the watch does not cover (measured).** s1 left 28% unused and s3 17%,
  against A2's 6-8%. Most early tags arrive when a joker slot is free. The late waste comes from not selling
  (inferred).
- **The other two flags are clear.** They fire on too much late skipping, and v3.1 skips less than A2 late.

## 6. Paired deals

Pooled over the three twin pairs (measured; `numbers.json` `q6`, `tables/q6_v31_death_on_A2_only_wins.csv`):

- **A2 won and v3.1 lost: 380 games. v3.1 won and A2 lost: 52 games. Both won: 28.**
- **Where v3.1 ended on A2's 380 extra wins.** Mostly at a Boss in Antes 4-8. The counts are Ante 4 Boss 38, Ante 5
  Boss 66, Ante 6 Boss 79, Ante 7 Boss 43 and Ante 8 Boss 38. Big blinds add 13 at Ante 5, 24 at Ante 6 and 25 at
  Ante 7. The Bosses are the ones from section 2: Needle 28, Wall 20, Water 19, Serpent 18. On the 350 of these
  deals where both reached the Ante 4 Boss, both held about 5 jokers (5.15 and 5.07). v3.1 held less money there,
  $27.1 against $31.8.
- **Where A2 ended on v3.1's 52 wins.** Mostly near the end: Ante 8 Boss 18, Ante 7 Boss 15. These are close games
  that either recipe could lose (inferred).
- **Deals won by any copy:** A2 266 of 1,000, v3.1 70. 28 deals were won by some v3.1 copy and by no A2 copy. No
  deal was won by all three v3.1 copies. A2 won 31 deals with all three copies.

## 7. Over training (curve points, 600 games each)

Pooled; per copy in `tables/q7_curves.csv` (measured). The 30M point equals the first 200 deals of the final
evaluation, game for game, for both recipes (checked by `curves.py`). Shop rates here are per visit.

| Steps | Wins (A2 / v3.1) | Top Boss ante | Skips per game | Late Small skip | Joker buys per visit | Sells per visit | Rerolls per visit | Edition jokers at A4 Boss |
|---|---|---|---|---|---|---|---|---|
| 5M | 2 / 1 | 3.96 / 3.77 | 3.29 / 1.05 | 17% / 4% | 0.54 / 0.40 | 0.23 / 0.16 | 0.47 / 0.31 | 1.36 / 0.52 |
| 10M | 8 / 2 | 4.39 / 3.93 | 4.54 / 2.10 | 34% / 11% | 0.67 / 0.45 | 0.38 / 0.18 | 0.64 / 0.34 | 1.64 / 0.75 |
| 15M | 37 / 9 | 4.87 / 4.16 | 4.37 / 2.12 | 33% / 10% | 0.61 / 0.44 | 0.37 / 0.18 | 0.64 / 0.39 | 1.61 / 0.87 |
| 20M | 60 / 3 | 5.18 / 4.26 | 4.54 / 2.45 | 32% / 13% | 0.57 / 0.46 | 0.34 / 0.20 | 0.67 / 0.40 | 1.67 / 0.90 |
| 25M | 84 / 16 | 5.54 / 4.44 | 4.17 / 2.45 | 29% / 10% | 0.53 / 0.44 | 0.30 / 0.19 | 0.67 / 0.42 | 1.69 / 0.99 |
| 30M | 94 / 20 | 5.61 / 4.64 | 4.92 / 2.40 | 38% / 9% | 0.57 / 0.46 | 0.33 / 0.21 | 0.76 / 0.41 | 1.70 / 1.03 |

- **A2 had its shop habits by 10M, and v3.1's barely moved (measured).** A2's sells and rerolls per visit reached
  about their final level at 10M. Over 25M steps, v3.1's rerolls went from 0.31 to 0.41 per visit and its sells from
  0.16 to 0.21. It never reached A2's 5M rate of selling.
- **Fixed habits per copy (measured).** s1's sells per visit are 0.054, 0.030, 0.016, 0.025, 0.020 and 0.020 across
  the six points. s1 had 0 skips at 5M and 2.5-3.7 per game afterwards. s2 had 0 skips at all six points. s3
  behaves most like A2. It sells 0.29-0.32 per visit, and it is the best v3.1 copy at 30M (9 wins of 200).
- **v3.1 was still improving (measured).** Top Boss ante rose at each of the last three points: 4.26, 4.44, 4.64.
  The 20M dip in wins (3) is within 600-game noise (inferred). On top Boss ante, v3.1 at 30M (4.64) lies between
  A2's 10M and 15M points.

## Limits

- Board quality here means rarity and edition counts. Joker synergy, scaling jokers' built-up values, hand levels per
  hand type and card enhancements are not in the saved records. Planet keys are known only for pack picks. Shop
  `BuyAndUse` events carry no key.
- "Discards before a hand" in the Ante 1 test is read from step numbers: an action between a blind's entry and its
  first hand counts as a discard. Using a consumable or selling a joker there counts too, but both are rare during
  hand play (215 such events in v3.1 s1's 1,000 games). The per-Boss discard counts come from the blind record's own
  `discards_used`.
- Win rates by skips, by hand size and by edition-tag use are descriptive. Longer games have more of everything.
- The A2 reference is one recipe with three copies, and its copies differ too. Its late Small skip rate ranges
  from 27% to 52%.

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
