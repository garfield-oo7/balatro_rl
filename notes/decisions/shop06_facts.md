# shop06 facts: how the shop head buys in Antes 4-7

Written 11 Nov 2026 by the shop06 planning thread. Owner's brief (11 Nov, `owner_questions.md` "shop05 step-1 close-out
answers"): the next pass studies how the **shop head** (the part of the network that makes shop decisions) chooses what
to buy in Antes 4-7. The hypothesis "buying judgement limits the late game" is **untested**; this note collects facts
for and against it. No training, no replays: every number below comes from CSVs already on this branch.

- Script and full output: `notes/decisions/rust_port/shop06/facts/board_facts.py` and `board_facts.txt` (sections F1-F14;
  about 6 s on 1 core). Data: `data/jackdaw_0.2.3/shop_baseline/{shop04c_sK+ownshop,+shopAM,+shopAR,shop03_sK+ownshop,
  +shopC}` (panel deals 100000-100299, 300 games per row). Arm A = the agent plays its own shop; AM and AR = shop05's
  test-time search rules; shop C = the scripted shop.
- Terms. **xMult joker**: a joker that multiplies the mult (Card Sharp X3, Duo X2, Ramen X2, ...); flat jokers add chips
  or mult. **Growing joker**: starts weak and gains value from events (Hologram, Constellation, Vampire, Campfire,
  Obelisk). **Fading joker**: starts strong and loses value (Popcorn, Ice Cream; Gros Michel can die). **Full board**:
  5 jokers held on an ordinary five-slot board; a new joker needs a sale first unless it is Negative (an extra slot).

## 1. What the agent buys, and what it passes up

**1a. It reliably buys a short list of strong jokers that work at once, and rarely buys jokers that grow or need a
particular board or hand** (F9;
shop04c arm A, Ante 4-7 offers the agent could afford, pooled over 3 copies):

| Bought nearly always | Bought rarely or never |
|---|---|
| Card Sharp 54/55, Cavendish 20/20, Duo 32/34, Ramen 61/66, Seeing Double 42/58 (xMult); Stuntman 20/21 (+250 chips, not xMult) | Hologram 0/65, Bloodstone 0/64, Constellation 0/45, Vampire 0/35, Campfire 0/29, The Tribe 1/54, The Family 1/44, Obelisk 2/48, Baron 3/42, Baseball Card 2/33, Blueprint 4/40, Brainstorm 5/27, Photograph 26/202, Acrobat 3/69, Throwback 2/68 |

**1b. Shop C buys the same short list** (F6 and the shop03+shopC event counts in this thread): Card Sharp, Banner, Ramen,
Popcorn, Abstract, Ice Cream, Blue Joker, Cavendish lead C's Ante 4-7 buys; C never bought Hologram, Constellation,
Vampire or Obelisk late. The shop head was cloned from shop C (shop01, 92% agreement) before PPO (shop02-04), and the
shop03 offers check found it buys 86-92% of the upgrades C would buy from the same offers
(`shop04/offers_check/report.txt`). **So shop C cannot judge the jokers in question**: C values a joker by one sampled
hand on today's board (owner's note, `notes/design_ideas.md` "Shop C's horizon"), which gives growing jokers little or
no value.

**1c. The skipped jokers, grouped by what they need to pay off.** These groups are hypotheses about fit, not findings:
how much any of these jokers is worth to *this* player, in the states it actually reaches, is **not measured**
(Sol facts r1, finding 2).

