#!/bin/bash
# shop14 smoke (plan section 6.4), on the Mac in the scratch clones ~/jru/shop14_work/{build,pre}:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop14/build/smoke.sh > smoke.nohup 2>&1 &
# build = the branch with the uncommitted shop14 files copied in; pre = the same bundle checked out at 43dee366 (the
# commit before the build). shop13c_s1+ov2 (its run folder linked read-only from ~/jru/shop13_run) on arms A AO OH OHAO
# (build) and A AO (pre), 10 non-panel deals 900000-900009, one process per arm. Then shop14_check.py smoke-report:
# accounting, OH counters by component, BuyAndUse legality, prefix identity OHAO/AO and OH/A, divergence, and arms
# A / AO against the pre-build commit (rows, blind stream, identity). Records nothing. Status file smoke_status.txt.
W=~/jru/shop14_work; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop13_run
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/smoke_out; S=$W/smoke_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O
for c in build pre; do
  mkdir -p $W/$c/$F
  [ -e $W/$c/$F/shop13c_s1 ] || ln -s $SRC/$F/shop13c_s1 $W/$c/$F/shop13c_s1
done
st "start build=$(cd $W/build && git rev-parse --short HEAD) dirty=$(cd $W/build && git status --porcelain | wc -l | tr -d ' ') pre=$(cd $W/pre && git rev-parse --short HEAD)"
shasum -a 256 $W/build/$F/shop13c_s1/final.zip >> "$S"
cd $W/build || stop "no build clone"
/usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms A AO OH OHAO --seed-offset 900000 --seeds 10 \
    --workers 4 --out $O/build --fresh > $O/build.log 2>&1; rc=$?
st "build panel exit=$rc $(grep real $O/build.log)"; [ $rc -eq 0 ] || stop "build panel ($O/build.log)"
cd $W/pre || stop "no pre clone"
/usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms A AO --seed-offset 900000 --seeds 10 \
    --workers 2 --out $O/pre --fresh > $O/pre.log 2>&1; rc=$?
st "pre panel exit=$rc $(grep real $O/pre.log)"; [ $rc -eq 0 ] || stop "pre panel ($O/pre.log)"
cd $W/build
$P scripts/shop14_check.py smoke-report --results $O/build/results.json --pre $O/pre/results.json \
    --json-out $O/smoke.json > $O/smoke.txt 2>&1; rc=$?
st "smoke-report exit=$rc"
st "ALLDONE"
