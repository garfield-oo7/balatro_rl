#!/bin/bash
# Smart-branching gated chain for v3_jm_silu_ent_floor (Sharpened Option A).
# Owner approved immediate launch (22 Dec 22:37 SGT), subject to AC Power check before each batch.
# Batch 0 (jm_silu_200m_ent020_005) runs first.
# gate_200m.py routes cleanly (verified against both exit code AND freshly written gate_200m.json):
#   exit 0 + verdict=PASS_300M       -> Batch 1 (jm_silu_300m_ent020_005)
#   exit 2 + verdict=FALLBACK_ENT010 -> Batch 2 (jm_silu_200m_ent020_010)
#   anything else                    -> STOP cleanly
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_floor
LOGTSV=$J/launch_log.tsv
cd "$J" || exit 1
mkdir -p status
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
batt() { pmset -g batt | tr '\t\n' '  ' | tr -s ' '; }
MODULE=$(shasum -a 256 run/native/python/balatro_native/_native.abi3.so | cut -c1-8)
row() {
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(batt)" "$(git -C run rev-parse --short HEAD)" \
    "$MODULE (_native.abi3.so from wheel 7feed160, jackdaw 8eb474ef)" "$2" "$3" >> "$LOGTSV"
}
PY="run/.venvs/py-j130-fast/bin/python"

all_finals_present() {
  local run_prefix=$1 seeds=$2
  for K in $seeds; do
    [ -f "run/runs/jackdaw_1.3.0/${run_prefix}_s$K/final.zip" ] || return 1
  done
  return 0
}

run_one_batch() {
  local idx=$1 B=$2
  local ROW ARM SEEDS STEPS EXTRA RUN first_s last_s eval_valid b t0 rc mins erc why
  ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
  [ -n "$ROW" ] || { log "ERROR unknown batch $B"; return 1; }
  ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
  RUN="v3_entfl_$ARM"
  first_s=${SEEDS%% *}; last_s=${SEEDS##* }
  eval_valid="run/eval/${RUN}_s${first_s}-${last_s}_${B}_dev.VALID"

  if [ -f "status/$B" ]; then
    local st
    st=$(cat "status/$B")
    if echo "$st" | grep -q "eval_rc=0" && [ -f "$eval_valid" ]; then
      log "SKIP $B (validated status: $st)"
      return 0
    fi
    log "PREVIOUS STATUS FOR $B WAS NOT VALIDATED ($st); stopping safely rather than treating as success"
    return 1
  fi

  b=$(batt)
  echo "$b" | grep -q "AC Power" || {
    state "ABORT not on AC before $B: $b"
    row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"
    return 99
  }

  # If training already completed cleanly (all final.zip exist and no guard.STOPPED),
  # resume directly at evaluation without re-running train_batch.sh or truncating logs.
  if all_finals_present "$RUN" "$SEEDS" && [ ! -f "run/logs/$B/guard.STOPPED" ]; then
    log "RESUME_EVAL $B: all final.zip present with no guard stop; skipping training to preserve logs"
    rc=0; mins=0
  else
    state "TRAIN $idx $B"
    row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
    t0=$(date +%s)
    bash train_batch.sh "$B" < /dev/null; rc=$?
    mins=$(( ($(date +%s) - t0) / 60 ))
  fi

  if [ "$rc" -eq 0 ]; then
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
    [ "$erc" -eq 0 ] && [ -f "$eval_valid" ] && return 0 || return 2
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
    return 1
  fi
}

state START

B0="jm_silu_200m_ent020_005"
run_one_batch 0 "$B0"; rc0=$?
if [ "$rc0" -eq 99 ]; then exit 1; fi

if [ "$rc0" -eq 0 ]; then
  if [ ! -f "status/gate_verdict" ]; then
    mkdir -p "run/logs/$B0"
    rm -f "$J/gate_200m.json"
    PYTHONPATH="$J/run/native/python" $PY "$J/gate_200m.py" "$J" "$J/gate_200m.json" > "run/logs/$B0/gate_200m.txt" 2>&1; grc=$?
    json_verdict=""
    if [ -f "$J/gate_200m.json" ]; then
      json_verdict=$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict",""))' "$J/gate_200m.json" 2>/dev/null || echo "")
    fi
    row "G0 gate $B0" "gate_200m.py" "gate rc=$grc json_verdict=${json_verdict:-MISSING}: $(tail -1 "run/logs/$B0/gate_200m.txt")"
    if [ "$grc" -eq 0 ] && [ "$json_verdict" = "PASS_300M" ]; then
      echo "PASS_300M" > "status/gate_verdict"
    elif [ "$grc" -eq 2 ] && [ "$json_verdict" = "FALLBACK_ENT010" ]; then
      echo "FALLBACK_ENT010" > "status/gate_verdict"
    else
      echo "STOP" > "status/gate_verdict"
    fi
  fi
  VERDICT=$(cat "status/gate_verdict")
  log "GATE VERDICT: $VERDICT"
  if [ "$VERDICT" = "PASS_300M" ]; then
    run_one_batch 1 "jm_silu_300m_ent020_005"; rc1=$?
    [ "$rc1" -eq 99 ] && exit 1
  elif [ "$VERDICT" = "FALLBACK_ENT010" ]; then
    run_one_batch 2 "jm_silu_200m_ent020_010"; rc2=$?
    [ "$rc2" -eq 99 ] && exit 1
  else
    row "G0 chain stopped cleanly" "-" "gate verdict=$VERDICT; no Batch 1 or Batch 2 launched"
  fi
else
  log "Batch 0 did not complete cleanly (rc=$rc0); stopping chain before gate"
fi

state DONE