| Group | Jokers | What the data says |
|---|---|---|
| (a) Value soon, with a mild condition | Card Sharp (a hand type played twice in a round), Cavendish, Ramen (fades with discards); Photograph (first face card X2), Acrobat (last hand X3), Loyalty Card (every 6th hand X4), Brainstorm (copies a useful leftmost joker) | The first three are bought 92-100%. Photograph 13%, Acrobat 4%, Loyalty Card 11%, Brainstorm 19%: possible misses, each with a condition whose frequency in this player's games is unmeasured |
| (b) Needs a hand type or a board | The Tribe (Flush), The Family (Four of a Kind), The Order (Straight), The Trio, Duo; Baseball Card (X1.5 per other uncommon joker held) | Buy rates line up with the Planet cards it used (F12): Two Pair 41%, Pair 30%, Straight 14%, Flush 1%, Four of a Kind 1%; Duo 94%, Trio 34%, Order 12%, Tribe 2%, Family 2%. Planet use is not the played-hand mix (no CSV records played hands), so this is a weak check. Baseball Card 2/33: whether uncommon jokers were held at those offers is not yet counted |
| (c) Grow from events | Constellation (Planets used), Campfire (cards sold; resets after each Boss), Obelisk (hands other than the most played), Hologram (cards added), Vampire (enhanced cards), Baron (Kings held); Lucky Cat / Glass / Steel Joker never appear (offered only when the deck has that enhancement) | Mixed. Hologram, Vampire and Baron need deck building the agent does not do. **Constellation and Campfire grow from things it already does**: 932 Planets used over 900 games (F12), 1,820 Ante 4-7 joker sales (F6). So "it cannot use them" is not shown for those two; their late value to this player is unmeasured |

Checked: the growing jokers do grow in the engine. jackdaw tag v0.2.3 (commit ec7a49f) has Rust handlers ported from the
game's code for each (`crates/jackdaw-core/src/joker/batch_{b,c,d,e}.rs`: Vampire, Obelisk, Hologram, Constellation,
Campfire; read with `git show v0.2.3:<path>` in the local jackdaw clone). Sol r2 checked the same handlers at that tag (`batch_e.rs:67-100,166-190`, `batch_b.rs:456-480,542-565`,
`batch_c.rs:473-483` for Baseball Card). This verifies handlers and conditions, not runtime parity or value.

**Blueprint**: our wrapper masks joker reordering (SwapJokersLeft/Right are masked as idle actions,
`scripts/balatro_wrappers.py` line 5). Blueprint copies the joker to its right; a bought joker joins at the right end.
A Blueprint bought onto a full board after a sale sits at the right end and copies nothing until another joker is
bought after it. That can explain the skips but the CSVs do not show it does. Joker order also matters for scoring
(+mult before xMult), and the agent cannot change it. A Negative joker adds a slot, so a full board does not always
need a sale.

**1d. Fading jokers are its top late buys** (F6, F9): in Antes 4-7 it bought Ice Cream at 148 of 161 affordable offers
(92%), Popcorn 132/160 (83%), Gros Michel 66/97 (68%). Ice Cream and Popcorn are its two most acquired jokers there.
The owner's view (1 Nov) is that these are bridge jokers, not useful past Ante 2-3. Measured: they are bought at the same
rate as Card Sharp; whether buying them at Ante 5 costs blinds is **not measured**.

## 2. Spending more did not shift the coarse board composition

**2a. Coarse board counts look the same in every arm** (F3; reconstructed board before the Ante 5 Boss, mean per game that reached it):

| | xMult jokers | rare or legendary | uncommon |
|---|---|---|---|
| shop04c A (own shop) | 0.53 | 0.26 | 0.79 |
| shop04c AM (forced to spend) | 0.52 | 0.25 | 0.80 |
| shop04c AR (forced rerolls) | 0.51 | 0.25 | 0.77 |
| shop03 A | 0.51 | 0.24 | 0.76 |
| shop03 + shop C | 0.56 | 0.25 | 0.79 |

Sensitivity (Sol r1, finding 3): with the food-joker inference switched off, the A / AM / AR xMult means are .531 / .514
/ .516 instead of about .52 / .51 / .50 (Baseball Card not yet counted then): the similarity holds either way.

