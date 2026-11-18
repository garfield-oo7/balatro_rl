# Round 25 facts: which lever next (gathered 19 Nov 2026, Linux, before any plan)

No games were played and the engine was not called. Sources: shop21's committed Stage B records (copied into
`jobs/round24/run/data/shop21_rao_952000/shop_baseline/`, deals 952000-952449, shop13c copies 1-3, arms LH2RAOa4 = the
reference and LH2AOa4), and Round 24's saved shop states and scores (`jobs/round24/run/replay_{952000,c2,c3}/exits/`,
`analysis_*/exits.jsonl`: 8,764 rule-R exits in Antes 4-6, each with the engine's fixed-policy clear rate p of the
observed board for the next blind, 256 draws, bank A). Scripts and outputs in this folder:
`econ_facts.py` -> `econ_facts.out` (E), `exit_facts.py` -> `exit_facts.out` (S, H), `r_facts.py` -> `r_facts.out` (R),
`offer_facts.py` -> `offer_facts.out` (O).
Every number below is in those outputs. Linux Python: `~/.cache/jdvenvs/py-rust023/bin/python` (the home has no
`.venvs/` on this box).

The question: Round 24 left three unranked hypotheses: more options per shop (rerolls, packs, several moves per
exit), the economy that funds them, or the hand player. These facts say where the reference loses and what it leaves
unused.

## 1. Where the reference (LH2RAOa4) loses (E3, 1,350 games, 44 wins)
| Ante of the loss | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | won |
|---|---|---|---|---|---|---|---|---|---|
| Games | 39 | 52 | 56 | 137 | 334 | 355 | 233 | 100 | 44 |

Antes 5-7 hold 68% of the losses. Antes 7-8 (333 losses, 25%) are outside rule R's scope and outside Round 24's
captured exits. Their lost blinds (O3) are mostly near misses: Ante 7 Big 70 lost at a median 0.75 of the target, Ante 7
bosses 0.47-0.92 (Needle 0.52, Wall 0.47 far again); Ante 8: Vessel 30 lost at 0.40, Acorn 10 at 0.33, Heart 20 at 0.64,
Leaf 18 at 0.74.

## 2. The economy is not short of money; the agent does not spend it (E1, E3, S1)
- Money at shop entry climbs every ante (median): $9, 13, 25, 48, 68, 86, 106, 126 (Antes 1-8). Interest stops at $25
  ($5 a round), so money above $25 earns nothing.
- Money left when the game is lost (median): Ante 4 $37, Ante 5 $62, Ante 6 $78, Ante 7 $101. Winners end with $138.
- At the Antes 4-6 exits (the last shop action before the next blind), the spare money above $25 is a median $19 /
  $39 / $57 (Antes 4 / 5 / 6). That buys a median 3 / 5 / 6 rerolls at the escalating price (reroll cost $5-6).
  Before a lost Water / Needle / Wall fight: $41 spare, 5 rerolls; only 13% of those exits could not afford one.
- 14% of Antes 4-6 exits (1,255 of 8,764) hold Bull or Bootstraps, which scale with money: there the spare is not idle
  (O2).
- So "the economy that funds more options" is already there: the money exists and goes unspent. A rule or policy that
  spends it well is the question, not one that earns more. (The control arm LH2AOa4 shows the same numbers.)
- **Not new, and unscored spending has failed before.** shop17 measured the same climb ($48 at Ante 4 to $134 at Ante
  8); shop19's money facts (`../../shop19/facts/money.md`) found vouchers, Celestial packs and Planets affordable from
  the surplus at most late visits. Every unscored spend rule tested on these copies was flat or worse: vouchers (AOV,
  shop19) -0.010 +/- 0.088; Planets for the most-played hand (PAO), the leftmost xMult joker (XAO, FAO, FSAO, shop15)
  and the owner's habits (OHAO, shop14) all within noise of AO; the owner's xMult filter (OSAO, shop16) at or below AO
  (-0.177 +/- 0.125 exploratory in shop17's diagnosis). The agent resold 30% of rule-bought jokers within one blind
  (shop17) and 67% of rule buys over the game (shop17, quoted in the shop20 handoff).

## 3. What the agent does in the shop (E1, E2; per shop visit, R arm)
| Ante | Joker buys | Planet buys | Packs opened | Rerolls | Reroll $ |
|---|---|---|---|---|---|
| 2 | 0.68 | 0.05 | 0.16 | 0.24 | 1.0 |
| 4 | 0.39 | 0.08 | 0.04 | 0.43 | 2.1 |
| 5 | 0.36 | 0.11 | 0.03 | 0.55 | 2.8 |
| 6 | 0.29 | 0.12 | 0.04 | 0.66 | 3.3 |

- Packs: opened at 51% of Ante 1 visits, then almost never (3-4% from Ante 4). Every Antes 4-6 exit still had about 2
  packs on offer ($4-8; Standard, Arcana, Celestial most often, Buffoon 14%, Spectral 5%).
- Vouchers: one redemption in 1,350 games. A voucher ($10) was on offer at every exit and affordable keeping $25 at
  7,147 of 8,764. (shop19 already tested a voucher rule, AOV: -0.010 +/- 0.088, no measured reading; set aside.)
- Tarots: 172 bought in 1,350 games. Consumable slots are free at 98% of exits.
- Joker sales 4,454 against 9,591 joker buys: the agent churns its board.
- The agent does reroll: it had rerolled in the same visit at 81% of exits before a lost blind (79% before a lost
  Water / Needle / Wall, 48% before a beaten one), usually about once (S1). It stops rerolling with money left.

## 4. Board or hand player: a third of late losses are hopeless boards; the middle is not ranked (H1, R2, R3)
p = the engine's fixed-policy clear rate of the board as it left the shop (greedy public play, Round 24's estimator).
- **Antes 4-6, all 826 losses:** p < 0.05 for 293 (35%), 0.05-0.5 for 274 (33%), 0.5-0.95 for 197 (24%), p >= 0.95
  for 62 (8%).
  So 35% of losses are boards the fixed policy almost never clears, 8% boards it almost always clears, and the middle
  57% (471) is not split between board and hand player by these facts. Other boss losses were a median 0.72 of the
  target (Round 24 F1), closer than the resource bosses.
