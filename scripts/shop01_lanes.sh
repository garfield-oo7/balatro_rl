#!/usr/bin/env bash
# shop01 pipeline (notes/decisions/shop01_preregistration.md; design notes/decisions/advisor/shop01_plan.md section B):
# the whole experiment as one resumable unit, one step after another. Usage: scripts/shop01_lanes.sh
#   round 0 labels (ft01_s1@1M plays, C acts in the shop, beta 1, 3,000 games, seeds 0-2999)
#   -> BC r0 (seed 1) -> gate G0 -> round 1 labels (student shop01_r0_s1, beta 0.5, 1,500 games, seeds 3000-4499)
#   -> BC r1 (seed 1, rounds 0-1) -> round 2 labels (student shop01_r1_s1, beta 0, 1,500 games, seeds 4500-5999)
#   -> final BC seed 1 (rounds 0-2) -> seed-1 panels (plain row; scripted_shop arms A and C) -> gates G1, G2
#   -> final BC seeds 2, 3 -> their panels -> G2 each -> primary rule -> secondary readouts.
# A step is skipped when its output exists (label folder .done, final.zip, panel marker or results.json), so a
# restarted unit resumes; record_shop_labels.py itself resumes per game. Panels: a .done marker after exit 0. Gates are computed by scripts/shop01_gates.py:
# a fired gate writes runs/shop01_gate_<G>.fired with its numbers and the unit stops; nothing later runs until an
# amendment row removes the file or adds runs/shop01_gate_<G>.waived. runs/shop01_lanes.lock (mkdir) stops two units;
# after a reboot remove the stale lock first. RUNS_DIR overrides runs/ (tests); DRY=1 prints the next step and exits.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
RUNS=${RUNS_DIR:-runs}
LOG=logs/shop01_lanes.log
WORKERS=6
# BC settings, fixed from the 300-game round-0 smoke before the freeze (pre-registration "Recipe"; campaign log 1 Nov):
# the epoch is chosen per run on validation games (10% of the training games), never on the held-out games
EPOCHS=60
LR=3e-3
BATCH=256
VAL=0.1
ENTRY="entry 39"

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) $*" >> "$LOG"; fi; }
ft01() { echo "$RUNS/ft01_s$1/ckpt/ppo_1000000_steps.zip"; }

for f in "$RUNS"/shop01_gate_*.fired; do
  if [ -e "$f" ]; then say "gate file $f present: stop ($(cat "$f"))"; exit 0; fi
done
if [ -z "${DRY:-}" ]; then
  if ! mkdir "$RUNS/shop01_lanes.lock" 2>/dev/null; then say "locked by another unit: stop"; exit 0; fi
  trap 'rmdir "$RUNS/shop01_lanes.lock"' EXIT
fi

# run NAME MARKER CMD...: skip when MARKER exists; DRY prints the command and exits; else run, log, and check MARKER
run() {
  local name=$1 marker=$2; shift 2
  if [ -e "$marker" ]; then return 0; fi
  if [ -n "${DRY:-}" ]; then echo "next $name: $*"; exit 0; fi
  say "start $name"
  "$@" >> "logs/shop01_$name.log" 2>&1
  say "done $name: $(tail -n 1 "logs/shop01_$name.log")"
}

# gate G ARGS...: run the check; exit 3 writes the .fired file and stops the unit
gate() {
  local g=$1; shift
  if [ -e "$RUNS/shop01_gate_$g.waived" ]; then say "gate $g waived"; return 0; fi
  local msg rc=0
  msg=$($PY scripts/shop01_gates.py "$@") || rc=$?
  if [ "$rc" -eq 0 ]; then say "gate $g passes: $msg"; return 0; fi
  if [ "$rc" -ne 3 ]; then say "gate $g check failed (exit $rc): $msg"; exit 1; fi
  if [ -n "${DRY:-}" ]; then echo "GATE $g FIRES: $msg"; exit 0; fi
  echo "$msg" > "$RUNS/shop01_gate_$g.fired"
  say "GATE $g FIRED: $msg"
  exit 0
}

labels() {   # labels ROUND STUDENT BETA GAMES FIRST
  local out="$RUNS/shop01_labels_r$1"
  run "labels_r$1" "$out/.done" $PY scripts/record_shop_labels.py --student "$2" --beta "$3" --round "$1" --games "$4" \
      --first-seed "$5" --workers $WORKERS --out "$out"
  [ -n "${DRY:-}" ] || touch "$out/.done"
}

bc() {       # bc NAME SEED DATA...
  local name=$1 k=$2; shift 2
  run "bc_$name" "$RUNS/$name/final.zip" $PY scripts/train_bc.py --data "$@" --policy shop --init "$(ft01 "$k")" --seed "$k" --holdout 0.1 \
      --epochs "$EPOCHS" --lr "$LR" --batch "$BATCH" --val-frac "$VAL" --torch-threads 2 --out "$RUNS/$name"
}

panels() {   # panels K: the own-shop plain row, then scripted_shop arms A (own shop, events) and C (identity)
  local k=$1
  run "plain_s$k" "$RUNS/shop01_s${k}_plain.done" $PY scripts/reevaluate.py --agents "shop01_s$k" --workers 1
  [ -n "${DRY:-}" ] || touch "$RUNS/shop01_s${k}_plain.done"
  # marker touched only after scripted_shop exits 0: it writes results.json before its arm-A check and before
  # recording the + C row, so results.json alone would let a restart skip a failed panel (freeze review change 1)
  run "panel_s$k" "$RUNS/shop01_s${k}_panel.done" $PY scripts/scripted_shop.py --run shop01 --models "shop01_s$k" \
      --arms A C --record --chunks $WORKERS --workers $WORKERS --entry "$ENTRY" --out "$RUNS/shop01_s${k}_panel"
  [ -n "${DRY:-}" ] || touch "$RUNS/shop01_s${k}_panel.done"
}

R0="$RUNS/shop01_labels_r0"; R1="$RUNS/shop01_labels_r1"; R2="$RUNS/shop01_labels_r2"
labels 0 "$(ft01 1)" 1 3000 0
bc shop01_r0_s1 1 "$R0"
gate G0 g0 "$RUNS/shop01_r0_s1"
labels 1 "$RUNS/shop01_r0_s1/final.zip" 0.5 1500 3000
bc shop01_r1_s1 1 "$R0" "$R1"
labels 2 "$RUNS/shop01_r1_s1/final.zip" 0 1500 4500
bc shop01_s1 1 "$R0" "$R1" "$R2"
panels 1
gate G2 g2 "$RUNS/shop01_s1_panel/results.json" shop01_s1 ft01_s1@1M
gate G1 g1 "$RUNS/shop01_s1_panel/results.json" shop01_s1
for k in 2 3; do
  bc "shop01_s$k" "$k" "$R0" "$R1" "$R2"
  panels "$k"
  gate "G2s$k" g2 "$RUNS/shop01_s${k}_panel/results.json" "shop01_s$k" "ft01_s$k@1M"
done
run primary data/shop01/primary.txt $PY logs/shop01_primary.py --out data/shop01/primary.txt
run readouts data/shop01/readouts.txt $PY logs/shop01_readouts.py --out data/shop01/readouts.txt
say "shop01 pipeline finished"
