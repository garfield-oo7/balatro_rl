#!/bin/bash
# shop13 production (plan sections 2-6, AM1), on the Mac in ~/jru/shop13_run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop13/results/pipeline.sh > pipeline.nohup 2>&1 &
# Needs banks.sh's ALLDONE. Then: training (wave 1: shop13c 1 2 3; wave 2: shop13l 1 2 3, LATE_FRAC 0.5; lanes
# scripts/shop13_mac_lanes.sh), finals pinned, the 12 panel cells, validity, record, readout (exposure gate from the
# three late_starts.jsonl logs, P, descriptives against shop12's recorded panel). Each stage is skipped when its output
# exists, so a rerun resumes. Status file pipeline_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/pipeline_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD)"
grep -q ALLDONE banks_status.txt || stop "banks not complete (banks_status.txt)"
for k in 1 2 3; do [ -s runs/shop13_banks/s$k/complete.json ] || stop "bank s$k incomplete"; done
F=runs/jackdaw_0.2.3+scoreapi.597d581
shasum -a 256 $F/shop12c_s*/final.zip > start_models.sha256
grep -q 1b82990830f06b335825242dc54b0eba6329b042730d59176db793101ec14cb2 start_models.sha256 &&
grep -q 522d21020d3f4d6785cd621ced40abd541522f5dade8bef62aae8eef42ac7ba5 start_models.sha256 &&
grep -q 8432dff162c0822a48037f08bb89593aa1cba5f3c0b57a5e170fc194efb98367 start_models.sha256 || stop "start models off their pins"
st "start models pinned"
PE=~/jru/venvs/py-rust023/bin/python
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export LATE_FRAC=0.5 BANKS=runs/shop13_banks
for RUN in shop13c shop13l; do
  pids=""
  for k in 1 2 3; do
    if [ -e $F/${RUN}_s$k.gates/lane_done ]; then continue; fi
    bash scripts/shop13_mac_lanes.sh $RUN $k > lane_${RUN}_s$k.out 2>&1 & pids="$pids $!"
  done
  st "wave $RUN started (pids$pids)"
  rc=0; for p in $pids; do wait $p || rc=1; done
  st "wave $RUN exit=$rc"
  for k in 1 2 3; do [ -e $F/${RUN}_s$k.gates/lane_done ] || stop "$RUN s$k not done (see lane_${RUN}_s$k.out, logs/shop13/)"; done
done
mkdir -p out
[ -s out/finals.sha256 ] || shasum -a 256 $F/shop13l_s*/final.zip $F/shop13c_s*/final.zip > out/finals.sha256
cat out/finals.sha256 >> "$S"
S12=~/jru/shop12_run/out/panel/results.json
$PE scripts/shop13_check.py verify-pins --pins out/finals.sha256 --shop12-results $S12 > out/verify_pins.txt 2>&1 || stop "verify-pins (out/verify_pins.txt)"
st "verify-pins ok"
LOGS="$F/shop13l_s1/late_starts.jsonl $F/shop13l_s2/late_starts.jsonl $F/shop13l_s3/late_starts.jsonl"
st "exposure (layer) $(for l in $LOGS; do $PY scripts/late_starts.py exposure $l; done | tr '\n' ' ')"
[ -s out/E13.json ] || { $PE scripts/shop13_check.py expected --out out/E13.json > out/expected.txt 2>&1 || stop "expected (out/expected.txt)"; }
st "expected ok"
A="shop13l_s1+ov2 shop13l_s2+ov2 shop13l_s3+ov2 shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
if [ ! -s out/panel/results.json ]; then
  st "panel start workers=$W"
  if [ -d out/panel ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms A AO --workers $W --out out/panel >> out/panel.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms A AO --workers $W --out out/panel --fresh > out/panel.log 2>&1; rc=$?
  fi
  st "panel workers=$W exit=$rc"; [ $rc -eq 0 ] || stop "panel (out/panel.log; rerun resumes)"
fi
R=out/panel/results.json
$PE scripts/shop13_check.py validity --results $R --expected out/E13.json --out-dir out > out/validity.log 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: nothing recorded (plan section 7)"
shasum -a 256 $R > out/results.sha256
$PE scripts/shop13_check.py record --validity out/validity.json --results $R --data-out data/jackdaw_0.2.3 > out/record.txt 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record (out/record.txt)"
shasum -a 256 -c out/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
$PE scripts/shop13_check.py readout --results $R --late-logs $LOGS --validity out/validity.json \
    --shop12-results $S12 --out-dir out > out/readout.log 2>&1; rc=$?
st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused (out/readout.log)"
git status --porcelain -- data >> "$S"
st "ALLDONE"
