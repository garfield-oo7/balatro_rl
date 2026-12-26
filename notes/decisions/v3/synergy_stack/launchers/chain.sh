#!/bin/bash
# Single-batch gated chain for v3_synergy_stack (3-way Pure-RL Synergy Stack).
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2
LOGTSV=$J/launch_log.tsv
cd "$J" || exit 1
mkdir -p status
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
batt() { pmset -g batt | tr '\t\n' '  ' | tr -s ' '; }
export PYTHONPATH="$J/run/native/python"
PY="run/.venvs/py-j130-fast/bin/python"

# Pre-flight: verify isolated 3-way native extension loads from $J/run/native/python and supports all 3 flags.
"$PY" - "$J/run/native/python" <<'PYEOF' || { state "ABORT invalid isolated balatro_native extension"; exit 2; }
import pathlib, sys
import balatro_native as bn
import balatro_native._native as nat
expected = pathlib.Path(sys.argv[1]).resolve() / "balatro_native"
actual = pathlib.Path(nat.__file__).resolve().parent
assert actual == expected, f"Loaded _native from {actual}, expected isolated {expected}"
e = nat.NativeVecEnv(["PREFLIGHTx0"], obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
                    shop_actions=True, max_steps=100, reward_mode="v3", shop_visit_cap=30,
                    joker_moves=True, tarot_steps=True, hand_moves=True, threads=1)
assert e.joker_moves(0) and e.tarot_steps(0) and e.hand_moves(0)
PYEOF

MODULE=$($PY -c 'import hashlib, pathlib, balatro_native._native as n; print(hashlib.sha256(pathlib.Path(n.__file__).read_bytes()).hexdigest()[:8])' 2>/dev/null || echo "unknown")
JD_SHA=$($PY -c 'import balatro_native as bn; print(bn.JACKDAW_SHA[:8])' 2>/dev/null || echo "unknown")
row() {
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(batt)" "$(git -C run rev-parse --short HEAD)" \
    "$MODULE (_native.abi3.so, jackdaw $JD_SHA)" "$2" "$3" >> "$LOGTSV"
}

is_ext_morning() {
  local d hm
  d=$(TZ=Asia/Singapore date +%Y-%m-%d)
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  [ "$d" = "2026-12-27" ] && [ "$hm" -lt 1200 ]
}

in_train_window() {
  [ "${ALLOW_DAYTIME_OVERRIDE:-0}" = "1" ] && return 0
  local hm
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  if is_ext_morning; then
    [ "$hm" -lt 1115 ]
  else
    [ "$hm" -ge 2300 ] || [ "$hm" -lt 745 ]
  fi
}

in_eval_window() {
  [ "${ALLOW_DAYTIME_OVERRIDE:-0}" = "1" ] && return 0
  local hm
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  if is_ext_morning; then
    [ "$hm" -lt 1128 ]
  else
    [ "$hm" -ge 2300 ] || [ "$hm" -lt 758 ]
  fi
}

all_finals_present() {
  local run_prefix=$1 seeds=$2
  for K in $seeds; do [ -f "run/runs/jackdaw_1.3.0/${run_prefix}_s$K/final.zip" ] || return 1; done
  return 0
}

