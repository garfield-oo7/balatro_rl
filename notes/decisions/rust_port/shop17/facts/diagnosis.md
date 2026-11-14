# shop17 facts: why the fixed agents lose (non-panel deals 900000-900399)

Facts stage of shop17 (handoff, shop16 close, "Next"). It reports facts only; the last section lists the levers
the facts point at, without ranking them. Every number below comes from
`notes/decisions/rust_port/shop17/facts/diagnosis.txt`. That file is the output of `scripts/shop17_diagnose.py`
(sha256 5a05e50b...) at commit a31f581c, run on the Mac in a clean clone. Two reruns gave the same bytes
(sha256 f2c72dd2...).

## What was played and read

- **Agents.** shop13c_s1, s2 and s3 (+ov2), the fixed finals. Nothing was trained.
- **Arms.** AO is the joker-order rule only. OSAO is the owner-fit xMult buy rule (shop16 variant O, with the sale step)
  followed by AO.
- **Deals.** 900000-900399, 400 deals per copy and arm: 2,400 games, 1,200 per arm.
  - 900000-900099 come from shop16's calibration (`~/jru/shop16_work/cal_out/cal/results.json`, sha256 dcd17149...).
  - 900100-900399 were played in this pass (`~/jru/shop17_work/diag_out/cal/results.json`, sha256 9e7843fa...),
    using `notes/decisions/rust_port/shop17/build/diag_games.sh` at e8f987e3.
  - The run took 1,180 s (13:01:45 to 13:21:25 UTC, 14 Nov 2026) for 1,800 games. `machine.py` sized it at 8 workers.
- **Excluded deals.** No panel deal (100000-100299) was read, and no deal at or above 910000 was played. The script
  refuses both.
- **Checks.**
  - The engine identity and shop thresholds are equal across the two input files for every copy and arm.
  - Every lost game ends on a blind row with outcome `lost`, and every won game has no such row: 1,177 lost and
    23 won per arm. There are no dead ends.
  - Prefix check: no OSAO blind row differs from AO's before the first rule action, and
    no game without a rule action differs from AO. 0 violations. The first differing row is always the blind right
    after the action; this is forced, because blind rows carry step counters, so it is a check and not a finding.
- **Mean blinds beaten** (games pooled over the three copies): AO 14.576 (14.658 / 14.485 / 14.585 per copy),
  OSAO 14.399 (14.512 / 14.250 / 14.435). This sample is not a result. It does not replace the shop16 panel reading.

## 1. Where AO games end

- **Final blind** (AO, pooled over 1,200 games):
  - Ante 5 Boss: 266 (22%)
  - Ante 6 Boss: 183 (15%)
  - Ante 4 Boss: 146 (12%)
  - Ante 6 Big: 117 (10%)
  - Ante 7 Boss: 83
  - Ante 5 Big: 70
  - Ante 7 Big: 66
  - Ante 8 Boss: 48
  - won: 23 (1.9%)

  By slot, 807 of the 1,177 losses are at a Boss, 307 at a Big blind and 63 at a Small blind. The per-copy columns
  have the same shape (`diagnosis.txt` section 1).
- **Boss loss rate by ante** (AO): Ante 4 0.14, Ante 5 0.32, Ante 6 0.44, Ante 7 0.51, Ante 8 0.68. Antes 1-3 are
  0.01-0.03.
- **Bosses above their ante's base rate.** O/E is observed losses over the losses expected from the ante base rates at
  the antes where that boss was faced.

  | Boss | Losses (AO) | Faced | O/E | Per copy |
  |---|---|---|---|---|
  | The Needle | 87 | 243 | 2.50 | 29 / 26 / 32 |
  | The Wall | 58 | 263 | 1.98 | 23 / 18 / 17 |
  | The Fish | 69 | 286 | 1.38 | 18 / 28 / 23 |
  | The Mouth | 48 | 220 | 1.31 | 13 / 21 / 14 |

  The Water (1.29) and The House (1.28) come next. The Serpent's raw rate is 0.41, but it is faced late, so its
  O/E is 1.08.

  Below their base rate: The Tooth 0.56, The Manacle 0.60 and The Goad 0.77. The Needle leaves one hand and The Wall
  has a larger target; together they are about 12% of all losses (145 / 1,177). OSAO shows the same pattern
  (Needle 2.50, Wall 1.99).
