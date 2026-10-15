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

## Where each idea lands in the roadmap
- Phase 1: oracle hand player (reference + teacher); heuristic + random baselines; test seeds.
- Phase 2: scripted shop = economy floor rules + with/without joker valuation.
- Phase 3: synergy graph from jokers.py + learned joker embeddings as features; economy via
  the value function; BC from the scripted bot, then PPO.
