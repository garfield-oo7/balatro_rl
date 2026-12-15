---
tags: [concept]
---
# The guard and the supervisor (launchd)

**Used by:** [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]]. Hub: [[notes/map/Concepts|Concepts]].

**Why launchd.** On 13 Dec, while jobs ran from an agent's session, unexplained kills stopped the three training copies twice, at 15:25 and 16:12 SGT, and a learning-curve evaluation once, at 15:58. The cause was never confirmed. Since then long jobs run under launchd, the Mac's own job manager, outside any agent session ([[notes/map/Owner decisions|Owner decisions]], row "The three unexplained kills"). The job must be marked as interactive. Under launchd's default background class, Ablation A's copies slowed to 444-583 steps per second, against about 700 once switched.

**The supervisor** checks every 60 seconds. It launches copies only on mains power and never after a guard stop. A copy that died resumes from its newest checkpoint whose files match the ledger. It never restarts a copy whose log ends in a Python error, and it launches each copy at most 4 times. When all three copies finish, it runs the V3_DEV evaluation and the learning-curve points. It also writes a speed gate 10 minutes after launch.

**The guard** stops all copies when a rule fires. Examples: memory over 8 GB, swap growing across 3 heartbeats, free memory under 15%, or shop-row overflow not 0 ([[notes/map/Reference shop rows|Reference shop rows]]). A stop writes a sticky file. Nothing restarts until a person has read the guard log and moved the stop file aside, and the owner approves the resume.

**The A2 lesson.** On 15 Dec at 01:36 SGT the guard stopped A2 because another project's transcription job, about 17 GB, filled the Mac's swap. The swap rule watches the whole Mac. The owner learned of it about 75 minutes later. Since then a guard stop posts a notification and the thread tells the owner at once.

Sources: `notes/decisions/v3/v31/supervisor_v31.sh` and `guard_v31.sh` headers, `notes/decisions/v3/night2_launch_log.tsv` row A8, [[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]].
