#!/bin/bash
# shop18 production (plan sections 3-5, AM1), on the Mac in the production clone ~/jru/shop18_work/run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop18/results/pipeline.sh > ~/jru/shop18_work/pipeline.nohup 2>&1 &
# Waits for labels.sh's ALLDONE (~/jru/shop18_work/labels_status.txt; STOP stops). Then: start models pinned; training in
# three waves of three lanes (shop18c 1 2 3; shop18t 1 2 3 with TEACH_TARGET v2 on runs/shop18_labels/sK; shop18d 1 2 3,
# seed K+10; scripts/shop18_mac_lanes.sh, +1M, gates every 250k); finals pinned; verify-pins; the gate on the held-out
# AOS labels; expected identities; the fresh block 920000-921999 (arm AO, nine agents, 18,000 games) and the panel
# 100000-100299 (arms A and AO, 5,400 games); validity per block; record (fresh into data/shop18_fresh920000/, panel
# into data/jackdaw_0.2.3/); the readout. Each stage is skipped when its output exists, so a rerun resumes. Status file
# ~/jru/shop18_work/pipeline_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop18_work; S=$W0/pipeline_status.txt; O=out
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
until grep -q ALLDONE $W0/labels_status.txt 2>/dev/null; do
  grep -q STOP $W0/labels_status.txt 2>/dev/null && stop "labels stopped ($W0/labels_status.txt)"
  sleep 300
done
for k in 1 2 3; do [ -s runs/shop18_labels/s$k/complete.json ] || stop "labels s$k incomplete"; done
st "labels complete"
F=runs/jackdaw_0.2.3+scoreapi.597d581
mkdir -p $O
shasum -a 256 $F/shop13c_s*/final.zip > $O/start_models.sha256
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $O/start_models.sha256) > /dev/null \
  || stop "start models off their pins ($O/start_models.sha256)"
st "start models pinned"
PE=~/jru/venvs/py-rust023/bin/python
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export TEACH_COEF=1.0 TEACH_STEPS=1 TEACH_BATCH=256 TEACH_TARGET=v2 LABELS=runs/shop18_labels
for RUN in shop18c shop18t shop18d; do
  pids=""
  for k in 1 2 3; do
    if [ -e $F/${RUN}_s$k.gates/lane_done ]; then continue; fi
    bash scripts/shop18_mac_lanes.sh $RUN $k > $O/lane_${RUN}_s$k.out 2>&1 & pids="$pids $!"
  done
  st "wave $RUN started (pids$pids)"
  rc=0; for p in $pids; do wait $p || rc=1; done
  st "wave $RUN exit=$rc"
  for k in 1 2 3; do [ -e $F/${RUN}_s$k.gates/lane_done ] || stop "$RUN s$k not done (see $O/lane_${RUN}_s$k.out, logs/shop18/)"; done
done
[ -s $O/finals.sha256 ] || shasum -a 256 $F/shop18t_s*/final.zip $F/shop18c_s*/final.zip $F/shop18d_s*/final.zip > $O/finals.sha256
cat $O/finals.sha256 >> "$S"
$PE scripts/shop18_check.py verify-pins --pins $O/finals.sha256 > $O/verify_pins.txt 2>&1 || stop "verify-pins ($O/verify_pins.txt)"
st "verify-pins ok"
if [ ! -s $O/gate.json ]; then
  $PE scripts/shop18_check.py gate --labels-root runs/shop18_labels --json-out $O/gate.json > $O/gate.txt 2>&1 || stop "gate ($O/gate.txt)"
fi
st "gate $(head -1 $O/gate.txt)"
[ -s $O/E18.json ] || { $PE scripts/shop18_check.py expected --out $O/E18.json > $O/expected.txt 2>&1 || stop "expected ($O/expected.txt)"; }
st "expected ok"
A=""; for r in shop18t shop18c shop18d; do for k in 1 2 3; do A="$A ${r}_s$k+ov2"; done; done
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
[ -s $O/chunks.txt ] || echo 4 > $O/chunks.txt
K=$(cat $O/chunks.txt)
evalblock() {   # evalblock NAME OFFSET N ARMS...: resumable rust_shop_panel run into $O/NAME
  local name=$1 off=$2 n=$3; shift 3
  if [ -s $O/$name/results.json ]; then return 0; fi
  st "$name start workers=$W chunks=$K deals $off+$n arms $*"
  if [ -d $O/$name ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $off --seeds $n --workers $W --chunks $K --out $O/$name >> $O/$name.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $off --seeds $n --workers $W --chunks $K --out $O/$name --fresh > $O/$name.log 2>&1; rc=$?
  fi
  st "$name exit=$rc"; [ $rc -eq 0 ] || stop "$name ($O/$name.log; rerun resumes)"
}
evalblock fresh 920000 2000 AO
evalblock panel 100000 300 A AO
for b in fresh panel; do
  $PE scripts/shop18_check.py validity --block $b --results $O/$b/results.json --expected $O/E18.json \
      --json-out $O/validity_$b.json > $O/validity_$b.txt 2>&1; rc=$?
  st "validity $b exit=$rc"; [ $rc -eq 0 ] || stop "validity $b FAIL: INVALID RUN, nothing recorded ($O/validity_$b.txt)"
done
shasum -a 256 $O/fresh/results.json $O/panel/results.json > $O/results.sha256
for b in fresh panel; do      # record_<block>.txt is written only on success (a failed record leaves .err, rerun retries)
  [ -s $O/record_$b.txt ] && continue
  d=data/jackdaw_0.2.3; [ $b = fresh ] && d=data/shop18_fresh920000
  $PE scripts/shop18_check.py record --block $b --validity $O/validity_$b.json --results $O/$b/results.json \
      --data-out $d > $O/record_$b.err 2>&1 || stop "record $b ($O/record_$b.err)"
  mv $O/record_$b.err $O/record_$b.txt
done
st "record ok"
shasum -a 256 -c $O/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
if [ ! -s $O/readout.json ]; then
  $PE scripts/shop18_check.py readout --fresh-validity $O/validity_fresh.json --fresh-results $O/fresh/results.json \
      --panel-validity $O/validity_panel.json --panel-results $O/panel/results.json --gate $O/gate.json \
      --out $O/readout.json > $O/readout.log 2>&1 || stop "readout refused ($O/readout.log)"
fi
st "readout $(grep 'VERDICT P' $O/readout.txt)"
git status --porcelain -- data >> "$S"
st "ALLDONE"
