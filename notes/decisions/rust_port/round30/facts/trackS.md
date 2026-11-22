# Round 30 Stage F, Track S: the Ante 7-8 trace (records only)

Written 23 Nov 2026 by the Track S worker, under the frozen plan `round30/facts_plan.md` section 3 (sha256
a3a4c773171c66f6fa008964a60876a0dd85e781b456b2f0004378c0b5d7b545, checked before work began).

**Result.** No declared candidate passes the plan's candidate rule. Track S closes as a facts note for shop26 Stage C
and the learning lane. Of the four candidates, S1 cannot be counted, S2 misses the floor even if every one of its
losses were saved, and S3 and S4 have no records basis for f_save or f_risk (section 4).

## 0. Inputs, commands and where each number lives

- Data: the 40 Round 29 Stage B outs in `~/personal_projects/balatro_rl/archive/round29/out/` (the archive copy of the
  outs `round29/stageB/progress.tsv` names). The loader refuses unless each `results.json.gz` sha256 equals the one
  `readoutB.json` (sha256 d99bef1c) binds for its chunk. All 40 matched (`trackS.json` `inputs.outs`).
- Join check: all 3,000 games of both worlds agree with `data/round29_lhf_980000/pairs.csv` (sha256 3dd18b89) on blinds
  beaten, win, final ante, slot and blind key, and on the LHF world's source.
- Worlds, named beside every number. **LHF** is the played LHF2RR78AOa4 game where Round 29 played one (1,282 games),
  else the control game (the zero fill). **control** is the 3,000 LH2RR78AOa4 games.
- Commands, run from the repository root with the project venv at `nice -n 10`, single process. `$S` is a scratch
  folder, and the pickle is never committed.

  ```bash
  P=/home/lostcase/.cache/jdvenvs/py-rust023/bin/python
  $P scripts/round30_tracks.py load --cache $S/games.pkl.gz        # about 8 s, 0.5 GB
  $P scripts/round30_tracks.py readout --cache $S/games.pkl.gz     # trackS.json: reach, readout, unknowns
  $P scripts/round30_tracks.py candidates --cache $S/games.pkl.gz  # trackS.json: candidates
  ```

- Every number below comes from `notes/decisions/rust_port/round30/facts/trackS.json`. Each table names its key.
- Definitions. A loss is any blind outcome other than `beaten`. All traced losses are `lost`, with no dead end and no
  truncation (`readout.<world>.<blind>.pooled.loss_outcomes`). w is the wins over the clears of the same blind. "Chips
  / target" is the blind's final chips over its target. "Best hand / target" is the highest single-hand `total` over the
  target. Shop visit v is the shop after blind v, so it precedes blind v + 1. The "Ante 6-7 shops" before a blind are
  the visits labelled ante 6 or 7 (`round_resets.ante`) before it: 5 visits before the Ante 7 Big and 6 before the
  Ante 8 blinds. The Ante 8 shops are outside the plan's scope.

**Anchors reproduced.** LHF: Ante 7 Big 241 losses of 947 entrants, Ante 8 Big 37 of 378, Ante 8 Boss 341 entrants
and 105 wins. Control: Ante 7 Big 209 of 878. Ante 8 Boss wins by boss, control: Leaf 38/57, Bell 35/55, Heart 16/62,
Acorn 12/71, Vessel 3/55. LHF: Leaf 40/71, Bell 36/58, Heart 16/74, Acorn 10/78, Vessel 3/60. All equal the lever
brief and plan section 0.

## 1. The readout: losses with clears in the denominator

`readout.<world>.<blind>.pooled` and `.copies`. Losses / entrants per copy are for copies 1 / 2 / 3.

| World | Blind | Entrants | Losses | Clears | Wins after clear | w | Losses / entrants by copy |
|---|---|---:|---:|---:|---:|---:|---|
| LHF | Ante 7 Big | 947 | 241 | 706 | 105 | 0.149 | 85/322, 82/305, 74/320 |
| LHF | Ante 8 Small | 383 | 5 | 378 | 105 | 0.278 | 2/121, 1/117, 2/145 |
| LHF | Ante 8 Big | 378 | 37 | 341 | 105 | 0.308 | 15/119, 17/116, 5/143 |
| LHF | Ante 8 Boss | 341 | 236 | 105 | 105 | 1 | 76/104, 68/99, 92/138 |
| control | Ante 7 Big | 878 | 209 | 669 | 104 | 0.155 | 73/294, 68/282, 68/302 |
| control | Ante 8 Small | 334 | 3 | 331 | 104 | 0.314 | 2/106, 0/101, 1/127 |
| control | Ante 8 Big | 331 | 31 | 300 | 104 | 0.347 | 13/104, 13/101, 5/126 |
| control | Ante 8 Boss | 300 | 196 | 104 | 104 | 1 | 61/91, 59/88, 76/121 |

