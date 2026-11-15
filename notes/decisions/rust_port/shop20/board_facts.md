# shop20 section 6: board-strength facts from existing records (no games)

Status: complete. Facts only, no recommendation; shop21 decides. No game was played and nothing was trained.

## How the numbers were made

- **Script.** `scripts/shop20_board_facts.py` (stdlib Python, imports the frozen class tables of
  `scripts/joker_order_rule.py` and `scripts/owner_habits_rule.py`). Runner
  `notes/decisions/rust_port/shop20/board/run.sh`. It ran on the Mac in the scratch clone `~/jru/shop20_work/board` at
  commit fad1ef35, one core, 18:22:07 to 18:22:21 UTC on 15 Nov 2026 (02:22 SGT, 16 Nov). An earlier run at 774a9b26
  had a bug in how it read the event columns, so its Planet, reroll and buy counts were all 0. It was discarded and
  replaced.
- **Output.** `notes/decisions/rust_port/shop20/board/out/board.txt`. Every number below comes from that file unless it
  is labelled otherwise; `[L123]` gives the line number in it.
- **Sources** (read-only, all tracked in git):
  - **S950:** `data/shop19_fresh950000/shop_baseline/*+shopAO/`. 24 copies (8 recipes x 3: shop18c, shop18d,
    shop19fa/fb/fc/ra/rb/rc) x 1,000 AO games on deals 950000-950999. This is the main source.
  - **S910:** `data/shop17_confirm910000/shop_baseline/shop13c_s{1,2,3}+ov2+shop{AO,LH2AO}/`. 900 + 900 games on deals
    910000-910299.
  - **S933:** `notes/decisions/rust_port/shop20/facts/out/games/shop13c_s?_{AO,LH2AO}_{blinds,runs}.csv.gz`. 450 + 450
    games on deals 933000-933149. The diagnostic pk / pk3 arms are not used.
- **Groups** (from `runs.csv` `blinds` = blinds beaten): **die5** = 12-14 (lost in Ante 5), **die6** = 15-17,
  **deep** = 18+ (reached Ante 7; wins included). S950 has 7,190 / 6,140 / 5,076 games in these groups, and 5,594 games
  end before Ante 5. No S950 game is `dead_end` [L7].
- **Snapshots.** Each blind row is compared at entry, at the Ante A Small and the Ante A Boss blind, selected by the
  `ante` and `slot` columns. At Ante 5 the three groups stay separate. At Ante 6 only die6 and deep exist.

### What the records hold

- **Blind rows** (`blinds.csv[.gz]`, written by `scripts/blind_recorder.py`). The row has the board at entry and the
  board at the end of the blind: the ordered `entry_board` and `end_board` (per joker the key, edition, sell cost,
  stickers and the full `ability` object), plus `entry_dollars`, `n_jokers_entry`, hands and discards at entry, `target`,
  and at the end `chips`, `hands_played`, `discards_used` and `dollars_end`. This note uses only the entry board; the end
  board's grown values already carry the outcome. The S933 blind files carry no boards, only `n_jokers_entry` and
  `entry_dollars`.
- **Hand rows** (`hands.csv`). Each row is the engine's `last_score` after a played hand: hand type, final chips, final
  mult and total, after jokers. For example, deal 950000 played Two Pair at 60 x 12 while holding Mad Joker (+10 on Two
  Pair). `null` = 1 when the engine left no score.
- **Events** (`events.csv`). Shop and pack actions in order, without a step number. The visit index used here counts
  `NextRound` rows. It matched `runs.csv` `shop_visits` in 24,000 / 24,000 games, and its ante matched the
  `ao_firings.csv` ante in 235,138 / 235,138 firings [L6].
- **Board S check.** S is AO's surrogate Mult (`joker_order_rule.surrogate`, base Mult 4), recomputed from `entry_board`.
  It is compared with `ao_firings.csv` `s_after` at the previous visit:
  - 54,557 boards give equal values.
  - 2 boards differ; both hold a joker whose value depends on context this note cannot read.
  - 458 boards had different keys at the two points and were not compared [L8].
