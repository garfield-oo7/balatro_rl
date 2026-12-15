---
tags: [experiment, planned]
aliases: [v3.2]
---
# v3.2: late-ante curriculum (planned)

**Status:** planned in Neon's reset plan for Week 5 (4-10 Jan 2027) as "Ablation C". No build files exist yet. The decisions file notes that the plan's calendar runs later than written, because no v3 code existed by 12 Dec. **Before:** [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]] and [[notes/map/v3-1|v3.1]]. **Led to:** [[notes/map/January confirmatory run|January confirmatory run]]. Hub: [[notes/map/Experiments|Experiments]].

**The idea.** Every v3 run loses most games at Antes 5-7. [[notes/map/Ablation A2|Ablation A2]] beat the Ante 4 Boss in 88.6% of games but the Ante 7 Boss in only 33.7% ([[notes/decisions/v3/ablation_a2/readout|A2 readout]]). A curriculum starts some training games late, so the agent practises the hard antes more. The plan starts 40% of training games at Antes 4-7, from a bank of states the agent's own policy reached on separate training deals. Three copies with late starts are compared with three matched copies that play full runs, each for 20M more steps. In Week 6 (11-17 Jan) an automated failure audit finds the biggest remaining weakness, one more v3.2 pass attacks it, and the best recipe is then frozen for January.

**The earlier attempt.** shop13l tried late starts on the old learned shop. Against its twin shop13c it gave no measured reading on blinds (+0.084 ± 0.333), though it won 21 panel games against 8 ([[README]], shop13 row; [[notes/map/Before v3 - learned shops|Before v3 - learned shops]]).

**The risk.** Neon's video report warns that late starts may teach the agent to rely on boards already built and hurt the Ante 1-3 economy. The plan checks for that.

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 3 (Ablation C) and Weeks 5-6, [[notes/decisions/v3/REPORT|REPORT.md]] section 6, [[notes/decisions/v3/decisions|decisions.md]] date note.
