---
tags: [concept]
---
# Scored menu

**First used by:** run06 ([[notes/map/Before v3 - learned shops|Before v3 - learned shops]]). **Still used by:** every v3 run, as a bias on hand-play scores. Hub: [[notes/map/Concepts|Concepts]].

In the hand-play phase each possible play is one action slot. The menu gives each slot a number: the score that play would make, divided by the chips the blind still needs. The policy adds that number, times a learned weight, straight onto the slot's score. The network then does not have to learn hundreds of separate routes from input to output to use it. Later versions use five menu channels: `menu`, `menu_high`, `menu_hidden` and two discard channels.

run06 added the menu and beat 7.84 blinds per game against 5.15 for the run before it ([[README]], run06 row).

In v3.0, A and A2 the menu numbers also go into the flat network as inputs (5 keys of 2,304 numbers). The [[notes/map/Entity network|Entity network]] of v3.1 drops them from its body and keeps only the bias. In v3.1's [[notes/map/KL and PPO update size|KL analysis]], the hand-play scores start as the menu bias alone, which is why its first training updates were small.

Sources: `scripts/scored_menu.py` docstring, [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] sections 1 and 3, [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]].
