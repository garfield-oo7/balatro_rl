#!/usr/bin/env bash
# shop26 Stage C1 (notes/decisions/rust_port/shop26/stageC_prereg.md sections 2, 4.2 and 6; shop26_plan.md section 4
# "Start", "Recipe", "Lane checks"): training lane for the nine C1 copies, each shop13c_sK/final.zip continued +1M on
# shop19 F's recipe with a fresh reseeded stream, one copy per lineage per arm:
#   shop26cp_sK  (arm P):  --joker-layer record (the layer's counters only; no reorder in training);
#   shop26co_sK  (arm O):  --joker-layer ao1 (AO1 at every sampled shop exit of Antes 1-8, a free scripted move);
#   shop26cot_sK (arm OT): --joker-layer ao1 --shop-teacher $KK_OUT --shop-teacher-lineage sK (the copier teacher,
#                          updates 1-195; KK_OUT is the Stage B out root, required for OT and checked to exist).
# Usage:
#   PY=<module venv python> MODULE_SHA256=<digest> [KK_OUT=<Stage B out root>] \
#       scripts/shop26c_mac_lanes.sh shop26cp|shop26co|shop26cot K [K ...]
# Waves (prereg 6, plan 4 "Start"): one lineage's P, O and OT per wave, side by side on the Mac, in the order K = 1, 2, 3;
# a wave starts when the three lanes of the wave before have ended. Wave K is three lane processes:
#   scripts/shop26c_mac_lanes.sh shop26cp K;  scripts/shop26c_mac_lanes.sh shop26co K;  KK_OUT=... scripts/shop26c_mac_lanes.sh shop26cot K
# C2-O and the conditional C2 (prereg 2 and 5.4; "lane checks and checkpoints as C1"): the seed-slot copies train with
# the same recipe and checks from the same parent, as run shop26c2<arm><slot> (arm p, o or ot; slot 1-10), with the PPO
# seed and prefix TRAIN{seed}x of row (arm, sK, slot) of shop26/stageC/seed_slots.tsv (seed_of). C2-O is
# `shop26c2p<slot>` and `shop26c2o<slot>`, slots 1-5, K = 1, 2, 3 (30 lanes). A full-budget seed-slot lane starts (DRY
# included) only with the logged family decision that schedules its slot (Sol code review r3 finding 5): C2_RECEIPT, the
# C2-O eligibility receipt for a C2-O slot or the approved conditional-C2 amendment for a C2 slot, with its logged
# C2_RECEIPT_SHA256 (`shop26_stage_c.py authorize`: the receipt's checks, the slot in its cohort, a slot shared with a
# scheduled C2-O only under the C2-O receipt). The completion record names the receipt; evaluation admission
# (shop26_stage_c.check_roles) admits a slot only under the receipt that schedules it. C1 lanes take no receipt.
# A copy of scripts/shop19_mac_lanes.sh (its record stays as it ran) with these changes only:
# - RUN is shop26cp, shop26co or shop26cot; arm_args gives the arm's flags above; logs under logs/shop26c/;
# - every arm: PPO seed K+80 (seed_of; prefix TRAIN{K+80}x through --seed-in-prefix; first-reset deals K+80..K+84);
#   TRAIN adds `--keep-ckpt 2 --keep-ckpt-at` parent + 250,000 / 499,200 / 500,000 / 750,000 as absolute steps (the
#   +499,200 entry keeps the first save at or past it, the +500k milestone: the weights after update 195);
# - the parent shop13c_sK/final.zip must have its pinned sha256 (PARENT_SHA256_K, as shop26_check.MODEL_SHA256), checked
#   before anything else for the copy, DRY included;
# - no recovery and no --resume (prereg 6, plan 4): an interrupted lane restarts from its parent with the same seeds. The
#   recovery path (RECOVER=1, attempt and reconcile files, latest_ckpt, n_recoveries) is gone. A copy whose run folder or
#   gates folder an earlier attempt left without final.zip is refused, with the commands that move both aside (never
#   delete); a folder holding final.zip but no lane_done finishes its gates (training is not repeated) only when every
#   artifact and gate pass is as the trainer recorded it at its save (EVIDENCE_PY; Sol code review r3 finding 2), else the
#   copy restarts from its parent;
# - S1-S3 at the milestones are readouts, not stops (plan 4 "Lane checks": the reorder and the teacher change them):
#   recorded in RUN_sK.gates/stop_sK_<step>.readout and checks.jsonl, as the final readout already was. The stops stay:
#   the module pin, the rollout size (2,560) on every milestone and on final.zip, the trunk gate against the start model
#   and update health in the first 500k (shop02_checks.py health applies its rule to START + 500k only). A fired stop
#   ends its own copy only;
# - the deal readout: the lane exports BALATRO_DEAL_LOG=2 (train_ppo_baseline.DEAL_LOG_ENV: each env's first-reset deal
#   and first autoreset deal into RUN_sK/deal_names.txt) and, once every env has both lines, logs them with the expected
#   deals K+80..K+84 and prefix TRAIN{K+80}x and a match or MISMATCH verdict (RUN_sK.gates/deals_sK.readout). A
#   MISMATCH, or no complete record when training ends, is an implementation fault (plan 7; Sol code review r1 finding
#   2): deal_check ends the copy without lane_done, also on a rerun that finds final.zip. It is not a gate (nothing waives
#   it); shop26_stage_c.lane_copy admits a C1 copy only with lane_done and a matching record;
# - DRY=1 prints the exact trainer command line (cmd_of builds it once; the lane runs the same text);
# - the native route only: the NATIVE switch and its --subproc branch are gone (Stage C trains on the native module);
# - check is split into run_check (the exit-4 retry), check (a gate: pass or fire) and readout (S1-S3: record only);
#   the start model's missing or unreadable cases go through refuse() (lane log and stderr);
# - KK_OUT must not hold whitespace (the command is word-split, as shop19's was, which bash 3.2 needs).
# ALLOW_RESTART=1 after a stopped copy and *.waived gate files stay as shop19 had them (each needs an amendment row).
# shop19's header, for the rest:
# shop19 (notes/decisions/rust_port/shop19_plan.md section 2; Sol plan r1): training lane for the plain +1M continuations
# of shop13c_sK/final.zip that separate the PPO seed from the training-deal stream. A copy of scripts/shop18_mac_lanes.sh
# (whose header, and those of shop13, shop12, shop10, shop08 and shop05, describe the rest: the MODULE_SHA256 pin check,
# START per copy from the start zip, TOTAL = START + LANE_STEPS, gates every GATE_EVERY, the untrunk gate against the
# start model, fired gates (RUN_gate_<name>.fired, RUN_sK_stopped_<step>), the lock RUN_sK.lock, kill_tree, lane_done).
set -euo pipefail
set -m                              # job control: the trainer gets its own process group (its forkserver and env
                                    # workers inherit it), so stopping the lane kills the whole tree
