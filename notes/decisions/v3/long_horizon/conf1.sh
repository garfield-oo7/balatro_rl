#!/bin/bash
# Held-out check (conf1.md): the six 0.995 copies on V3_CONF_1, once. Same code copy, flags and checks as their V3_DEV panels.
set -eu -o pipefail
H=/Users/garfield007/personal_projects/balatro_rl
J=$H/jobs/v3_long_horizon; OUT=$J/eval/v3_gamma995_s19-24_conf1; LOG=$J/logs/v3_gamma995_s19-24_conf1.log
PY=$H/.venvs/py-j130-fast/bin/python
cd "$J/run"
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
[ "$(git rev-parse --short=8 HEAD)" = 43fbfda2 ] && [ -z "$(git status --porcelain)" ] || { echo "wrong or dirty code copy"; exit 1; }
[ ! -e "$OUT" ] || { echo "already played"; exit 1; }
Z=(); for k in 19 20 21 22 23 24; do
  z=runs/jackdaw_1.3.0/v3_gamma995_s$k/final.zip; cmp "$z" "$H/archive/v3_long_horizon/models/v3_gamma995_s$k/final.zip"; Z+=("$z"); done
row() { printf '%s\t%s\teval:v3_gamma995_s19-24_conf1\t43fbfda2\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" | tee -a "$J/launch_log.tsv"; }
row start
$PY scripts/v3_eval.py --models "${Z[@]}" --block V3_CONF_1 --n 1000 --out "$OUT" --workers 10 --chunks 4 --batch-size 8 --fast-amx --offer-log > "$LOG" 2>&1
$PY scripts/ao_check.py "$OUT" | tee -a "$LOG"
# panel_valid.py accepts V3_DEV only; here its block name is set to V3_CONF_1 and every rule stays as it is
$PY -c 'import sys; sys.path.insert(0, "scripts"); import panel_valid as p; p.BLOCK = "V3_CONF_1"; sys.exit(p.main())' "$OUT" --run v3_gamma995 --seeds 19 20 21 22 23 24 | tee -a "$LOG"
row end
