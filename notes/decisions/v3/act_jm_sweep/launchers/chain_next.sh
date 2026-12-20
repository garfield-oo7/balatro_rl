#!/bin/bash
# Successor of the first chain process (owner amendment, 21 Dec 2026 03:04 SGT: no wall-clock cutoff).
# The first chain.sh (PID 83236) holds the old 12:45 / 13:25 SGT cutoffs in memory. This waits for it to exit,
# then runs the amended chain.sh, which skips every batch with a status/ marker and runs what is left (unstarted
# batches, missing milestone evals) with no cutoff. Launched by launchd (balatro.v3actjm.chain2) under caffeinate -i.
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_act_jm_sweep
OLD=83236
while ps -p "$OLD" -o command= 2>/dev/null | grep -q "v3_act_jm_sweep/chain.sh"; do sleep 30; done
echo "$(date -u +%FT%TZ) chain_next: first chain (PID $OLD) gone; STATE was: $(cat $J/STATE); starting amended chain.sh" | tee -a "$J/chain.log"
exec /bin/bash "$J/chain.sh"
