#!/usr/bin/env bash
# shop19 (notes/decisions/rust_port/shop19_plan.md section 2; Sol plan r1): training lane for the plain +1M continuations
# of shop13c_sK/final.zip that separate the PPO seed from the training-deal stream:
#   R (replayed stream): shop19ra|shop19rb|shop19rc, --seed K+20|K+30|K+40 and --deal-seed K (prefix TRAIN{K}x);
#   F (fresh stream):    shop19fa|shop19fb|shop19fc, --seed K+50|K+60|K+70, no --deal-seed (prefix TRAIN{seed}x).
# A copy of scripts/shop18_mac_lanes.sh with these changes only:
# - RUN is one of the six above; no teacher (teach_args and its env vars are gone: every lane is shop13c's recipe);
# - TRAIN adds --reseed (Sol plan r1: without it MaskablePPO.load seeds from the zip's saved seed and --seed never
#   reaches the continued model); deal_args adds `--deal-seed K` for the R runs; both go into the fresh and the recovery
#   command; seed_of gives the mapping above; logs under logs/shop19/;
# - DRY=1 prints --seed (and --deal-seed) in the next-train and next-recover lines, so the mapping can be read;
# - a fired gate stops only its own copy (plan section 6): the start-up check reads only RUN_gate_*_sK_* files of the
#   copies on the command line (shop18 stopped every copy of the RUN on any fired gate).
# Usage:
#   PY=<module venv python> MODULE_SHA256=<digest> scripts/shop19_mac_lanes.sh shop19ra|shop19rb|shop19rc|shop19fa|shop19fb|shop19fc K [K ...]
# The shop18 header, for the rest:
# shop18 (notes/decisions/rust_port/shop18_plan.md section 3 step 3): training lane for shop18t_sK (teacher v2: the
# shop13c_sK final continued +1M on obs v2 with the imitation step on copy K's shadow labels, --teacher-target v2),
# shop18c_sK (control: the same +1M, plain, shop13c's recipe exactly) or shop18d_sK (a second plain continuation with
# --seed K+10, the descriptive no-teacher reference). A copy of scripts/shop13_mac_lanes.sh with these changes only:
# RUN shop18t|shop18c|shop18d; start and untrunk base runs/.../shop13c_sK/final.zip; logs under logs/shop18/;
# teach_args gives `--teacher-labels $LABELS/sK --teacher-coef --teacher-steps --teacher-batch --teacher-target v2` for
# shop18t only (TEACH_TARGET is required for shop18t and must be v2, else the lane refuses; labels need complete.json);
# the trainer seed is K (shop18t, shop18c) or K+10 (shop18d), in the fresh and the recovery command. Usage:
#   PY=<module venv python> MODULE_SHA256=<digest> TEACH_COEF=1.0 TEACH_STEPS=1 TEACH_BATCH=256 TEACH_TARGET=v2 \
#       LABELS=runs/shop18_labels scripts/shop18_mac_lanes.sh shop18t|shop18c|shop18d K [K ...]
# The shop13 header, for the rest:
# shop13 (notes/decisions/rust_port/shop13_plan.md section 2): training lane for shop13l_sK (late starts: shop12c_sK final
# continued +1M on obs v2 with --late-starts on copy K bank) or shop13c_sK (control: the same +1M, plain). A copy of
# scripts/shop12_mac_lanes.sh with shop12t->shop13l, shop12c->shop13c, start/untrunk base shop10v_sK->shop12c_sK, logs
# under logs/shop13/, and teach_args giving the late-start flags. Usage:
#   PY=<module venv python> MODULE_SHA256=<digest> LATE_FRAC=0.5 scripts/shop13_mac_lanes.sh shop13l|shop13c K [K ...]
# The shop12 header, for the rest:
# shop12 (notes/decisions/rust_port/shop12_plan.md section 3): training lane for shop13l_sK (teacher: the shop12c_sK final
# continued +1M on obs v2 with the LH v2 imitation step on copy K's labels) or shop13c_sK (control: the same +1M, plain).
#
#   PY=<module venv python> MODULE_SHA256=<frozen digest> TEACH_COEF=.. TEACH_STEPS=.. TEACH_BATCH=.. \
#       scripts/shop13_mac_lanes.sh shop13l|shop13c K [K ...]
#
# A copy of scripts/shop10_mac_lanes.sh (its record stays as it ran) with these changes only:
# - RUN is shop13l or shop13c; the start model and the untrunk base are runs/.../shop12c_sK/final.zip; logs under
#   logs/shop13/;
# - shop13l adds `--teacher-labels runs/shop12_labels/sK --teacher-coef --teacher-steps --teacher-batch` (teach_args) to
#   the fresh and the recovery command, and refuses to start a copy whose label folder has no complete.json; shop13c
#   adds nothing, so the control is the plain trainer.
# shop10's header, for the rest (read "shop10v" as RUN and "shop04c" as shop10v):
#   shop10 (notes/decisions/rust_port/shop09_next_plan.md sections 3 and 6): training lane for shop12c_sK, shop04c_sK's
#   final continued for +1M steps under obs v2 with shop08c's recipe, on the native route, made for the MacBook (bash
#   3.2, no systemd: launch under nohup + caffeinate, from notes/decisions/rust_port/shop10/build/launch_mac.sh).
#
#     PY=<module venv python> MODULE_SHA256=<frozen digest> scripts/shop10_mac_lanes.sh shop10v K [K ...]
#
#   A copy of scripts/shop08_mac_lanes.sh (the shop08 record stays as it ran) with these changes only (plan section 3):
#   - RUN is shop10v only (the shop08r code is dropped: no --shop-swaps, no migrated start model); logs, checks.err,
#     checks.jsonl, drift.log and the trainer logs under logs/shop13/;
#   - --obs-version v2 is inside TRAIN, so the fresh (--init-from) and the recovery (--resume) command both carry it;
#   - the stop check is the S2 variant with --s2-noswap control (shop08c's), at the gates and in the final readout;
#   - one recovery per copy, counted before the attempt. RECOVER=1 refuses at once if $RUNS/shop12c_sK.recovery_attempt
#     exists (before the lane_done and final.zip branches, so a finished copy is refused too). Under the per-copy lock and
#     before it spawns the --resume trainer, the lane creates that file with noclobber (beside the run folder, not in it);
#     the lane never removes it. When manifest.recoveries gains its entry (the trainer appends it only after a
#     successful load, train_ppo_baseline.py:588-591), the lane writes $RUNS/shop12c_sK.recovery_reconciled. A trainer that
#     ends before that append has still used the one recovery. A second attempt stops the copy (plan section 6);
#     RECOVER=1 with nothing to recover is refused, and so is a manifest that already records a recovery (before the
#     attempt file is written; review-diff r1 Spec 3);
#   - the final S1-S3 readout (a readout, never a stop, plan F3) is written to RUN_sK.gates/stop_sK_final.readout (the
#     check's JSON line, then `exit N`) as well as to checks.jsonl; lane_done needs the file, never its value, and
#     shop10_check.py finals requires and reports it (review-diff r1 Spec 4);
#   - the loaded rollout size: n_steps x n_envs read from each zip's data (as start_of reads num_timesteps) must be 2,560
#     (5 envs x 512, the frozen B of plan section 3 "Pins", Sol r3 finding 6), on the resume checkpoint before a recovery,
#     on every finished milestone checkpoint at each gate and at the end, and on final.zip before lane_done. Any other
#     value fires gate rollout_sK_<milestone> and stops the copy (fail closed);
#   - helpers for the two items above: refuse() (a refusal goes to the lane log and to stderr, the lane's out file),
#     rollout_of, check_rollouts, json_get, n_recoveries; and RUN_sK.gates/ is made right after the lock, before the
#     trainer spawns (shop08 made it after), so the rollout check of a resume checkpoint has a gates folder.
#   Everything else is shop08's: the MODULE_SHA256 pin check, START per copy from the shop04c zip, TOTAL = START +
#   LANE_STEPS, gates every GATE_EVERY, untrunk against shop04c_sK/final.zip, fired gates, ALLOW_RESTART, the lock,
#   kill_tree, DRY=1, lane_done and the pass records.
#   shop08's header, for the rest:
#   - PY is required, never defaulted; the lane refuses to start unless $PY imports balatro_native and the sha256 of
#     balatro_native/_native.abi3.so equals $MODULE_SHA256 (required; the frozen digest).
#   shop05's header, for the rest:
#   - start model runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip (--init-from; a new folder RUN_sK beside it);
#   - START is each start model's own step counter, read from the zip (shop04c_s1/s3 3,003,392, shop04c_s2 3,002,992 after
#     its crash recovery): the trainer anchors the milestones at the start zip's counter. TOTAL = START + LANE_STEPS
#     (1,000,000; a smoke sets less).
#   Everything else is shop04's: milestones START + k x 50k, gates at START + 250k / 500k / 750k and on final.zip (the
#   inverse trunk gate against the start model, update health in the first 500k, stop rules S1-S3 from the run's own
#   reference window START + (20k, 50k]), RUN_sK.gates/, fired gates (RUN_gate_<name>.fired, RUN_sK_stopped_<step>,
#   .waived after an amendment row), ALLOW_RESTART, locks RUN_sK.lock, kill_tree, DRY=1. Crash recovery: RECOVER=1
#   resumes the latest milestone checkpoint into the same run.
set -euo pipefail
set -m                              # job control: the trainer gets its own process group (its forkserver and env
                                    # workers inherit it), so stopping the lane kills the whole tree