run_one_batch() {
  local idx=$1 B=$2
  local ROW ARM SEEDS STEPS EXTRA RUN first_s last_s eval_valid eval_100m_valid eval_150m_valid b t0 rc mins erc why
  ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
  [ -n "$ROW" ] || { log "ERROR unknown batch $B"; return 1; }
  ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
  RUN="v3_${ARM}"
  first_s=${SEEDS%% *}; last_s=${SEEDS##* }
  eval_valid="run/eval/${RUN}_s${first_s}-${last_s}_${B}_dev.VALID"
  eval_100m_valid="run/eval/${RUN}_s${first_s}-${last_s}_${B}_100m_dev.VALID"
  eval_150m_valid="run/eval/${RUN}_s${first_s}-${last_s}_${B}_150m_dev.VALID"

  if [ -f "status/$B" ]; then
    local st; st=$(cat "status/$B")
    if echo "$st" | grep -q "eval_rc=0" && [ -f "$eval_valid" ] && [ -f "$eval_100m_valid" ] && [ -f "$eval_150m_valid" ]; then
      log "SKIP $B (validated status incl. 100m & 150m milestones: $st)"; return 0
    fi
    log "PREVIOUS STATUS FOR $B WAS NOT VALIDATED ($st); stopping safely"; return 1
  fi

  b=$(batt)
  echo "$b" | grep -q "AC Power" || {
    state "ABORT not on AC before $B: $b"
    row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"
    return 99
  }

  if [ -f "run/logs/$B/guard.STOPPED" ]; then
    why=$(cat "run/logs/$B/guard.STOPPED")
    log "REFUSING AUTO-RESUME $B: guard.STOPPED present ($why); requires explicit recovery amendment"
    state "STOPPED_BY_GUARD $idx $B: $why"
    return 1
  fi

  if all_finals_present "$RUN" "$SEEDS"; then
    log "RESUME_EVAL $B: all final.zip present with no guard stop; skipping training to preserve logs"
    rc=0; mins=0
  else
    in_train_window || {
      state "ABORT outside train window before $B (SGT $(TZ=Asia/Singapore date +%H:%M))"
      row "ABORT before batch $idx $B" "-" "outside approved compute window"
      return 98
    }
    local tmode="full"
    [ -d "run/runs/jackdaw_1.3.0/${RUN}_s${first_s}" ] && tmode="resume"
    state "TRAIN $idx $B ($tmode)"
    row "L$idx launch batch $idx $B ($tmode)" "train_batch.sh $B $tmode ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
    t0=$(date +%s)
    bash train_batch.sh "$B" "$tmode" < /dev/null; rc=$?
    mins=$(( ($(date +%s) - t0) / 60 ))
  fi

  if [ "$rc" -eq 10 ]; then
    state "PAUSED_WINDOW $idx $B (clean --stop-at cutoff; resumable next window)"
    row "P$idx batch $B paused at window cutoff" "train_batch.sh $B" "clean --stop-at boundary after ${mins} min (SGT $(TZ=Asia/Singapore date +%H:%M))"
    return 10
  elif [ "$rc" -eq 98 ]; then
    state "ABORT outside compute window in train_batch.sh $B"
    return 98
  elif [ "$rc" -eq 0 ]; then
    in_eval_window || {
      state "PAUSED_WINDOW before EVAL $idx $B (SGT $(TZ=Asia/Singapore date +%H:%M); resumable next window)"
      row "P$idx eval deferred at window cutoff" "eval_batch.sh $B" "outside approved eval window after ${mins} min training"
      return 98
    }
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    if [ "$erc" -eq 98 ]; then
      state "PAUSED_WINDOW in eval_batch.sh $idx $B (resumable next window)"
      row "P$idx eval/milestones deferred at window cutoff" "eval_batch.sh $B" "deferred at SGT $(TZ=Asia/Singapore date +%H:%M); resumable next window"
      return 98
    fi
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $B finished + V3_DEV eval (final+100m+150m)" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
    if [ "$erc" -eq 0 ] && [ -f "$eval_valid" ] && [ -f "$eval_100m_valid" ] && [ -f "$eval_150m_valid" ]; then
      return 0
    fi
    state "EVAL_FAILED $idx $B (erc=$erc)"
    return 2
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
    state "TRAIN_FAILED $idx $B: $why"
    return 1
  fi
}

state START
B0="synergy_stack"
run_one_batch 0 "$B0"; rc0=$?
if [ "$rc0" -eq 10 ]; then
  exit 0
fi
if [ "$rc0" -ne 0 ]; then
  exit "$rc0"
fi

mkdir -p "run/logs/$B0"
rm -f "$J/gate_synergy_stack.json"
$PY "$J/gate_synergy_stack.py" "$J" "$J/gate_synergy_stack.json" > "run/logs/$B0/gate_synergy_stack.txt" 2>&1; grc=$?
json_verdict=""
[ -f "$J/gate_synergy_stack.json" ] && json_verdict=$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict",""))' "$J/gate_synergy_stack.json" 2>/dev/null || echo "")
row "G0 gate $B0" "gate_synergy_stack.py" "gate rc=$grc json_verdict=${json_verdict:-MISSING}: $(tail -1 "run/logs/$B0/gate_synergy_stack.txt")"

if [ "$grc" -eq 0 ] && [ "$json_verdict" = "PASS_NEW_RECORD" ]; then
  echo "$json_verdict" > "status/gate_verdict"
  state "DONE ($json_verdict)"
  exit 0
elif [ "$grc" -eq 2 ] && [ "$json_verdict" = "PASS_HEALTHY" ]; then
  echo "$json_verdict" > "status/gate_verdict"
  state "DONE ($json_verdict)"
  exit 0
elif [ "$grc" -eq 1 ] && [ "$json_verdict" = "FAIL" ]; then
  echo "FAIL" > "status/gate_verdict"
  state "DONE (FAIL)"
  exit 1
else
  echo "GATE_ERROR" > "status/gate_verdict"
  state "GATE_ERROR $B0 (rc=$grc verdict=${json_verdict:-MISSING})"
  exit 3
fi
