#!/bin/bash
# The No-AO baseline's smoke (notes/minimum_tests.md item 2), run by the supervisor at the start of a night when
# logs/smoke.PASS does not name this job copy's head and module (ident in env.sh), and by hand only with the owner's
# approval (it trains and evaluates). From jobs/v3noao/run with the job's Python:
#   1. copy 1's recipe under a new run name v3noao_smoke<MMDDHHMMSS>_s1 (never a copy's name, never reused), to
#      65,536 steps: a checkpoint at 49,152 and final.zip;
#   2. --resume from that checkpoint to 65,536 (the native resume check, train_ppo_baseline.check_resume_v3);
#   3. v3_eval on the first 10 V3_SMOKE deals (arm V3, joker-order check on), then ao_check on its output;
#   4. smoke_check.py: the pass predicate on the run folder and the evaluation.
# Writes logs/smoke.PASS (first line: ident) only when every step exits 0. Exit 0 = PASS. Usage: smoke.sh
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run" || exit 1; mkdir -p logs
name=v3noao_smoke$(TZ=Asia/Singapore date +%m%d%H%M%S)
lg=logs/${name}.log
smoke_args() { local RUN=$name; recipe_args 1; }
d=$R/${name}_s1; ev=eval/${name}_smoke10
step() { echo "== $(date -u +%FT%TZ) $*" >> $lg; "$@" >> $lg 2>&1; local rc=$?; echo "== exit $rc" >> $lg; return $rc; }
{ echo "smoke $name ($(pmset -g batt | grep -m1 drawing))"; ident; } > $lg
step $TRAIN $(smoke_args) --timesteps 65536 \
  && step $TRAIN $(smoke_args) --timesteps 65536 --resume $d/ckpt/ppo_49152_steps.zip \
  && step $EVAL --models $d/final.zip --block V3_SMOKE --n 10 --out $ev --workers 2 --chunks 2 \
  && step $PY scripts/ao_check.py $ev \
  && step $PY "$here/smoke_check.py" $d $ev --digest $PIN_DIGEST --jackdaw $PIN_JACKDAW \
  || { echo "SMOKE FAIL ($lg)" | tee -a $lg; exit 1; }
{ ident; echo "$name $(date -u +%FT%TZ)"; } > logs/smoke.PASS
echo "SMOKE PASS ($lg)" | tee -a $lg