cd "$(dirname "$0")/.."
USAGE="usage: shop26c_mac_lanes.sh shop26cp|shop26co|shop26cot|shop26c2{p,o,ot}{1..10} K [K ...]"
RUN=${1:?$USAGE}; shift
[ "$#" -ge 1 ] || { echo "$USAGE"; exit 2; }
case "$RUN" in
  shop26cp|shop26co|shop26cot) ;;
  shop26c2p[1-9]|shop26c2p10|shop26c2o[1-9]|shop26c2o10|shop26c2ot[1-9]|shop26c2ot10) ;;
  *) echo "RUN must be one of shop26cp/shop26co/shop26cot or a seed-slot run shop26c2{p,o,ot}{1..10}"; exit 2 ;;
esac
for k in "$@"; do case "$k" in 1|2|3) ;; *) echo "K must be 1, 2 or 3 (got $k)"; exit 2 ;; esac; done
case "$RUN" in shop26cot|shop26c2ot*) TEACHER=1 ;; *) TEACHER="" ;; esac
if [ -n "$TEACHER" ]; then
  [ -n "${KK_OUT:-}" ] || { echo "KK_OUT is required for the OT arm (the Stage B out root holding KkAO2_tranche/side and KkAO2_rest/side)"; exit 2; }
  [ -d "$KK_OUT" ] || { echo "KK_OUT $KK_OUT is not a directory: refuse to start"; exit 2; }
  case "$KK_OUT" in *[[:space:]]*) echo "KK_OUT must not hold whitespace (the trainer command is word-split)"; exit 2 ;; esac
