#!/bin/bash
# shop12 production after the labels (plan sections 3-5), on the Mac in ~/jru/shop12_run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop12/build/pipeline.sh > pipeline.nohup 2>&1 &
# Waits for record.sh's ALLDONE, then: training (wave 1: shop12c 1 2 3; wave 2: shop12t 1 2 3; lanes
# scripts/shop12_mac_lanes.sh, the frozen recipe, TEACH_COEF 1.0 / STEPS 1 / BATCH 256 from the smoke calibration),
# finals pinned, the manipulation-check agreement of 9 models on each copy's held-out labels, the 12 panel cells, validity,
# record, readout. Each stage is skipped when its output exists, so a rerun resumes (the lanes skip finished copies;
# the panel resumes per game). Status file pipeline_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/pipeline_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD)"
until grep -q "ALLDONE\|STOP" record_status.txt 2> /dev/null; do sleep 60; done
grep -q ALLDONE record_status.txt || stop "the recording stopped (record_status.txt)"
for k in 1 2 3; do [ -s runs/shop12_labels/s$k/complete.json ] || stop "labels s$k incomplete"; done
st "labels complete"
PE0=~/jru/venvs/py-rust023/bin/python
for k in 1 2 3; do                          # advisor: the recorded input is what the network acted on (100%)
  $PE0 notes/decisions/rust_port/shop12/build/replay_check.py runs/jackdaw_0.2.3+scoreapi.597d581/shop10v_s$k/final.zip \
      runs/shop12_labels/s$k >> out_replay.jsonl 2>> out_replay.err || stop "replay check s$k (out_replay.jsonl)"
done
st "replay check ok (3 copies)"
F=runs/jackdaw_0.2.3+scoreapi.597d581; SRC=~/jru/shop10_run
mkdir -p runs/jackdaw_0.2.3/drift_states
for k in 1 2 3; do
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || ln -s $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz
done
PE=~/jru/venvs/py-rust023/bin/python
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export TEACH_COEF=1.0 TEACH_STEPS=1 TEACH_BATCH=256 LABELS=runs/shop12_labels
for RUN in shop12c shop12t; do
  pids=""
  for k in 1 2 3; do
    if [ -e $F/${RUN}_s$k.gates/lane_done ]; then continue; fi
    bash scripts/shop12_mac_lanes.sh $RUN $k > lane_${RUN}_s$k.out 2>&1 & pids="$pids $!"
  done
  st "wave $RUN started (pids$pids)"
  rc=0; for p in $pids; do wait $p || rc=1; done
  st "wave $RUN exit=$rc"
  for k in 1 2 3; do [ -e $F/${RUN}_s$k.gates/lane_done ] || stop "$RUN s$k not done (see lane_${RUN}_s$k.out, logs/shop12/)"; done
  if [ $RUN = shop12t ] && grep -l -w "NaN\|Infinity" $F/shop12t_s*/teacher.jsonl > /dev/null 2>&1; then stop "NaN in a teacher.jsonl"; fi
done
mkdir -p out
[ -s out/finals.sha256 ] || shasum -a 256 $F/shop12t_s*/final.zip $F/shop12c_s*/final.zip > out/finals.sha256
cat out/finals.sha256 >> "$S"
$PE scripts/shop12_check.py verify-pins --pins out/finals.sha256 --shop10-results $SRC/out/panel/results.json \
    --shop11-results ~/jru/shop11_run/out > out/verify_pins.txt 2>&1 || stop "verify-pins (out/verify_pins.txt)"
st "verify-pins ok"
if [ ! -s out/agree.jsonl ]; then
  for k in 1 2 3; do
    for m in $F/shop12t_s$k/final.zip $F/shop12c_s$k/final.zip $F/shop10v_s$k/final.zip; do
      $PE scripts/lh_teacher.py agree --model $m --dirs runs/shop12_labels/s$k --out out/agree.tmp >> out/agree.log 2>&1 \
          || stop "agree $m"
    done
  done
  mv out/agree.tmp out/agree.jsonl
fi
st "agree done ($(wc -l < out/agree.jsonl) lines)"
[ -s out/E12.json ] || { $PE scripts/shop12_check.py expected --out out/E12.json > out/expected.txt 2>&1 || stop "expected (out/expected.txt)"; }
st "expected ok"
A="shop12t_s1+ov2 shop12t_s2+ov2 shop12t_s3+ov2 shop12c_s1+ov2 shop12c_s2+ov2 shop12c_s3+ov2"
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
$PE scripts/shop12_check.py validity --results $R --expected out/E12.json --out-dir out > out/validity.log 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: nothing recorded (plan section 6)"
shasum -a 256 $R > out/results.sha256
$PE scripts/shop12_check.py record --validity out/validity.json --results $R --data-out data/jackdaw_0.2.3 > out/record.txt 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record (out/record.txt)"
shasum -a 256 -c out/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
$PE scripts/shop12_check.py readout --results $R --agree out/agree.jsonl --validity out/validity.json \
    --shop10-results $SRC/out/panel/results.json --shop11-results ~/jru/shop11_run/out --out-dir out > out/readout.log 2>&1; rc=$?
st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused (out/readout.log)"
git status --porcelain -- data >> "$S"
st "ALLDONE"
