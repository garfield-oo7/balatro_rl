---
tags: [hub]
---
# Concepts

Plain-language pages for the ideas the experiments use. Back to [[notes/map/Home|Home]].

## What the network sees and does

- [[notes/map/Observation v3|Observation v3]]: what the v3 network can see.
- [[notes/map/Entity network|Entity network]]: one small network reads every card, joker and shop item.
- [[notes/map/Latent growth|Latent growth]]: the shared middle layer's output grew unchecked in v3.1.
- [[notes/map/Shop context|Shop context]]: what the shop head reads, directly or through the trunk.
- [[notes/map/Scored menu|Scored menu]]: a precomputed score for each possible hand.
- [[notes/map/Slot head and hand_refs|Slot head and hand_refs]]: how a play or discard is scored from its own cards.
- [[notes/map/Reference shop rows|Reference shop rows]]: how shop moves are stored and scored (decision D-caps).
- [[notes/map/Joker reorder AO1|Joker reorder AO1]]: the one scripted move.

## How it learns

- [[notes/map/v3 reward|v3 reward]]: the reward the agent trains on.
- [[notes/map/Gamma and GAE lambda|Gamma and GAE lambda]]: how far ahead the agent looks.
- [[notes/map/KL and PPO update size|KL and PPO update size]]: how far one training update moves the network.
- [[notes/map/Replay loophole|Replay loophole]]: how the old reward paid twice for some blinds.
- [[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]]: what happens when a game gets stuck.
- [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]: skipping a blind for a reward tag.

## How results are judged

- [[notes/map/Evaluation blocks|Evaluation blocks]]: the fixed sets of games used to judge runs.
- [[notes/map/Wins vs blinds beaten|Wins vs blinds beaten]]: which number to read.
- [[notes/map/Training seed and game seed|Training seed and game seed]]: the two meanings of "seed".
- [[notes/map/Blue Deck bar|Blue Deck bar]]: when the project moves on.
- [[notes/map/Councils and reviews|Councils and reviews]]: who checks plans and results.

## How runs are kept safe

- [[notes/map/Guard and supervisor|Guard and supervisor]]: the scripts that start, watch and stop a run.
- [[notes/map/Compute window|Compute window]]: when and where training runs.
- [[notes/map/Exact resume|Exact resume]]: how a stopped run continues without repeating games.
- [[notes/map/Automated invariant checks|Automated invariant checks]]: the checks that run before every launch.

## Where the ideas came from

- [[notes/map/Expert strategy report|Expert strategy report]]: what an expert player does, from 468 videos, and which changes the report proposed from it.