- **Water / Needle / Wall losses (160):** 61% had p < 0.05, 77% p < 0.25; only 4% had p >= 0.75. Every beaten one had
  p >= 0.05, 80% p >= 0.75. Round 24 showed one joker trade at that exit rarely moves p by 0.10 (6.3%).
- **The hand player is about as good as the fixed greedy policy, a little better on Big:** expected losses sum(1 - p)
  against real LH losses: Small 50 vs 25, Big 237 vs 189, resource bosses 163 vs 160 (Water 63 vs 69, Needle 48 vs 42,
  Wall 51 vs 49), other bosses 430 vs 452 (their previews see face-down cards, which flatters the fixed policy).
  The estimator is the same greedy policy on every board, so these say LH is not losing many blinds the board should
  win; they do not bound what a much stronger hand player would gain. shop20's facts put a peeking LH (a diagnostic
  that sees the real draws, not a ceiling) +0.17 to +0.24 blinds over LH2AO.

## 5. How much more would more offers give? (O1, rough)
For each joker still on offer at an Antes 4-6 exit with a feasible move keeping $25, the best move that buys it was
scored by Round 24 on its 32-draw selection bank. Share of offers whose clear rate beats the observed board by 0.10 or
more, by the observed board's p:

| Observed board p | Exits | Offers | Gain >= 0.10 | Share | Naive share over 10 offers, 1-(1-s)^10 |
|---|---|---|---|---|---|
| < 0.05 | 307 | 346 | 38 | 0.11 | 0.69 |
| 0.05-0.25 | 206 | 226 | 40 | 0.18 | 0.86 |
| 0.25-0.5 | 256 | 265 | 57 | 0.22 | 0.91 |
| 0.5-0.75 | 349 | 383 | 64 | 0.17 | 0.84 |
| 0.75-0.95 | 752 | 795 | 65 | 0.08 | 0.57 |
| >= 0.95 | 6,894 | 7,407 | 49 | 0.007 | 0.06 |

Read with care. The 32-draw bank is noisy (Round 24 confirmed on 256 draws only a part of what the selection bank
showed: 6.3% of resource fights against these single-offer shares); taking the best of many offers inflates the gain
further; offers after a reroll are not independent draws of these; a +0.10 gain on a board at p < 0.05 mostly still
loses. This says only that per-offer gains are not rare on contested boards and that about 1.1 jokers per exit are
on offer, while spare money buys about 5 rerolls (2 jokers each). Only an offline reroll pass can size it properly.

## 6. Rule R's exits (R1)
Of the 8,764 Antes 4-6 exits: no passing pair 6,632, no joker on offer 1,354 (the shop was empty or already bought out),
swap 455, free slot (R does not act) 323. R sees only the two joker slots left at exit; it never rerolls or opens a pack.

## 7. What the facts do not show
- Whether spending the spare money (rerolls, packs, several moves) raises the clear rate: no reroll or pack was
  simulated. Round 24's estimator could score it offline on the saved states (a reroll draws from the game's own shop
  RNG, which a real player also sees), at about 30 s per exit and move set on one Linux core (Mac 2.6-3x faster).
- Whether board or hand player decides the middle 57% of losses (p 0.05-0.95).
- How far back the hopeless boards were already hopeless: p is scored only for the next blind at each exit, so a board
  at the ante's first shop is not scored against its boss.
- Antes 7-8 (25% of losses): no captured exits; only their blind records (O3).
- One sample of 1,350 games on spent deals, three fixed copies; no confidence intervals here.

## Reading for the lever choice (for the advisor and the owner; not a decision)
Confirmed gains so far on these copies: the lookahead hand player (LH2AO - AO +0.307, shop20 facts; LH from Ante 4
+0.160 HELPS, shop20) and the score-checked one-joker replacement R (+0.340 HELPS, shop21). Two of the three are hand
player gains; every unscored shop spend was flat.
1. **Economy:** money is not the bottleneck; it piles up unspent ($39-57 spare at Antes 5-6). Earning more is not the
   next lever.
2. **More options per shop:** the spare buys about 5 rerolls per Antes 5-6 exit, and per-offer gains of 0.10 are not
   rare on contested boards (rough, section 5). Unscored spending failed before, so a candidate must be score-checked
   like R (a clear-rate or one-hand check on every offer seen across rerolls) and must survive the agent's resales.
   Round 24's single move at the last shop was too small; rerolls multiply offers, earlier antes give time to compound.
3. **Hand player:** LH matches or beats the greedy estimator overall; it already gave two confirmed gains, and shop20's
   peeking diagnostic (+0.17 to +0.24, not a ceiling) says room is left. These facts do not split the middle 57% of
   losses between board and hand player.
