---
tags: [concept]
---
# Scored menu

**First used by:** run06 ([[notes/map/Before v3 - learned shops|Before v3 - learned shops]]). **Still used by:** every v3 run, as a bias on hand-play scores. Hub: [[notes/map/Concepts|Concepts]].

In the hand-play phase each possible play is one action slot. The menu gives each slot a number: the score that play would make, divided by the chips the blind still needs. The policy adds that number, times a learned weight, straight onto the slot's score. The network then does not have to learn hundreds of separate routes from input to output to use it. Later versions use five menu channels. run07 made the menu honest, so it shows only what a player can know. It gives a low and a high bound on the score (`menu`, `menu_high`) and flags plays that include a face-down card (`menu_hidden`). run10 added two discard channels.

run06 added the menu and averaged 7.84 blinds beaten per game, against 5.15 for the run before it ([[README]], run06 row).

In v3.0, A and A2 the menu numbers also go into the actor's flat network as inputs (5 keys of 2,304 numbers). The critic, which judges positions, no longer reads them from v3.0 on. The [[notes/map/Entity network|Entity network]] of v3.1 drops them from its body and keeps only the bias. In v3.1's [[notes/map/KL and PPO update size|KL analysis]], the hand-play scores start as the menu bias alone, which is why its first training updates were small. The menu weights then grew from 0.5 to about 0.81 by 1M steps, but the menu sets only about 0.08 of the 1.0 to 1.5 spread between slot scores. The learned head does most of the work.

Sources: `scripts/scored_menu.py` and `scripts/honest_view.py` docstrings, [[notes/decisions/v3/build_plan|v3.0 build plan]] (critic inputs), [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] sections 1 and 3, [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]].
