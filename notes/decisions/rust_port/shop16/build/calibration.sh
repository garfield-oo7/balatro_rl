#!/bin/bash
# shop16 calibration (plan section 6.5, Round 17 Q7), on the Mac in the scratch clone ~/jru/shop16_work/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop16/build/calibration.sh > cal.nohup 2>&1 &
# shop13c_s1-s3+ov2 (linked read-only from ~/jru/shop13_run) on arms AO FSAO OSAO, non-panel deals 900000-900099 (900
# games); then shop16_check.py calibration-report (changed games, OS vs FS traces, the FSAO control, sd, 95% forecast,
# owner rejections by key, Baron deck tests, pending-list snapshots). Records nothing; sets AM1 only. Resumes. Status
# file cal_status.txt.
W=~/jru/shop16_work; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/cal_out; S=$W/cal_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O $W/build/$F
for k in 1 2 3; do [ -e $W/build/$F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $W/build/$F/shop13c_s$k; done
cd $W/build || stop "no build clone"
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/shop13c_s{1,2,3}/final.zip >> "$S"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 9 ] && WK=9
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
if [ ! -s $O/cal/results.json ]; then
  st "calibration start workers=$WK"
  if [ -d $O/cal ]; then
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms OSAO FSAO AO --seed-offset 900000 --seeds 100 \
        --workers $WK --out $O/cal >> $O/cal.log 2>&1; rc=$?
  else
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms OSAO FSAO AO --seed-offset 900000 --seeds 100 \
        --workers $WK --out $O/cal --fresh > $O/cal.log 2>&1; rc=$?
  fi
  st "calibration exit=$rc $(grep real $O/cal.log | tail -1)"; [ $rc -eq 0 ] || stop "calibration ($O/cal.log; rerun resumes)"
fi
$P scripts/shop16_check.py calibration-report --results $O/cal/results.json --json-out $O/calibration.json \
    > $O/calibration.txt 2>&1; rc=$?
st "calibration-report exit=$rc"
st "ALLDONE"