- **Class tables.**
  - **AO-x** (28 keys) and **AO-plus** (23) come from `joker_order_rule.VALUES`, the AO value table, which counts
    main-stage Mult only.
  - **R15-x** (23 keys) is `owner_habits_rule.XMULT`, Round 15 Q2, frozen. Compared with AO-x, it adds Ancient, Baron,
    Baseball, Bloodstone, Idol and Photograph, and it leaves out 11 AO-x keys, such as Hologram, Madness, Vampire and
    Steel Joker [L2].
  - **Any xMult** is the union of the two lists.
  - **"x>1 or poly"** means at least one board joker whose stored xMult, read by the AO table, is above 1, or a
    polychrome joker. Only AO-x keys can count: the six keys that are only in R15-x (Baseball, Photograph and the
    others) never do. A Constellation or Campfire that has not grown yet counts as held but is not x>1.
  - **CHIPS** (20 keys), **ECON** (23), **SCALING** (28) and **DECAY** (6) are lists written in the script for this note,
    from the joker effects in the game. No owner decision or earlier pass froze them. The membership of each key is in
    the script.

## 1. What separates deep boards from dying boards at the same ante

S950, board at Ante 5 Small entry, die5 / die6 / deep [L10-L50]:

| At Ante 5 Small entry | die5 (7,190) | die6 (6,140) | deep (5,076) |
|---|---|---|---|
| jokers, mean (share with 5+) | 4.99 (0.952) | 5.01 (0.971) | 5.01 (0.972) |
| any xMult key held | 0.343 | 0.386 | 0.420 |
| an x>1 joker or a polychrome | 0.329 | 0.377 | 0.446 |
| xMult keys per board, mean (AO-x / R15-x) | 0.36 / 0.38 | 0.39 / 0.44 | 0.45 / 0.47 |
| +Mult (AO-plus) / chips / econ / scaling jokers, mean | 1.90 / 1.41 / 0.19 / 0.52 | 1.91 / 1.58 / 0.18 / 0.61 | 1.96 / 1.63 / 0.27 / 0.74 |
| holds a decaying joker (Popcorn, Ice Cream, Gros Michel, ...) | 0.498 | 0.466 | 0.380 |
| board S, median (mean) | 38.0 (47.4) | 42.0 (51.9) | 47.5 (60.3) |
| money at entry, median | $63 | $67 | $71 |
| a free slot and $10 or more | 0.041 | 0.024 | 0.027 |
| rerolls before Ante 5, mean | 3.07 | 2.46 | 1.92 |
| joker buys / sells before Ante 5, mean | 7.97 / 2.63 | 8.09 / 2.74 | 7.99 / 2.62 |

The other snapshots point the same way. At Ante 5 Boss entry the xMult share is 0.362 / 0.408 / 0.466, the median S is
42 / 48 / 58 and the median money is $73 / $78 / $86 [L92-L132]. At Ante 6 Small, die6 against deep: xMult share
0.403 against 0.477, x>1 or poly 0.407 against 0.518, median S 48.0 against 59.5, median money $84 against $94. At
Ante 6 Boss: x>1 or poly 0.447 against 0.555, median S 50.5 against 67.0, median money $95 against $107
[L174-L296].

- **The joker count does not separate the groups.** About 95-98% of boards are full at 5 jokers in every group. What
  differs is what the jokers are.
- **Per copy** (Ante 5 Small, die5 against deep) [L404-L431]:
  - In 24 of 24 copies, deep boards are higher on four measures: the any-xMult share, the share with an x>1 joker or a
    polychrome, the median S and the median money.
  - Deep boards hold more chips jokers in 24 / 24 copies and more econ jokers in 23 / 24.
  - Deep boards have a lower reconstructed main hand level in 23 / 24 copies. That gap disappears on the same deal
    (section 2).
  - At Ante 6 Small (die6 against deep), S and money are higher in 24 / 24 copies, and the any-xMult share is higher in
    23 / 24 [L432-L459].