**2b. Paired by deal, AM's board before the Ante 5 Boss differs from A's by -0.07 to +0.04 xMult jokers per game** (F4,
per copy), although AM bought about twice the jokers in Antes 4-7 (4,243 vs 2,200 acquisitions, F6) and sold about as
many (3,946 vs 1,820). Only 19-29% of paired boards held the same jokers (F4; same keys, ignoring order, edition and grown value), so the boards did change; what did not move is
these coarse counts. They ignore editions, a joker's grown value, order and fit. Under AM, the agent sometimes
sold an xMult joker for a flat one (F14, e.g. deal 100060 s1: Card Sharp sold for Banner, Ramen for The Trio; deal 100279
s2: Card Sharp sold for Square Joker).

**2c. Churn without the rule is lower** (F8): in arm A, 5-10% of Ante 4-7 joker sales sell a joker bought in the same
visit (shop04c 6.1 / 6.3 / 9.8%), against 18% of AM's rule-bound sales (`shop05/results/step1_sales_review.txt`). The
round trips are mostly a product of the AM rule, not of the agent's own play.

## 3. A full board turns almost every late buy into a sell decision

At Ante 4-7, 97% of the affordable joker offers the agent saw came at a full board (F5: 9,108 of 9,417 common offers,
697 of 714 rare). At a full board the game shows no BuyCard action for an offered joker until a joker is sold
(`scripts/shop_head.py` docstring); the shop head sees the offer only in its context features. A late "buy" is
therefore two decisions: which joker to sell, then which to buy.

Visits at a full board with an affordable xMult, copy or rare offer (F13, pooled copies):

| | visits | sold and bought a strong offer | sold, bought another joker | sold only | left without selling |
|---|---|---|---|---|---|
| A (own shop) | 1,545 | 18% | 18% | 1% | 64% |
| AM | 1,879 | 24% | 32% | 3% | 41% |
| AR | 2,299 | 14% | 18% | 0% | 68% |

"Strong" here includes the group (b) and (c) jokers of section 1c, so "left without selling" is not a miss count.

## 4. What wins look like

**4a. Wins concentrate on a few deals** (F10): 39 wins over 15 recorded rows (shop03 and shop04c, arms A/AM/AR/C) fall on
14 deals; deal 100236 is won by 7 rows, 100279 and 100230 by 6 each. The deal (the cards and shops the game deals) matters
a great deal.

**4b. Winning boards hold more multipliers** (F7, end boards from `runs.csv`):

| shop04c A | games | xMult jokers | rare+ |
|---|---|---|---|
| wins | 8 | 1.50 | 0.88 |
| games ending in Antes 7-8 | 127 | 0.65 | 0.43 |
| games ending in Antes 5-6 | 543 | 0.50 | 0.21 |

Stuntman (+250 chips, rare) is on 4 of the 8 winning boards; Green Joker on 5; Card Sharp, Duo, Ramen or Cavendish on all 8.
The same pattern holds for shop03 and shop C wins.

**4c. Holding an xMult joker goes with passing later Boss blinds, but not in a steady dose-response** (F2, shop04c A,
before the Boss; an association among the games that got there, confounded by deal luck and hand play, not a cause).
Beaten / reached by xMult+copy jokers held, 0 / 1 / 2 / 3+: Ante 6 Boss 61/151, 53/95, 19/34, 2/7 (40 / 56 / 56 / 29%);
Ante 7 Boss 11/39, 24/37, 3/8, 0/1. At the Ante 5 Boss the gap is small (66% with none vs 72% with one).

**4d. On the same deal, winning and losing rows took different shop paths** (F14). Deal 100279: s1 A won
holding Card Sharp, Stuntman, Abstract, Misprint; s1 AM made many more swaps in Antes 4-6, sold Green Joker and Abstract, and lost
at 16 blinds. Deal 100060: s2 AM won after selling Ramen for Reserved Parking (later Smiley); s2 AR won after selling Flash for
Reserved Parking and keeping Ramen; s2 A sold Green Joker for Seltzer and lost at 17. These are single games whose paths differ in many actions and random draws: illustrations, not evidence of what one
swap is worth.

## 5. Evidence on the other side: hand play and the deal may limit too

