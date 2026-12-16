# Who wrote which review (revealed 17 Dec 2026, after both arms' councils finished)

The owner asked (17 Dec, about 03:10 SGT) for each arm to get independent evaluations by Opus 5.5 and Gemini 4 Neon,
then a council of a fresh Opus 5.5 and a fresh Gemini 4 Neon that did not know who wrote which report. The slots were
assigned before any agent started and kept outside the repository until now. The slots were swapped between the arms
so that no seat could carry a guess from arm L to arm S.

| Arm | analyst_1 | analyst_2 | council seat_a | council seat_b |
|---|---|---|---|---|
| L (`v3_1L`) | Gemini 4 Neon | Opus 5.5 | Opus 5.5 | Gemini 4 Neon |
| S (`v3_1S`) | Opus 5.5 | Gemini 4 Neon | Gemini 4 Neon | Opus 5.5 |

Each council seat was asked to rank the two reports' recommendations:

| Arm | seat (model) | ranked first |
|---|---|---|
| L | seat_a (Opus) | Report 2 (Opus) |
| L | seat_b (Neon) | Report 1 (Neon) |
| S | seat_a (Neon) | Report 2 (Neon) |
| S | seat_b (Opus) | Report 1 (Opus) |

**Every seat ranked its own model's report first, 4 of 4.** The blinding hid the names but not the reasoning style:
each model favoured the report that argues the way it does. So the rankings carry little weight. What does carry weight
is what was checked against the data: all four reviewers reproduced the gate numbers for both arms, and their
corrections of each other (run-time estimates, the latent-size scales, pack-opening sells, the saturation argument)
were each backed by a command or a file. On the decision itself, the reviewers split for arm L (continue L alone, or
wait for S and run L+S) and agreed for arm S (drop S; run L alone to 15M).

Agents: analysts and council seats ran as T3 delegate tasks (Neon, thought level high) and Workflow agents (Opus 5.5,
effort high), read-only on code and jobs, writing only their own file.
