#!/bin/bash
# Owner-approved (21 Dec 2026, ~02:00 SGT): V3_DEV evals of the 30M and 60M checkpoints of both NA arms.
set -u
H=/Users/garfield007/personal_projects/balatro_rl
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
rc=0
for A in exact b1b2; do
  cd "$H/jobs/v3noao100m_na_$A/run" || exit 1
  PY=".venvs/py-j130-fast/bin/python"; RUN="v3_noao100m_na_$A"
  for M in 30:30007296 60:60006400; do
    T=${M%%:*}; S=${M##*:}; OUT="eval/${RUN}_${T}M_dev"; L="logs/eval_${RUN}_${T}M"
    echo "$(date -u +%FT%TZ) EVAL $RUN ${T}M $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
    $PY scripts/v3_eval.py --models runs/jackdaw_1.3.0/${RUN}_s{1,2,3}/ckpt/ppo_${S}_steps.zip --block V3_DEV --out "$OUT" \
      --workers 12 --chunks 4 --fast-amx > "$L.log" 2>&1 || { echo "EVAL_FAIL $RUN $T"; rc=1; continue; }
    $PY scripts/ao_check.py "$OUT" > "${L}_ao_check.txt" 2>&1 || rc=1
    $PY scripts/finalize_panel.py "$OUT" > "${L}_finalize.txt" 2>&1 || rc=1
    echo "$(date -u +%FT%TZ) EVAL_DONE $RUN ${T}M $(tail -1 ${L}_ao_check.txt)" | tee -a logs/supervisor.log
  done
done
exit $rc
