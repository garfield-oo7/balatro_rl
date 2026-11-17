#!/usr/bin/env bash
# Run the port's gate suite on the MacBook in parallel shards (owner, 9 Nov: use the Mac for heavy runs).
#
# From the Linux worktree:
#   rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=runs/ ./ mac:jru/wt/
#   git rev-parse HEAD | ssh mac 'cat > ~/jru/wt/COMMIT'
#   ssh mac 'bash ~/jru/wt/notes/decisions/rust_port/mac_gate.sh 8'
# Logs:     ~/jru/gate/<commit>/shard_<k>.log on the Mac
# Summary:  ~/jru/gate/<commit>/SUMMARY
#
# Test data lives in ~/jru/tmpdata; /tmp/jru is a symlink to it, recreated here after a reboot. JRU_GATE=1 makes a
# skipped gate test fail (tests/conftest.py). Files are dealt round-robin to N shards, largest first, so the shards
# finish at about the same time. Each shard is one pytest process with OMP_NUM_THREADS=1.
set -euo pipefail
N=${1:-8}
WT=~/jru/wt
PY=~/jru/venvs/py-rust023/bin/python
PY42=~/jru/venvs/py-42404f6/bin/python
[ -L /tmp/jru ] || { [ -e /tmp/jru ] && { echo "/tmp/jru exists and is not a link" >&2; exit 2; }; ln -s ~/jru/tmpdata /tmp/jru; }
C=$(cut -c1-12 "$WT/COMMIT")
OUT=~/jru/gate/$C
mkdir -p "$OUT"
cd "$WT"
FILES=$(ls -S tests/test_rs_*.py tests/test_fast_enumeration.py)
pids=()
for k in $(seq 0 $((N - 1))); do
  sel=$(echo "$FILES" | awk -v n="$N" -v k="$k" 'NR % n == k')
  # shellcheck disable=SC2086
  ( OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 JRU_GATE=1 JRU_P1_STRICT=1 JRU_RUNS=~/personal_projects/balatro_rl/runs \
      "$PY" -m pytest -q -p no:cacheprovider -rfEs $sel > "$OUT/shard_$k.log" 2>&1; echo "exit $?" >> "$OUT/shard_$k.log" ) &
  pids+=($!)
done
( OMP_NUM_THREADS=1 "$PY42" -m pytest -q -p no:cacheprovider tests/parity/check_convert.py > "$OUT/check_convert.log" 2>&1; \
  echo "exit $?" >> "$OUT/check_convert.log" ) &
pids+=($!)
for p in "${pids[@]}"; do wait "$p" || true; done
{
  echo "commit $(cat "$WT/COMMIT")  shards $N  $(date)"
  for f in "$OUT"/shard_*.log "$OUT/check_convert.log"; do echo "$(basename "$f"): $(grep -E '[0-9]+ (passed|failed)' "$f" | tail -1)"; done
  echo "--- failures / errors / skips"
  grep -hE '^(FAILED|ERROR|SKIPPED)' "$OUT"/*.log || echo "none"
  python3 - "$OUT" <<'EOF'
import re, sys, glob
tot = {}
for f in glob.glob(sys.argv[1] + "/shard_*.log"):
    line = [l for l in open(f) if re.search(r"\d+ (passed|failed)", l)]
    for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?)", line[-1] if line else ""):
        tot[k] = tot.get(k, 0) + int(n)
print("TOTAL", tot)
EOF
} > "$OUT/SUMMARY"
cat "$OUT/SUMMARY"
