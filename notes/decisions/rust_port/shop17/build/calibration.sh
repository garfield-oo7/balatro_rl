#!/bin/bash
# shop17 calibration (plan section 6; AM1's forecast only), on the Mac in the scratch clone ~/jru/shop17_work/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop17/build/calibration.sh > ~/jru/shop17_work/cal17.nohup 2>&1 &
# shop13c_s1-s3+ov2 (linked read-only from ~/jru/shop13_run) on arms LH2AO AO, non-panel deals 900400-900499 (600
# games, 300 of them LH); then shop17_check.py calibration-report (checks, changed games per copy, paired sd of the
# copies-mean difference, 95% forecast half-width 1.96 sd / sqrt(300), seconds per LH game, the Obelisk line). Records
# nothing. Resumes: --chunks K is written to cal_out/chunks.txt on the first start and read back, since checkpoint files
# are named by chunk. Status file ~/jru/shop17_work/cal17_status.txt: ALLDONE or STOP.
W=~/jru/shop17_work; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/cal_out; S=$W/cal17_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O $W/build/$F
for k in 1 2 3; do [ -e $W/build/$F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $W/build/$F/shop13c_s$k; done
cd $W/build || stop "no build clone"
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/shop13c_s{1,2,3}/final.zip >> "$S"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 9 ] && WK=9
[ -s $O/chunks.txt ] || echo $WK > $O/chunks.txt
K=$(cat $O/chunks.txt)
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
if [ ! -s $O/cal/results.json ]; then
  st "calibration start workers=$WK chunks=$K"
  if [ -d $O/cal ]; then
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 900400 --seeds 100 \
        --workers $WK --chunks $K --out $O/cal >> $O/cal.log 2>&1; rc=$?
  else
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 900400 --seeds 100 \
        --workers $WK --chunks $K --out $O/cal --fresh > $O/cal.log 2>&1; rc=$?
  fi
  st "calibration exit=$rc $(grep real $O/cal.log | tail -1)"; [ $rc -eq 0 ] || stop "calibration ($O/cal.log; rerun resumes)"
fi
$P scripts/shop17_check.py calibration-report --results $O/cal/results.json --json-out $O/calibration.json \
    > $O/calibration.txt 2>&1; rc=$?
st "calibration-report exit=$rc"
st "ALLDONE"