- **S910 repeats the direction** on other agents (shop13c) with larger gaps. In AO at Ante 5 Small, die5 against deep:
  any xMult 0.338 against 0.500, x>1 or poly 0.306 against 0.551, median S 38.2 against 55.0 [L503-L543]. LH2AO:
  0.341 against 0.486, 0.314 against 0.519, 39.0 against 50.2 [L912-L952]. All 3 copies point the same way in both arms
  [L875-L888, L1292-L1305].
- **S933 (no boards):** the joker count again does not separate the groups, with 4.99 to 5.10 jokers in every group.
  Deep games enter the Ante 5 Boss with a median $72 in AO, against $60 for die5. LH2AO gives the same pair, $72 and
  $60 [L1323-L1335].

**Over- and under-represented keys.** Ante 5 Small, boards holding the key, die5 against deep, keys with at least 150
holders [L51-L91]. The counts are boards, not deals: one deal gives up to 24 boards, one per copy. The "deals" column
counts the distinct deals with the key on at least one Ante 5 Small board, in any group. "Same deal" is the deep rate
of holders minus that of non-holders on deals where the key is on some boards and missing from others, with a 95%
half-width (appendix [L1336-L1361]).

- **Over-represented in deep:**

  | Key | die5 boards | deep boards | Deep / die5 | Deals | Same deal |
  |---|---|---|---|---|---|
  | Cavendish | 49 (0.7%) | 277 (5.5%) | 8.0x | 48 | +0.38 +/- 0.12 |
  | Stuntman | 174 (2.4%) | 909 (17.9%) | 7.4x | 106 | +0.34 +/- 0.13 |
  | Bull | 437 (6.1%) | 1,043 (20.5%) | 3.4x | 153 | +0.40 +/- 0.07 |
  | Bootstraps | 369 (5.1%) | 690 (13.6%) | 2.7x | 111 | +0.29 +/- 0.07 |
  | Spare Trousers | 106 (1.5%) | 172 (3.4%) | 2.3x | 62 | +0.08 +/- 0.09 |
  | Green Joker | 838 (11.7%) | 1,163 (22.9%) | 2.0x | 253 | +0.14 +/- 0.05 |
  | Banner | 1,507 (21.0%) | 1,707 (33.6%) | 1.6x | 359 | +0.07 +/- 0.05 |
  | Card Sharp | 506 (7.0%) | 530 (10.4%) | 1.5x | 130 | +0.06 +/- 0.07 |
  | Duo | 341 (4.7%) | 355 (7.0%) | 1.5x | 80 | +0.18 +/- 0.08 |
  | Ramen | 503 (7.0%) | 486 (9.6%) | 1.4x | 122 | +0.04 +/- 0.05 |
  | Abstract | 1,776 (24.7%) | 1,706 (33.6%) | 1.4x | 375 | +0.06 +/- 0.04 |