- **Shortfall at the lost blind** (chips / target, AO): median 0.759, quartiles 0.546-0.900. 25% of losses reached
  at least 0.9 of the target, and 19% reached less than half. Per-copy medians: 0.746 / 0.765 / 0.762.

  Measured per hand, the agent was short by a median factor of 1.32: the target divided by the hands at the start of
  the blind, over the mean hand score. Quartiles 1.11-1.83.
- **Hands and discards left.** Every loss uses all its hands. 595 of 1,177 losses (51%) end with at least one
  discard unused, and 217 end with 4 discards left. Per copy the share is 0.44 / 0.57 / 0.51. The Needle allows one
  hand (`entry_hands_left` is 1 on all 196 Needle rows of step A's AO games), so its 87 losses can explain at most
  87 of the 595.
- **Board size.** At the lost blind, 980 of 1,177 boards held exactly 5 jokers and 79 held 6-7. Boards below 5
  jokers: 49 / 35 / 34 per copy (12% / 9% / 9%).
- **Money.**
  - Dollars at the entry of the lost blind, by ante:
    - Antes 1-3: median $7.
    - Antes 4-5: median $54. 88% held at least $25.
    - Antes 6-8: median $91, quartiles $70-111. 88% held at least $50.
  - Per-copy Ante 6+ medians: $94 / $90 / $88.
  - Dollars at the last shop: median $73.
  - In the last three shops of a lost game the agent bought a median of 1 joker in total and rerolled twice ($10).
- **OSAO.** It ends in the same places: 807 Boss losses, the same O/E order, and shortfall median 0.758. Two
  differences:
  - More Ante 3 Boss losses: 49 vs 36.
  - More Ante 6 Small losses: 33 vs 17.

  OSAO holds less money at Ante 6+ lost blinds (median $84 vs $91).

**Paired OSAO vs AO** (same copy and deal, 1,200 pairs):

| | Games | OSAO - AO blinds |
|---|---|---|
| no rule action | 550 | 0 by construction |
| same result | 313 | 0 |
| OSAO earlier | 195 | mean -3.22, median -3 |
| OSAO later | 142 | mean +2.93, median +3 |

Per copy (earlier / later): 54 / 45, 69 / 44, 72 / 53. The net is (-628 + 416) / 1,200 = -0.177 blinds, which equals
the difference of the means above.

The first rule actions look alike in the earlier and later groups:
- The first action falls at Antes 2-5 in both groups.
- The class mix is also similar: in the earlier group, decaying sale 49, buy into a free slot 41, remove sale 105;
  in the later group, 29 / 35 / 78.
- The top first buys are Photograph, Campfire, Idol and Bloodstone in the earlier group, and Photograph,
  Constellation, Blackboard and Idol in the later group.
- Decaying sales (Popcorn, Ice Cream) lead slightly more often in the earlier group: 49 of 195 (25%) vs 29 of 142
  (20%).

## 2. Rule-bought xMult jokers: is the condition met, and how long are they kept

- **Buys.** 939 OSAO buys (291 / 309 / 339 per copy).
- **The agent sells most of them.** Of the 939:
  - 619 were sold by the agent in a later shop and 6 during a blind;
  - 2 left the board in a shop with no sale event;
  - 4 never appeared on a later entry board;
  - 308 were held to the end of the game.

  So 627 of 939 (67%) left the board before the game ended. A joker the agent sold was held a median of 2 blinds,
  and 45% (280 / 619) were sold after exactly 1 blind. Over all buys, the median blinds held per key is 1-3 for most
  keys (Baseball Card 5, Card Sharp 6, Seeing Double 4.5). Per copy, agent shop sales were 189 / 227 / 203.

  For comparison, 28% of the stretches of listed xMult jokers on the AO board end before the game ends, with a
  median stretch of 7 blinds; for other jokers the figures are 41% and 7 blinds. The two sets differ in their keys:
  the AO set holds the xMult jokers the agent chose itself. A same-key base rate was not computed.
- **Condition met while held**, where the data can judge it:

  | Joker | Buys | Condition | Met |
  |---|---|---|---|
  | Obelisk | 34 | hand not the most played (grows) | 182 / 275 hands (66%) |
  | Acrobat | 62 | last hand of the blind | 46 / 392 hands (12%) |
  | Card Sharp | 9 | hand type repeated in the blind | 63 / 150 hands (42%) |
  | Baseball Card | 38 | at least 1 Uncommon joker on the entry board | 183 / 491 hands (37%) |
  | Constellation | 75 | Planets used while held | board x_mult above 1 in 52 / 372 readings (14%); max per buy median x1.0 |
  | Campfire | 67 | jokers sold since the last boss | board x_mult above 1 in 30 / 325 readings (9%); mean 1.03 |
  | Ramen | 5 | x2 decaying with discards | readings mean 1.97 |
  | Duo | 2 | Pair in the hand | 21 / 24 hands |
  | Trio | 2 | Three of a Kind in the hand | 17 / 55 hands |
  | Order | 1 | Straight in the hand | 2 / 9 hands |
  | Tribe | 1 | Flush in the hand | 0 / 4 hands |

  For Obelisk, the board x_mult reached a median of x1.6 per buy (mean 1.76). The event counts in `diagnosis.txt`
  for Constellation (15 Planets) and Campfire (62 joker sales) are upper bounds: they run to the last ante held, so
  they include the joker's own sale and events after it left the board.
- **Cannot be judged from these records.** The hand rows carry the hand type, chips, mult and total, but not the
  cards, and the held cards are not recorded. So the condition cannot be checked for:
  - Photograph (181 buys, the most bought)
  - Bloodstone (98)
  - Idol (84)
  - Blackboard (73)
  - Ancient (39)
  - Seeing Double (26)
  - Flower Pot and Baron (none bought, by rule O)
  - Hit the Road (54): every board reading is x1, because the value resets at round end. The rows cannot tell
    "no Jack discarded" from "reset before the reading".
  - Loyalty Card (88): it fires on every 6th hand held whatever the play (engine `joker/mod.rs` loyalty_card).
    About 67 of 617 hands would have fired. Its `remaining` text in the snapshot is constant.

  The board x_mult field is 1 for every static xMult joker, so it says nothing about those jokers.

## 3. What the sold joker was contributing

- **Sales.** 772 OSAO sales (239 / 252 / 281 per copy). For 59 of them the sold joker is not on the previous blind's
  end board: it was bought in the same shop, or there was no blind row. Those have no ability reading.
- **Decaying class**, 179 sales (46 / 63 / 70):

  | Sold joker | Sales | Remaining life at sale, median | Quartiles |
  |---|---|---|---|
  | Ice Cream | 81 | 0.70 | 0.50-0.85 |
  | Popcorn | 72 | 0.60 | 0.40-0.80 |
  | Seltzer | 26 | 0.50 | 0.30-0.60 |

  Deal outcome per sale (OSAO - AO): mean -0.36; earlier 66, same 73, later 40.
- **Valuation.remove class**, 593 sales (193 / 189 / 211). The most sold:
  - Swashbuckler 40
  - Raised Fist 33
  - Even Steven 28
  - Jolly 23
  - Hanging Chad 23
  - Clever 19
  - Scary Face 19
  - Gluttonous 19
  - Half 18
  - Odd Todd 17
  - Green Joker 17

  Most are flat +Mult or +chips jokers whose ability shows the configured bonus (Jolly +8 Mult, Clever +80 chips,
  Half +20 Mult). The scaling ones show the value they had built up, for example Swashbuckler at +9 to +12 Mult.
  The full examples are in `diagnosis.txt`. The script does not score how much each sold joker added to a hand.
  Deal outcome per sale: mean -0.28; earlier 194, same 264, later 135.
- **By the class of the game's first rule action**, the deal outcome is about the same: decaying sale -0.34
  (134 games), free-slot buy with no sale -0.30 (149), remove sale -0.33 (367). Buying into a free slot, with
  nothing sold, scores as badly as the swaps.
- **Score per hand after the swap**, against AO on the same deal and blind. The log ratio is ln(OSAO / AO) of the mean
  hand total. The first rule action of a game is the only point where both games had the same state before.

  | First action | Blind after | n | Median log ratio | OSAO higher | Blinds beaten, OSAO vs AO |
  |---|---|---|---|---|---|
  | Decaying sale | +1 | 134 | -0.30 (about 26% lower) | 18% | 118 vs 129 |
  | Decaying sale | +2 | 118 | -0.21 | 31% | 114 vs 116 |
  | Decaying sale | +3 | 113 | -0.05 | 36% | 93 vs 100 |
  | Remove sale | +1 | 367 | -0.03 | 33% | 335 vs 342 |
  | Remove sale | +2 | 323 | 0.00 | 38% | 296 vs 291 |
  | Remove sale | +3 | 283 | 0.00 | 36% | 258 vs 261 |

  These pairs exist only where both games reached the blind, so the +2 and +3 rows hold only the survivors.
  Score and pair counts are pooled over the copies.

## 4. Obelisk play pattern

- **AO:** 3 games hold Obelisk (0 / 2 / 1 per copy), 34 Obelisk hands. The most-played share is 0.35, against 0.37
  for hands without Obelisk at the same antes. No hand had a lead of 6 or more.
- **OSAO:** 36 games (13 / 11 / 12), 309 hands. The most-played share is 0.34 (0.38 without). A lead of 6 or more
  appears in 20% of hands and 10 or more in 13%. The large leads come from a few games: s3 900184 (lead 8 rising to
  25, 19 resets in 24 hands, max x1.4), s2 900270, and s1 900356. Most games keep a lead of 0-3, so Obelisk resets
  often and stays low. Board x_mult has mean 1.41, and 11% of readings are x2 or more. Per game the maximum ranges
  from x1.0 to x3.6.
- The tracking reproduces shop16's calibration Obelisk lines on 900000-900099 exactly (PASS, 10 lines).
- Rebuilding x_mult from the grow and reset sequence (+0.2 per hand that is not the most played, x1 otherwise) matches
  the board at 133 of 134 held blinds in OSAO and 18 of 18 in AO.
- The agent's lead does not track the owner's habit of building a lead of about 10, then playing other hands. Where
  the lead is large, the agent keeps playing the most-played hand, which resets Obelisk (900184).

## 5. Other facts about the losses

- **Hand types at Ante 6+** (AO): lost and beaten blinds are alike. Lost: Pair 0.35, Two Pair 0.27, High Card 0.17.
  Beaten: Pair 0.37, Two Pair 0.22, High Card 0.21. One hand in five is High Card at Ante 6+, on both sides.
- **Chips and mult on lost vs beaten blinds**, same ante (AO, medians per hand). Both are lower, and chips fall
  about as much as mult:

  | Ante | Chips, lost vs beaten | Mult, lost vs beaten | Total, lost vs beaten |
  |---|---|---|---|
  | 5 | 110 vs 164 | 32 vs 42 | 3,535 vs 6,650 |
  | 6 | 144 vs 194 | 41 vs 51 | 6,415 vs 10,188 |
  | 8 | 240 vs 279 | 66 vs 96 | 13,662 vs 26,640 |

  Bosses that debuff cards or hands lower both, and these rows do not separate them out.
- **Money.** Late losses go in with a lot of cash, as shown in section 1.

## What the data cannot tell

- **No cards.** The hand rows and the held hand carry no cards, so the condition of 7 of the 19 xMult keys bought
  is unobserved: 555 of 939 buys (59%). Loyalty Card is mechanical (88 more buys). Nor can the data show why the agent
  left discards unused: hand quality and draw odds are not recorded.
- **No reason for the agent's sales.** The agent sells most rule-bought jokers within 1-3 blinds. The records
  show that, but not why: the policy's value of the board is not logged.
- **No per-joker contribution.** The scoring trace per joker is not recorded, so the share of a hand's score from each
  joker is unknown. Section 3's per-hand comparison is a whole-board effect.
- **Not a result.** These 400 deals are an exploratory sample. The paired counts describe them; they do not test any
  hypothesis. Seeds 910000+ remain unseen.
- **Pooled only.** The per-copy counts cover the final blinds, boss losses, shortfall medians, unused discards,
  money, paired groups, buys, fates and sales. The condition rates (section 2), the post-swap scores (section 3) and
  section 5 are pooled over the copies only.

## Candidate levers the facts point at (unranked; no recommendation)

1. **The agent undoes the rule's buys.** 67% of rule-bought xMult jokers leave the board before the game ends, most
   of them sold by the agent after 1-3 blinds. On the AO board, 28% of xMult joker stretches end early (a different
   key mix). Options: a rule or feature that keeps rule buys, or a training-side signal about xMult jokers.
2. **Selling decaying jokers early.** Ice Cream, Popcorn and Seltzer are sold with a median of 0.5-0.7 of their life
   left. When that sale is a game's first rule action, per-hand score in the next blind is a median 26% lower than
   AO's, and 118 of those blinds are beaten against AO's 129. Option: the sale valuation, such as a life threshold or
   no decaying sale.
3. **Unspent money.** The median is $91 at Ante 6+ lost blinds, far above the $25 interest cap. Options: shop
   spending, rerolls and buying power late in the run.
4. **Unused discards.** 51% of losses end with a discard left. Option: hand-play training or teacher scenarios on
   discards.
5. **Specific bosses.** The Needle (O/E 2.5) and The Wall (2.0) together account for about 12% of losses. Option:
   boss-aware play or shop preparation.
6. **Obelisk lead play.** The lead is rarely built and Obelisk resets often (mean x1.41). Option: the Round 18
   feature or teacher question.
7. **Unobservable conditions.** Card-level hand records (cards played and held) would be needed to judge the
   suit and rank xMult jokers, Photograph above all.

## Follow-up checks

Requested by the coordinator after the first readout. They are section 6 of `diagnosis.txt`, produced by
`shop17_diagnose.py` at a6939c62 (sha256 b129d97e...). Sections 1-5 are byte-identical apart from the script hash in the
header line. Same 400 deals, no new games.

1. **Paired OSAO - AO interval** (blinds beaten; exploratory, non-panel deals, not a result; 95% half-width =
   1.96 sd / sqrt(400)):

   | | Mean | sd | Half-width | 95% CI | Better / worse / same |
   |---|---|---|---|---|---|
   | s1 | -0.145 | 1.941 | 0.190 | -0.335 to +0.045 | 45 / 54 / 301 |
   | s2 | -0.235 | 2.169 | 0.213 | -0.448 to -0.022 | 44 / 69 / 287 |
   | s3 | -0.150 | 2.123 | 0.208 | -0.358 to +0.058 | 53 / 72 / 275 |
   | copies-mean per deal | -0.177 | 1.276 | 0.125 | -0.302 to -0.052 | 88 / 125 / 187 |

   All three copies point the same way. On these deals the copies-mean interval excludes zero (below it). The shop16
   panel read -0.046 +/- 0.140.
2. **Free-slot first actions** (the rule's first act is a buy with no sale; 149 games, 47 / 53 / 49 per copy;
   OSAO - AO blinds mean -0.30). Per-hand score after the buy, against AO on the same deal and blind:
   - At +1, +2 and +3 the median log ratio is 0.000 (means +0.028, +0.012, -0.005).
   - OSAO is higher in 35% / 32% / 31% of the blinds; many are exactly equal (74 / 55 / 47).
   - Blinds beaten, OSAO vs AO: 147 vs 148, 145 vs 144, 140 vs 143.

   By key, the groups are small (n 1-21) and the medians are near 0, except Obelisk (+1 median +0.18, 9 of 10 higher)
   and Ancient (+1 median +0.13, n 5). Unlike the decaying sale (median -0.30 at +1), a free-slot buy does not lower
   the score of the next blinds. Its -0.30 blinds per game shows up later than three blinds, or comes through other
   paths such as money (check 4).
3. **How long acquired jokers stay** (share of all acquisitions; "within k" = sold by the agent after at most k
   blinds on the board):

   | Acquisitions | n | Sold within 1 | Within 3 | Ever sold | Held to the end |
   |---|---|---|---|---|---|
   | AO, agent shop buys, listed xMult keys | 678 | 3% | 8% | 23% | 77% |
   | AO, agent shop buys, other keys | 7,262 | 4% | 11% | 32% | 60% |
   | AO, agent Buffoon-pack picks, xMult / other | 166 / 1,735 | 2% / 6% | 5% / 12% | 55% / 46% | 45% / 47% |
   | OSAO, agent shop buys, listed xMult / other | 639 / 7,308 | 3% / 4% | 7% / 10% | 23% / 27% | 76% / 56% |
   | **OSAO, rule buys** | 939 | **30%** | **52%** | **67%** | **33%** |

   Per copy, the agent's own shop buys in AO are sold within 1 blind at 4% / 4% / 4%; the rule buys at 29% / 40% /
   21%. The agent keeps its own xMult buys to the end 77% of the time. It sells a rule-bought xMult joker within one
   blind about 10 times as often as one it bought itself. (The 45% in the first write-up was a share of the jokers
   sold; here every share is of all buys.)
4. **Dollars after the first rule action** (shop entry dollars, OSAO - AO, same deal and visit index; oh_log `visit`
   is 1-based):
   - In the rule's own shop, before it acts: 0 in all 650 games, which checks the indexing.
   - Next shop: median -$5 (mean -5.4); OSAO is lower in 99% of 588 pairs.
   - Second shop: median -$5 (mean -5.5); 91% of 540.
   - Third shop: median -$6 (mean -5.6); 87% of 482.

   That is the buy price minus any sale value, carried forward. It is also $1 less interest per shop for games below
   the $25 cap.
5. **AO shops by ante** (per visit; exit = the next blind's entry dollars):

   | Ante | Visits | Rerolls | Joker buys | Other buys | Packs | Sells | Median $ in | Median $ exit | Median net out | No buy, pack or reroll |
   |---|---|---|---|---|---|---|---|---|---|---|
   | 4 | 3,214 | 0.43 | 0.36 | 0.09 | 0.03 | 0.30 | 48 | 44 | 4 | 36% |
   | 5 | 2,618 | 0.60 | 0.32 | 0.12 | 0.03 | 0.27 | 70 | 65 | 5 | 26% |
   | 6 | 1,511 | 0.68 | 0.22 | 0.15 | 0.03 | 0.17 | 91 | 86 | 5 | 25% |
   | 7 | 629 | 0.68 | 0.18 | 0.17 | 0.06 | 0.14 | 108 | 104 | 5 | 27% |
   | 8 | 230 | 0.67 | 0.10 | 0.17 | 0.02 | 0.09 | 134 | 128 | 5 | 31% |

   At Ante 6+ the agent spends a median of about $5 net per visit, mostly on one reroll ($3.40 mean). Joker buys fall
   to 0.1-0.2 per visit. The dollars it carries rise by about $20 per ante, from a median of $48 at Ante 4 entry to
   $134 at Ante 8. The board is full (5 jokers) in most of these shops (section 1), so a joker buy needs a sale first;
   the per-visit sell rate is 0.09-0.17.
