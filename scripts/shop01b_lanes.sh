#!/usr/bin/env bash
# shop01b pipeline (notes/decisions/shop01b_preregistration.md; design notes/decisions/advisor/shop01_result.md section 5,
# option 1): shop01's recipe with the shop head also reading the offered items (train_bc.py --offers), on shop01's
# recorded labels (rounds 0-2, no new collection). Usage: scripts/shop01b_lanes.sh
#   final BC seed 1 (rounds 0-2, --offers) -> gate G0b (offline: hard set, SellJoker, full-slot sell AUC)
#   -> seed-1 panels (plain row; scripted_shop arms A and C) -> gates G2, G1 -> final BC seeds 2, 3 -> their panels
#   -> G2 each -> primary rule -> secondary readouts.
# Steps are skipped when their output exists (final.zip, .done markers, data files), so a restarted unit resumes. Gates
# by scripts/shop01_gates.py; a fired gate writes runs/shop01b_gate_<G>.fired and the unit stops until an amendment row
# removes it or adds runs/shop01b_gate_<G>.waived. runs/shop01b_lanes.lock (mkdir) stops two units; after a reboot
# remove the stale lock first. RUNS_DIR overrides runs/ and DATA_DIR data/ (tests); DRY=1 prints the next step and exits.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
RUNS=${RUNS_DIR:-runs}
DATA=${DATA_DIR:-data}/shop01b
LOG=logs/shop01b_lanes.log
WORKERS=6
# BC settings: shop01's frozen ones (shop01 pre-registration "Recipe"), unchanged
EPOCHS=60
LR=3e-3
BATCH=256
VAL=0.1
ENTRY="entry 40"

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) $*" >> "$LOG"; fi; }
ft01() { echo "$RUNS/ft01_s$1/ckpt/ppo_1000000_steps.zip"; }

for f in "$RUNS"/shop01b_gate_*.fired; do
  if [ -e "$f" ]; then say "gate file $f present: stop ($(cat "$f"))"; exit 0; fi
done
if [ -z "${DRY:-}" ]; then
  if ! mkdir "$RUNS/shop01b_lanes.lock" 2>/dev/null; then say "locked by another unit: stop"; exit 0; fi
  trap 'rmdir "$RUNS/shop01b_lanes.lock"' EXIT
fi

# run NAME MARKER CMD...: skip when MARKER exists; DRY prints the command and exits; else run, log, and check MARKER
run() {
  local name=$1 marker=$2; shift 2
  if [ -e "$marker" ]; then return 0; fi
  if [ -n "${DRY:-}" ]; then echo "next $name: $*"; exit 0; fi
  say "start $name"
  "$@" >> "logs/shop01b_$name.log" 2>&1
  say "done $name: $(tail -n 1 "logs/shop01b_$name.log")"
}

# gate G ARGS...: run the check; exit 3 writes the .fired file and stops the unit
gate() {
  local g=$1; shift
  if [ -e "$RUNS/shop01b_gate_$g.waived" ]; then say "gate $g waived"; return 0; fi
  local msg rc=0
  msg=$($PY scripts/shop01_gates.py "$@") || rc=$?
  if [ "$rc" -eq 0 ]; then say "gate $g passes: $msg"; return 0; fi
  if [ "$rc" -ne 3 ]; then say "gate $g check failed (exit $rc): $msg"; exit 1; fi
  if [ -n "${DRY:-}" ]; then echo "GATE $g FIRES: $msg"; exit 0; fi
  echo "$msg" > "$RUNS/shop01b_gate_$g.fired"
  say "GATE $g FIRED: $msg"
  exit 0
}

R0="$RUNS/shop01_labels_r0"; R1="$RUNS/shop01_labels_r1"; R2="$RUNS/shop01_labels_r2"

bc() {       # bc SEED
  local k=$1
  run "bc_s$k" "$RUNS/shop01b_s$k/final.zip" $PY scripts/train_bc.py --data "$R0" "$R1" "$R2" --policy shop --offers \
      --init "$(ft01 "$k")" --seed "$k" --holdout 0.1 --epochs "$EPOCHS" --lr "$LR" --batch "$BATCH" --val-frac "$VAL" \
      --torch-threads 2 --out "$RUNS/shop01b_s$k"
}

panels() {   # panels K: the own-shop plain row, then scripted_shop arms A (own shop, events) and C (identity)
  local k=$1
  run "plain_s$k" "$RUNS/shop01b_s${k}_plain.done" $PY scripts/reevaluate.py --agents "shop01b_s$k" --workers 1
  [ -n "${DRY:-}" ] || touch "$RUNS/shop01b_s${k}_plain.done"
  # marker touched only after scripted_shop exits 0 (it writes results.json before its arm-A check)
  run "panel_s$k" "$RUNS/shop01b_s${k}_panel.done" $PY scripts/scripted_shop.py --run shop01b --models "shop01b_s$k" \
      --arms A C --record --chunks $WORKERS --workers $WORKERS --entry "$ENTRY" --out "$RUNS/shop01b_s${k}_panel"
  [ -n "${DRY:-}" ] || touch "$RUNS/shop01b_s${k}_panel.done"
}

for d in "$R0" "$R1" "$R2"; do
  [ -e "$d/.done" ] || { say "label folder $d not finished: stop"; exit 1; }
done
bc 1
gate G0b g0b "$RUNS/shop01b_s1"
panels 1
gate G2 g2 "$RUNS/shop01b_s1_panel/results.json" shop01b_s1 ft01_s1@1M
gate G1 g1 "$RUNS/shop01b_s1_panel/results.json" shop01b_s1
for k in 2 3; do
  bc "$k"
  panels "$k"
  gate "G2s$k" g2 "$RUNS/shop01b_s${k}_panel/results.json" "shop01b_s$k" "ft01_s$k@1M"
done
run primary "$DATA/primary.txt" $PY logs/shop01_primary.py --run shop01b --out "$DATA/primary.txt"
run readouts "$DATA/readouts.txt" $PY logs/shop01_readouts.py --run shop01b --out "$DATA/readouts.txt"
say "shop01b pipeline finished"
