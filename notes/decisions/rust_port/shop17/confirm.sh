#!/bin/bash
# shop17 confirmation (plan section 4 trigger; Sol plan r1 S1), on the Mac in the panel clone ~/jru/shop17_run, ONLY
# after the panel readout and a clean loophole review:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop17/confirm.sh clean > confirm.nohup 2>&1 &
# The argument is the panel's loophole review result ("clean"); the script runs `shop17_check.py decide` on
# out/readout.json and stops unless the confirmation trigger is MET (valid, gated, clean HELPS). Then verify-pins,
# expected, arms LH2AO AO x 3 copies on the fresh deals 910000-910299 (comparator: this block's AO rerun, never shop13's
# record), validity --seed-offset 910000, readout --seed-offset 910000, into out_confirm/ (never out/). Does NOT record;
# a confirmation recording goes to its own data folder (`record --seed-offset 910000 --data-out <not data/jackdaw_0.2.3>`).
# Status file out_confirm/status.txt; ALLDONE or STOP. Written for shop17, not run by the build.
cd "$(dirname "$0")/../../../.." || exit 1
mkdir -p out_confirm; S=$PWD/out_confirm/status.txt; O=out_confirm
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PE=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ') review=${1:-none}"
[ "$1" = clean ] || stop "the panel loophole review is not given as clean (bash confirm.sh clean)"
[ -s out/readout.json ] || stop "no panel readout (out/readout.json)"
$PE scripts/shop17_check.py decide --panel-readout out/readout.json --panel-loophole clean > $O/decide_panel.txt 2>&1 \
    || stop "decide ($O/decide_panel.txt)"
grep -q "confirmation trigger.*MET: run" $O/decide_panel.txt || stop "confirmation trigger not met ($O/decide_panel.txt)"
st "trigger met"
mkdir -p $F
for k in 1 2 3; do [ -e $F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $F/shop13c_s$k; done
$PE scripts/shop17_check.py verify-pins > $O/verify_pins.txt 2>&1 || stop "verify-pins ($O/verify_pins.txt)"
[ -s $O/E17.json ] || { $PE scripts/shop17_check.py expected --out $O/E17.json > $O/expected.txt 2>&1 || stop "expected"; }
st "pins and expected ok $(shasum -a 256 $O/E17.json | cut -c1-16)"
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 9 ] && W=9
[ -s $O/chunks.txt ] || echo $W > $O/chunks.txt
K=$(cat $O/chunks.txt)
if [ ! -s $O/panel/results.json ]; then
  st "confirmation start workers=$W chunks=$K"
  if [ -d $O/panel ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 910000 --seeds 300 --workers $W --chunks $K \
        --out $O/panel >> $O/panel.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms LH2AO AO --seed-offset 910000 --seeds 300 --workers $W --chunks $K \
        --out $O/panel --fresh > $O/panel.log 2>&1; rc=$?
  fi
  st "confirmation workers=$W exit=$rc"; [ $rc -eq 0 ] || stop "confirmation ($O/panel.log; rerun resumes)"
fi
R=$O/panel/results.json
$PE scripts/shop17_check.py validity --seed-offset 910000 --expected $O/E17.json --results $R \
    --json-out $O/validity.json > $O/validity.txt 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: INVALID RUN, no verdict"
shasum -a 256 $R > $O/results.sha256
[ -s $O/readout.json ] || { $PE scripts/shop17_check.py readout --seed-offset 910000 --validity $O/validity.json \
    --results $R --out $O/readout.json > $O/readout.txt 2>&1; rc=$?; st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused"; }
shasum -a 256 -c $O/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
st "ALLDONE (decide with: shop17_check.py decide --panel-readout out/readout.json --panel-loophole clean --confirm-readout $O/readout.json --confirm-loophole <review>)"
