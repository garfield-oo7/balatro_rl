# Design ideas (from play experience → agent design)

Running notes on how domain knowledge gets into the agent. Rule of thumb from the survey:
knowledge goes in as **baselines, teachers, features, or search**, never as reward terms.

## Hand play: "dig for the 300-point straight/flush" (Red Deck, Ante 1)
- Red Deck: 4 hands, 4 discards. Small Blind target 300.
- Level-1 straights that clear in one hand (30 chips × 4 mult + card chips):
  K-Q-J-10-9 = 316 · A-K-Q-J-10 = 324 · Q-J-10-9-8 = 308 · 9-8-7-6-5 = 260 (fails).
  Flush (35 × 4 + card chips) needs ≈ 40 card chips, i.e. face-heavy.
- Do NOT hand-write this. It is a lookahead: for each discard subset, P(reach a hand with
  score ≥ target within remaining hands/discards) over the known remaining deck.
  - Exact: Wisker-style inclusion–exclusion + score threshold.
  - Monte Carlo: shuffle undrawn deck N times, greedy play-out with the engine's scorer
    (balatro-1v1 expectimax: 96% ante-1 clears vs 32% greedy script).
- The oracle is the Level-1 reference and teacher; PPO's job is to approximate it without
  rollouts. Keep named test seeds where the oracle digs for a straight.

## Economy
- Money pays off 2–3 antes later (rerolls → synergy). Score oracles cannot see it.
- Floor rules for the scripted shop (Level 2): keep ≥ $25 for $5 interest; budget rerolls;
  sell economy jokers once a 4-joker core exists; value an economy joker by projected $ to
  end of ante.
- Learned: the PPO critic must carry "money at ante k is worth X". Needs money, interest
  cap, reroll cost, shop contents as features; progress-based reward only (money in the
  reward → hoarding, Maharaj).

## Joker synergy (150 jokers)
- Three mechanisms, no hand-labelled pair list:
  1. Measured: value(joker) = oracle(board with) − oracle(board without) (BalatRobot).
  2. Derived from rules: tag each joker in jackdaw `engine/jokers.py` as producing /
     consuming / triggering on {enhancement, edition, seal, face card, suit, rank, hand type,
     discard, money, retrigger}; producer → consumer pairs are synergy candidates.
     Example: Midas Mask (produces Gold enhancement on played face cards) → Vampire
     (consumes enhancements, +0.1 ×mult each).
  3. Learned: joker embeddings from co-occurrence in winning runs (makemake/5k-balatro-games,
     balatro-zero's 189 LLM wins, our rollouts). Generalises to "can't roll the exact pair".
- +mult vs ×mult: +mult (Joker, Popcorn, Jolly) usually better early; ×mult (Cavendish,
  Baron, Blackboard) once there is mult to multiply. Priority should be ante-dependent;
  worth an explicit experiment.
- Negative jokers / Antimatter / Crystal Ball / Painted Deck change slot counts: engine and
  masks handle it; the SB3 wrapper truncates obs (see phase0_log.md).

## Shop C's horizon: one hand now (owner, 1 Nov 2026; measured in the shop logs)
Shop C values a joker by one sampled hand on today's board. Counts over 20,100 shop C panel games (both jackdaw
versions, `data/jackdaw_*/shop_baseline/*+shopC/events.csv`, checked by GPT-6.1-Sol and by hand):
- **Jokers that fade are overrated.** Popcorn (+20 mult, −4 per round) and Ice Cream (+100 chips, −5 per hand) are
  C's two most-bought jokers (3,561 and 3,432 buys). Strong early, worth nothing later; they should be bridge jokers
  that are sold once long-term ones arrive.
- **Jokers that grow are underrated, not ignored.** C credits only the first step, which happens inside the test
  hand: Spare Trousers is valued as +2 mult, Square Joker as +4 chips (bought 235 and 337 times). After ten Two
  Pairs, Trousers gives +20 mult. Jokers that grow on events no test hand has (Hologram: cards added; Flash Card:
  rerolls) get no value at all (0 and 1 buys).
- **Deck-gated jokers never appear.** Lucky Cat, Glass Joker, Steel Joker and Stone Joker enter the shop pool only
  when the deck already holds that enhancement (jackdaw `centers.json` `enhancement_gate`, `pools.py:445`, as in the
  real game). Red Deck starts with none and C never buys Tarots, Spectrals or Standard packs, so: 0 Lucky Cat and
  0 Glass Joker in every game.
