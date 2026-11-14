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
  - Prefix check: every OSAO game first differs from its AO game exactly one blind after the first rule action, and
    no game without a rule action differs from AO. 0 violations.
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

  The Water, The House and The Serpent are near 1.3. The Serpent's raw rate is 0.41, but it is faced late, so its
  O/E is 1.08.

  Below their base rate: The Tooth 0.56, The Manacle 0.60 and The Goad 0.77. The Needle leaves one hand and The Wall
  has a larger target; together they are about 12% of all losses (145 / 1,177). OSAO shows the same pattern
  (Needle 2.50, Wall 1.99).
- **Shortfall at the lost blind** (chips / target, AO): median 0.759, quartiles 0.546-0.900. 25% of losses reached
  at least 0.9 of the target, and 19% reached less than half. Per-copy medians: 0.746 / 0.765 / 0.762.

  Measured per hand, the agent was short by a median factor of 1.32: the target divided by the hands at the start of
  the blind, over the mean hand score. Quartiles 1.11-1.83.
- **Hands and discards left.** Every loss uses all its hands. 595 of 1,177 losses (51%) end with at least one
  discard unused, and 217 end with all 4 unused. Per copy the share is 0.44 / 0.57 / 0.51. The Needle's 87 losses
  can explain at most 87 of the 595.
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

Every changed game first diverges in the blind after the first rule action. The first rule actions look alike in the
earlier and later groups:
- The first action falls at Antes 2-5 in both groups.
- The class mix is also similar: in the earlier group, decaying sale 49, buy into a free slot 41, remove sale 105;
  in the later group, 29 / 35 / 78.
- The top first buys are Photograph, Campfire, Idol and Bloodstone in the earlier group, and Photograph,
  Constellation, Blackboard and Idol in the later group.
- Decaying sales (Popcorn, Ice Cream) lead slightly more often in the earlier group: 49 of 195 (25%) vs 29 of 142
  (20%).

## 2. Rule-bought xMult jokers: is the condition met, and how long are they kept

- **Buys.** 939 OSAO buys (291 / 309 / 339 per copy).
- **The agent sells most of them.** 619 of 939 (66%) were sold by the agent in a later shop and 6 in a blind.
  308 were held to the end of the game. A sold joker was held a median of 2 blinds, and 45% (280 / 619) for exactly
  1 blind. Per copy, agent shop sales were 189 / 227 / 203.

  For comparison, on the AO board any listed xMult joker stays a median of 7 blinds, and 28% of those stretches end
  before the game ends; for other jokers it is 7 blinds and 41%. So the agent drops jokers the rule bought much
  sooner than jokers it bought or held itself.
- **Condition met while held**, where the data can judge it:

  | Joker | Buys | Condition | Met |
  |---|---|---|---|
  | Obelisk | 34 | hand not the most played (grows) | 182 / 275 hands (66%) |
  | Acrobat | 62 | last hand of the blind | 46 / 392 hands (12%) |
  | Card Sharp | 9 | hand type repeated in the blind | 63 / 150 hands (42%) |
  | Baseball Card | 38 | at least 1 Uncommon joker on the entry board | 183 / 491 hands (37%) |
  | Constellation | 75 | Planets used while held | 15 Planets over 75 buys; board x_mult above 1 in 14% of readings, max x1.1 typical |
  | Campfire | 67 | jokers sold while held, reset at each boss | 62 sales; board x_mult above 1 in 9% of readings, mean 1.03 |
  | Ramen | 5 | x2 decaying with discards | readings mean 1.97 |
  | Duo | 2 | Pair in the hand | 21 / 24 hands |
  | Trio | 2 | Three of a Kind in the hand | 17 / 55 hands |
  | Order | 1 | Straight in the hand | 2 / 9 hands |
  | Tribe | 1 | Flush in the hand | 0 / 4 hands |

  For Obelisk, the board x_mult reached a median of x1.6 per buy (mean 1.76).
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
  | Seltzer | 26 | 0.50 | |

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
  | Decaying sale | +2 | 118 | -0.21 | | |
  | Decaying sale | +3 | 113 | -0.05 | | |
  | Remove sale | +1 | 367 | -0.03 | 33% | 335 vs 342 |
  | Remove sale | +2 | 323 | 0.00 | | |
  | Remove sale | +3 | 283 | 0.00 | | |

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
  | 6 | 144 vs 194 | 41 vs 51 | |
  | 8 | 240 vs 279 | 66 vs 96 | |

  Bosses that debuff cards or hands lower both, and these rows do not separate them out.
- **Money.** Late losses go in with a lot of cash, as shown in section 1.

## What the data cannot tell

- **No cards.** Without cards in the hand rows or the held hand, the conditions of 8 of the 13 xMult keys bought are
  unobserved. Neither can it show why the agent left discards unused: hand quality and draw odds are not
  recorded.
- **No reason for the agent's sales.** The agent sells rule-bought jokers within a median of 2 blinds. The records
  show that, but not why: the policy's value of the board is not logged.
- **No per-joker contribution.** The scoring trace per joker is not recorded, so the share of a hand's score from each
  joker is unknown. Section 3's per-hand comparison is a whole-board effect.
- **Not a result.** These 400 deals are an exploratory sample. The paired counts describe them; they do not test any
  hypothesis. Seeds 910000+ remain unseen.

## Candidate levers the facts point at (unranked; no recommendation)

1. **The agent undoes the rule's buys.** It sells 66% of rule-bought xMult jokers within a median of 2 blinds,
   against a median of 7 blinds for xMult jokers on the AO board. Options: a rule or feature that keeps rule buys, or
   a training-side signal about xMult jokers.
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
