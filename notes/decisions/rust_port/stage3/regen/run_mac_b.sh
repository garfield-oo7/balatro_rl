#!/usr/bin/env bash
# Stage 3 steps 8-9 data (builder B) on the MacBook: two lanes, one process each (builder B's share: 2 processes).
# From the Linux worktree (builder B's own mirror, never ~/jru/wt):
#   rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=runs/ ./ mac:jru/wt_B/
#   echo "<head>-s3b89" | ssh mac 'cat > ~/jru/wt_B/COMMIT'
#   ssh mac 'mkdir -p ~/jru/s3B && nohup bash ~/jru/wt_B/notes/decisions/rust_port/stage3/regen/run_mac_b.sh > ~/jru/s3B/run.log 2>&1 &'
# Output: ~/jru/tmpdata/stage3_players/<tag>/s<seed>.{jsonl.gz,npz} (= /tmp/jru/stage3_players on the Mac)
# Logs:   ~/jru/s3B/<lane>.log.  Seeds: 793001-793999 only (builder B's sub-block; sub-ranges in MANIFEST_B.json).
set -uo pipefail
WT=~/jru/wt_B
PY42=~/jru/venvs/py-42404f6/bin/python
[ -L /tmp/jru ] || { [ -e /tmp/jru ] && { echo "/tmp/jru exists and is not a link" >&2; exit 2; }; ln -s ~/jru/tmpdata /tmp/jru; }
O=/tmp/jru/stage3_players
L=~/jru/s3B
mkdir -p "$O" "$L"
PP="$WT/notes/decisions/rust_port/stage3/regen/players_py.py"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$WT"
pp() { echo "== $(date +%T) $*"; "$PY42" "$PP" "$@"; }
lane1() {   # 2.2: lookahead + C node records (the long one)
  pp look 793001 4 "$O"
}
lane2() {   # step 8 CLI players, evaluator fixtures; step 9 shop scenarios
  pp cli greedy 793101 30 3 "$O"
  pp cli greedy-discard 793201 30 1 "$O"
  pp cli menu-argmax 793301 10 1 "$O"
  pp cli lookahead 793401 6 2 "$O"
  pp cli greedy-discard 793501 10 1 "$O" --inject evalfix
  pp evalfix 793900 5000 "$O"
  pp shop plain 793601 10 "$O"
  pp shop stickers 793611 4 "$O"
  pp shop credit 793615 4 "$O"
  pp shop perframe 793619 4 "$O"
  pp shop aura 793623 8 "$O"
  pp shop packs 793631 6 "$O"
}
lane1 > "$L/lane1.log" 2>&1 &
lane2 > "$L/lane2.log" 2>&1 &
wait
echo "done $(date)"