The LHF-world losses split into played LHF games and zero fills as follows. Ante 7 Big: 146 played, 95 filled. Ante 8
Big: 26 played, 11 filled. Ante 8 Boss: 162 played, 74 filled (`pooled.loss_sources`).

### Lost against cleared, LHF world (control in brackets)

`readout.<world>.<blind>.lost` and `.cleared`. Medians unless marked.

| Blind | Group | n | Entry hands / discards / jokers | Entry $ median / p75 / mean | Entry $ >= 50 | Chips / target | Best hand / target | Reached 80% of target | Discards used, mean |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| Ante 7 Big | lost | 241 (209) | 4 / 4 / 5 | 28 / 30 / 32.9 (28 / 30 / 32.7) | 27 (24) | 0.761 (0.777) | 0.234 (0.252) | 98 (94) | 2.45 (2.54) |
| Ante 7 Big | cleared | 706 (669) | 4 / 4 / 5 | 29 / 73.5 / 52.1 (29 / 76 / 52.9) | 203 (199) | 1.172 (1.173) | 0.445 (0.445) | 705 (669) | 0.54 (0.57) |
| Ante 8 Big | lost | 37 (31) | 4 / 4 / 5 | 28 / 30 / 30.7 (27 / 30 / 34.7) | 3 (5) | 0.817 (0.817) | 0.265 (0.269) | 20 (18) | 2.97 (2.97) |
| Ante 8 Big | cleared | 341 (300) | 4 / 4 / 5 | 29 / 124 / 69.7 (29.5 / 129.5 / 72.5) | 130 (121) | 1.191 (1.202) | 0.452 (0.471) | 341 (300) | 0.41 (0.39) |
| Ante 8 Boss | lost | 236 (196) | 4 / 4 / 5 | 29 / 102.25 / 59.1 (29 / 112.5 / 60.9) | 73 (63) | 0.524 (0.528) | 0.168 (0.169) | 36 (33) | 1.54 (1.60) |
| Ante 8 Boss | cleared | 105 (104) | 4 / 4 / 5 | 108 / 169 / 101.0 (102.5 / 166.5 / 100.9) | 57 (57) | 1.201 (1.203) | 0.449 (0.452) | 105 (104) | 0.63 (0.81) |

The Ante 8 Small (5 LHF and 3 control losses) is in the JSON but too small to describe.

**Board and its changes**, by joker key and edition, over two windows:

- *The one shop before the blind* (`.board_change`: the previous blind's end board against this blind's entry board).
  Ante 7 Big, LHF: 203 of 241 losses and 594 of 706 clears entered unchanged. A joker was added in 36 losses and 110
  clears.
- *From the Ante 6 Small entry to this blind's entry* (`.board_change_since_ante6_small_entry`, covering the last four
  Ante 6-7 shops and the blinds between). Ante 7 Big, LHF: 100 of 241 losses (41%) and 316 of 706 clears (45%) were
  unchanged; a joker was added in 134 losses (56%) and 389 clears (55%). Control: 90 of 209 and 297 of 669 unchanged.
  Over this window, how often the board changed does not separate losses from clears.
- Ante 8 Boss, LHF, one shop: 151 of 236 losses entered unchanged and 57 had a reorder only. 65 of the 78 Acorn
  entries are reorder only, and no other boss has one (`readout.LHF.A8 Boss.boss.*.board_reorder_only`). Inferred:
  these are Amber Acorn's flip-and-shuffle at blind start, since the entry board is latched after it.

Joker shares at entry, from the top-15 list (`.jokers_entry_top`). In the LHF world, Bull was on 8.3% of Ante 7 Big
losses and 20.7% of clears. Blue Joker was on 54.8% of losses and 37.4% of clears.

**Ante 8 Boss losses by boss**, LHF (`readout.LHF.A8 Boss.boss`):

| Boss | Losses / entrants | Chips / target, median | Best hand / target, median | Fights with an LH row |
|---|---:|---:|---:|---:|
| Amber Acorn | 68/78 | 0.425 | 0.147 | 4 of 78 |
| Violet Vessel | 57/60 | 0.413 | 0.119 | 60 of 60 |
| Crimson Heart | 58/74 | 0.613 | 0.223 | 74 of 74 |
| Verdant Leaf | 31/71 | 0.671 | 0.195 | 71 of 71 |
| Cerulean Bell | 22/58 | 0.724 | 0.246 | 58 of 58 |

### The hand player's own estimate

`.lh_first` holds the first LH decision row in the blind. `best_value` is LH's sampled search estimate of the chance
to clear. It is computed at that decision, and it is not a measured probability.