fi
: "${PY:?PY is required (the Stage C module venv python); it is never defaulted}"
: "${MODULE_SHA256:?MODULE_SHA256 is required (the frozen sha256 of balatro_native/_native.abi3.so)}"
"$PY" -c "import balatro_native" 2> /dev/null || { echo "$PY cannot import balatro_native"; exit 2; }
RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
DRIFT_STATES=runs/jackdaw_0.2.3/drift_states    # recorded once on the official wheel, read on either route
sha_of() { "$PY" -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"; }
SO=$("$PY" -c 'import balatro_native._native as m; print(m.__file__)') || { echo "cannot locate balatro_native._native in $PY"; exit 2; }
GOT=$(sha_of "$SO") || { echo "cannot hash $SO"; exit 2; }
[ "$GOT" = "$MODULE_SHA256" ] || { echo "module $SO sha256 $GOT is not MODULE_SHA256 $MODULE_SHA256: refuse to start"; exit 2; }
PARENT_SHA256_1=164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20   # shop13c_s1/final.zip (plan 4 "Start")
PARENT_SHA256_2=e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02   # shop13c_s2/final.zip
PARENT_SHA256_3=68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce   # shop13c_s3/final.zip
START=""                           # per copy, from its start model (start_of); TOTAL = START + LANE_STEPS
TOTAL=""
PROD_STEPS=1000000                 # the frozen budget (plan 4) and its gate schedule: untrunk and update health at
PROD_GATE_EVERY=250000             # START + 250k, + 500k and + 750k (Sol code review r2 finding 3)
LANE_STEPS=${LANE_STEPS:-$PROD_STEPS}       # LANE_STEPS and GATE_EVERY: smoke only (a shorter run may gate at another
GATE_EVERY=${GATE_EVERY:-$PROD_GATE_EVERY}  # cadence); a full-budget lane runs the production schedule, never an override
case "$LANE_STEPS$GATE_EVERY" in *[!0-9]*) echo "LANE_STEPS and GATE_EVERY must be whole numbers: refuse to start"; exit 2 ;; esac
if [ "$LANE_STEPS" -gt "$PROD_STEPS" ]; then
  echo "LANE_STEPS $LANE_STEPS is above the frozen budget $PROD_STEPS: refuse to start"; exit 2
fi
if [ "$LANE_STEPS" -eq "$PROD_STEPS" ] && [ "$GATE_EVERY" -ne "$PROD_GATE_EVERY" ]; then
  echo "a full-budget lane runs the production gate schedule (every $PROD_GATE_EVERY); GATE_EVERY=$GATE_EVERY is for a short smoke only: refuse to start"; exit 2
fi
case "$RUN" in                     # the family decision that schedules a seed-slot lane (header; r3 finding 5)
  shop26c2*)
    if [ "$LANE_STEPS" -eq "$PROD_STEPS" ] || [ -n "${C2_RECEIPT:-}${C2_RECEIPT_SHA256:-}" ]; then
      if [ -z "${C2_RECEIPT:-}" ] || [ -z "${C2_RECEIPT_SHA256:-}" ]; then
        echo "a full-budget seed-slot lane starts only with its family receipt: C2_RECEIPT (the C2-O eligibility receipt or the approved conditional-C2 amendment) and its logged C2_RECEIPT_SHA256: refuse to start"; exit 2
      fi
      for k in "$@"; do
        "$PY" scripts/shop26_stage_c.py authorize --run "$RUN" --lineage "$k" --receipt "$C2_RECEIPT" \
            --receipt-sha256 "$C2_RECEIPT_SHA256" > /dev/null || { echo "$RUN s$k: the receipt $C2_RECEIPT does not schedule this slot: refuse to start"; exit 2; }
      done
    fi ;;
  *) [ -z "${C2_RECEIPT:-}${C2_RECEIPT_SHA256:-}" ] || { echo "C1 lanes take no receipt: refuse to start"; exit 2; } ;;
