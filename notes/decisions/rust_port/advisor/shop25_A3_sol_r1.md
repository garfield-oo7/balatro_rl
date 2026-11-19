# shop25 A3 r1 council review (Sol)

Reviewed commit `f7d976ca8`, amendment SHA-256 `4c073277b80c70e81bcc6063b56714730f9bcc8a4d2b1b197b0ada8c5037d8fe`.

**Q1. No as written.** The current manifest tiles 964000–965249 exactly. Keeping each row’s start and length and using the same panel command preserves coverage. The proposed dispatch criteria use availability, power and completion, and the existing Mac dispatcher still gates launches on AC or a valid battery permission. The handoff and wake conditions below need revision.

**Q2. The manifest rule can select one counted output without using game results. It cannot authorize the handoff.** The Mac may already have started or finished before the Linux claim is recorded. Excluding that Mac attempt would violate A3 item 2 and the adopted A2 rule that a started chunk stays on its machine.

## Blocking items

- **Make the claim exclusive before reassigning.** A3 items 3.1–3.4 commit the Linux claim before proving the chunk is unstarted and securing it against Mac dispatch. An SSH failure says nothing about the Mac’s progress. Even with SSH, an atomic queue replacement and read-back leave a race because the dispatcher can read the row before replacement and launch it afterward. Use a dispatcher-acknowledged hold or a claim synchronized with row selection and launch. Verify the chunk has never started under that guard and keep it unavailable to the Mac through the committed handoff. During an outage, Linux can claim only rows already fenced this way. Keep any started or paused chunk on its original machine. [dispatcher.sh](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB_scripts/dispatcher.sh:96)
- **Revalidate eligibility at every Linux claim.** A BATTERY or MAC UNREACHABLE event can be stale by launch time. At the battery deadline and before another claim, use current reachability, power and permission for the same battery episode. Log the owner’s refusal or timer expiry. Make recovery durable across watcher restarts. `watch3.sh` emits MAC BACK only when `mac_away` exists and that same watcher process has already seen three failures. The ordinary unreachable wake exits that process, so recovery can go unreported. [watch3.sh](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB_scripts/watch3.sh:9) · [MacBook power rule](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/AGENTS.md:70)

## Should-fixes

- Record each superseded attempt with its own `excluded` row and unique output path. Build the explicit results list from the reconciled `done` or `counted` rows, with the A1 sizing and confirmation reference. The checker accepted a synthetic B25 selection and rejected both a duplicate input and a missing selected input. [shop25_check.py](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/shop25_check.py:338)
- Wake on termination of the actual per-chunk Linux unit as well as DONE or FAILED. If the unit has exited without a marker, preserve the attempt and use item 5’s whole-chunk retry on Linux after confirming the unit is gone. The existing watcher’s unit check refers to B26’s runner. [runner.sh](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB_scripts/runner.sh:19) · [watch3.sh](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/stageB_scripts/watch3.sh:41)

VERDICT: DISAGREE
