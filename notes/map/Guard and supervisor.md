---
tags: [concept]
---
# The guard and the supervisor (launchd)

**Used by:** [[Ablation A]], [[Ablation A2]], [[v3-1|v3.1]]. Hub: [[Concepts]].

**Why launchd.** On 13 Dec, copies started from an agent's session were killed three times, cause unconfirmed. Since then long jobs run under launchd, the Mac's own job manager, outside any agent session ([[Owner decisions]], row "The three unexplained kills").

**The supervisor** checks every 60 seconds. It launches copies only on mains power and never after a guard stop. A copy that died resumes from its newest checkpoint whose files match the ledger. When all three copies finish, it runs the V3_DEV evaluation and the learning-curve points. It also writes a speed gate 10 minutes after launch.

**The guard** stops all copies when a rule fires. Examples: memory over 8 GB, swap growing across 3 heartbeats, free memory under 15%, or shop-row overflow not 0 ([[Reference shop rows]]). A stop writes a sticky file. Nothing restarts until a person has read the guard log and the owner has approved the resume.

**The A2 lesson.** On 15 Dec at 01:36 SGT the guard stopped A2 because another project's transcription job, about 17 GB, filled the Mac's swap. The swap rule watches the whole Mac. The owner learned of it about 75 minutes later. Since then a guard stop posts a notification and the thread tells the owner at once.

Sources: `notes/decisions/v3/v31/supervisor_v31.sh` and `guard_v31.sh` headers, [[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]].