esac
ROLLOUT=2560                       # the frozen loaded n_steps x n_envs
DEAL_LOG_N=2                       # deal_names.txt: each env's first reset and its first autoreset
LOG=logs/shop26c/${RUN}_lanes.log
NENVS=${NENVS:-5}
TORCH_THREADS=${TORCH_THREADS:-2}
TRAIN="--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads ${NATIVE_THREADS:-4} --obs-version v2 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs $NENVS --torch-threads $TORCH_THREADS --reseed"
S2ARM=control
seed_of() {                         # seed_of K: the PPO seed (prefix TRAIN{seed}x). C1, every arm: K+80 (prereg 2). A
  local a slot                      # seed-slot run: row (arm, sK, slot) of shop26/stageC/seed_slots.tsv, whose 0-based
  case "$RUN" in                    # index i = arm x 30 + (K-1) x 10 + slot - 1 (arms P, O, OT) gives seed 100 + 5i
    shop26cp|shop26co|shop26cot) echo $(( $1 + 80 )); return ;;
    shop26c2ot*) a=2; slot=${RUN#shop26c2ot} ;;
    shop26c2o*) a=1; slot=${RUN#shop26c2o} ;;
    shop26c2p*) a=0; slot=${RUN#shop26c2p} ;;
  esac
  echo $(( 100 + 5 * (a * 30 + ($1 - 1) * 10 + slot - 1) ))
}
parent_sha_of() { case "$1" in 1) echo "$PARENT_SHA256_1" ;; 2) echo "$PARENT_SHA256_2" ;; 3) echo "$PARENT_SHA256_3" ;; esac; }
arm_args() {                        # arm_args K: the arm's trainer flags (a seed-slot run: its arm's, as C1's)
  case "$RUN" in
    shop26cp|shop26c2p*) echo "--joker-layer record" ;;
    shop26cot|shop26c2ot*) echo "--joker-layer ao1 --shop-teacher $KK_OUT --shop-teacher-lineage s$1" ;;
    shop26co|shop26c2o*) echo "--joker-layer ao1" ;;
  esac
}
keep_args() {                       # keep_args START: newest two, plus the plan's four milestones as absolute steps
  echo "--keep-ckpt 2 --keep-ckpt-at $(( $1 + 250000 )) $(( $1 + 499200 )) $(( $1 + 500000 )) $(( $1 + 750000 ))"
}
cmd_of() {                          # cmd_of K FROM NAME: the trainer's command line (DRY prints it, the lane runs it)
  echo "scripts/train_ppo_baseline.py --init-from $2 $TRAIN $(keep_args "$START") $(arm_args "$1") --timesteps $TOTAL --seed $(seed_of "$1") --run-name $3"
}
mkdir -p logs/shop26c "$RUNS"
export OMP_NUM_THREADS=1            # env workers single-threaded; the learner's threads come from --torch-threads
export BALATRO_DEAL_LOG=$DEAL_LOG_N

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) [$RUN $$] $*" >> "$LOG"; fi; }

refuse() { say "$*"; echo "$*" >&2; exit 1; }   # a refusal: in the lane log and on stderr (the lane's out file)

for k in "$@"; do                   # a fired gate stops its own copy only (gate names carry _sK_)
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
RUNDIR=""                           # the current seed's run folder
# Sol code review r3 finding 2: every artifact is bound to its lane when it is written. The trainer appends each
# milestone zip, its sidecar, final.zip and the teacher log to RUNDIR/artifacts.jsonl with its sha256 at its save
# (train_ppo_baseline.record_artifact); each gate pass records the artifact it checked and that file's sha256. EVIDENCE_PY
# RUNDIR GATES RUN_sK TEACHER checks both against the trainer's lines (every lane-run line names RUN_sK; every milestone
# file and final.zip on disk, and the teacher log once final.zip exists, as recorded at its save; every pass's artifact
# as recorded): exit 0, or 1 with the reason. It runs before a retry that finds final.zip reuses anything, and before
# lane_done is written; a failure is the frozen recovery (restart from the parent), never a repair.
EVIDENCE_PY='import hashlib, json, sys
from pathlib import Path
d, g, run, teacher = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4] == "1"
led = d / "artifacts.jsonl"
if not led.is_file():
    print("no artifacts.jsonl (the trainer records each artifact at its save)")
    sys.exit(1)
rec = {}
for line in led.read_text().splitlines():
    e = json.loads(line)
    if e.get("run") != run:
        print("artifacts.jsonl names run %s, not %s" % (e.get("run"), run))
        sys.exit(1)
    rec[e["file"]] = e["sha256"]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
