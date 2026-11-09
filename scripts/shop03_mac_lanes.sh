#!/usr/bin/env bash
# First Rust campaign (notes/decisions/rust_port/first_campaign/plan.md): training lane for shop03 or its control
# shop02x on jackdaw 0.2.3, made for the MacBook (no systemd: launch under nohup + caffeinate, see below).
#
#   scripts/shop03_mac_lanes.sh RUN K [K ...]        RUN = shop03 (hand play unfrozen) or shop02x (trunk frozen)
#
# Per seed K, one after another: warm start from runs/shop02_sK/final.zip (--init-from, a new folder
# runs/jackdaw_0.2.3/RUN_sK; the step counter continues from 1,001,472, so --timesteps 2001472 trains 1M more), with a
# watcher at the first checkpoint at or past START + 250k / 500k / 750k and at final.zip:
#   shop03:  inverse trunk gate (fires if hand play has not moved: a silent freeze), update health (first 500k),
#            stop rules S1-S3 from the run's own reference window (scripts/shop02_checks.py, START = 1,001,472)
#   shop02x: the shop02 trunk gate (fires if hand play moved), stop rules S1-S3
#   both:    the hand-play drift readout (monitoring only) when scripts/hand_drift.py and its fixed
#            states exist
# A fired check writes runs/jackdaw_0.2.3/RUN_gate_<name>.fired, renames the seed folder RUN_sK_stopped_<step> and
# stops the lane; it runs again only after an amendment row (remove the file, or add .waived). A seed with checkpoints
# but no final.zip was interrupted: recover by hand (campaign_protocol.md step 5: --resume the last checkpoint into the
# same run name, --freeze-trunk again for shop02x), then restart the lane. Locks: runs/jackdaw_0.2.3/RUN_sK.lock (mkdir),
# so two lanes never train the same seed; after a reboot remove stale locks first. DRY=1 prints the next step and exits.
#
# Launch on the Mac (from the mirror's root), one lane per process group; the Linux-side watcher reads the log:
#   nohup caffeinate -i scripts/shop03_mac_lanes.sh shop03 1 3 > logs/first_campaign/lane_a.out 2>&1 &
# Sizes: NENVS (default 5) env workers + TORCH_THREADS (default 2) learner threads per lane; two lanes side by side
# fit the port threads' leftover Mac cores (owner answer Q6 A). Set them from the step-4 measurement.
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=${1:?usage: shop03_mac_lanes.sh RUN K [K ...]}; shift
[ "$#" -ge 1 ] || { echo "usage: shop03_mac_lanes.sh RUN K [K ...]"; exit 2; }
case "$RUN" in shop03|shop02x) ;; *) echo "RUN must be shop03 or shop02x"; exit 2 ;; esac
if [ -z "${PY:-}" ]; then
  for p in "$HOME/jru/venvs/py-rust023/bin/python" "$HOME/.cache/jdvenvs/py-rust023/bin/python"; do
    [ -x "$p" ] && { PY=$p; break; }
  done
fi
: "${PY:?no py-rust023 interpreter found; set PY}"
RUNS=runs/jackdaw_0.2.3
START=1001472                       # shop02's finals: 489 rollouts of 2,048 (shop03_facts.md section 1)
TOTAL=2001472
LOG=logs/first_campaign/${RUN}_lanes.log
NENVS=${NENVS:-5}
TORCH_THREADS=${TORCH_THREADS:-2}
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs $NENVS --torch-threads $TORCH_THREADS"
[ "$RUN" = shop02x ] && TRAIN="$TRAIN --freeze-trunk"
mkdir -p logs/first_campaign "$RUNS"
export OMP_NUM_THREADS=1            # env workers single-threaded; the learner's threads come from --torch-threads

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) [$RUN $$] $*" >> "$LOG"; fi; }

for f in "$RUNS"/${RUN}_gate_*.fired; do
  if [ -e "$f" ]; then say "gate file $f present: stop ($(cat "$f"))"; exit 0; fi
done

fire() { echo "$2" > "$RUNS/${RUN}_gate_$1.fired"; say "GATE $1 FIRED: $2"; }

