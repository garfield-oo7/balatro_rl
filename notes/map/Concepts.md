---
tags: [hub]
---
# Concepts

Plain-language pages for the ideas the experiments use. Back to [[Home]].

## What the network sees and does

- [[Observation v3]]: what the v3 network can see.
- [[Entity network]]: one small network reads every card, joker and shop item.
- [[Scored menu]]: a precomputed score for each possible hand.
- [[Slot head and hand_refs]]: how a play or discard is scored from its own cards.
- [[Reference shop rows]]: how shop moves are stored and scored (decision D-caps).
- [[Joker reorder AO1]]: the one scripted move.

## How it learns

- [[v3 reward]]: the reward the agent trains on.
- [[Gamma and GAE lambda]]: how far ahead the agent looks.
- [[KL and PPO update size]]: how far one training update moves the network.
- [[Replay loophole]]: how the old reward paid twice for some blinds.
- [[Dead ends and softlock-as-loss]]: what happens when a game gets stuck.
- [[Blind skipping and skip tags]]: skipping a blind for a reward tag.

## How results are judged

- [[Evaluation blocks]]: the fixed sets of games used to judge runs.
- [[Wins vs blinds beaten]]: which number to read.
- [[Training seed and game seed]]: the two meanings of "seed".
- [[Blue Deck bar]]: when the project moves on.
- [[Councils and reviews]]: who checks plans and results.

## How runs are kept safe

- [[Guard and supervisor]]: the scripts that start, watch and stop a run.
- [[Compute window]]: when and where training runs.
