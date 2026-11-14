#!/bin/bash
# shop16 smoke (plan sections 5.7 and 6.4), on the Mac in the scratch clone ~/jru/shop16_work/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop16/build/smoke.sh > smoke.nohup 2>&1 &
# shop13c_s1+ov2 (run folder linked read-only from ~/jru/shop13_run) on arms AO OH OHAO PAO XAO FAO FSAO OSAO, 10 non-panel
# deals 900000-900009. Then shop16_check.py smoke-report: refactor check (OH OHAO equal to shop14's smoke, PAO XAO FAO
# FSAO AO equal to shop15's smoke: rows, blind stream, oh_log, identity; both read only) and OSAO's runs, provenance,
# basic checks, accounting, prefix against AO, owner log, the FSAO control against this smoke's FSAO, pending-list
# snapshots, counts, time per game. Records nothing. Status file smoke_status.txt.
W=~/jru/shop16_work; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/smoke_out; S=$W/smoke_status.txt
S14=~/jru/shop14_work/smoke_out/build/results.json; S15=~/jru/shop15_work/smoke_out/build/results.json
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O $W/build/$F
[ -e $W/build/$F/shop13c_s1 ] || ln -s $SRC/$F/shop13c_s1 $W/build/$F/shop13c_s1
cd $W/build || stop "no build clone"
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/shop13c_s1/final.zip $S14 $S15 >> "$S"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 8 ] && WK=8
/usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms AO OH OHAO PAO XAO FAO FSAO OSAO \
    --seed-offset 900000 --seeds 10 --workers $WK --out $O/build --fresh > $O/build.log 2>&1; rc=$?
st "build panel workers=$WK exit=$rc $(grep real $O/build.log)"; [ $rc -eq 0 ] || stop "build panel ($O/build.log)"
$P scripts/shop16_check.py smoke-report --results $O/build/results.json --shop14 $S14 --shop15 $S15 \
    --json-out $O/smoke.json > $O/smoke.txt 2>&1; rc=$?
st "smoke-report exit=$rc"
st "ALLDONE"
