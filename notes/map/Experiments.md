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
6. [[notes/map/v3-1|v3.1]] (15-16 Dec): A2's recipe with an entity network and up to 32 hand cards. 2.7% wins, against its A2 twin's 13.6%. The pre-registered rule says to keep A2's network and diagnose.
7. [[notes/map/v3-1 deep dive|v3.1 deep dive]] (16 Dec): four read-only investigations and two council reviews of why v3.1 lost. No bug, two design suspects.
8. [[notes/map/v3-1 tests L and S|v3.1 tests L and S]] (from 16 Dec, paused): one run per suspect, one change each, stopped at 5M steps. Arm L started at 17:14:53 SGT on 16 Dec and the owner paused it at 17:57 SGT at about 0.97M steps; as of 19:00 SGT on 16 Dec its three copies are still paused and wait on the owner's word to resume.

## Current state

A2 is the base. Nothing has beaten it. The two 5M arms decide whether the entity network gets another night.

## Planned

9. [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]]: moved onto A2 on 16 Dec, in its own thread.
10. [[notes/map/v3-2 late-ante curriculum|v3.2 late-ante curriculum]]: training games that start at Antes 4-7.
11. [[notes/map/January confirmatory run|January confirmatory run]]: 6 fresh copies of the frozen recipe on untouched games.

The win rates above for runs 3-6 are on the V3_DEV block. The pre-v3 numbers are on other games, so they are not comparable game for game. See [[notes/map/Evaluation blocks|Evaluation blocks]].