final = d / "final.zip"
disk = [*(d / "ckpt").glob("ppo_*_steps.zip"), *(d / "ckpt").glob("ppo_*_steps.json"), final,
        *([d / "shop_teacher.jsonl"] if teacher and final.is_file() else [])]
bad = sorted(str(p.relative_to(d)) for p in disk if p.is_file() and rec.get(str(p.relative_to(d))) != sha(p))
for p in sorted(g.glob("*.pass")):
    try:
        x = json.loads(p.read_text())
    except ValueError:
        x = {}
    if x != {"waived": True} and (not x.get("artifact") or rec.get(x["artifact"]) != x.get("sha256")):
        bad.append(p.name)
if bad:
    print("not as the trainer recorded them at their save (artifacts.jsonl): " + " ".join(bad))
    sys.exit(1)'

restart_fault() {                   # restart_fault K REASON: no lane_done; the frozen recovery is a restart from the parent
  local stamp name="${RUN}_s$1"
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  refuse "FAULT $name: $2 (Sol code review r3 finding 2); no lane_done: the lane restarts from its parent with the same seeds and never reuses this folder (prereg 6). Log the crash row, move both aside (never delete): mv $RUNDIR $RUNS/${name}_interrupted_$stamp; mv $RUNDIR.gates $RUNS/${name}_interrupted_$stamp.gates; then rerun"
}

evidence() {                        # evidence K: the artifacts and gate passes against the trainer's artifacts.jsonl
  local out
  out=$($PY -c "$EVIDENCE_PY" "$RUNDIR" "$GATES" "${RUN}_s$1" "${TEACHER:-0}") || restart_fault "$1" "$out"
}

pass_record() { "$PY" -c 'import hashlib, json, sys
print(json.dumps({"artifact": sys.argv[2], "sha256": hashlib.sha256(open(sys.argv[1] + "/" + sys.argv[2], "rb").read()).hexdigest()}))' "$RUNDIR" "$1"; }

run_check() {                      # run_check CMD...: the check's output; exit 4 (records not flushed yet) is retried
  local rc tries=0 out              # for up to 60 min; prints the output and returns the check's last exit code
  while :; do
    rc=0
    out=$("$@" 2>> "logs/shop26c/checks.err") || rc=$?
    if [ "$rc" -ne 4 ]; then break; fi
    tries=$((tries + 1))
    if [ "$tries" -gt 60 ]; then say "check $*: records still not flushed after 60 min"; exit 1; fi
    nap 60
  done
  echo "$out"
  return "$rc"
}

check() {                           # check NAME ARTIFACT CMD...: 0 passes; 3 fires (returns 3); anything else is a
  local name=$1 art=$2 out want rc=0; shift 2   # broken check and stops the lane. ARTIFACT: the file the check reads,
  want=$(pass_record "$art") || { say "cannot hash $RUNDIR/$art"; exit 1; }   # relative to RUNDIR; the pass records it
  if [ -e "$GATES/$name.pass" ]; then             # with its sha256, and is reused only for that same file
    case "$(cat "$GATES/$name.pass")" in "$want"|'{"waived": true}') return 0 ;; esac
    restart_fault "$LANE_K" "gate pass $name was written for another $art than the one in $RUNDIR"
  fi
  if [ -e "$RUNS/${RUN}_gate_$name.waived" ]; then say "check $name waived"; echo '{"waived": true}' > "$GATES/$name.pass"; return 0; fi
  out=$(run_check "$@") || rc=$?
  echo "$out" >> logs/shop26c/checks.jsonl
  if [ "$rc" -eq 0 ]; then say "check $name passes"; echo "$want" > "$GATES/$name.pass"; return 0; fi
  if [ "$rc" -eq 3 ]; then fire "$name" "$out"; return 3; fi
  say "check $name broken (exit $rc): $out"; exit 1
}

readout() {                         # readout NAME CMD...: S1-S3, a readout and never a stop; its JSON line and exit code
  local name=$1 out rc=0; shift     # go to GATES/NAME.readout and checks.jsonl
  if [ -e "$GATES/$name.readout" ]; then return 0; fi
  out=$(run_check "$@") || rc=$?
  echo "$out" >> logs/shop26c/checks.jsonl
  { echo "$out"; echo "exit $rc"; } > "$GATES/$name.readout"
  say "$name readout (not a gate): exit $rc, recorded in $GATES/$name.readout"
}

