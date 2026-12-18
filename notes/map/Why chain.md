---
tags: [hub]
---
# Why chain: how each experiment led to the next

This page follows the reasons from one experiment to the next, from the old approach to the January run. Hub: [[notes/map/Home|Home]]. See also [[notes/map/Experiments|Experiments]] and [[notes/map/Timeline|Timeline]].

## 1. Why reset to v3

Before December, the project trained a small network on top of the [[notes/map/Before v3 - learned shops|shop13c line]]. Gemini Neon's system audit found that the network itself had stopped improving around 10-11 Nov. Without scripts, shop13c won 0.78% of panel games (0.89% with the joker reorder), and the newest trained copies in shop26c won about 1.9% to 2.2% of fresh games. The best result, 3.50% of fresh games, came from hand-written scripts stacked on the frozen network. Those scripts made 48.2% of the game's active decisions and cost 73-115 seconds of compute per game.

The audit also found what held the network back. It could not see the coming boss or the skip tags. Arcana and Spectral packs were cut off after 32 choices. Two moves, buying and using a card in one step and rerolling the boss, had been removed. The critic, the part of the network that predicts how well a game will go, could not see the shop. The reward charged 0.02 for every move, so each extra shop move cost the agent something.

On 12 Dec the owner stopped adding scripts and accepted Neon's reset plan as written. New networks learn every decision themselves. The [[notes/map/Joker reorder AO1|joker reorder]] is the one scripted move kept ([[notes/map/Owner decisions|Owner decisions]]).

## 2. Why build v3.0 before the entity network

The plan split the reset in two, so that training could start before all the code was written. [[notes/map/v3-0|v3.0]] came first. It kept a plain network with two layers of 128 units and added the new [[notes/map/Observation v3|observation]], the [[notes/map/Reference shop rows|reference shop rows]], a critic that sees the shop, the [[notes/map/v3 reward|v3 reward]] and a long horizon, gamma 0.998 and GAE lambda 0.98 ([[notes/map/Gamma and GAE lambda|Gamma and GAE lambda]]). The shop rows came from decision D-caps, after a probe on 12 Dec found that the planned limits of 192 rows and 640 actions overflowed.

v3.0 won 249 of 3,000 V3_DEV games (8.3%) with no scripted move except the joker reorder. The 3.50% benchmark was measured on other deals, so the two numbers do not compare game for game ([[notes/map/Evaluation blocks|Evaluation blocks]]).

One training copy hit a dead end, a state with no legal move. The diagnosis found a softlock that players also report in the real game. Two fixes followed. One fixed a crash at the limit of 30 moves per shop visit, and a new rule counts such a game as a loss ([[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]]).

## 3. Why run Ablation A right after v3.0

v3.0 changed many things at once. Did its result come from what the network can see and do, or from the long horizon and the new reward? [[notes/map/Ablation A|Ablation A]] set gamma back to 0.99, GAE lambda back to 0.95 and the reward back to the old one.

A won 347 of 3,000 games (11.6%), 3.3 points above v3.0, and each of its 3 copies beat its v3.0 twin. It also learned faster, with its learning curve ahead of v3.0's from 10M steps on.

The cause stayed open. The old reward differs from the v3 reward in four ways (no pay for a skipped blind, pay again for a replayed blind, a step cost and a smaller win bonus), so A changed five things at once, counting the horizon. The old reward also paid twice for blinds replayed after a Hieroglyph voucher, and A bought Hieroglyph in about 30% of games ([[notes/map/Replay loophole|Replay loophole]]). It never skipped a blind.

During A's launch, unexplained kills stopped its training copies twice and an evaluation once. The cause was never confirmed. Since then long jobs run under launchd ([[notes/map/Guard and supervisor|Guard and supervisor]]).

## 4. Why run Ablation A2 before v3.1

The council advised against training v3.1 on the old reward, because it would lose the softlock-as-loss rule, pay for Hieroglyph replays and undo the owner's reward decision. All three members recommended [[notes/map/Ablation A2|Ablation A2]] instead. A2 kept v3.0 as it was, with the v3 reward and the two fixes, and changed only gamma to 0.99 and GAE lambda to 0.95.

A2 won 408 of 3,000 games (13.6%), 5.3 points above v3.0, and each copy beat its v3.0 twin. It bought Hieroglyph in no game. The shorter horizon alone carried A's gain under the clean reward.

A2 skipped 4.84 blinds per game, most often for Polychrome, Holographic and Foil tags. The owner noted that Balatro University says skip tags are rarely worth it, the channel the [[notes/map/Expert strategy report|Expert strategy report]] studied. On 15 Dec the owner asked a thread to watch how often the agent skips, with no reward change ([[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]).

## 5. Why v3.1 now, and what comes after

With the horizon settled, [[notes/map/v3-1|v3.1]] tests the second half of the reset. The flat network's move-choosing part read 11,520 menu numbers, and its hand-play part switched off for hands above 8 cards. v3.1 replaces it with the [[notes/map/Entity network|Entity network]] and allows hands of up to 32 cards ([[notes/map/Slot head and hand_refs|Slot head and hand_refs]]).

While v3.1 trains:
- Its first updates moved the network several times less than A2's. The cause was the network's design, not a fault. From 1M steps on, v3.1 beat more blinds per training game than A2 ([[notes/map/KL and PPO update size|KL and PPO update size]]).
- [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]] is being built, by the owner's decision of 15 Dec, and will be tested against v3.1. On an 8-card hand a Tarot that targets cards fills up to 92 shop rows against 1 for a Tarot with no target, and the change removes that imbalance.

After that comes the [[notes/map/v3-2 late-ante curriculum|v3.2 late-ante curriculum]], which starts 40% of training games at Antes 4-7 to work on the Ante 5-8 drop-off. Last is the [[notes/map/January confirmatory run|January confirmatory run]]: 6 fresh copies, judged on the untouched V3_CONF_2 deals and the 300-seed panel.

Sources: [[notes/decisions/v3/system_audit|system audit]], [[notes/decisions/v3/ADVICE|ADVICE.md]], [[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/build_plan|v3.0 build plan]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]], [[notes/decisions/v3/ablation_a2/hypothesis|A2 hypothesis]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/decisions/v3/v31/build_plan|v3.1 build plan]], [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]].
