---
tags: [hub]
---
# Home: the balatro_rl map

This map links the project's experiments, ideas and owner decisions so Obsidian's graph shows how they connect. Each page has a short plain-language summary and links to the files it came from. The map was written on 15 Dec 2026 from the files in this repository and last updated on 16 Dec. It does not change any existing note.

## The goal

The aim is an agent that wins Balatro on Red Deck, White Stake. A win means beating the Ante 8 Boss Blind, which is 24 blinds. The headline number is the win rate. When the agent wins at least 50% of the 300-seed panel in two evaluations in a row, the project moves to Blue Deck. See [[notes/map/Blue Deck bar|Blue Deck bar]] and [[AGENTS|AGENTS.md]].

## Where things stand (16 Dec 2026)

- The project reset its approach on 12 Dec. New networks learn every decision from scratch. The only scripted move is the joker reorder. See [[notes/map/Owner decisions|Owner decisions]] and [[notes/map/Joker reorder AO1|Joker reorder AO1]].
- Four v3 runs have finished. Each was evaluated on the same 1,000 development deals, 3,000 games per run with 3 copies ([[notes/map/Evaluation blocks|Evaluation blocks]]). [[notes/map/v3-0|v3.0]] won 8.3%. [[notes/map/Ablation A|Ablation A]] won 11.6%. [[notes/map/Ablation A2|Ablation A2]] won 13.6%. [[notes/map/v3-1|v3.1]] won 2.7%. Source: `data/v3/v3_dev_eval.csv`, [[notes/decisions/v3/ablation_a2/readout|the A2 readout]] and [[notes/decisions/v3/v31/readout|the v3.1 readout]].
- **A2 is the base.** v3.1's entity network lost to its A2 twin on every copy, so the pre-registered rule keeps A2 and diagnoses v3.1. Four investigations found no bug and two design suspects ([[notes/map/v3-1 deep dive|v3.1 deep dive]]).
- Paused: [[notes/map/v3-1 tests L and S|v3.1 tests L and S]], one 5M run per suspect. Arm L started at 17:14:53 SGT on 16 Dec and the owner paused it at 17:57 SGT at about 0.97M steps; as of 19:00 SGT on 16 Dec its three copies are still paused and wait on the owner's word to resume. Arm S follows it.
- [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]] moved onto A2 on 16 Dec, in its own thread. Then come [[notes/map/v3-2 late-ante curriculum|v3.2]] and the [[notes/map/January confirmatory run|January confirmatory run]].

## Hubs

- [[notes/map/Experiments|Experiments]]: every run in order, with what each one led to.
- [[notes/map/Concepts|Concepts]]: the ideas the experiments use, in plain language.
- [[notes/map/Owner decisions|Owner decisions]]: the owner's decisions since the v3 reset.
- [[notes/map/Source documents|Source documents]]: the primer, README, plans and published pages.
- [[notes/map/Why chain|Why chain]]: why each experiment led to the next one.
- [[notes/map/Timeline|Timeline]]: the project from October 2026 to the January run, by date.
- [[notes/map/Where sources disagree|Where sources disagree]]: numbers and rules that differ between notes, and which one is current.

## How to read the graph

Open the graph with Cmd+G or the graph icon in the left ribbon. Map pages are coloured by kind. Experiments, concepts and hubs each have their own colour, and the project's own notes have another. The graph hides notes with no links. To see every note, open the graph's settings (the gear at its top right) and turn on "Orphans". From this page, open the local graph from the command palette (Cmd+P, then "Open local graph").