- **Owner's plan: spend money on building the deck.** Choose a deck plan and play towards it, e.g. a Steel deck
  (The Chariot makes Steel cards; each Steel card held in hand gives X1.5 mult; Steel Joker grows with the number
  in the deck), removing the cards that don't fit. Combine it with smarter swapping (sell bridge jokers) and plan
  for the X-mult jokers the plan unlocks: by Ante 8, +chips and +mult alone do not reach the blind targets, so
  winning needs multipliers. Hologram (X0.25 mult per card added to the deck) fits a plan that adds cards (owner
  confirmed).
- **Owner, 1 Nov (second message): teach the model to modify the deck.** Card modifications are worth money on their
  own, without their jokers:
  - Lucky card: 1 in 5 for +20 mult, 1 in 15 for $20. Steel card: X1.5 mult while held in hand. Stone card: +50
    chips, always scores (Stone Joker adds chips per Stone card on top).
  - The Hanged Man destroys up to 2 cards: a thinner deck draws its good cards more often. Example: a Blue Seal card
    (held at round end, it gives the Planet of the last hand played) shows up more often in a trimmed deck.
  - Valuation idea: the same before/after test C uses for jokers, run on the deck (score sampled hands from the deck
    with and without the change). To check before relying on it: whether C's scorer counts held-in-hand effects
    (Steel, Blue Seal) and end-of-round effects, and whether the agent's observation shows enhancements and seals.
- **Owner: the economy.** With C's valuation the run may not earn enough to pay for good jokers plus Tarots for deck
  building. Measured so far: a money reserve cost about 1 blind (arm D minus C, entry 24) and stage 2's economy term
  cost more (entry 25), but both were measured when there was nothing worth saving for except jokers. Once deck
  building has value, the trade-off can change; measure money at each shop (`visits.csv` dollars_at_shops) when
  testing it.
- **Owner: value growing jokers, discount fading ones.** Popcorn and Ice Cream are not useful past Ante 2-3; growing
  jokers should be valued over the rest of the run.
- How it can enter the agent (never as a reward term): a valuation over the rest of the run, not one hand (stage 2
  tried the rest of the ante, entry 25; its economy term, not the horizon, caused its loss); Tarot / Standard-pack
  valuation by the same before/after score of the deck; a deck-plan feature or teacher. After shop01, which clones C
  and so inherits all of these blind spots.

## Where each idea lands in the roadmap
- Phase 1: oracle hand player (reference + teacher); heuristic + random baselines; test seeds.
- Phase 2: scripted shop = economy floor rules + with/without joker valuation.
- Phase 3: synergy graph from jokers.py + learned joker embeddings as features; economy via
  the value function; BC from the scripted bot, then PPO.

## Spectral cards (owner, 10 Nov 2026, round 5 Q8)
- **The Soul: always take it** when an opened pack shows it.
- **Black Hole is not always taken.** The owner's example: with a run built on Four of a Kind and mostly Kings
  dealt, take Black Hole (it levels every poker hand); otherwise Immolate can be better, because it thins the deck
  (destroys 5 random hand cards) and gives money. The example is one case, not the rule: the choice depends on the run.
  The owner's rule of thumb, as stated: "we don't always take Black hole except when in a celestial pack or when there
  is immoluate or soul in the spectral pack" (confirmed in round 5: Black Hole always taken from a Celestial pack; in a Spectral pack the agent decides). Other
  good Spectral cards named by the owner: Trance (Blue Seal) and Medium (Purple Seal). Choices left open stay the agent's
  learned decision, never a reward term.
- **Ghost Deck for more Spectral exposure**: Spectral cards can appear in the base shop with the Ghost Deck, and it
  starts with a Hex. A training-only exposure source; the project's target stays Red Deck, White Stake.


## Owner's late-game buys (round 7 Q5, 11 Nov 2026)
Asked: in Antes 4-7, holding a Pair/Two Pair board of flat jokers, which of the jokers the agent skips would you buy?
- **Constellation: yes.**
- **Campfire: yes, with a condition.** It needs an economy that can pay for buying and selling cards to grow it (a joker
  when a slot is free, or consumables). It resets after each Boss, so buy and sell more aggressively early in each ante.
- **Baseball Card: yes**, as a source of xMult (X1.5 per other uncommon joker held).
- **Sell Ice Cream and Popcorn to make room for these: yes.**
- **Blueprint: yes**, "one of the most powerful cards in the game, if not the most powerful". To use it the agent must
  be able to move jokers; our wrapper masks joker swaps (since the run01 stall fix). Owner: unmask in the next pass.
