---
tags: [concept]
---
# Exact resume

**Built in:** [[notes/map/v3-0|v3.0]]. **Used by:** v3.0, [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]]. See also [[notes/map/Guard and supervisor|Guard and supervisor]] and [[notes/map/Automated invariant checks|Automated invariant checks]]. Hub: [[notes/map/Concepts|Concepts]].

**Why it was built.** A 30M-step run takes about 10-11 hours for the v3.0 network and about 21 hours for v3.1's, longer than one 9-hour night on the Mac ([[notes/map/Compute window|Compute window]]). So a run must stop and later continue. Before v3, every restart replayed the same training deals from the start, and the trainer quietly ignored some settings on a restart ([[notes/decisions/v3/system_audit|system audit]]). The reset plan made an exact resume a requirement ([[notes/decisions/v3/ADVICE|ADVICE.md]]).

**How it works.** The trainer saves a checkpoint only between training updates, never in the middle of one. It is a pair of files. The first holds the network with its optimizer state and step count. The second holds everything else the run needs. That includes the running averages used to scale inputs and rewards, the random-number states, and for each parallel game its deal, its game count and the moves made so far. On a resume each game replays its unfinished deal move by move, checks that the game state matches, and carries on. No deal is played twice, and the learning-rate and exploration schedules continue where they stopped. The trainer refuses to resume if a fixed setting, such as gamma, the batch size, the reward or the network, differs from the run's record ([[notes/decisions/v3/build_plan|v3.0 build plan]]).

**A save cut by a kill.** A2's first council found that a kill during a save could leave a half-written checkpoint. Since then the supervisor resumes from the newest checkpoint whose two files both match the checksums in the run's ledger ([[notes/decisions/v3/ablation_a2/council|A2 council]]).

**Where it has been used.** v3.0 resumed twice, after the memory stop at 12.8M steps and after the morning stop at 25.2M. Ablation A resumed three times on its first afternoon, twice after kills and once after a move to a faster launchd setting. A2 resumed after the guard stop at about 19M steps, with under 50,000 steps repeated per copy and the learning rate on its planned line ([[notes/decisions/v3/night1_report|night 1 report]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]]).

**Limits.** A resume restores the saved state exactly. A long continuation is still not bit-for-bit repeatable on the Mac. Two replays of the same copy matched for about 2,200 games, about 0.25M steps, then drifted apart. This affects diagnostics only, not results. The training logs also keep the rows of any stretch thrown away by a resume, so analysis scripts must drop the duplicates ([[notes/decisions/v3/day1_dead_end|day1_dead_end.md]], [[notes/decisions/v3/night1_report|night 1 report]]).

Sources: [[notes/decisions/v3/build_plan|v3.0 build plan]] ("Exact nightly resume" and check N4), [[notes/decisions/v3/ablation_a2/council|A2 council]], [[notes/decisions/v3/night1_report|night 1 report]], [[notes/decisions/v3/day1_dead_end|day1_dead_end.md]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], `notes/decisions/v3/night2_launch_log.tsv`.