cd "$(dirname "$0")/.."
USAGE="usage: shop19_mac_lanes.sh shop19ra|shop19rb|shop19rc|shop19fa|shop19fb|shop19fc K [K ...]"
RUN=${1:?$USAGE}; shift
[ "$#" -ge 1 ] || { echo "$USAGE"; exit 2; }
case "$RUN" in shop19ra|shop19rb|shop19rc|shop19fa|shop19fb|shop19fc) ;; *) echo "RUN must be one of shop19ra/rb/rc/fa/fb/fc"; exit 2 ;; esac
for k in "$@"; do case "$k" in 1|2|3) ;; *) echo "K must be 1, 2 or 3 (got $k)"; exit 2 ;; esac; done
NATIVE=1
: "${PY:?PY is required (the shop10 module venv python); it is never defaulted}"
: "${MODULE_SHA256:?MODULE_SHA256 is required (the frozen sha256 of balatro_native/_native.abi3.so)}"
RUNS=runs/jackdaw_0.2.3
DRIFT_STATES=runs/jackdaw_0.2.3/drift_states    # recorded once on the official wheel, read on either route
if [ -n "$NATIVE" ]; then
  "$PY" -c "import balatro_native" 2> /dev/null || { echo "NATIVE=1 but $PY cannot import balatro_native"; exit 2; }
  RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