check() {                           # check NAME CMD...: 0 passes; 3 fires (returns 3); anything else stops the lane
  local name=$1 out rc=0; shift
  if [ -e "$RUNS/${RUN}_gate_$name.waived" ]; then say "check $name waived"; return 0; fi
  out=$("$@" 2>> "logs/first_campaign/checks.err") || rc=$?
  echo "$out" >> logs/first_campaign/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

drift() {                           # drift K MODEL TAG: monitoring only, never stops the lane
  local k=$1 model=$2 tag=$3
  [ -e scripts/hand_drift.py ] || return 0
  $PY scripts/hand_drift.py --model "$model" --k "$k" --out "logs/first_campaign/drift_${RUN}_s${k}_$tag.json" \
      >> logs/first_campaign/drift.log 2>&1 || say "drift readout s$k $tag failed (monitoring only)"
}

at_checkpoint() {                   # at_checkpoint K STEP ZIP: the run's gates for one checkpoint; 3 if one fired
  local k=$1 step=$2 ck=$3 base="runs/shop02_s$1/final.zip" dir="$RUNS/${RUN}_s$1"
  if [ "$RUN" = shop03 ]; then
    check "untrunk_s${k}_$step" $PY scripts/shop02_checks.py untrunk "$base" "$ck" || return 3
    check "health_s${k}_$step" $PY scripts/shop02_checks.py health "$dir" "$step" "$START" || return 3
  else
    check "trunk_s${k}_$step" $PY scripts/shop02_checks.py trunk "$base" "$ck" || return 3
  fi
  drift "$k" "$ck" "$step"
  check "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dir" "$step" "$START" || return 3
}

first_ckpt() {                      # first_ckpt DIR TARGET: the first checkpoint step at or past TARGET, or nothing
  local f n best=""
  for f in "$1"/ckpt/ppo_*_steps.zip; do
    [ -e "$f" ] || continue
    n=${f##*/ppo_}; n=${n%_steps.zip}
    if [ "$n" -ge "$2" ] && { [ -z "$best" ] || [ "$n" -lt "$best" ]; }; then best=$n; fi
  done
  echo "$best"
}

train() {                           # train K: one seed under the watcher
  local k=$1 name="${RUN}_s$1" dir="$RUNS/${RUN}_s$1" from="runs/shop02_s$1/final.zip"
  [ -e "$dir/final.zip" ] && { say "$name has final.zip: skip"; return 0; }
  if compgen -G "$RUNS/${name}_stopped_*" > /dev/null && [ -z "${ALLOW_RESTART:-}" ]; then
    say "$name has a stopped folder: not trained again without ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  if compgen -G "$dir/ckpt/*.zip" > /dev/null; then
    say "$name has checkpoints but no final.zip: interrupted; recover by hand (protocol step 5), then restart the lane"; exit 1
  fi
  [ -e "$from" ] || { say "start model $from missing"; exit 1; }
  if [ -n "${DRY:-}" ]; then echo "next train $name: --init-from $from --timesteps $TOTAL $TRAIN"; exit 0; fi
  if ! mkdir "$RUNS/$name.lock" 2>/dev/null; then say "$name locked by another lane: skip"; return 0; fi
  say "start train $name from $from to $TOTAL ($TRAIN)"
  $PY scripts/train_ppo_baseline.py --init-from "$from" $TRAIN --timesteps "$TOTAL" --seed "$k" --run-name "$name" \
      >> "logs/first_campaign/$name.log" 2>&1 &
  TRAINER=$!
  trap 'kill "$TRAINER" 2>/dev/null; rmdir "$RUNS/'"$name"'.lock" 2>/dev/null' EXIT
  local targets=($((START + 250000)) $((START + 500000)) $((START + 750000))) i=0 fired="" n
  while [ "$i" -lt "${#targets[@]}" ]; do
    n=$(first_ckpt "$dir" "${targets[$i]}")
    if [ -n "$n" ]; then
      sleep 20                      # let the checkpoint save finish
      if ! at_checkpoint "$k" "$n" "$dir/ckpt/ppo_${n}_steps.zip"; then fired=$n; break; fi
      i=$((i + 1))
    elif ! kill -0 "$TRAINER" 2>/dev/null; then break
    else sleep 60
    fi
  done
  if [ -n "$fired" ]; then
    kill "$TRAINER" 2>/dev/null || true
    wait "$TRAINER" 2>/dev/null || true
    mv "$dir" "$RUNS/${name}_stopped_$fired"
    rmdir "$RUNS/$name.lock" 2>/dev/null || true
    trap - EXIT
    say "seed stopped: $name at $fired (folder ${name}_stopped_$fired); the lane stops for diagnosis"
    exit 0
  fi
  [ "$i" -lt "${#targets[@]}" ] && say "watcher: the trainer ended before checkpoint ${targets[$i]}"
  if ! wait "$TRAINER"; then say "train $name exited with an error: see logs/first_campaign/$name.log"; exit 1; fi
  rmdir "$RUNS/$name.lock" 2>/dev/null || true
  trap - EXIT
  say "done train $name: $(tail -n 1 "logs/first_campaign/$name.log")"
  if [ "$RUN" = shop03 ]; then
    check "untrunk_s${k}_final" $PY scripts/shop02_checks.py untrunk "$from" "$dir/final.zip" || exit 0
  else
    check "trunk_s${k}_final" $PY scripts/shop02_checks.py trunk "$from" "$dir/final.zip" || exit 0
  fi
  drift "$k" "$dir/final.zip" final
  $PY scripts/shop02_checks.py stop "$dir" "$TOTAL" "$START" >> logs/first_campaign/checks.jsonl 2>> logs/first_campaign/checks.err || true  # readout, not a stop rule
}

for k in "$@"; do train "$k"; done
say "lane finished: $RUN seeds $*"