- **Under-represented in deep:**

  | Key | die5 boards | deep boards | Deep / die5 | Deals | Same deal |
  |---|---|---|---|---|---|
  | Seltzer | 247 (3.4%) | 72 (1.4%) | 0.41x | 66 | -0.06 +/- 0.07 |
  | Devious | 168 (2.3%) | 50 (1.0%) | 0.42x | 59 | -0.11 +/- 0.10 |
  | Onyx Agate | 428 (6.0%) | 145 (2.9%) | 0.48x | 103 | -0.06 +/- 0.05 |
  | Brainstorm | 173 (2.4%) | 63 (1.2%) | 0.52x | 57 | +0.01 +/- 0.05 |
  | Even Steven | 804 (11.2%) | 296 (5.8%) | 0.52x | 244 | -0.04 +/- 0.03 |
  | Crazy | 214 (3.0%) | 79 (1.6%) | 0.52x | 117 | -0.03 +/- 0.05 |
  | Popcorn | 926 (12.9%) | 381 (7.5%) | 0.58x | 215 | -0.05 +/- 0.03 |
  | Ice Cream | 1,882 (26.2%) | 805 (15.9%) | 0.61x | 328 | -0.06 +/- 0.03 |
  | Mad | 707 (9.8%) | 306 (6.0%) | 0.61x | 244 | -0.06 +/- 0.03 |
  | Odd Todd | 1,358 (18.9%) | 618 (12.2%) | 0.64x | 301 | -0.03 +/- 0.03 |
  | Hanging Chad | 1,095 (15.2%) | 521 (10.3%) | 0.67x | 273 | -0.05 +/- 0.03 |
  | Smiley | 599 (8.3%) | 291 (5.7%) | 0.69x | 211 | -0.06 +/- 0.03 |

  The four strongest keys sit on few deals: Cavendish on 48 of 987 deals, Stuntman on 106. The board counts above
  overstate how often they occur.

- **At Ante 6 Small** (die6 against deep), the top four are Bootstraps 3.6x, Stuntman 3.1x, Cavendish 2.9x and Bull
  2.2x [L215-L255].
- By the game rules (not from the records): Bull (+2 chips per $1 held) and Bootstraps (+2 Mult per $5 held) turn held
  money into score, Stuntman is a flat +250 chips, and Cavendish (x3) is in the shop pool only after Gros Michel has
  died. The flat +Mult and suit or rank jokers
  (Mad, Crazy, Even Steven, Odd Todd, Smiley, Onyx Agate) and the decaying jokers lean toward the dying games.