fi
sha_of() { "$PY" -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"; }
SO=$("$PY" -c 'import balatro_native._native as m; print(m.__file__)') || { echo "cannot locate balatro_native._native in $PY"; exit 2; }
GOT=$(sha_of "$SO") || { echo "cannot hash $SO"; exit 2; }
[ "$GOT" = "$MODULE_SHA256" ] || { echo "module $SO sha256 $GOT is not MODULE_SHA256 $MODULE_SHA256: refuse to start"; exit 2; }
START=""                           # per copy, from its start model (start_of); TOTAL = START + LANE_STEPS
TOTAL=""
LANE_STEPS=${LANE_STEPS:-1000000}  # LANE_STEPS and GATE_EVERY: smoke only (shorter run, gates every 50k)
GATE_EVERY=${GATE_EVERY:-250000}
ROLLOUT=2560                       # the frozen loaded n_steps x n_envs (B of plan section 3 "Pins")
LOG=logs/shop19/${RUN}_lanes.log
NENVS=${NENVS:-5}
TORCH_THREADS=${TORCH_THREADS:-2}
if [ -n "$NATIVE" ]; then VEC="--native --native-threads ${NATIVE_THREADS:-4}"; else VEC="--subproc"; fi
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix $VEC --obs-version v2 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs $NENVS --torch-threads $TORCH_THREADS --reseed"
S2ARM=control
seed_of() {                         # seed_of K: the PPO seed (plan section 2): ra/rb/rc K+20/30/40, fa/fb/fc K+50/60/70
  case "$RUN" in
    shop19ra) echo $(( $1 + 20 )) ;; shop19rb) echo $(( $1 + 30 )) ;; shop19rc) echo $(( $1 + 40 )) ;;
    shop19fa) echo $(( $1 + 50 )) ;; shop19fb) echo $(( $1 + 60 )) ;; shop19fc) echo $(( $1 + 70 )) ;;
  esac
}
deal_args() {                       # deal_args K: the R runs replay the lineage's stream TRAIN{K}x; the F runs add nothing
  case "$RUN" in shop19r?) echo "--deal-seed $1" ;; *) return 0 ;; esac
}
mkdir -p logs/shop19 "$RUNS"
export OMP_NUM_THREADS=1            # env workers single-threaded; the learner's threads come from --torch-threads

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) [$RUN $$] $*" >> "$LOG"; fi; }