Facts behind the question: `notes/decisions/shop06_facts.md` section 1 (agent buys Constellation 0/45, Campfire 0/29,
Baseball Card 2/33 of affordable Ante 4-7 offers; Ice Cream 92%, Popcorn 83%). Use: candidate test-time rules, teacher
labels or features for a later pass, never reward terms.

- **Gros Michel (owner, 11 Nov): a decent buy when no xMult joker is held**: when it dies (1 in 6 per round) it
  unlocks Cavendish (X3 mult) in the shop pool (`centers.json` `yes_pool_flag: gros_michel_extinct`). The agent buys
  Cavendish 20 of 20 times when offered late (shop06 facts F9). **Discourage Popcorn and Ice Cream** late (owner).

## In-blind copy switching (owner, round 8 Q3, 11 Nov 2026)
With Blueprint or Brainstorm, the owner moves jokers during a blind: while discarding, the copy joker copies a
money-on-discard joker (e.g. Mail-In Rebate); before the scoring hand it is moved to copy the scoring joker. This
needs joker swaps during `selecting_hand`, which the wrapper masks (shop-only reordering would not cover it). A
candidate for a later pass after shop reordering; never a reward term. Recorded here because round 8 Q3 said so and it
was missing (shop08 facts section 6).

## Obelisk: build a lead, then play everything except the most-played hand (owner, 14 Nov 2026, about 18:53 SGT; recorded 69138e8e 18:54 SGT)
"After first picking it up, if you have not just been playing just one hand the entire game, then play your most played
hand for a bit, and then when you have a buffer of around 10 hands over the second most played hand then you stop and
start playing all other hands, except the most played hand to get the max value out of Obelisk; this depends a little on
when it was picked up and the distribution of the hand types played so far."
Engine (Sol shop15 plan r1 table): Obelisk resets to x1 when the played hand type has no other visible type with at least
its played count, else gains. Measured on the recorded shop13c panel games (awk over hands.csv / blinds.csv, shop15
thread, descriptive): with Obelisk held the agent plays its most-played hand on 27% of hands (39% at the same antes
without it), so it reacts somewhat; but the lead of its top hand over the second is <= 2 on 69-88% of Obelisk hands and
>= 10 on 0-4%: it never builds the owner's buffer. Obelisk averaged about x1.5-1.65 on recorded boards. Exposure: 2-4
games per copy hold Obelisk under AO, 13-16 under OH+AO, far below a 30-game gate, so a test-time Obelisk hand rule
cannot be read on the 300-deal panel alone. Candidate uses: a hand-play feature (lead of the top hand type, Obelisk
held), a teacher rule in a scenario set of Obelisk games, or an Obelisk "not fitting" filter in the buy rule. Never a
reward term.
Follow-up (owner, 14 Nov 2026, about 18:57 SGT; recorded 2c225b6b): the lead can be smaller, depending on the ante Obelisk is picked up in:
"even 6-7 works in the late ante" (fewer hands left to play, so a smaller buffer lasts). Rule taken for any Obelisk
rule or feature: the buffer scales with the hands left in the run (about 10 early, 6-7 late), not a fixed 10. Measured
(same data, descriptive): lead >= 6 on 4% of Obelisk hands in Antes 1-5 and 5% in Ante 6+ under AO (6% / 13% under
OH+AO): even the late-ante buffer is rarely there.
Owner instruction (14 Nov 2026, about 18:59 SGT; recorded c27995bf): "see how it progresses in the next few rounds and if we have to fix the
behaviour for this later on". Rule taken: every pass from shop15 on reports a descriptive Obelisk line in its readout
(games holding Obelisk per copy; hands with Obelisk held; share that are the most-played hand vs the same antes without
it; share with lead >= 6 and >= 10 by Antes 1-5 / 6+; Obelisk xMult on boards). Not fixed now; if after a few passes the
agent still never builds the lead, a fix (input, teacher scenarios or a buy filter) goes to a questions round.

## Joker order per hand, not only at shop exit (owner, 16 Dec 2026)

Owner, citing the expert transcripts (Balatro University / Dr. Spector, `notes/decisions/v3/REPORT.md`): experts
rearrange jokers during a blind, to keep the best joker order for each hand or discard they play. "That is not
something that I guess we should do now. But this is something to keep in mind." Today AO reorders jokers only at
shop exit, and the agent's joker swaps stay masked (D6; shop08r saw 33-41% immediate undos). Revisit once hand
rearranging (two-step Tarot thread, `notes/decisions/v3/two_step_tarot/`) shows how ordered choices behave in training.
