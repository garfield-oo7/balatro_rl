---
tags: [concept]
---
# Automated invariant checks

**Used before the launches of:** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]]. See also [[notes/map/Councils and reviews|Councils and reviews]] and [[notes/minimum_tests|minimum_tests.md]]. Hub: [[notes/map/Concepts|Concepts]].

An invariant is a rule that must always hold, such as "the network never sees a face-down card". These checks are short automatic tests of such rules. They run before a launch, so a silent bug does not waste a night of Mac time.

**Where they came from.** On 14 Nov the owner judged the testing too heavy. The same smokes and regressions were rerun after every small fix. Since then the project keeps one short standing list of checks, [[notes/minimum_tests|minimum_tests.md]], and runs one smoke of the real job per pass ([[AGENTS|AGENTS.md]], "Tests"). The reset plan, accepted on 12 Dec, replaced the GPT-6.2-Sol review rounds with five automated checks, planned to take about 2 minutes, plus one review round that reports blockers only ([[notes/decisions/v3/ADVICE|ADVICE.md]], section 8).

## The five checks for v3.0 (N1 to N5)

1. **N1, public information only.** On 20 or more live game states, the test shuffles everything a player cannot see, such as the draw order and face-down cards. The network's input and its list of legal moves must not change at all. This guards against hidden-information leaks like the ones found in observation v1 ([[notes/map/Observation v3|Observation v3]]).
2. **N2, the two code routes agree.** The game runs through both the Rust and the Python code side by side. Every input, legal-move list, reward and end-of-game flag must match.
3. **N3, every move is available.** Over many deals, no shop row is cut off, the two restored moves (buy-and-use, boss reroll) work, and each choice of Tarot target has its own row ([[notes/map/Reference shop rows|Reference shop rows]]).
4. **N4, settings and resume.** The trainer's settings match the run's record. A run stopped after one update and resumed must reach the same network, the same deals and no repeated deal as a run that never stopped ([[notes/map/Exact resume|Exact resume]]).
5. **N5, the standing guards.** The joker-reorder rule checks ([[notes/map/Joker reorder AO1|Joker reorder AO1]]), the check that per-game data files are stored compressed, and the rest of the minimum list.

## Checks added for v3.1

The [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] added checks for the larger hand and the new network:
- H1 to H5 test hands above 8 cards. Every legal play or discard must map to the right cards, the 8-card case must stay exactly as before, and the public-information test must also hold for cards past position 8. In review, Astra checked 24,496 play and discard rows across hand sizes 1 to 34 ([[notes/decisions/v3/v31/council|v3.1 council]]).
- P1 and P2 test the [[notes/map/Entity network|Entity network]]. Empty padding slots must not change its output, the menu numbers must not reach its main layers, and for 8 or fewer cards its hand scoring must match the old one.
- S1 is a 5-minute speed and memory test on the Mac, with 2 and then 3 copies side by side. Each copy must run at least 200 steps per second and stay under 4 GB of memory.
- E1 runs a tiny v3.1 checkpoint through the evaluation script on 4 deals.

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 8, [[notes/decisions/v3/build_plan|v3.0 build plan]] section 3, [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] checks table, [[notes/decisions/v3/v31/council|v3.1 council]], [[notes/decisions/v3/decisions|decisions.md]] row "Reviews", [[AGENTS|AGENTS.md]].
