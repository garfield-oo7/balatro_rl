---
tags: [experiment]
---
# Before v3: learned shops and shop13c

**Next:** [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]]. Hub: [[notes/map/Experiments|Experiments]].

The project first taught a network to play hands only (level L1), then whole antes with a scripted shop (L2), then the full run with the agent's own shop (L3). The levels are defined in the glossary of [[AGENTS|AGENTS.md]]. Early runs were judged on blinds beaten on the 300-seed panel, because wins were too rare to count. For example, run06 added the [[notes/map/Scored menu|Scored menu]] and beat 7.84 blinds per game against 5.15 for the run before it ([[README]], results table).

**shop13c** is the learned-shop agent the later work built on. It is the shop12c copies trained 1M more steps on observation v2 (the version that shows only what a player can see). With the [[notes/map/Joker reorder AO1|joker reorder]] it won 8 of 900 panel games, 2 / 1 / 5 per copy, and 7 of 900 without it ([[README]], shop13 row). Gemini Neon's reset plan lists it as an anchor at 0.89% panel wins ([[notes/decisions/v3/ADVICE|ADVICE.md]], section 3).

From shop14 on, most rounds kept the shop13c networks fixed and tested scripted rules on top of them: the owner's shop habits, joker buy filters, a lookahead hand player and rerolls. That line ends in the [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]].

Neon's system audit found that the network itself had stopped improving around 10-11 Nov (shop03 and shop04c). The few later rounds that trained the shop13c copies further, such as shop26 Stage C, still won only about 2% of fresh games ([[notes/decisions/v3/system_audit|system audit]]).

**What it led to.** On 12 Dec the owner stopped adding scripts and kept shop13c only as a benchmark ([[notes/map/Owner decisions|Owner decisions]], row "Direction").

Sources: [[README]] (results table, rows shop13 to Round 32), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 3, [[notes/decisions/v3/system_audit|system audit]], [[AGENTS|AGENTS.md]] Goals.
