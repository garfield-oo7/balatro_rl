#!/bin/bash
# v3-act-jm-sweep chain (owner-approved Option B, 20-21 Dec 2026, through 13:30 SGT). Launched by launchd
# (balatro.v3actjm.chain) under caffeinate -i. For each batch in batches.tsv, in order:
#   gate: on AC power (else ABORT the chain); no wall-clock cutoff (owner amendment, 21 Dec 2026 03:04 SGT:
#   "not stop until all 9 finish"); train_batch.sh (3 x 100M) -> eval_batch.sh if all three finals exist.
# A failed batch (guard stop: nonfinite / stall / memory; crash) is logged and the chain moves to the next batch.
# After the last batch: 30M and 60M milestone evals while SGT is before 13:25. Marker files in status/ let a
# relaunch skip finished batches. One row per event in the worktree's launch_log.tsv.
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_act_jm_sweep
LOGTSV=/Users/garfield007/.t3/worktrees/balatro_rl/v3-act-jm-sweep-846d638c9e11b187/notes/decisions/v3/act_jm_sweep/launch_log.tsv
cd "$J" || exit 1
mkdir -p status
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
batt() { pmset -g batt | tr '\t\n' '  ' | tr -s ' '; }
row() {  # step command result
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(batt)" "$(git -C run rev-parse --short HEAD)" \
    "8226a973 (_native.abi3.so from wheel 7feed160, jackdaw 8eb474ef)" "$2" "$3" >> "$LOGTSV"
}
sgt_min() { local h m; h=$(TZ=Asia/Singapore date +%H); m=$(TZ=Asia/Singapore date +%M); echo $((10#$h * 60 + 10#$m)); }
# minutes since 23:00 SGT on 20 Dec (wraps past midnight), so 12:45 SGT = 825
since23() { local x; x=$(sgt_min); [ "$x" -ge 1380 ] && echo $((x - 1380)) || echo $((x + 60)); }
LAST_JM_START=825   # 12:45 SGT: no JM batch starts later (owner amendment 3: JM runs "till the deadline", 13:30 SGT)
state START
# owner amendment 3: once the No-AO batches are done, the held JM batches run; release their hold markers here
# (this chain.sh runs only after the first chain process has exited, via chain_next.sh)
for f in status/jm_*; do
  [ -f "$f" ] && grep -q "held by owner" "$f" || continue
  b=$(basename "$f"); rm -f "$f"; log "RELEASED hold on $b (owner amendment 3)"
  row "R release $b" "rm status/$b" "hold released: owner amendment 3 (JM batches after the No-AO ones, until 13:30 SGT)"
done
while IFS=$'\t' read -r idx B EXTRA; do
  [ -z "$B" ] && continue
  if [ -f "status/$B" ]; then log "SKIP $B (status: $(cat status/$B))"; continue; fi
  b=$(batt)
  echo "$b" | grep -q "AC Power" || { state "ABORT not on AC before $B: $b"; row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"; exit 1; }
  if [ "${B#jm_}" != "$B" ] && [ "$(since23)" -ge "$LAST_JM_START" ]; then
    echo "not started: SGT $(TZ=Asia/Singapore date +%H:%M) past the 12:45 JM start cutoff" > "status/$B"
    state "CUTOFF $B not started (past 12:45 SGT)"
    row "C$idx batch $idx $B not started" "-" "SGT $(TZ=Asia/Singapore date +%H:%M) >= 12:45: JM start cutoff (owner amendment 3)"
    continue
  fi
  state "TRAIN $idx $B"
  row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; 3 x 100M s1-s3; JM: --stop-at 13:20 SGT)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
  t0=$(date +%s)
  bash train_batch.sh "$B" < /dev/null; rc=$?
  mins=$(( ($(date +%s) - t0) / 60 ))
  if [ "$rc" -eq 0 ]; then
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    res=$(grep "EVAL_DONE v3_actjm_${B} full" run/logs/supervisor.log | tail -1 | cut -d' ' -f4-)
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $idx $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min, exits 0 0 0; eval rc=$erc ($res); summary in run/logs/$B/eval_v3_actjm_${B}_full_summary.txt"
  elif [ "$rc" -eq 3 ]; then
    echo "stopped-at ${mins}m" > "status/$B"
    row "S$idx batch $idx $B exited without final.zip" "train_batch.sh $B" "no final.zip after ${mins} min (--stop-at 13:20 SGT); steps: $(for K in 1 2 3; do grep total_timesteps run/logs/$B/v3_actjm_${B}_s$K.log 2>/dev/null | tail -1 | tr -s ' ' | cut -d'|' -f3; done | tr '\n' ' '); not evaluated at 100M"
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; a copy exited non-zero")
    ex=$(grep "EXITS v3_actjm_${B}:" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-)
    tails=""
    for K in 1 2 3; do tails="$tails | s$K: $(grep -E 'total_timesteps|Error|Traceback|nan' "run/logs/$B/v3_actjm_${B}_s$K.log" 2>/dev/null | tail -2 | tr -s ' ' | tr '\t\n' '  ')"; done
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $idx $B FAILED (chain advances)" "train_batch.sh $B" "after ${mins} min: $why; exits $ex;$tails"
  fi
done < batches.tsv
# milestone evals (30M, 60M) for every batch with all six milestone checkpoints, while time remains
for B in $(cut -f2 batches.tsv); do
  for M in 30M 60M; do
    n=$(ls run/runs/jackdaw_1.3.0/v3_actjm_${B}_s?/ckpt/ppo_$( [ $M = 30M ] && echo 30007296 || echo 60006400 )_steps.zip 2>/dev/null | wc -l | tr -d ' ')
    [ "$n" -eq 3 ] || continue
    [ -d "run/eval/v3_actjm_${B}_${M}_dev" ] && continue
    pmset -g batt | grep -q "AC Power" || { state "ABORT milestones: not on AC"; exit 1; }
    state "MILESTONE $B $M"
    bash eval_batch.sh "$B" "$M" < /dev/null; erc=$?
    row "M $B $M V3_DEV eval" "eval_batch.sh $B $M" "rc=$erc"
  done
done
state DONE