deal_readout() {                    # deal_readout K DIR: once every env has its first-reset and first-autoreset lines,
  local k=$1 dir=$2 out             # log them against K+80..K+84 and TRAIN{K+80}x; 0 when the record matches, 2 when
  if [ -e "$GATES/deals_s$k.readout" ]; then   # it does not, 1 while incomplete (read from the file on every call)
    if grep -q '"match": true' "$GATES/deals_s$k.readout"; then return 0; fi
    return 2
  fi
  [ -e "$dir/deal_names.txt" ] || return 1
  out=$($PY -c 'import json, re, sys
seed, n = int(sys.argv[2]), int(sys.argv[3])
first, auto = {}, {}
for line in open(sys.argv[1]):
    m = re.match(r"env (\d+) deal (\d+) (\S+) \((first reset|autoreset),", line)
    if m:
        (first if m.group(4) == "first reset" else auto).setdefault(int(m.group(1)), m.group(3))
if len(first) < n or len(auto) < n:
    sys.exit(1)
want = {i: str(seed + i) for i in range(n)}
prefix = f"TRAIN{seed}x"
ok = all(first.get(i) == want[i] and auto.get(i, "").startswith(f"{prefix}{i}_") for i in range(n))
print(json.dumps({"first_reset": first, "first_autoreset": auto, "want_first_reset": want, "want_prefix": prefix,
                  "match": ok}, sort_keys=True))' "$dir/deal_names.txt" "$(seed_of "$k")" "$NENVS") || return 1
  echo "$out" > "$GATES/deals_s$k.readout"
  case "$out" in *'"match": true'*) say "deals s$k match: $out"; return 0 ;; *) say "deals s$k MISMATCH: $out"; return 2 ;; esac
}

deal_check() {                      # deal_check K DIR END: a mismatched first-deal record (or, at END=1, none) is an
  local rc=0                        # implementation fault (plan 7): the copy ends here, without lane_done (the EXIT
  deal_readout "$1" "$2" || rc=$?   # trap stops the trainer); never a gate, so nothing can waive it
  if [ "$rc" -eq 2 ] || { [ "$rc" -eq 1 ] && [ "$3" = 1 ]; }; then
    say "FAULT ${RUN}_s$1: first-reset deals $(seed_of "$1")..$(( $(seed_of "$1") + NENVS - 1 )) and prefix TRAIN$(seed_of "$1")x not confirmed ($([ "$rc" -eq 2 ] && echo "mismatch: $GATES/deals_s$1.readout" || echo "no complete record in $2/deal_names.txt")); no lane_done (plan section 7)"
    echo "FAULT ${RUN}_s$1: first-deal record (see $LOG)" >&2
    exit 1
  fi
}

