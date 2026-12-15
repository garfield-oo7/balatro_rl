---
tags: [concept]
---
# Compute window

**Affects:** every run's schedule. Hub: [[notes/map/Concepts|Concepts]].

All training and evaluation run on the owner's MacBook (15 cores, 24 GB). Since 12 Dec they run only between 23:00 and 08:00 SGT, and only after the owner approves that night's launches. Each launch logs the power state, and the supervisor starts copies only on mains power. The Linux dev box was retired on 13 Dec and runs nothing ([[AGENTS|AGENTS.md]], "Compute" and "The Linux dev box is retired").

The owner has made exceptions for the v3 runs. [[notes/map/Ablation A2|Ablation A2]] launched at 17:27 SGT with the owner's approval, and since 14 Dec no stop time is built into a run; the owner pauses a run if needed. [[notes/map/v3-1|v3.1]] was pre-approved to launch as soon as its checks passed, and started at 14:21 SGT ([[notes/map/Owner decisions|Owner decisions]]).

**Speed sets the calendar.** Three copies run side by side. In v3.1's smoke test, three copies gave more total speed than two (about 1,100 against 970 steps per second). The flat v3 network ran at about 735-825 steps per second per copy (A2's median was 736), so 30M steps took about 11 hours. v3.1's entity network ran at 401-443 per copy at its 10-minute gate, and the launch log estimates about 21 hours for 30M steps.

Other heavy jobs on the Mac can stop a run ([[notes/map/Guard and supervisor|Guard and supervisor]]).

Sources: [[AGENTS|AGENTS.md]], [[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]] "Next pass", [[notes/decisions/v3/night1_report|night 1 report]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]] (speed), `notes/decisions/v3/v31/launch_log.tsv` rows B6 and B9, `supervisor_v31.sh` header.