- Ante 7 Big, LHF. Losses: median 0.305, and 52 of 241 at 0. Clears: median 1.0, and 41 of 706 at 0.
- Ante 8 Boss, LHF. Losses: median 0, with 132 of the 172 lost fights that have a row at 0. Clears: median 1.0.
- **Unused discards are in positions where LH's search scored 0.** 154 of the 241 Ante 7 Big losses (LHF) ended with
  discards left. In 146 of the 154, LH's first estimate on the last hand was 0
  (`.lost.ended_with_discards_left_last_hand_lh_zero`). Control: 117 of 125. Ante 8 Boss, LHF: 150 of 165, and 12 of
  the 165 have no last-hand LH row. The search samples 8 draws to depth 2 and then plays greedily without discarding
  (`scripts/lookahead_hand_rule.py` `LookaheadV2`), so with one hand and three or more discards left, lines that use
  all the discards are beyond its horizon. A 0 is the search's score, not a proof that the position was lost.

### The preceding Ante 6-7 shops

`.shops_ante6_7`. Means are per game.

| Blind (LHF) | Group | Joker buys (network) | RR swaps (= RAO buys) | Planet buys | RR rerolls | Reroll spend $ | Games with an RR swap | $ at last visit, median |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Ante 7 Big | lost | 0.85 | 0.28 | 0.41 | 5.09 | 40.0 | 66 of 241 | 36 |
| Ante 7 Big | cleared | 0.67 | 0.42 | 0.40 | 4.89 | 36.8 | 264 of 706 | 39 |
| Ante 8 Big | lost | 1.19 | 0.51 | 0.32 | 6.95 | 51.2 | 17 of 37 | 37 |
| Ante 8 Big | cleared | 0.75 | 0.54 | 0.46 | 5.40 | 40.6 | 156 of 341 | 40 |
| Ante 8 Boss | lost | 0.77 | 0.55 | 0.52 | 6.00 | 44.5 | 108 of 236 | 39 |
| Ante 8 Boss | cleared | 0.70 | 0.53 | 0.33 | 4.05 | 31.6 | 48 of 105 | 93 |

Every traced game had at least one RR evaluation at an Ante 6-7 shop (`games_with_rr_eval` equals n). Most
evaluations end `no_pass`: 8.78 per lost Ante 7 Big game and 8.51 per cleared one. Each evaluation records only its
best pair, with `r`, `lb` and `a`, not the full set of pairs it scored.

## 2. Unknowns, counted (`unknowns`)

| What | LHF | control | The field it needs |
|---|---:|---:|---|
| Games with any offer-menu row | 0 of 3,000 | 0 of 3,000 | the offer log (`offers` is empty and `offer_log` is False in every Stage B job) |
| Ante 6-7 shop visits without an offer menu | 7,966 of 7,966 | 7,705 of 7,705 | the same |
| Traced blind entries without a pre-action snapshot (deck, hand, consumables, hand levels) | 2,049 of 2,049 | 1,843 of 1,843 | a full state before each shop and hand action |
| Traced entries without hand rows | 0 | 0 | |
| Traced entries without an LH row | 74 | 67 | (all are Ante 8 Acorn fights, where LH steps aside at gate J: 78 - 4 and 71 - 4) |

The event stream records the shop and pack phases only. It has no step field, so events join to visits by their
NextRound boundaries, and the NextRound count equals the visit count in every game (checked on load). No stream records
deck composition or planet levels.

## 3. Mechanism brief: what the records show and what they do not

**They show.** Both worlds give the same picture.

1. **Ante 7 Big losses are mostly short of scoring power, not near misses.** They score a median 76% of the target over
   their 4 hands (LHF). Their best single hand is a median 23% of the target, against 45% for clears. 98 of 241 reached
   80%.
2. **The losses do not start short of resources.** Losses and clears enter with the same hands (4), discards (4) and
   jokers (5), and the same median money ($28 against $29). A rich minority of clears differs: 203 of 706 clears
   hold $50 or more against 27 of 241 losses (p75 $73.5 against $30). Bull, a money-scaling joker, is on 20.7% of
   clears and 8.3% of losses.
3. **Board changes happen about equally often in losses and clears.** In the one shop before the Ante 7 Big, 84% of
   losses (203 of 241) and 84% of clears (594 of 706) kept their board. From the Ante 6 Small entry onward, 59% of
   losses and 55% of clears changed it. An Ante 6-7 RR swap happened in 27% of losses (66 of 241) and 37% of clears
   (264 of 706).
4. **Unused discards sit in positions LH's search scored 0.** 154 of 241 Ante 7 Big losses ended with discards left.
   In 146 of them, LH's estimate on the last hand was 0. That search (8 draws, depth 2, then greedy play without
   discards) does not see lines that use three or more discards.
5. **The Ante 8 Boss losses differ by boss.** Vessel, Acorn and Heart lose 57/60, 68/78 and 58/74, with low
   scores (median best hand 12%, 15% and 22% of the target). LH logs a decision in only 4 of 78 Acorn fights. Its
   first estimate is 0 in 132 of 172 lost fights with a row.

