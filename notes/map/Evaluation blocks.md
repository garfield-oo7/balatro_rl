---
tags: [concept]
---
# Evaluation blocks (V3_DEV, V3_CONF, the panel)

**Used by:** every experiment. Hub: [[notes/map/Concepts|Concepts]].

A run is judged by playing a fixed list of games (deals) that it never trained on. Every agent plays the same list, so results are paired game by game. Evaluation is greedy, so the agent always takes its most likely move.

- **V3_DEV** (deals 1,100,000-1,100,999): the shared development block for the exploratory v3 runs. Each copy plays all 1,000, so a 3-copy recipe gives 3,000 games. Its first 200 deals give fast learning-curve points every 5M steps. Those points are only a guide. At 30M they read higher than the full block for A (13.7% against 11.6%) and A2 (15.7% against 13.6%), so decisions use all 1,000 deals.
- **V3_CONF_1** (1,200,000-1,200,999): an untouched holdout for an optional early check.
- **V3_CONF_2** (1,300,000-1,300,999): kept untouched for the [[notes/map/January confirmatory run|January confirmatory run]].
- **The 300-seed panel** (100,000-100,299): the project's long-standing panel. In v3 it is played only by confirmed champions, so the [[notes/map/Blue Deck bar|Blue Deck bar]] stays comparable.

**The two tracks.** Exploratory runs use 3 copies on V3_DEV and write a one-page hypothesis before launch. A change is kept at +2 to 3 points of win rate with at least 2 of 3 copies better and none collapsed. The confirmatory run uses 6 copies on V3_CONF_2 and the panel, with a frozen pre-registration. To pass, its win rate must beat 3.50%, the [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]], with the lower end of the 95% interval and every one of the 6 copies above that line.

**Not comparable.** The pre-v3 numbers ([[notes/map/Before v3 - learned shops|Before v3 - learned shops]], [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]]) come from other deals and other blocks. Read them as context, not game-for-game comparisons.

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 7, [[notes/decisions/v3/ablation_a2/readout|A2 readout]] (curve table), [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2.9, [[AGENTS|AGENTS.md]] glossary.
