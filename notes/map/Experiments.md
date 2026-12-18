---
tags: [hub]
---
# Experiments

The runs in the order they happened. Each line says how a run connects to the one before it. Back to [[notes/map/Home|Home]].

## Before the reset

1. [[notes/map/Before v3 - learned shops|Before v3 - learned shops]]: the learned-shop agents up to shop13c. They won about 1% of panel games.
2. [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]]: shop13c plus scripted hand play, rerolls and the joker reorder (LHF2RR78AOa4). It won 3.5% of fresh games. It led to the v3 reset, which dropped scripts.

## The v3 reset (from 12 Dec 2026)

3. [[notes/map/v3-0|v3.0]] (13 Dec): the first network that makes every decision. 8.3% wins. It led to Ablation A.
4. [[notes/map/Ablation A|Ablation A]] (v3.0-myopic, 13-14 Dec): v3.0 with a short horizon and the old reward. 11.6% wins. It is v3.0's twin and led to A2.
5. [[notes/map/Ablation A2|Ablation A2]] (v3.0-short, 14-15 Dec): v3.0 with only the short horizon. 13.6% wins. It is v3.0's and A's twin, and v3.1 took its recipe.
6. [[notes/map/v3-1|v3.1]] (from 15 Dec): A2's recipe with an entity network and up to 32 hand cards. Training now. Its twin is A2.

## Planned

7. [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]]: built while v3.1 trains, then run against v3.1.
8. [[notes/map/v3-2 late-ante curriculum|v3.2 late-ante curriculum]]: training games that start at Antes 4-7.
9. [[notes/map/January confirmatory run|January confirmatory run]]: 6 fresh copies of the frozen recipe on untouched games.

The win rates above for runs 3-5 are on the V3_DEV block. The pre-v3 numbers are on other games, so they are not comparable game for game. See [[notes/map/Evaluation blocks|Evaluation blocks]].
