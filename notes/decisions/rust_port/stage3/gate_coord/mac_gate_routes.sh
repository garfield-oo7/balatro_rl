#!/usr/bin/env bash
# Coordinator: Mac gate after the score API fold-in, on both routes, at most 7 processes (6 shards + check_convert).
# route dict: official 0.2.3 wheel (py-rust023), every test_rs_*.py + test_fast_enumeration.py minus test_rs_score_api.py
# route api:  patched wheel (py-rust023-sapi-patched), BALATRO_SCORE_ROUTE=api, same files minus test_rs_first_campaign.py
#             (official-wheel-only by design)
# Usage: bash mac_gate_routes.sh <dict|api> [N]
set -euo pipefail
ROUTE=$1; N=${2:-6}
WT=~/jru/wt_coord
case $ROUTE in
  dict) PY=~/jru/venvs/py-rust023/bin/python; EXTRA="";;
  api)  PY=~/jru/venvs/py-rust023-sapi-patched/bin/python; EXTRA="BALATRO_SCORE_ROUTE=api";;
  *) echo "route?" >&2; exit 2;;
esac
PY42=~/jru/venvs/py-42404f6/bin/python
[ -L /tmp/jru ] || { [ -e /tmp/jru ] && { echo "/tmp/jru exists and is not a link" >&2; exit 2; }; ln -s ~/jru/tmpdata /tmp/jru; }
C=$(cut -c1-12 "$WT/COMMIT")
OUT=~/jru/gate_coord/$C/$ROUTE
mkdir -p "$OUT"
cd "$WT"
FILES=$(ls -S tests/test_rs_*.py tests/test_fast_enumeration.py)
# test_rs_score_api.py needs the patched wheel (skips, so fails under JRU_GATE, on the official one)
[ "$ROUTE" = dict ] && FILES=$(echo "$FILES" | grep -v test_rs_score_api.py)
[ "$ROUTE" = api ] && FILES=$(echo "$FILES" | grep -v test_rs_first_campaign.py)
"$PY" -c "import importlib.metadata as m; print('jackdaw', m.version('jackdaw'))" > "$OUT/version.txt"
pids=()
for k in $(seq 0 $((N - 1))); do
  sel=$(echo "$FILES" | awk -v n="$N" -v k="$k" 'NR % n == k')
  # shellcheck disable=SC2086
  ( env $EXTRA OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 JRU_GATE=1 JRU_P1_STRICT=1 JRU_RUNS=~/personal_projects/balatro_rl/runs \
      "$PY" -m pytest -q -p no:cacheprovider -rfEs $sel > "$OUT/shard_$k.log" 2>&1; echo "exit $?" >> "$OUT/shard_$k.log" ) &
  pids+=($!)
done
if [ "$ROUTE" = dict ]; then
  ( OMP_NUM_THREADS=1 "$PY42" -m pytest -q -p no:cacheprovider tests/parity/check_convert.py > "$OUT/check_convert.log" 2>&1; \
    echo "exit $?" >> "$OUT/check_convert.log" ) &
  pids+=($!)
fi
for p in "${pids[@]}"; do wait "$p" || true; done
LOGS=$(ls "$OUT"/shard_*.log "$OUT"/check_convert.log 2>/dev/null || true)
{
  echo "commit $(cat "$WT/COMMIT") route $ROUTE $(cat "$OUT/version.txt") shards $N $(date)"
  for f in $LOGS; do echo "$(basename "$f"): $(grep -E '[0-9]+ (passed|failed)' "$f" | tail -1)"; done
  echo "--- failures / errors / skips"
  grep -hE '^(FAILED|ERROR|SKIPPED)' $LOGS || echo "none"
  python3 - $LOGS <<'PY'
import re, sys
tot = {}
for f in sys.argv[1:]:
    line = [l for l in open(f) if re.search(r"\d+ (passed|failed)", l)]
    if not line: tot["no_result_files"] = tot.get("no_result_files", 0) + 1
    for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?)", line[-1] if line else ""):
        tot[k] = tot.get(k, 0) + int(n)
print("TOTAL", tot)
PY
} > "$OUT/SUMMARY"
cat "$OUT/SUMMARY"
