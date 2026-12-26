#!/bin/bash
# Score v3_synergy_stack on V3_DEV (1,000 deals/copy, exact-FP32 --fast-amx, joker-order check on).
# Scores final.zip (200M) AND 100M / 150M milestones; enforces extended 2026-12-27 morning cutoff (11:29 SGT -> dead < 11:30 SGT)
# and standard 23:00-08:00 SGT (07:59 SGT -> dead < 08:00 SGT) on all other dates. V3_CONF_1 and V3_CONF_2 stay strictly untouched.
# Exit codes: 0 = final + 100m + 150m all .VALID; 98 = deferred at compute-window cutoff (resumable); non-zero = failure.
# usage: eval_batch.sh BATCH
set -u
B=$1
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4)
cd "$J/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
export PYTHONPATH="$J/run/native/python"
PY=".venvs/py-j130-fast/bin/python"

is_ext_morning() {
  local d hm
  d=$(TZ=Asia/Singapore date +%Y-%m-%d)
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  [ "$d" = "2026-12-27" ] && [ "$hm" -lt 1200 ]
}

check_window() {
  [ "${ALLOW_DAYTIME_OVERRIDE:-0}" = "1" ] && return 0
  local sgt_hm
  sgt_hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  if is_ext_morning; then
    if [ "$sgt_hm" -ge 1128 ]; then
      echo "REFUSING TO EVAL $B outside approved 2026-12-27 extended eval window (< 11:28 SGT, hard cutoff 11:30 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
      return 98
    fi
  else
    if [ "$sgt_hm" -ge 758 ] && [ "$sgt_hm" -lt 2300 ]; then
      echo "REFUSING TO EVAL $B outside approved 23:00-07:58 SGT eval start window (hard cutoff 08:00 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
      return 98
    fi
  fi
  return 0
}
check_window || exit 98

run_eval_with_deadline() {
  local log_file=$1
  shift
  check_window || return 98
  local flag_file="${log_file}.WINDOW_CUTOFF"
  rm -f "$flag_file"
  "$PY" -c 'import os, sys; os.setsid(); os.execv(sys.argv[1], sys.argv[1:])' "$PY" "$@" > "$log_file" 2>&1 &
  local ep=$!
  local wp=""
  if [ "${ALLOW_DAYTIME_OVERRIDE:-0}" != "1" ]; then
    (
      while kill -0 "$ep" 2>/dev/null; do
        sgt_hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
        local hit=0
        if is_ext_morning; then
          [ "$sgt_hm" -ge 1129 ] && hit=1
        else
          [ "$sgt_hm" -ge 759 ] && [ "$sgt_hm" -lt 2300 ] && hit=1
        fi
        if [ "$hit" -eq 1 ]; then
          echo "WINDOW_CUTOFF $(date -u +%FT%TZ) SGT $(TZ=Asia/Singapore date +%H:%M:%S)" > "$flag_file"
          kill -TERM -- "-$ep" 2>/dev/null || kill -TERM "$ep" 2>/dev/null
          sleep 10
          kill -KILL -- "-$ep" 2>/dev/null || kill -KILL "$ep" 2>/dev/null
          exit 0
        fi
        sleep 5
      done
    ) &
    wp=$!
  fi
  local rc=0
  wait "$ep" || rc=$?
  if [ -f "$flag_file" ]; then
    [ -n "$wp" ] && wait "$wp" 2>/dev/null
    kill -KILL -- "-$ep" 2>/dev/null || true
    echo "$(date -u +%FT%TZ) EVAL_WINDOW_CUTOFF $B ($(cat "$flag_file"))" | tee -a logs/supervisor.log
    return 98
  fi
  [ -n "$wp" ] && kill "$wp" 2>/dev/null && wait "$wp" 2>/dev/null
  return "$rc"
}

# Pre-flight: verify isolated 3-way native extension loads from $J/run/native/python and supports all 3 flags.
"$PY" - "$J/run/native/python" <<'PYEOF' || { echo "FATAL: isolated 3-way balatro_native extension check failed" >&2; exit 2; }
import pathlib, sys
import balatro_native as bn
import balatro_native._native as nat
expected = pathlib.Path(sys.argv[1]).resolve() / "balatro_native"
actual = pathlib.Path(nat.__file__).resolve().parent
assert actual == expected, f"Loaded _native from {actual}, expected isolated {expected}"
e = bn.NativeEnv(obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
                 shop_actions=True, max_steps=100, reward_mode="v3", shop_visit_cap=30,
                 joker_moves=True, tarot_steps=True, hand_moves=True)
