#!/bin/bash
# shop17 panel (plan sections 3-7), on the Mac in the scratch clone ~/jru/shop17_run (branch bundle at the run commit):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop17/results_panel.sh > panel.nohup 2>&1 &
# shop13c_s1-s3 finals linked read-only from ~/jru/shop13_run; shop13's and shop11's results read in place (read only).
# verify-pins, expected, arms LH2AO AO x 3 copies on the panel 100000-100299 (1,800 games, --chunks K so every worker
# is busy; K kept in out/chunks.txt for resume), validity (AO rerun = shop13's record in game, blind and hand rows;
# LH2AO = AO through Ante 4 on every stream; LH scope; identities), results sha256, readout. Does NOT record: recording
# (shop17_check.py record, LH2AO only) follows the loophole review. Each stage resumes. Status file out/status.txt:
# one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../.." || exit 1
mkdir -p out; S=$PWD/out/status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PE=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
mkdir -p $F
for k in 1 2 3; do [ -e $F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $F/shop13c_s$k; done
$PE scripts/shop17_check.py verify-pins > out/verify_pins.txt 2>&1 || stop "verify-pins (out/verify_pins.txt)"
st "verify-pins ok"
[ -s out/E17.json ] || { $PE scripts/shop17_check.py expected --out out/E17.json > out/expected.txt 2>&1 || stop "expected"; }
st "expected ok $(shasum -a 256 out/E17.json | cut -c1-16)"
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 9 ] && W=9
[ -s out/chunks.txt ] || echo $W > out/chunks.txt
K=$(cat out/chunks.txt)
if [ ! -s out/panel/results.json ]; then
  st "panel start workers=$W chunks=$K"
  if [ -d out/panel ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 100000 --seeds 300 --workers $W --chunks $K \
        --out out/panel >> out/panel.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 100000 --seeds 300 --workers $W --chunks $K \
        --out out/panel --fresh > out/panel.log 2>&1; rc=$?
  fi
  st "panel workers=$W exit=$rc"; [ $rc -eq 0 ] || stop "panel (out/panel.log; rerun resumes)"
fi
R=out/panel/results.json
$PE scripts/shop17_check.py validity --seed-offset 100000 --expected out/E17.json --results $R \
    --json-out out/validity.json > out/validity.txt 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: INVALID RUN, no verdict (plan section 7)"
shasum -a 256 $R > out/results.sha256
[ -s out/readout.json ] || { $PE scripts/shop17_check.py readout --seed-offset 100000 --validity out/validity.json \
    --results $R --out out/readout.json > out/readout.txt 2>&1; rc=$?; st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused (out/readout.txt)"; }
shasum -a 256 -c out/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
st "ALLDONE (not recorded: loophole review, then shop17_check.py record --seed-offset 100000)"