# lane_record K DIR NEED...: the completion record, written last and atomically as GATES/lane_done (Sol code review r2,
# round 1 finding 4): the copy (run, lineage, seed, start), its budget and gate cadence, the sha256 of the trainer
# manifest, the trainer's artifacts.jsonl, final.zip, the +500k milestone and its sidecar, the teacher log (OT), and of
# every gate record NEED (each pass names the artifact it checked and its sha256) plus the
# first-deal readout; gates waived by an amendment are listed. A missing record, or at full budget a missing milestone,
# sidecar or teacher log, leaves no lane_done. Admission (shop26_stage_c.lane_copy) and the probe gates check the files
# they read against this record.
lane_record() {
  local k=$1 dir=$2 out rc=0
  shift 2
  out=$($PY -c 'import hashlib, json, os, sys
from pathlib import Path
d, g, run = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
k, seed, start, steps, every = (int(x) for x in sys.argv[4:9])
teacher, receipt, need = sys.argv[9] == "1", sys.argv[10], sys.argv[11:]
m = start + 500000
extra = [f"ckpt/ppo_{m}_steps.zip", f"ckpt/ppo_{m}_steps.json", *(["shop_teacher.jsonl"] if teacher else [])]
want = ["manifest.json", "artifacts.jsonl", "final.zip", *(extra if steps == 1000000 else [f for f in extra if (d / f).is_file()])]
gates = [*need, f"deals_s{k}.readout"]
missing = [f for f in want if not (d / f).is_file()] + [f for f in gates if not (g / f).is_file()]
if missing:
    print("missing: " + " ".join(missing))
    sys.exit(1)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rec = {"tool": "shop26 stage C lane record", "run": run, "lineage": k, "seed": seed, "start": start, "lane_steps": steps,
       "gate_every": every, "files": {f: sha(d / f) for f in want}, "gates": {f: sha(g / f) for f in gates},
       "waived": sorted(f for f in need if f.endswith(".pass") and (d.parent / f"{run}_gate_{f[:-5]}.waived").is_file()),
       "receipt": {"sha256": receipt} if receipt else None}
(g / "lane_done.tmp").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
os.replace(g / "lane_done.tmp", g / "lane_done")
print("final.zip " + rec["files"]["final.zip"])' "$dir" "$GATES" "$RUN" "$k" "$(seed_of "$k")" "$START" "$LANE_STEPS" \
      "$GATE_EVERY" "$TEACHER" "${C2_RECEIPT_SHA256:-}" "$@") || rc=$?
  if [ "$rc" -ne 0 ]; then say "${RUN}_s$k: no lane_done ($out)"; exit 1; fi
  say "${RUN}_s$k completion record: $out"
}

drift() {                           # drift K MODEL TAG: monitoring only, never stops the lane
  [ -e "$DRIFT_STATES/s$1.npz" ] || return 0
  $PY scripts/hand_drift.py --model "$2" --k "$1" --out "logs/shop26c/drift_${RUN}_s$1_$3.json" \
      >> logs/shop26c/drift.log 2>&1 || say "drift readout s$1 $3 failed (monitoring only)"
}

gates_at() {                        # gates_at K STEP ZIP: the run's gates for one model; 3 if one fired
  local k=$1 step=$2 ck=$3 base="$RUNS/shop13c_s$1/final.zip" dir="$RUNS/${RUN}_s$1"
  check "untrunk_s${k}_$step" "${ck#"$dir"/}" $PY scripts/shop02_checks.py untrunk "$base" "$ck" || return 3
  check "health_s${k}_$step" "ckpt/ppo_${step}_steps.json" $PY scripts/shop02_checks.py health "$dir" "$step" "$START" || return 3
  if [ ! -e "$GATES/drift_$step.done" ]; then drift "$k" "$ck" "$step"; touch "$GATES/drift_$step.done"; fi
  readout "stop_s${k}_$step" $PY scripts/shop02_checks.py stop "$dir" "$step" "$START" --s2-noswap "$S2ARM"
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
      fire "rollout_s${k}_$n" "$z: loaded n_steps x n_envs $got is not $ROLLOUT"
      stop_seed "${RUN}_s$k" "$dir" "$n"
    fi
  done
}

train() {                           # train K: one seed under the watcher
  local k=$1 name="${RUN}_s$1" dir="$RUNS/${RUN}_s$1" base="$RUNS/shop13c_s$1/final.zip" how t got stamp cmd
  if [ -e "$dir.gates/lane_done" ]; then say "$name done: skip"; return 0; fi
  if compgen -G "$RUNS/${name}_stopped_*" > /dev/null && [ -z "${ALLOW_RESTART:-}" ]; then
    say "$name has a stopped folder: not trained again without ALLOW_RESTART=1 and an amendment row"; exit 1
  fi
  [ -e "$base" ] || refuse "start model $base missing"
  got=$(sha_of "$base") || refuse "cannot hash $base"
  [ "$got" = "$(parent_sha_of "$k")" ] || refuse "$name: start model $base sha256 $got is not the pinned $(parent_sha_of "$k") (plan 4 \"Start\"): refuse to start"
  if [ -e "$dir/final.zip" ]; then how=final
  elif [ -e "$dir" ] || [ -e "$dir.gates" ]; then  # no resume: a restart begins from the parent in a new folder
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    refuse "$name: an earlier attempt left $dir or $dir.gates without final.zip; the lane restarts from its parent with the same seeds and never resumes (prereg 6). Log the crash row, move both aside (never delete): mv $dir $RUNS/${name}_interrupted_$stamp; mv $dir.gates $RUNS/${name}_interrupted_$stamp.gates; then rerun"
  else how=fresh
  fi
  START=$(start_of "$base") || refuse "cannot read the step counter of $base"
  TOTAL=$((START + LANE_STEPS))
  cmd=$(cmd_of "$k" "$base" "$name")
  if [ -n "${DRY:-}" ]; then
    case $how in
      fresh) echo "next train $name: BALATRO_DEAL_LOG=$DEAL_LOG_N $PY $cmd" ;;
      final) echo "next final gates $name" ;;
    esac
    exit 0
  fi
  if ! mkdir "$RUNS/$name.lock" 2>/dev/null; then
    say "$name locked by another lane (pid $(cat "$RUNS/$name.lock/pid" 2>/dev/null)): skip"; return 0
  fi
  echo $$ > "$RUNS/$name.lock/pid"
  TRAINER=""
  TLOG="logs/shop26c/$name.log"
  trap 'if [ -n "$TRAINER" ]; then kill_tree "$TRAINER"; fi; unlock "'"$name"'"' EXIT
  trap 'exit 130' INT TERM
  mkdir -p "$dir.gates"
  GATES="$dir.gates"
  RUNDIR="$dir"
  LANE_K=$k
  if [ "$how" = final ]; then evidence "$k"; fi   # a retry reuses nothing the trainer did not record (r3 finding 2)
  if [ "$how" = fresh ]; then
    say "start train $name from $base (sha256 $got) to $TOTAL: $cmd"
    $PY $cmd >> "$TLOG" 2>&1 &
    TRAINER=$!
  fi
  local required=""                 # the milestone gates this run must pass: the production schedule at full budget,
  if [ "$LANE_STEPS" -eq "$PROD_STEPS" ]; then    # else (a smoke) every cadence target at or below TOTAL
    required="$((START + 250000)) $((START + 500000)) $((START + 750000))"
  else
    for t in $((START + GATE_EVERY)) $((START + 2 * GATE_EVERY)) $((START + 3 * GATE_EVERY)); do
      if [ "$t" -le "$TOTAL" ]; then required="$required $t"; fi
    done
  fi
  for t in $required; do
    while [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; do
      deal_check "$k" "$dir" 0
      if [ -z "$TRAINER" ] || ! kill -0 "$TRAINER" 2>/dev/null; then break; fi
      nap 60
    done
    if [ ! -e "$dir/ckpt/ppo_${t}_steps.json" ]; then    # fail closed: a required gate that cannot run is not a pass
      say "$name: no checkpoint at required milestone $t; its gates cannot run"; exit 1
    fi
    check_rollouts "$k" "$dir"
    gates_at "$k" "$t" "$dir/ckpt/ppo_${t}_steps.zip" || stop_seed "$name" "$dir" "$t"
  done
  if [ -n "$TRAINER" ]; then
    if ! wait "$TRAINER"; then say "train $name exited with an error: see $TLOG"; exit 1; fi
    TRAINER=""
  fi
  [ -e "$dir/final.zip" ] || { say "$name: no final.zip after training"; exit 1; }
  deal_check "$k" "$dir" 1           # also on a rerun that finds final.zip: no lane_done without a matching record
  say "trained $name: $(tail -n 1 "$TLOG" 2>/dev/null)"
  check_rollouts "$k" "$dir"        # every milestone checkpoint and final.zip
  check "untrunk_s${k}_final" final.zip $PY scripts/shop02_checks.py untrunk "$base" "$dir/final.zip" || stop_seed "$name" "$dir" final
  if [ ! -e "$GATES/drift_final.done" ]; then drift "$k" "$dir/final.zip" final; touch "$GATES/drift_final.done"; fi
  readout "stop_s${k}_final" $PY scripts/shop02_checks.py stop "$dir" "$TOTAL" "$START" --s2-noswap "$S2ARM"
  local g need=""                   # lane_done only with every required gate's pass record and every readout record
  for t in $required final; do
    for g in untrunk health; do
      if [ "$t" = final ] && [ "$g" != untrunk ]; then continue; fi
      need="$need ${g}_s${k}_$t.pass"
    done
    need="$need stop_s${k}_$t.readout"
  done
  evidence "$k"                     # every artifact and pass as the trainer recorded it, then the completion record
  lane_record "$k" "$dir" $need
  unlock "$name"
  trap - EXIT INT TERM
  say "done $name"
}

for k in "$@"; do train "$k"; done
say "lane finished: $RUN seeds $*"
