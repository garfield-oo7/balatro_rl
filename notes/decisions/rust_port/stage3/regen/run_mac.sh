#!/usr/bin/env bash
# Stage 3 step 2 (2.1 and 2.3) on the MacBook: four lanes, one process each (at most 4 processes).
# From the Linux worktree:
#   rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=runs/ ./ mac:jru/wt/
#   rsync -a ~/personal_projects/balatro_rl/runs/ft01_s1/ckpt/ppo_1000000_steps.zip mac:jru/runs_ro/ft01_s1/ckpt/
#   ssh mac 'nohup bash ~/jru/wt/notes/decisions/rust_port/stage3/regen/run_mac.sh > ~/jru/stage3_regen/run.log 2>&1 &'
# Output: ~/jru/tmpdata/stage3_visits/<tag>/s<seed>.jsonl.gz, ~/jru/tmpdata/stage3_teach/<name>/ (= /tmp/jru/... on the Mac)
# Logs:   ~/jru/stage3_regen/<lane>.log.  Seeds: decision 9 sub-blocks (790301-791999 visits, 792001-792999 teachers).
set -uo pipefail
WT=~/jru/wt
PY42=~/jru/venvs/py-42404f6/bin/python
FROZEN=~/.t3/worktrees/balatro_rl/pre-rust-port/scripts
RUNS=~/personal_projects/balatro_rl/runs          # read-only: run07_s1/final.zip
RO=~/jru/runs_ro                                   # read-only copy of ft01_s1's 1M checkpoint
[ -L /tmp/jru ] || { [ -e /tmp/jru ] && { echo "/tmp/jru exists and is not a link" >&2; exit 2; }; ln -s ~/jru/tmpdata /tmp/jru; }
V=/tmp/jru/stage3_visits
T=/tmp/jru/stage3_teach
L=~/jru/stage3_regen
mkdir -p "$V" "$T" "$L"
SV="$WT/notes/decisions/rust_port/stage3/regen/shop_visits_py.py"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$WT"
sv() { echo "== $(date +%T) $*"; "$PY42" "$SV" "$@"; }
lane1() {   # stage-1 arms on the greedy driver; the run07_s1 drivers
  sv C 790301 60 "$V"
  sv D 790401 30 "$V"
  sv C 790501 25 "$V" --model "$RUNS/run07_s1/final.zip"
  sv B 790551 25 "$V" --model "$RUNS/run07_s1/final.zip"
}
lane2() { sv C2 790601 30 "$V"; sv C2s 790701 30 "$V"; }
lane3() { sv D2 790801 30 "$V"; sv E2 790901 30 "$V"; sv C3 791001 50 "$V"; }
lane4() {   # 2.3 teachers and labels (frozen recorders, unedited)
  echo "== $(date +%T) teacher greedy"
  "$PY42" "$FROZEN/record_teacher.py" --teacher greedy --games 20 --first-seed 792001 --out "$T/teacher_greedy"
  echo "== $(date +%T) labels beta 1"
  "$PY42" "$FROZEN/record_shop_labels.py" --student "$RO/ft01_s1/ckpt/ppo_1000000_steps.zip" --beta 1 --round 0 \
      --games 20 --first-seed 792201 --out "$T/labels_b1"
  echo "== $(date +%T) labels beta 0.5"
  "$PY42" "$FROZEN/record_shop_labels.py" --student "$RO/ft01_s1/ckpt/ppo_1000000_steps.zip" --beta 0.5 --round 0 \
      --games 20 --first-seed 792301 --out "$T/labels_b05"
  echo "== $(date +%T) teacher lookahead"
  "$PY42" "$FROZEN/record_teacher.py" --teacher lookahead --games 8 --first-seed 792101 --out "$T/teacher_lookahead"
}
lane1 > "$L/lane1.log" 2>&1 &
lane2 > "$L/lane2.log" 2>&1 &
lane3 > "$L/lane3.log" 2>&1 &
lane4 > "$L/lane4.log" 2>&1 &
wait
echo "done $(date)"
