#!/bin/bash
# shop14 panel (plan sections 3-6, AM1), on the Mac in the scratch clone ~/jru/shop14_run (branch bundle at the run commit):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop14/results_panel.sh > panel.nohup 2>&1 &
# shop13c_s1-s3 finals linked read-only from ~/jru/shop13_run; arms A AO OH OHAO, panel 100000-100299; then validity
# (incl. A/AO reruns equal to shop13's record, prefix identity, accounting), record (OH, OHAO), readout. Each stage
# resumes. Status file out/status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../.." || exit 1
mkdir -p out; S=$PWD/out/status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PE=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
mkdir -p $F
for k in 1 2 3; do [ -e $F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $F/shop13c_s$k; done
$PE scripts/shop14_check.py verify-pins > out/verify_pins.txt 2>&1 || stop "verify-pins (out/verify_pins.txt)"
st "verify-pins ok"
[ -s out/E14.json ] || { $PE scripts/shop14_check.py expected --out out/E14.json > out/expected.txt 2>&1 || stop "expected"; }
st "expected ok $(shasum -a 256 out/E14.json | cut -c1-16)"
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
if [ ! -s out/panel/results.json ]; then
  st "panel start workers=$W"
  if [ -d out/panel ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms OHAO OH AO A --workers $W --out out/panel >> out/panel.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms OHAO OH AO A --workers $W --out out/panel --fresh > out/panel.log 2>&1; rc=$?
  fi
  st "panel workers=$W exit=$rc"; [ $rc -eq 0 ] || stop "panel (out/panel.log; rerun resumes)"
fi
R=out/panel/results.json
$PE scripts/shop14_check.py validity --expected out/E14.json --results $R --json-out out/validity.json > out/validity.txt 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: nothing recorded (plan section 5)"
shasum -a 256 $R > out/results.sha256
$PE scripts/shop14_check.py record --validity out/validity.json --results $R --data-out data/jackdaw_0.2.3 > out/record.txt 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record (out/record.txt)"
shasum -a 256 -c out/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
$PE scripts/shop14_check.py readout --validity out/validity.json --results $R --out out/readout.json > out/readout.txt 2>&1; rc=$?
st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused (out/readout.txt)"
git status --porcelain -- data >> "$S"
st "ALLDONE"