- Historical: ft01 (hand play trained with shop C) scored -1.89 +/- 0.46 blinds per game against the lookahead hand
  player with the same shop C (README, entry 36; older engine ca0c061). The hand player had room to improve then; nothing
  since has measured how much is left on the Rust engine.
- Weak: arm A beats the Ante 5 Boss more often than shop03 + shop C (F2, pooled: 383/563 = 68% vs 200/326 = 61%) with
  similar coarse board counts. The populations differ (different survivors, shops and hand-player copies), so this does
  not isolate hand skill.
- F11: of 543 shop04c A games ending at Antes 5-6, 77 saw no affordable xMult, copy or rare offer at all in Antes 4+;
  and the "strong" label includes jokers that may not fit this player.
- shop05's AM result (+0.031 +/- 0.169) is no measured reading; it neither shows that spending is worthless nor rules out
  a worthwhile effect.

## 6. What the files cannot tell us (gaps)

1. **How far short the agent falls at the blind that ends its game.** No CSV records the chips scored against the target,
   the hands and discards used, or the board in order with editions and grown values. This describes the failures; it
   does **not** on its own separate "buying limits" from "hand play limits" from "the deal gave nothing", since each can
   produce a small or a large gap (Sol r1, finding 4). Cheapest source: one recorded arm-A panel row with a per-blind log
   (about 11 min of panel time per row on the Mac with many workers; snapshot overhead unmeasured).
2. **Whether a stronger board would help this hand player.** No experiment has given the agent a better board and watched
   what happens. A test-time rule (no training) or a replay from saved Ante 5 states could measure it.
3. **Mid-game boards are reconstructed, not recorded.** The engine creates and destroys jokers without logging them
   (food jokers dying, Madness, Riff-Raff). After inferring food-joker deaths, the end board matches `runs.csv` exactly in
   77-88% of games (F1), but that checks the end only, not the boards in between. The food inference removes the first
   food joker held, not the one that died, and ignores Negative slots; hand-phase sales (68 in shop04c A) are applied at
   the ante's first shop exit, which can be early. Good for rough counts; F5 and F13's full-board split are the most
   exposed. The next recording should log actual ordered boards rather than refine this inference.
4. **Affordability** uses the money at the start of the visit, not at the moment of the decision.
5. **Shop C cannot judge growing or plan-dependent jokers** (section 1b), so a shadow-C replay of shop04c's offers would
   repeat the shop03 offers check (86-92% agreement) and add little. It stays an option, not a recommended fact.
6. **Hand-type mix** is read from Planet use only (F12), a proxy that mixes preference with what was offered; no CSV
   records played hands.
7. **Not yet counted** (cheap, CSV only, for the plan's build step): Baseball Card offers with the uncommon jokers held;
   F9 split by ante and copy; visits where an affordable immediate multiplier was offered while a fading joker was held;
   Planet use and sales after a Constellation or Campfire offer.

## 7. Summary for the plan

- The agent's late buying matches shop C, its teacher, on what C can judge, and it buys a short list of strong
  immediate jokers (Card Sharp, Cavendish, Duo, Ramen, Stuntman) almost every time it can afford them.
- It rarely buys jokers that grow or need a particular hand or board. Some of those need things it never does (deck
  building, reordering); others (Constellation, Campfire) fit what it already does, and Baseball Card may fit, depending on the uncommon jokers held. Their value to this
  player is unmeasured, so "buying judgement limits the late game" is **still untested**, neither supported nor refuted.
- Concrete candidates: (i) fading jokers (Ice Cream 92%, Popcorn 83%, Gros Michel 68% of affordable late offers bought);
  (ii) 64% of full-board visits with a strong offer end without a sale; (iii) strategy-level limits (no deck plan, no
  reordering); (iv) how much a better board is worth to this hand player at all (gap 2).
- Forcing more spending (AM) bought more commons and churned them; the coarse board counts did not move.
- A first measurement can describe the failures (gap 1); only an intervention (a test-time rule or saved-state
  continuations) can say whether a buying change is worth blinds.
