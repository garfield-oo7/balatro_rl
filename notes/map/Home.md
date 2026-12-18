---
tags: [hub]
---
# Home: the balatro_rl map

This map links the project's experiments, ideas and owner decisions so Obsidian's graph shows how they connect. Each page has a short plain-language summary and links to the files it came from. The map was written on 15 Dec 2026 from the files in this repository. It does not change any existing note.

## The goal

The aim is an agent that wins Balatro on Red Deck, White Stake. A win means beating the Ante 8 Boss Blind, which is 24 blinds. The headline number is the win rate. When the agent wins at least 50% of the 300-seed panel in two evaluations in a row, the project moves to Blue Deck. See [[notes/map/Blue Deck bar|Blue Deck bar]] and [[AGENTS|AGENTS.md]].

## Where things stand (15 Dec 2026)

- The project reset its approach on 12 Dec. New networks learn every decision from scratch. The only scripted move is the joker reorder. See [[notes/map/Owner decisions|Owner decisions]] and [[notes/map/Joker reorder AO1|Joker reorder AO1]].
- Three v3 runs have finished. Each was evaluated on the same 1,000 development deals, 3,000 games per run with 3 copies ([[notes/map/Evaluation blocks|Evaluation blocks]]). [[notes/map/v3-0|v3.0]] won 8.3%. [[notes/map/Ablation A|Ablation A]] won 11.6%. [[notes/map/Ablation A2|Ablation A2]] won 13.6%. Source: `data/v3/v3_dev_eval.csv` and [[notes/decisions/v3/ablation_a2/readout|the A2 readout]].
- [[notes/map/v3-1|v3.1]] is training now. It launched at 14:21 SGT on 15 Dec, and the launch log estimates the slowest copy reaches 30M steps at about 11:15 SGT on 16 Dec. It has no evaluation result yet.
- Planned next: [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]], then [[notes/map/v3-2 late-ante curriculum|v3.2]], then the [[notes/map/January confirmatory run|January confirmatory run]].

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