assert e.joker_moves and e.tarot_steps and e.hand_moves, "NativeEnv did not enable all 3 synergy flags"
PYEOF

RUN="v3_${ARM}"; R=runs/jackdaw_1.3.0
L="logs/$B"; mkdir -p "$L"
MODELS=""; for K in $SEEDS; do m="$R/${RUN}_s$K/final.zip"; [ -f "$m" ] || { echo "missing $m"; exit 1; }; MODELS="$MODELS $m"; done
set -- $SEEDS
FIRST_S=$1; LAST_S=${!#}
OUT="eval/${RUN}_s${FIRST_S}-${LAST_S}_${B}_dev"
N=$($PY scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); N=${N:-9}; [ "$N" -gt 12 ] && N=12
W=$(( N / 3 * 3 )); [ "$W" -lt 3 ] && W=3; C=$(( W / 3 ))
E="$L/eval_${RUN}_$(echo $SEEDS | tr -d ' ')"

if [ -f "$OUT.VALID" ]; then
  echo "$(date -u +%FT%TZ) EVAL_SKIP_VALID $B final ($OUT.VALID already exists)" | tee -a logs/supervisor.log
else
  rm -f "$OUT.VALID"
  echo "$(date -u +%FT%TZ) EVAL $B block=V3_DEV models=[$MODELS] workers=$W chunks=$C PYTHONPATH=$PYTHONPATH $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
  run_eval_with_deadline "$E.log" scripts/v3_eval.py --models $MODELS --block V3_DEV --out "$OUT" --workers "$W" --chunks "$C" --fast-amx
  erc=$?
  if [ "$erc" -eq 98 ]; then
    exit 98
  elif [ "$erc" -ne 0 ]; then
    echo "EVAL_FAIL $B (rc=$erc)" | tee -a logs/supervisor.log
    exit 1
  fi
  $PY scripts/ao_check.py "$OUT" > "${E}_ao_check.txt" 2>&1; ao=$?
  $PY scripts/panel_valid.py "$OUT" --run "$RUN" --seeds $SEEDS > "${E}_panel_valid.txt" 2>&1; pv=$?
  $PY scripts/finalize_panel.py "$OUT" > "${E}_finalize.txt" 2>&1; fz=$?
  $PY scripts/v3_eval.py --summary-only "$OUT" > "${E}_summary.txt" 2>&1; sm=$?
  echo "$(date -u +%FT%TZ) EVAL_DONE $B ao_check=$ao panel_valid=$pv finalize=$fz summary=$sm" | tee -a logs/supervisor.log
  rm -f "$OUT.VALID"
  if [ $ao -ne 0 ] || [ $pv -ne 0 ] || [ $fz -ne 0 ] || [ $sm -ne 0 ]; then
    exit 1
  fi
  echo "seeds=$SEEDS ao_check=0 panel_valid=0 finalize=0 summary=0 $(date -u +%FT%TZ)" > "$OUT.VALID"
fi

find_milestone_ckpt() {
  local run_dir=$1 target=$2
  $PY - "$run_dir" "$target" <<'PYEOF'
import re, sys
from pathlib import Path
rd = Path(sys.argv[1]) / "ckpt"
target = int(sys.argv[2])
best = None
if rd.is_dir():
    for p in rd.glob("ppo_*_steps.zip"):
        m = re.fullmatch(r"ppo_(\d+)_steps\.zip", p.name)
        if not m:
            continue
        step = int(m.group(1))
        if abs(step - target) <= 2_000_000:
            cand = (abs(step - target), step, str(p))
            if best is None or cand < best:
                best = cand
if best is None:
    raise SystemExit(1)
print(best[2])
PYEOF
}

for PAIR in "100m:100000000" "150m:150000000"; do
  M_LABEL="${PAIR%%:*}"
  M_TARGET="${PAIR##*:}"
  M_OUT="eval/${RUN}_s${FIRST_S}-${LAST_S}_${B}_${M_LABEL}_dev"
  M_E="$L/eval_${RUN}_${M_LABEL}"
  if [ -f "$M_OUT.VALID" ]; then
    echo "$(date -u +%FT%TZ) MILESTONE_SKIP_VALID $B $M_LABEL ($M_OUT.VALID already exists)" | tee -a logs/supervisor.log
    continue
  fi
  if ! check_window; then
    echo "$(date -u +%FT%TZ) MILESTONE_DEFERRED_WINDOW $B $M_LABEL (outside compute window)" | tee -a logs/supervisor.log
    exit 98
  fi
  M_MODELS=""
  for K in $SEEDS; do
    ck=$(find_milestone_ckpt "$R/${RUN}_s$K" "$M_TARGET") || {
      echo "$(date -u +%FT%TZ) MILESTONE_MISSING $B $M_LABEL s$K" | tee -a logs/supervisor.log
      exit 1
    }
    M_MODELS="$M_MODELS $ck"
  done
  rm -f "$M_OUT.VALID"
  echo "$(date -u +%FT%TZ) EVAL_MILESTONE $B $M_LABEL block=V3_DEV models=[$M_MODELS] workers=$W chunks=$C $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
  run_eval_with_deadline "$M_E.log" scripts/v3_eval.py --models $M_MODELS --block V3_DEV --out "$M_OUT" --workers "$W" --chunks "$C" --fast-amx
  merc=$?
  if [ "$merc" -eq 98 ]; then
    echo "$(date -u +%FT%TZ) MILESTONE_DEFERRED_WINDOW $B $M_LABEL (hit cutoff during eval)" | tee -a logs/supervisor.log
    exit 98
  elif [ "$merc" -ne 0 ]; then
    echo "$(date -u +%FT%TZ) MILESTONE_EVAL_FAIL $B $M_LABEL (rc=$merc)" | tee -a logs/supervisor.log
    exit 1
  fi
  $PY scripts/ao_check.py "$M_OUT" > "${M_E}_ao_check.txt" 2>&1; mao=$?
  $PY scripts/finalize_panel.py "$M_OUT" > "${M_E}_finalize.txt" 2>&1; mfz=$?
  $PY scripts/v3_eval.py --summary-only "$M_OUT" > "${M_E}_summary.txt" 2>&1; msm=$?
  $PY - "$M_OUT" "$SEEDS" > "${M_E}_panel_valid.txt" 2>&1 <<'PYEOF'; mpv=$?
import gzip, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import v3_eval as ve
out = Path(sys.argv[1])
seeds = sys.argv[2].split()
pin = json.loads((out / "v3_eval.json").read_text())
gz, raw = out / "results.json.gz", out / "results.json"
data = json.loads(gzip.open(gz, "rt", encoding="utf-8").read() if gz.is_file() else raw.read_text(encoding="utf-8"))
summary = ve.summarize(data)
assert pin.get("block") == "V3_DEV" and pin.get("n") == 1000, f"Bad pin: {pin.get('block')} n={pin.get('n')}"
assert len(summary["copies"]) == len(seeds), f"Expected {len(seeds)} copies, got {list(summary['copies'])}"
for name, c in summary["copies"].items():
    assert c["games"] == 1000 and c["dead_ends"] == 0 and c["masked_taken"] == 0 and c["truncations"] == 0, f"Bad copy {name}: {c}"
    mp = Path(pin["copies"][name]["model"]).expanduser()
    assert mp.is_file(), f"Missing model {mp}"
    got = hashlib.sha256(mp.read_bytes()).hexdigest()
    assert got == pin["copies"][name]["model_sha256"], f"SHA mismatch on {name}"
print(f"OK milestone {out}: {len(seeds)} copies x 1000 V3_DEV deals")
PYEOF
  echo "$(date -u +%FT%TZ) MILESTONE_DONE $B $M_LABEL ao_check=$mao panel_valid=$mpv finalize=$mfz summary=$msm" | tee -a logs/supervisor.log
  if [ $mao -ne 0 ] || [ $mpv -ne 0 ] || [ $mfz -ne 0 ] || [ $msm -ne 0 ]; then
    exit 1
  fi
  echo "seeds=$SEEDS milestone=$M_LABEL ao_check=0 panel_valid=0 finalize=0 summary=0 $(date -u +%FT%TZ)" > "$M_OUT.VALID"
done

exit 0