refuse() { say "$*"; echo "$*" >&2; exit 1; }   # a refusal: in the lane log and on stderr (the lane's out file)

for k in "$@"; do                   # shop19: a fired gate stops its own copy only (gate names carry _sK_)
  for f in "$RUNS"/${RUN}_gate_*_s${k}_*.fired; do
    [ -e "$f" ] || continue
    if [ -e "${f%.fired}.waived" ]; then say "gate file $f waived (amendment): continue"; continue; fi
    say "gate file $f present: stop ($(cat "$f"))"; exit 0
  done
done

kill_tree() {                       # kill_tree PID: the trainer's process group (forkserver, env workers, resource tracker)
  kill -TERM -- "-$1" 2>/dev/null || true
  local i=0
  while kill -0 -- "-$1" 2>/dev/null && [ "$i" -lt 10 ]; do sleep 1; i=$((i + 1)); done
  kill -KILL -- "-$1" 2>/dev/null || true
}

nap() { sleep "$1" & wait $! || true; }   # an interruptible sleep: a TERM to the lane runs its trap at once

unlock() { rm -f "$RUNS/$1.lock/pid"; rmdir "$RUNS/$1.lock" 2>/dev/null || true; }

fire() { echo "$2" > "$RUNS/${RUN}_gate_$1.fired"; say "GATE $1 FIRED: $2"; }

