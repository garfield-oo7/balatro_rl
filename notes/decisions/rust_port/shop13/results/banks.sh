#!/bin/bash
# shop13 production banks (plan section 3) in ~/jru/shop13_run: copies 1-3 side by side, 10,000 games each on deals
# 13,000,000 + K x 100,000 + j (j 0-9999). Own process group:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop13/results/banks.sh > banks.nohup 2>&1 &
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/banks_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
st "start head=$(git rev-parse --short HEAD)"
PY=~/jru/shop10_work/module/venv/bin/python; F=runs/jackdaw_0.2.3+scoreapi.597d581
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
for k in 1 2 3; do
  $PY scripts/late_starts.py record --model $F/shop12c_s$k/final.zip --copy $k --games 10000 --out runs/shop13_banks/s$k > bank_s$k.log 2>&1 &
done
fail=0; for j in $(jobs -p); do wait $j || fail=1; done
for k in 1 2 3; do st "bank s$k: $(tail -1 bank_s$k.log | cut -c1-600)"; done
[ $fail -eq 0 ] && st "ALLDONE" || st "STOP a bank failed"
