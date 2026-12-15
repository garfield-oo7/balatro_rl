---
tags: [hub]
---
# Where sources disagree

Some notes were written before a correction or a later decision, so two files can give different numbers or rules. This page lists the ones found while building the map and says which is current. Back to [[notes/map/Home|Home]].

1. **Ablation A's distinct blinds: 17.88 or 17.84.** The [[README]] and the [[notes/decisions/v3/ablation_a/readout_draft|A readout]] give 17.58 / 18.10 / 17.97 (mean 17.88). They count Ante 0 blinds replayed after an Ante 1 Hieroglyph, in 73 games. The [[notes/decisions/v3/ablation_a2/readout|A2 readout]] and [[notes/decisions/v3/ablation_a2/council|A2 council]] count Antes 1-8 only: 17.54 / 18.05 / 17.94 (mean 17.84). Current: 17.84. See [[notes/map/Ablation A|Ablation A]].
2. **How large A's gain over v3.0 was.** The [[notes/decisions/v3/ablation_a2/hypothesis|A2 hypothesis]] says about 1.4 standard errors. The A2 readout corrects it to 2.3 paired standard errors. Current: 2.3.
3. **When training may run.** [[AGENTS]] (12 Dec) says training runs on the MacBook between 23:00 and 08:00 SGT only, after a nightly approval. The [[notes/campaign_protocol|campaign protocol]] and the README still describe systemd and two machines. Later owner decisions in [[notes/decisions/v3/decisions|decisions.md]] approved daytime launches run by run (A2 on 14 Dec, v3.1 on 15 Dec) and continuous runs under launchd with no baked stop time. The general rule in AGENTS.md has not been rewritten to match. See [[notes/map/Compute window|Compute window]].
4. **v3.1's hand cap: 12, 16 or 32.** [[notes/decisions/v3/ADVICE|ADVICE.md]] proposed 12. The [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] body says 16 (sentinel 17), and its Amendment 3 says to read 32 for 16 and 33 for 17. The launched run uses `--hand-cap 32` (`notes/decisions/v3/v31/env.sh`). Current: 32. See [[notes/map/Slot head and hand_refs|Slot head and hand_refs]].
5. **Why v3.0 hit a dead end.** An early row in decisions.md assumed the deck was empty. A later row and [[notes/decisions/v3/day1_dead_end|day1_dead_end.md]] found 45-50 cards still in the deck: Immolate destroyed the whole 5-card hand inside a Spectral pack. Current: the Immolate explanation. See [[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]].
6. **The schedule.** ADVICE.md planned v3.1 training for 23-26 Dec. It launched on 15 Dec, about a week early. See [[notes/map/Timeline|Timeline]].
7. **The `v3` observation key: 184 or 185 numbers.** Two early reviews used 184. The [[notes/decisions/v3/build_plan|v3.0 build plan]] has 185, after the hand-length feature was added at index 184. Current: 185.
8. **Curve win rates against V3_DEV win rates.** The learning-curve points use 200 deals and read higher than the 1,000-deal V3_DEV block: A 13.7% against 11.6%, A2 15.7% against 13.6% (the A and A2 readouts). Read V3_DEV for results. See [[notes/map/Evaluation blocks|Evaluation blocks]].