GATES=""                            # the current seed's gates/ folder
check() {                           # check NAME CMD...: 0 passes; 3 fires (returns 3); 4 = not logged yet, retried;
  local name=$1 out rc tries=0; shift   # anything else is a broken check and stops the lane
  if [ -e "$GATES/$name.pass" ]; then return 0; fi
  if [ -e "$RUNS/${RUN}_gate_$name.waived" ]; then say "check $name waived"; touch "$GATES/$name.pass"; return 0; fi
  while :; do
    rc=0
    out=$("$@" 2>> "logs/shop19/checks.err") || rc=$?
    if [ "$rc" -ne 4 ]; then break; fi
    tries=$((tries + 1))
    if [ "$tries" -gt 60 ]; then say "check $name: records still not flushed after 60 min"; exit 1; fi
    nap 60
  done
  echo "$out" >> logs/shop19/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; touch "$GATES/$name.pass"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

drift() {                           # drift K MODEL TAG: monitoring only, never stops the lane
  [ -e "$DRIFT_STATES/s$1.npz" ] || return 0
  $PY scripts/hand_drift.py --model "$2" --k "$1" --out "logs/shop19/drift_${RUN}_s$1_$3.json" \
      >> logs/shop19/drift.log 2>&1 || say "drift readout s$1 $3 failed (monitoring only)"
}

gates_at() {                        # gates_at K STEP ZIP: the run's gates for one model; 3 if one fired
  local k=$1 step=$2 ck=$3 base="$RUNS/shop13c_s$1/final.zip" dir="$RUNS/${RUN}_s$1"
  check "untrunk_s${k}_$step" $PY scripts/shop02_checks.py untrunk "$base" "$ck" || return 3
  check "health_s${k}_$step" $PY scripts/shop02_checks.py health "$dir" "$step" "$START" || return 3
  if [ ! -e "$GATES/drift_$step.done" ]; then drift "$k" "$ck" "$step"; touch "$GATES/drift_$step.done"; fi
  check "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dir" "$step" "$START" --s2-noswap "$S2ARM" || return 3
}

stop_seed() {                       # stop_seed NAME DIR STEP: a gate fired
  if [ -n "${TRAINER:-}" ]; then kill_tree "$TRAINER"; wait "$TRAINER" 2>/dev/null || true; fi
  mv "$2" "$RUNS/${1}_stopped_$3"
  mv "$2.gates" "$RUNS/${1}_stopped_$3.gates" 2>/dev/null || true
  unlock "$1"
  trap - EXIT INT TERM
  say "seed stopped: $1 at $3 (folder ${1}_stopped_$3); the lane stops for diagnosis"
  exit 0
}

start_of() {                        # start_of ZIP: the model's step counter (SB3 zip, "data" -> num_timesteps)
  unzip -p "$1" data | $PY -c 'import json, sys; print(int(json.load(sys.stdin)["num_timesteps"]))'
}

rollout_of() {                      # rollout_of ZIP: the loaded rollout size, n_steps x n_envs from the zip's "data"
  unzip -p "$1" data | $PY -c 'import json, sys; d = json.load(sys.stdin); print(int(d["n_steps"]) * int(d["n_envs"]))'
}

check_rollouts() {                  # check_rollouts K DIR: every finished checkpoint and final.zip has rollout ROLLOUT;
  local k=$1 dir=$2 f n z got       # any other value fires rollout_sK_<milestone> and stops the copy (fail closed)
  for f in "$dir"/ckpt/ppo_*_steps.json "$dir/final.zip"; do
    [ -e "$f" ] || continue
    if [ "$f" = "$dir/final.zip" ]; then n=final; z=$f
    else n=${f##*/ppo_}; n=${n%_steps.json}; z="$dir/ckpt/ppo_${n}_steps.zip"; [ -e "$z" ] || continue
    fi
    got=$(rollout_of "$z") || { say "cannot read the rollout size of $z"; exit 1; }
    if [ "$got" != "$ROLLOUT" ]; then
      fire "rollout_s${k}_$n" "$z: loaded n_steps x n_envs $got is not $ROLLOUT (plan section 3, Sol r3 finding 6)"
      stop_seed "${RUN}_s$k" "$dir" "$n"
    fi
  done
}

json_get() {                        # json_get FILE KEY: a top-level value of a JSON file
  $PY -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$1" "$2"
}

n_recoveries() {                    # n_recoveries MANIFEST: len(manifest.recoveries); -1 while the file is unreadable
  $PY -c 'import json, sys
try: print(len(json.load(open(sys.argv[1])).get("recoveries", [])))
except Exception: print(-1)' "$1"
}

latest_ckpt() {                     # latest_ckpt DIR: the highest milestone with a finished save (.json), or nothing
  local f n best=""
  for f in "$1"/ckpt/ppo_*_steps.json; do
    [ -e "$f" ] || continue
    n=${f##*/ppo_}; n=${n%_steps.json}
    if [ -e "$1/ckpt/ppo_${n}_steps.zip" ] && { [ -z "$best" ] || [ "$n" -gt "$best" ]; }; then best=$n; fi
  done
  echo "$best"
}

complete_milestones() {            # complete_milestones DIR: every milestone with a finished save (.json and .zip),
  local f n out=""                  # ascending, comma-separated (the set latest_ckpt chooses from; B open issue 1)
  for n in $(for f in "$1"/ckpt/ppo_*_steps.json; do [ -e "$f" ] || continue; n=${f##*/ppo_}; n=${n%_steps.json}; [ -e "$1/ckpt/ppo_${n}_steps.zip" ] && echo "$n"; done | sort -n); do
    out="${out:+$out,}$n"
  done
  echo "$out"
}

train() {                           # train K: one seed under the watcher
  local k=$1 name="${RUN}_s$1" dir="$RUNS/${RUN}_s$1" base="$RUNS/shop13c_s$1/final.zip" from how ck t
  local attempt="$RUNS/${RUN}_s$1.recovery_attempt" c_ts c_sha nrec0 nrec
  if [ -n "${RECOVER:-}" ] && [ -e "$attempt" ]; then   # before lane_done and final.zip: a finished copy refuses too
    refuse "$name: a recovery was already attempted ($attempt: $(head -n 1 "$attempt")); one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)"
  fi
  if [ -e "$dir.gates/lane_done" ]; then say "$name done: skip"; return 0; fi
  if compgen -G "$RUNS/${name}_stopped_*" > /dev/null && [ -z "${ALLOW_RESTART:-}" ]; then
    say "$name has a stopped folder: not trained again without ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  [ -e "$base" ] || { say "start model $base missing"; exit 1; }
  START=$(start_of "$base") || { say "cannot read the step counter of $base"; exit 1; }
  TOTAL=$((START + LANE_STEPS))
  from=$base
  if [ -e "$dir/final.zip" ]; then how=final
  elif compgen -G "$dir/ckpt/*.zip" > /dev/null; then
    ck=$(latest_ckpt "$dir")
    if [ -z "${RECOVER:-}" ] || [ -z "$ck" ]; then
      say "$name has checkpoints but no final.zip: interrupted; log the crash amendment, then rerun with RECOVER=1"; exit 1
    fi
    how=recover
  else how=fresh
  fi
  if [ -n "${RECOVER:-}" ] && [ "$how" != recover ]; then
    refuse "$name: RECOVER=1 but the copy is $how (a recovery needs checkpoints and no final.zip)"
  fi
  if [ -n "${DRY:-}" ]; then
    case $how in
      fresh) echo "next train $name: --init-from $from --timesteps $TOTAL $TRAIN $(deal_args "$k") --seed $(seed_of "$k")" ;;
      recover) echo "next recover $name: --resume $dir/ckpt/ppo_${ck}_steps.zip --timesteps $TOTAL $TRAIN $(deal_args "$k") --seed $(seed_of "$k")" ;;
      final) echo "next final gates $name" ;;
    esac
    exit 0
  fi
  if ! mkdir "$RUNS/$name.lock" 2>/dev/null; then
    say "$name locked by another lane (pid $(cat "$RUNS/$name.lock/pid" 2>/dev/null)): skip"; return 0
  fi
  echo $$ > "$RUNS/$name.lock/pid"
  TRAINER=""
  TLOG="logs/shop19/$name.log"
  [ "$how" = recover ] && TLOG="logs/shop19/$name.resume.log"
  trap 'if [ -n "$TRAINER" ]; then kill_tree "$TRAINER"; fi; unlock "'"$name"'"' EXIT
  trap 'exit 130' INT TERM
  mkdir -p "$dir.gates"
  GATES="$dir.gates"
  if [ "$how" = fresh ]; then
    say "start train $name from $from to $TOTAL ($TRAIN)"
    $PY scripts/train_ppo_baseline.py --init-from "$from" $TRAIN $(deal_args "$k") --timesteps "$TOTAL" --seed "$(seed_of "$k")" --run-name "$name" \
        >> "$TLOG" 2>&1 &
    TRAINER=$!
  elif [ "$how" = recover ]; then
    check_rollouts "$k" "$dir"      # the resume checkpoint among them: a wrong rollout size stops the copy, no attempt
    c_ts=$(json_get "$dir/ckpt/ppo_${ck}_steps.json" num_timesteps) || { say "cannot read the sidecar of $ck"; exit 1; }
    c_sha=$(sha_of "$dir/ckpt/ppo_${ck}_steps.zip") || { say "cannot hash the checkpoint $ck"; exit 1; }
    nrec0=$(n_recoveries "$dir/manifest.json")
    [ "$nrec0" -ge 0 ] || { say "$dir/manifest.json unreadable: no recovery"; exit 1; }
    if [ "$nrec0" -ne 0 ]; then     # one recovery per copy: a recovery the manifest already records refuses, no attempt
      refuse "$name: $dir/manifest.json already records $nrec0 recoveries; one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)"
    fi
    if ! ( set -C; echo "attempt $(date -u +%FT%TZ) lane_pid $$ checkpoint $dir/ckpt/ppo_${ck}_steps.zip milestone $ck num_timesteps $c_ts sha256 $c_sha target $TOTAL start $START recoveries_before $nrec0 complete_milestones $(complete_milestones "$dir")" > "$attempt" ) 2> /dev/null; then
      refuse "$name: a recovery was already attempted ($attempt exists); one recovery per copy, so the copy stops and the thread goes to the owner (plan section 6)"
    fi
    say "RECOVER $name from $dir/ckpt/ppo_${ck}_steps.zip (counter $c_ts) to $TOTAL ($TRAIN); attempt recorded in $attempt"
    $PY scripts/train_ppo_baseline.py --resume "$dir/ckpt/ppo_${ck}_steps.zip" $TRAIN $(deal_args "$k") --timesteps "$TOTAL" --seed "$(seed_of "$k")" \
        --run-name "$name" >> "$TLOG" 2>&1 &
    TRAINER=$!
    while :; do                     # reconcile: the trainer appends manifest.recoveries only after a successful load
      nrec=$(n_recoveries "$dir/manifest.json")
      if [ "$nrec" -gt "$nrec0" ]; then break; fi
      if ! kill -0 "$TRAINER" 2>/dev/null; then
        refuse "$name: the recovery attempt ended before the trainer's load (manifest.recoveries still $nrec0); the copy's one recovery is used, so the copy stops and the thread goes to the owner (plan section 6)"
      fi
      nap 5
    done
    $PY -c 'import json, sys
m = json.load(open(sys.argv[1])); r = m["recoveries"][-1]; c = r.get("checkpoint", {})
want = {"path": sys.argv[2], "num_timesteps": int(sys.argv[3]), "sha256": sys.argv[4]}
got = {"path": c.get("path"), "num_timesteps": c.get("num_timesteps"), "sha256": c.get("sha256")}
if got != want:
    sys.exit(f"manifest recovery {got} is not the attempt {want}")
print(json.dumps({"attempt": open(sys.argv[5]).read().strip(), "manifest_recovery_index": len(m["recoveries"]) - 1,
                  "checkpoint": got, "milestone_anchor": m.get("milestone_anchor"),
                  "obs_version": (r.get("args") or {}).get("obs_version")}))' \
        "$dir/manifest.json" "$dir/ckpt/ppo_${ck}_steps.zip" "$c_ts" "$c_sha" "$attempt" > "$attempt.tmp" \
      || refuse "$name: the recovery in $dir/manifest.json does not match the attempt ($attempt)"
    ( set -C; cat "$attempt.tmp" > "$RUNS/$name.recovery_reconciled" ) 2> /dev/null \
      || refuse "$name: $RUNS/$name.recovery_reconciled already exists"
    rm -f "$attempt.tmp"
    say "RECOVER $name reconciled: manifest.recoveries has $nrec entries ($RUNS/$name.recovery_reconciled)"
  fi
  local required=""                 # the milestone gates this run must pass: every target at or below TOTAL
  for t in $((START + GATE_EVERY)) $((START + 2 * GATE_EVERY)) $((START + 3 * GATE_EVERY)); do
    if [ "$t" -le "$TOTAL" ]; then required="$required $t"; fi
  done
  for t in $required; do
    while [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; do
      if [ -z "$TRAINER" ] || ! kill -0 "$TRAINER" 2>/dev/null; then break; fi
      nap 60
    done
    if [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; then    # fail closed: a required gate that cannot run is not a pass
      say "$name: no checkpoint at required milestone $t; its gates cannot run (Sol r2 finding 1)"; exit 1
    fi
    check_rollouts "$k" "$dir"
    gates_at "$k" "$t" "$dir/ckpt/ppo_${t}_steps.zip" || stop_seed "$name" "$dir" "$t"
  done
  if [ -n "$TRAINER" ]; then
    if ! wait "$TRAINER"; then say "train $name exited with an error: see logs/shop19/$name*.log"; exit 1; fi
    TRAINER=""
  fi
  [ -e "$dir/final.zip" ] || { say "$name: no final.zip after training"; exit 1; }
  say "trained $name: $(tail -n 1 "$TLOG" 2>/dev/null)"
  check_rollouts "$k" "$dir"        # every milestone checkpoint and final.zip
  check "untrunk_s${k}_final" $PY scripts/shop02_checks.py untrunk "$base" "$dir/final.zip" || stop_seed "$name" "$dir" final
  if [ ! -e "$GATES/drift_final.done" ]; then drift "$k" "$dir/final.zip" final; touch "$GATES/drift_final.done"; fi
  local rc=0 out                    # the final S1-S3: a mandatory readout, not a stop rule (plan F3); its record
  out=$($PY scripts/shop02_checks.py stop "$dir" "$TOTAL" "$START" --s2-noswap "$S2ARM" 2>> logs/shop19/checks.err) || rc=$?
  echo "$out" >> logs/shop19/checks.jsonl
  { echo "$out"; echo "exit $rc"; } > "$GATES/stop_s${k}_final.readout"   # stage two requires it and reports it
  say "$name final S1-S3 readout (not a gate): exit $rc, recorded in $GATES/stop_s${k}_final.readout"
  local g missing=""                # lane_done only with every required gate's pass record and the readout record
  for t in $required final; do
    for g in untrunk health stop; do
      if [ "$t" = final ] && [ "$g" != untrunk ]; then continue; fi
      [ -e "$GATES/${g}_s${k}_$t.pass" ] || missing="$missing ${g}_s${k}_$t"
    done
  done
  [ -e "$GATES/stop_s${k}_final.readout" ] || missing="$missing stop_s${k}_final.readout"
  if [ -n "$missing" ]; then say "$name: gates without a pass record:$missing; not done"; exit 1; fi
  touch "$GATES/lane_done"
  unlock "$name"
  trap - EXIT INT TERM
  say "done $name"
}

for k in "$@"; do train "$k"; done
say "lane finished: $RUN seeds $*"
