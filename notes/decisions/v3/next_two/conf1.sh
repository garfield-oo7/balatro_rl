#!/bin/bash
# Held-out check (conf1.md): the six 0.997 copies on V3_CONF_1, once, after run B. Same code copy, flags and checks as their V3_DEV panels.
# conf1.sh check: every guard but "B has finished", and no game. conf1.sh run: the check itself.
set -eu -o pipefail
MODE=${1:?check or run}
H=/Users/garfield007/personal_projects/balatro_rl
J=$H/jobs/v3_next_two; NAME=v3_gamma997_s25-30_conf1; OUT=$J/eval/$NAME; LOG=$J/logs/$NAME.log
PY=$H/.venvs/py-j130-fast/bin/python
cd "$J/run"
export PYTHONPATH=native/python BALATRO_METAL_NA=1 BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0 BALATRO_METAL_FAST_TANH=0 BALATRO_AMX_FAST_TANH=0
[ "$(git rev-parse --short=8 HEAD)" = cc261836 ] && [ -z "$(git status --porcelain)" ] || { echo "wrong or dirty code copy"; exit 1; }
git diff --quiet 43fbfda2 HEAD -- scripts native || { echo "the evaluator differs from the champion's check"; exit 1; }
shasum -a 256 native/python/balatro_native/_native.abi3.so | grep -q ^e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592 || { echo "wrong engine module"; exit 1; }
[ ! -e "$OUT" ] || { echo "already played"; exit 1; }
Z=(); for k in 25 26 27 28 29 30; do
  z=runs/jackdaw_1.3.0/v3_gamma997_s$k/final.zip
  grep -q "\"$(shasum -a 256 "$z" | cut -d' ' -f1)\"" "$J"/eval/v3_gamma997_s2?-??_dev/v3_eval.json || { echo "$z did not play V3_DEV"; exit 1; }
  Z+=("$z"); done
[ "$MODE" = run ] || { echo "guards passed, nothing played"; exit 0; }
for p in s31-33 s34-36; do [ -f "$J/eval/v3_gamma995_cf_${p}_dev/summary.json" ] || { echo "B is not scored yet"; exit 1; }; done
! launchctl print "gui/$(id -u)/balatro.v3nexttwo.supervisor" 2>/dev/null | grep -q "state = running" || { echo "B's job is still running"; exit 1; }
row() { printf '%s\t%s\teval:%s\tcc261836\t%s\n' "$(date -u +%FT%TZ)" "$1" "$NAME" "$(pmset -g batt | head -1 | sed "s/.*'\(.*\)'.*/\1/")" | tee -a "$J/launch_log.tsv"; }
row start
$PY scripts/v3_eval.py --models "${Z[@]}" --block V3_CONF_1 --n 1000 --out "$OUT" --workers 10 --chunks 4 --batch-size 8 --fast-amx --offer-log > "$LOG" 2>&1
$PY scripts/ao_check.py "$OUT" | tee -a "$LOG"
# panel_valid.py accepts V3_DEV only; here its block name is set to V3_CONF_1 and every rule stays as it is
$PY -c 'import sys; sys.path.insert(0, "scripts"); import panel_valid as p; p.BLOCK = "V3_CONF_1"; sys.exit(p.main())' "$OUT" --run v3_gamma997 --seeds 25 26 27 28 29 30 | tee -a "$LOG"
row end