**They do not show.**

1. **What was on offer.** There is no offer menu at any visit. A missed upgrade cannot be counted.
2. **The state before an action.** There is no deck, hand-level or consumable snapshot, so whether a different hand or
   shop action would have cleared cannot be checked.
3. **A cause.** Money, board strength, joker mix, LH's estimate and the outcome are all readings of the same board.
   The differences above are correlations between selected groups, and no action in the records varies while the state
   stays the same.

## 4. The candidate rule (plan section 3), applied mechanically

The candidates were declared in `trackS_candidates.md`, committed (2bbc6be01) before any candidate was counted.
Numbers: `candidates.list.<id>`. Rule 4 floor: E >= max(0.3, 100 x 2.8 x 0.041 / sqrt(1000)) = **0.363 points**.
The 0.073 sensitivity gives 0.646 (`candidates.rule4`). "E_max" sets f_save = 1 and f_risk = 0. It is arithmetic, not
E.

| Id | Blind, world | Trigger losses / clears (by copy) | Ended before the blind | Cannot tell | w (blind) | w (trigger clears) | E_max | Break-even f_save | Rule result |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| S1 Planet on offer | Ante 7 Big, LHF | none countable | | 1,882 | 0.149 | | 0 | | **fails rule 2**: the trigger cannot be read in any game that visited an Ante 6-7 shop (no offer menu) |
| S2 RR pair r >= 0.05 not taken | Ante 7 Big, LHF | 58 / 135 (20/52, 20/37, 18/46) | 158 | 0 | 0.149 | 0.089 | 0.288 | 1.26 | **fails rule 4**: E_max 0.288 < 0.363, so the floor is out of reach even if every trigger loss were saved |
| S3 LH estimate < 0.5 at entry | Ante 7 Big, LHF | 139 / 80 (50/26, 50/23, 39/31) | | 25 | 0.149 | 0.0375 | 0.689 | 0.53 | **fails rule 3**: no recorded game ran a deeper search, so f_save and f_risk have no basis |
| S4 Acorn shown | Ante 8 Boss, LHF | 68 / 10 (23/3, 20/3, 25/4) | | 0 | 1 | 1 | 2.267 | 0.16 | **fails rule 3**: no records basis (below) |

The basis contrasts the declaration named (`candidates.list.<id>.basis`):

- **S2.** Of the Ante 7 Big entrants, the games whose first Ante 6-7 RR swap had r in [0.15, 0.30) cleared 111 of 153
  (0.725). The trigger games with no swap cleared 85 of 125 (0.680), a difference of +0.045. It is a net difference
  between selected groups and does not change the result, because the candidate fails rule 4 at f_save = 1.
- **S4.** The 4 Acorn fights with an LH row cleared 0 of 4. The 74 without one cleared 10 of 74. Four selected fights
  where LH logged some rows do not test LH playing the fight from public information, so this is not a contrast of
  the action.

S2, S3 and S4 occur in all three copies (`rule2_in_all_copies`). To reach the floor at no risk, S3 would need about
half of its trigger losses saved (0.53) and S4 one in six (0.16), with nothing in the records to support either. For S3, the trigger's own clears
win at 0.0375, against the blind's 0.149. At that w, E_max falls to 0.17.

**Outcome.** No candidate qualifies, so nothing goes to a council. Track S closes as a facts note. What it hands on:

- **shop26 Stage C and the learning lane.** Ante 7 Big losses look like a scoring-power gap, not near misses: the
  best hand is about half the size of a clear's (median 23% against 45% of the target), with the same entry hands,
  discards, joker count and median money. Board changes in Ante 6-7 are about as frequent in losses as in clears, so
  the gap is (inferred) in what the board holds, which the records show only as joker keys. A rich minority of clears ($50 or
  more, often with Bull) has no counterpart among losses.
- **Any later shop-upgrade study** first needs the offer log (`--offer-log`) and a pre-action snapshot on spent deals.
  Without them, a missed-upgrade trigger cannot be counted (S1).

## 5. Deviations and limits

- No deviation from plan section 3. No game, training, engine call or code change outside `scripts/round30_tracks.py`.
- One file beyond the brief's two outputs: `trackS_candidates.md`, the candidate declaration, committed on its own
  before the counts.
- Scope choices, stated: (a) "preceding Ante 6-7 shops" are the ante-6 and ante-7 visits before the blind, so the Ante 8
  shops before the Ante 8 blinds are not traced; (b) w is the named blind's own rate, as rule 3 says, and the
  trigger-clear w is shown beside it; (c) a negative LH `best_value` (no search) counts as "cannot tell" for S3.
- The candidate list was written after the group-level readout was read, but before any trigger was counted. The
  declaration commit records that order.