**Hand types played** (all hands in the Ante's blinds, `hands.csv`):

- **Ante 5** [L338-L366]:
  - die5 plays Pair 28.5%, Two Pair 25.8%, High Card 18.9%. Median Pair 116 chips x 36 Mult = 4,180.
  - deep plays High Card 33.0%, Pair 31.6%, Two Pair 17.6%. Median Pair 210 x 46 = 9,282; median High Card
    220 x 39 = 8,216.
- **Ante 6** [L367-L386]: the median Pair is 168 x 44 = 7,682 in die6 and 238 x 54 = 12,716 in deep.
- Deep games score more on chips and on Mult alike, about 1.8x chips and 1.3x Mult on the Ante 5 Pair, and they play more
  High Card. The most-played hand before Ante 5 is High Card in 42% of deep games against 27% of die5 games [L387-L403].
  Strong flat chips and Mult jokers (Stuntman, Bull, Banner) score without a made hand. Part of the High Card share may
  also be hands thrown away once the target is safe; the records do not say which.

## 2. Hand levels and Planets

- **Not recorded.** No column header in the S950 and S910 CSV files or in the S933 `blinds`, `runs` and `lh` files
  names a level, and the board JSON holds jokers only. The levels here are a reconstruction and a lower
  bound: 1 + the Planet level-ups for that hand type before the snapshot. They come from:
  - shop `UseConsumable` Planet events, and pack `PickPackCard` Planet events, which level the hand at once (no
    `UseConsumable` follows them);
  - Black Hole picks;
  - Planet uses in the hand phase, from `hand_events.csv`, counted in earlier antes only.
- **Not counted:** Space Joker and Burnt Joker (held by 0.1-0.4% of boards [L49]), Blue Seal Planets, and Orbital tags.
  The hand phase had 1 Planet use (Saturn) and 147 other uses in all of S950 [L6].
- **Main hand type** = the most-played hand type before the snapshot. At Ante 5 Small entry in S950 [L387-L403]:

  | | die5 | die6 | deep |
  |---|---|---|---|
  | main hand at level 1 | 80.8% | 83.0% | 86.3% |
  | mean level | 1.23 | 1.20 | 1.17 |
  | Planet level-ups per game, mean | 0.72 | 0.65 | 0.56 |

  - With Two Pair as the main hand, the mean level is 1.35 / 1.35 / 1.36. With High Card it is 1.04 / 1.04 / 1.02.
  - In S910 AO the share at level 1 is 73.0% / 76.1% / 78.7% and the mean is 1.33 in all three groups [L858-L874].
- **Levels do not separate deep from dying games.** Pooled, deep games bought fewer Planets (0.50 against 0.63 per game
  before Ante 5 [L10-L50]) and had a lower main level in 23 / 24 copies. That gap lies between deals: on the same deal,
  deep - die5 is +0.03 +/- 0.04 for the main level and +0.03 +/- 0.07 for the level-ups, against -0.06 and -0.15 pooled
  [L468-L479].
- **Agreement with true levels.** The shop19 money probe recorded true levels on deals 932000-932299
  (`shop19/facts/money.md` "Hand levels stay low"). There the most-played hand is at level 1 in 74-80% of visits at
  Antes 4-8. Those games are shop13c copies, so the fair comparison is S910 AO, where this reconstruction gives 73-79% at
  level 1 at Ante 5 Small entry. The two are close.
- **What would be needed.** The engine snapshot already has a `hands` section with `level` and `played` per hand type
  (`scripts/rust_shop_state.py:131`; `scripts/shop19_money_facts.py` `_levels` reads it). The blind recorder would have
  to write it on each entry row (for example, `entry_levels`). Only new recorded games would carry it.

## 3. Scaling from Ante 4 to Ante 6

The cohort is the games that reached Ante 6 in S950: 6,140 die6 and 5,076 deep [L480-L491]. The figure is the median
over games of each game's median hand total. Targets are the median over the recorded blind rows.

| | Ante 4 | Ante 5 | Ante 6 | Ante 4 -> 6 |
|---|---|---|---|---|
| Small target (Big x1.5, Boss x2) | 5,000 | 11,000 | 20,000 | x4.00 |
| die6 hand total | 4,944 | 7,136 | 7,602 | x1.54 |
| deep hand total | 5,850 | 9,386 | 13,016 | x2.22 |
| die6 Boss per-hand factor (target / entry hands / mean hand) | 0.44 | 0.69 | 1.40 | |
| deep Boss per-hand factor | 0.37 | 0.50 | 0.69 | |

The per-hand factor here covers every Boss blind entered, beaten or lost. `facts.md` A2 computes it over lost blinds
only (1.29-1.46), so the two do not compare directly.

- **From Ante 4 to Ante 5** (cohort: reached Ante 5) [L492-L496]:

  | | Ante 4 | Ante 5 | Growth |
  |---|---|---|---|
  | die5 | 4,061 | 4,422 | x1.09 |
  | die6 | 4,944 | 7,136 | x1.44 |
  | deep | 5,850 | 9,386 | x1.60 |

  The Small target grows x2.20 over the same step.
- **S910 matches.** In AO, Ante 4 -> 6 is x1.43 (die6) and x2.21 (deep); Ante 4 -> 5 is x1.13 / x1.35 / x1.70
  [L889-L905]. LH2AO gives x1.42 and x2.33, and x1.13 / x1.43 / x1.75 [L1306-L1322].
- **The least circular point is Ante 4**, where all three groups still win. The groups already differ there: 4,061 /
  4,944 / 5,850, so die5 hands are 31% weaker than deep hands one ante before the loss. Ante 5 and Ante 6 figures include
  the blind that was lost.
- **Even deep games do not keep pace with the targets.** Their hands grow x2.2 against x4.0. They start with more slack:
  the Boss per-hand factor is 0.37 at Ante 4, so slack falls from Ante 4 to Ante 6 in every group.

## 4. Facts a shop or training change could act on, and the confounds

- **The board is full but weak.** About 95-97% of dying boards at Ante 5 have 5 jokers, and only 4.1% have a free slot
  with $10 or more [L10-L50].
- **Most dying boards have no xMult.** At Ante 5 Small entry:

  | | die5 | deep |
  |---|---|---|
  | no xMult key from either list | 65.7% (4,721 / 7,190) | 58.0% |
  | no x>1 joker and no polychrome | 67.1% | 55.4% |

  So most deep games have no xMult at Ante 5 either. Their extra strength comes as much from chips and money-scaling
  jokers (Stuntman, Bull, Bootstraps) as from xMult.
- **Money is plentiful and goes unspent in both groups.** The median at Ante 5 Small is $63 for die5 and $71 for deep
  [L10-L50]. The die5 games reroll more before Ante 5 (3.07 against 1.92) and buy more Planets (0.63 against 0.50),
  without a better board.
- **Decaying jokers.** 49.8% of die5 boards hold one at Ante 5 Small, against 38.0% of deep boards. Ice Cream (26.2%
  against 15.9%) and Popcorn (12.9% against 7.5%) are the largest.
- **The main hand stays at level 1 in more than 80% of games in every group.** The levels are reconstructed (a lower
  bound) and do not separate the groups (section 2).

**Confounds.**

1. **Deal luck.** All 24 copies play the same 1,000 deals:
   - On 345 deals, no copy reaches Ante 7.
   - 60.6% of all deep games come from deals where at least 12 of the 24 copies go deep, and 36.1% from deals where at
     least 18 do [L460-L467].
   - Within a deal (485 deals with at least 1 deep copy and at least 1 die5 copy), the deep - die5 differences at Ante
     5 Small shrink [L468-L479]:

     | | Within the deal | Pooled |
     |---|---|---|
     | S | +8.6 +/- 2.2 | +12.9 |
     | x>1 or poly | +0.075 +/- 0.026 | +0.117 |
     | any xMult key | +0.053 +/- 0.027 | +0.077 |
     | money | +$1.9 +/- 1.5 | +$8.5 |
     | chips jokers | +0.06 +/- 0.05 | +0.22 |
     | econ jokers | +0.05 +/- 0.03 | +0.08 |
     | main level | +0.03 +/- 0.04 | -0.06 |
     | Planet level-ups | +0.03 +/- 0.07 | -0.15 |

   - About two thirds of the S gap survives the same deal. Most of the money gap and all of the Planet and level gap
     come from the deal. Rerolls were compared pooled only, not within a deal.
   - The same holds key by key (appendix [L1336-L1361]). On the same deal, a board holding Bull is +0.40 +/- 0.07
     more often deep than a board without it (110 deals). The other large ones are Cavendish +0.38 +/- 0.12 (37 deals),
     Stuntman +0.34 +/- 0.13 (57) and Bootstraps +0.29 +/- 0.07 (96). Ice Cream gives -0.06 +/- 0.03 and Popcorn
     -0.05 +/- 0.03.
2. **Outcome feedback.** A stronger board wins more blinds, so it earns more money, and money feeds Bull and Bootstraps.
   Money at entry is part cause and part result. The same holds for rerolls and Planet buys: an agent with a weak board
   may reroll or buy Planets because the board is weak.
3. **Copy mix.** Pooled S950 numbers mix 8 recipes. The per-copy sign counts above (24 / 24 for S, money and xMult) are
   the guard against this.
4. **Survivor groups.** The groups are defined by the outcome. Ante 5 and Ante 6 hand totals include the lost blind; the
   Ante 4 figures and the entry boards are the cleaner comparisons.
5. **Coverage.** CHIPS, ECON, SCALING and DECAY are this note's own lists. Hand levels are a lower bound. S uses only
   the context the records hold: 52 playing cards and 0 Steel cards are assumed. Of the boards checked against AO's own
   value, 54,557 gave the same S and 2 did not.
