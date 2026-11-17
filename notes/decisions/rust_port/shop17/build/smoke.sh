#!/bin/bash
# shop17 smoke (plan section 6; minimum list item 2), on the Mac in the scratch clone ~/jru/shop17_work/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop17/build/smoke.sh > ~/jru/shop17_work/smoke17.nohup 2>&1 &
# shop13c finals linked read-only from ~/jru/shop13_run; shop13's and shop11's results read in place (read only).
# verify-pins (finals, module, digest, shop13 and shop11 results, E11), expected (LH2AO = recorded AO + shop11's lh),
# then shop13c_s1+ov2 on arms LH2AO AO, non-panel deals 900500-900503 (--chunks 4), then shop17_check.py smoke-report
# (basic, accounting, Ante 1-4 on every stream, LH scope, identity, provenance, LH counts, seconds per game). Records
# nothing. Status file ~/jru/shop17_work/smoke17_status.txt: ALLDONE or STOP.
W=~/jru/shop17_work; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/smoke17; S=$W/smoke17_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
[ -e $O/run ] && stop "$O/run exists (the smoke runs fresh)"
mkdir -p $O $W/build/$F
for k in 1 2 3; do [ -e $W/build/$F/shop13c_s$k ] || ln -s $SRC/$F/shop13c_s$k $W/build/$F/shop13c_s$k; done
cd $W/build || stop "no build clone"
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/shop13c_s{1,2,3}/final.zip >> "$S"
$P scripts/shop17_check.py verify-pins > $O/verify_pins.txt 2>&1; rc=$?
st "verify-pins exit=$rc"; [ $rc -eq 0 ] || stop "verify-pins ($O/verify_pins.txt)"
$P scripts/shop17_check.py expected --out $O/E17.json > $O/expected.txt 2>&1; rc=$?
st "expected exit=$rc $(shasum -a 256 $O/E17.json 2>/dev/null | cut -c1-16)"; [ $rc -eq 0 ] || stop "expected ($O/expected.txt)"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 8 ] && WK=8
st "run start workers=$WK chunks=4"
/usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2AO AO --seed-offset 900500 --seeds 4 \
    --workers $WK --chunks 4 --out $O/run --fresh > $O/run.log 2>&1; rc=$?
st "run workers=$WK exit=$rc $(grep real $O/run.log | tail -1)"; [ $rc -eq 0 ] || stop "run ($O/run.log)"
$P scripts/shop17_check.py smoke-report --results $O/run/results.json --json-out $O/smoke.json > $O/smoke.txt 2>&1; rc=$?
st "smoke-report exit=$rc"
st "ALLDONE"
