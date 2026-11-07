#!/usr/bin/env bash
# shop01c pipeline (notes/decisions/shop01c_preregistration.md; design notes/decisions/advisor/shop01b_result.md section 3,
# items 1-3): a greedy sell rule on the three trained shop01b heads (no training), the BC learning-curve diagnostic and
# the shop02 steps/s smoke. Usage: scripts/shop01c_lanes.sh
#   derive runs/shop01c_sK (mass rule) and runs/shop01c3_sK (logits + ln 3) from shop01b_sK -> learning-curve BC s1
#   (half the training games) -> plain greedy rows of the six agents -> arm A panels (own shop, events) -> gate G2c per
#   agent -> primary rule (both arms) and the vs-C readout -> shop02 smoke -> secondary readouts.
# Steps are skipped when their output exists, so a restarted unit resumes. A fired gate writes runs/shop01c_gate_<G>.fired
# and the unit stops until an amendment row removes it or adds runs/shop01c_gate_<G>.waived. runs/shop01c_lanes.lock
# (mkdir) stops two units; after a reboot remove the stale lock first. RUNS_DIR overrides runs/ and DATA_DIR data/ (tests);
# DRY=1 prints the next step and exits.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.balatro/bin/python
RUNS=${RUNS_DIR:-runs}
DATA=${DATA_DIR:-data}/shop01c
LOG=logs/shop01c_lanes.log
WORKERS=5                     # 6 on the box minus the Spectral-cards thread's core (handoff, 7 Nov)
ENTRY="entry 41"
AGENTS=(shop01c_s1 shop01c_s2 shop01c_s3 shop01c3_s1 shop01c3_s2 shop01c3_s3)

say() { if [ -n "${DRY:-}" ]; then echo "$*"; else echo "$(date -u +%FT%TZ) $*" >> "$LOG"; fi; }

for f in "$RUNS"/shop01c_gate_*.fired; do
  if [ -e "$f" ]; then say "gate file $f present: stop ($(cat "$f"))"; exit 0; fi
done
if [ -z "${DRY:-}" ]; then
  if ! mkdir "$RUNS/shop01c_lanes.lock" 2>/dev/null; then say "locked by another unit: stop"; exit 0; fi
  trap 'rmdir "$RUNS/shop01c_lanes.lock"' EXIT
fi

# run NAME MARKER CMD...: skip when MARKER exists; DRY prints the command and exits; else run, log, and check MARKER
run() {
  local name=$1 marker=$2; shift 2
  if [ -e "$marker" ]; then return 0; fi
  if [ -n "${DRY:-}" ]; then echo "next $name: $*"; exit 0; fi
  say "start $name"
  "$@" >> "logs/shop01c_$name.log" 2>&1
  say "done $name: $(tail -n 1 "logs/shop01c_$name.log")"
}

# gate G ARGS...: run the check; exit 3 writes the .fired file and sets GATE_FIRED (the caller stops the unit)
gate() {
  local g=$1; shift
  if [ -e "$RUNS/shop01c_gate_$g.waived" ]; then say "gate $g waived"; return 0; fi
  local msg rc=0
  msg=$($PY scripts/shop01_gates.py "$@") || rc=$?
  if [ "$rc" -eq 0 ]; then say "gate $g passes: $msg"; return 0; fi
  if [ "$rc" -ne 3 ]; then say "gate $g check failed (exit $rc): $msg"; exit 1; fi
  if [ -n "${DRY:-}" ]; then echo "GATE $g FIRES: $msg"; exit 0; fi
  echo "$msg" > "$RUNS/shop01c_gate_$g.fired"
  say "GATE $g FIRED: $msg"
  GATE_FIRED=1                # every G2c gate reports before the unit stops (review suggestion 2)
}

for k in 1 2 3; do
  run "derive_s$k" "$RUNS/shop01c_s$k/final.zip" $PY scripts/derive_sell_rule.py "$RUNS/shop01b_s$k/final.zip" "$RUNS/shop01c_s$k/final.zip" --rule mass
  run "derive3_s$k" "$RUNS/shop01c3_s$k/final.zip" $PY scripts/derive_sell_rule.py "$RUNS/shop01b_s$k/final.zip" "$RUNS/shop01c3_s$k/final.zip" --rule ln3
done
# learning curve: shop01b_s1's BC command with --train-frac 0.5 (held-out and validation games unchanged) and --epochs 120,
# the full run's number of optimizer updates (review change 2; train_bc.py has no learning-rate schedule)
run lc_s1 "$RUNS/shop01c_lc_s1/final.zip" $PY scripts/train_bc.py --data "$RUNS/shop01_labels_r0" "$RUNS/shop01_labels_r1" \
    "$RUNS/shop01_labels_r2" --policy shop --offers --init "$RUNS/ft01_s1/ckpt/ppo_1000000_steps.zip" --seed 1 --holdout 0.1 \
    --epochs 120 --lr 3e-3 --batch 256 --val-frac 0.1 --train-frac 0.5 --torch-threads 2 --out "$RUNS/shop01c_lc_s1"
# plain greedy rows (the primary's input); reevaluate rewrites data/jackdaw_42404f6/*.csv: nothing else may write there
run plain "$RUNS/shop01c_plain.done" $PY scripts/reevaluate.py --agents "${AGENTS[@]}" --workers $WORKERS
[ -n "${DRY:-}" ] || touch "$RUNS/shop01c_plain.done"
# arm A (own shop, events); its built-in check compares each agent's arm A rows with the plain rows. No --record:
# scripted_shop records arms B-D only, so nothing is written to data/ here
run panel "$RUNS/shop01c_panel.done" $PY scripts/scripted_shop.py --run shop01c shop01c3 --arms A --chunks $WORKERS \
    --workers $WORKERS --entry "$ENTRY" --out "$RUNS/shop01c_panel"
[ -n "${DRY:-}" ] || touch "$RUNS/shop01c_panel.done"
for ag in "${AGENTS[@]}"; do
  k=${ag##*_s}
  gate "G2c_$ag" g2c "$RUNS/shop01c_panel/results.json" "$ag" "$RUNS/shop01b_s${k}_panel/results.json" "shop01b_s$k"
done
if [ -n "${GATE_FIRED:-}" ]; then say "a G2c gate fired: stop before the primary"; exit 0; fi
mkdir -p "$DATA"
run primary "$DATA/primary.txt" $PY logs/shop01c_primary.py --arm shop01c --out "$DATA/primary.txt"
run primary3 "$DATA/primary_shop01c3.txt" $PY logs/shop01c_primary.py --arm shop01c3 --out "$DATA/primary_shop01c3.txt"
run vsC "$DATA/vs_C.txt" bash -c "$PY logs/shop01_primary.py --run shop01c > $DATA/vs_C.txt && $PY logs/shop01_primary.py --run shop01c3 >> $DATA/vs_C.txt && tail -n 1 $DATA/vs_C.txt"
# shop02 steps/s smoke: the shop head acting, shop C out of the loop, every parameter trainable; throughput only
run smoke "$RUNS/shop02_smoke/final.zip" $PY scripts/train_ppo_baseline.py --resume "$RUNS/shop01b_s1/final.zip" --shop-actions \
    --discard-menu --actions 640 --seed-in-prefix --timesteps 20480 --n-envs 4 --subproc --torch-threads 1 --seed 1 --run-name shop02_smoke
run readouts "$DATA/readouts.txt" $PY logs/shop01c_readouts.py --out "$DATA/readouts.txt"
say "shop01c pipeline finished"
