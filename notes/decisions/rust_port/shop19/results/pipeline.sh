#!/bin/bash
# shop19 production (notes/decisions/rust_port/shop19_plan.md sections 2-6, with Sol plan r1/r2 as relayed by the
# coordinator), on the Mac in the production clone ~/jru/shop19_work/run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/results/pipeline.sh > ~/jru/shop19_work/pipeline.nohup 2>&1 &
# 1. Start models: shop13c_s1-3 finals and the shop18c/shop18d finals copied (cp, never moved or linked) from
#    ~/jru/shop18_work/run (read-only) into runs/, pinned against shop13's and shop18's finals.sha256.
# 2. Training: six waves of three lanes, ra, fa, rb, fb, rc, fc, each wave K = 1, 2, 3 (scripts/shop19_mac_lanes.sh,
#    +1M, gates every 250k, --reseed; R runs --deal-seed K). After a wave each copy is done, gate-stopped (kept stopped,
#    never replaced, plan section 6) or crashed. A crashed copy is restarted once from scratch with the same seed: its
#    folder and gates folder are moved aside to <name>_crashed_<latest milestone> (nothing deleted) and the lane runs
#    fresh; a second crash stops the pipeline. Never resumed (RECOVER stays a manual tool; the readout flags any recovery).
# 3. lanes.json (shop19_check lanes: done / stopped / recovered / crash restarts, the seeds and deal seeds read from
#    each manifest), finals pinned, verify-pins, expected identities (shop18c/d x3 + the done shop19 copies).
# 4. Evaluation: the reserved fresh block 950000-950999 (1,000 deals, arm AO, every expected agent) and the panel
#    100000-100299 (arms A and AO, the shop19 copies); validity per block; record (fresh into data/shop19_fresh950000/,
#    panel into data/jackdaw_0.2.3/); the readout. Each stage is skipped when its output exists, so a rerun resumes.
# Status file ~/jru/shop19_work/pipeline_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop19_work; S=$W0/pipeline_status.txt; O=notes/decisions/rust_port/shop19/results/out
SRC=~/jru/shop18_work/run
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
mkdir -p $O $W0
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
F=runs/jackdaw_0.2.3+scoreapi.597d581
PE=~/jru/venvs/py-rust023/bin/python
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
# 1. start models and the shop18 comparators (copies; the source clone is read-only)
mkdir -p $F runs/jackdaw_0.2.3/drift_states
for k in 1 2 3; do
  for r in shop13c shop18c shop18d; do
    if [ ! -e $F/${r}_s$k/final.zip ]; then
      mkdir -p $F/${r}_s$k
      cp $SRC/$F/${r}_s$k/final.zip $F/${r}_s$k/final.zip || stop "copy $r s$k"
      cp $SRC/$F/${r}_s$k/manifest.json $F/${r}_s$k/manifest.json || stop "copy $r s$k manifest"
    fi
  done
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || cp $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/ 2>/dev/null
done
shasum -a 256 $F/shop13c_s*/final.zip > $O/start_models.sha256
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $O/start_models.sha256) > /dev/null \
  || stop "start models off their pins ($O/start_models.sha256)"
shasum -a 256 $F/shop18c_s*/final.zip $F/shop18d_s*/final.zip > $O/shop18_finals.sha256
grep -E 'shop18c|shop18d' notes/decisions/rust_port/shop18/results/out/finals.sha256 | sort | diff - <(sort $O/shop18_finals.sha256) > /dev/null \
  || stop "shop18c/d finals off their pins ($O/shop18_finals.sha256)"
st "start models and shop18c/d finals pinned"
# 2. training
latest_ms() { ls "$1"/ckpt/ppo_*_steps.json 2>/dev/null | sed 's/.*ppo_\([0-9]*\)_steps.json/\1/' | sort -n | tail -1; }
for RUN in shop19ra shop19fa shop19rb shop19fb shop19rc shop19fc; do
  pids=""
  for k in 1 2 3; do
    [ -e $F/${RUN}_s$k.gates/lane_done ] && continue
    ls -d $F/${RUN}_s${k}_stopped_* > /dev/null 2>&1 && continue
    bash scripts/shop19_mac_lanes.sh $RUN $k > $O/lane_${RUN}_s$k.out 2>&1 & pids="$pids $!"
  done
  [ -n "$pids" ] && st "wave $RUN started (pids$pids)"
  for p in $pids; do wait $p; done
  for k in 1 2 3; do
    n=${RUN}_s$k
    [ -e $F/$n.gates/lane_done ] && continue
    if ls -d $F/${n}_stopped_* > /dev/null 2>&1; then st "$n GATE STOPPED ($(ls -d $F/${n}_stopped_* | head -1)); kept, never replaced"; continue; fi
    ls -d $F/${n}_crashed_* > /dev/null 2>&1 && stop "$n crashed again after its one restart (see $O/lane_$n.out, logs/shop19/)"
    [ -e $F/$n.recovery_attempt ] && stop "$n has a recovery attempt: not restarted by the pipeline"
    if [ -d $F/$n.lock ]; then
      lp=$(cat $F/$n.lock/pid 2>/dev/null); if [ -n "$lp" ] && kill -0 "$lp" 2>/dev/null; then stop "$n locked by live pid $lp"; fi
      rm -f $F/$n.lock/pid; rmdir $F/$n.lock
    fi
    ms=$(latest_ms $F/$n); ms=${ms:-0}
    [ -d $F/$n ] && mv $F/$n $F/${n}_crashed_$ms
    [ -d $F/$n.gates ] && mv $F/$n.gates $F/${n}_crashed_$ms.gates
    mv $O/lane_$n.out $O/lane_${n}_crashed_$ms.out 2>/dev/null
    st "$n CRASHED (latest milestone $ms): moved aside to ${n}_crashed_$ms; restart from scratch, same seed"
    bash scripts/shop19_mac_lanes.sh $RUN $k > $O/lane_$n.out 2>&1
    if [ -e $F/$n.gates/lane_done ]; then st "$n restarted and done"
    elif ls -d $F/${n}_stopped_* > /dev/null 2>&1; then st "$n restarted, then GATE STOPPED; kept"
    else stop "$n restart failed (see $O/lane_$n.out)"; fi
  done
  st "wave $RUN finished"
done
# 3. lanes, pins, identities
$PE scripts/shop19_check.py lanes --json-out $O/lanes.json > $O/lanes.txt 2>&1 || stop "lanes ($O/lanes.txt)"
st "lanes $(tail -1 $O/lanes.txt)"
if [ ! -s $O/finals.sha256 ]; then
  for f in $F/shop19*_s[123]/final.zip; do [ -e "$(dirname $f).gates/lane_done" ] && shasum -a 256 $f; done > $O/finals.sha256
  cat $O/shop18_finals.sha256 >> $O/finals.sha256
fi
cat $O/finals.sha256 >> "$S"
$PE scripts/shop19_check.py verify-pins --pins $O/finals.sha256 --lanes $O/lanes.json > $O/verify_pins.txt 2>&1 || stop "verify-pins ($O/verify_pins.txt)"
st "verify-pins ok"
[ -s $O/E19.json ] || { $PE scripts/shop19_check.py expected --lanes $O/lanes.json --out $O/E19.json > $O/expected.txt 2>&1 || stop "expected ($O/expected.txt)"; }
st "expected ok ($(tail -1 $O/expected.txt))"
# 4. evaluation
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
[ -s $O/chunks.txt ] || echo 4 > $O/chunks.txt
K=$(cat $O/chunks.txt)
evalblock() {   # evalblock NAME OFFSET N ARMS...: resumable rust_shop_panel run into $O/NAME, agents from E19 for the block
  local name=$1 off=$2 n=$3; shift 3
  local A; A=$($PE scripts/shop19_check.py agents --expected $O/E19.json --block $name) || stop "agents $name"
  if [ -s $O/$name/results.json ]; then return 0; fi
  st "$name start workers=$W chunks=$K deals $off+$n arms $* agents $(echo $A | wc -w | tr -d ' ')"
  if [ -d $O/$name ]; then
    $PE scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $off --seeds $n --workers $W --chunks $K --out $O/$name >> $O/$name.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $off --seeds $n --workers $W --chunks $K --out $O/$name --fresh > $O/$name.log 2>&1; rc=$?
  fi
  st "$name exit=$rc"; [ $rc -eq 0 ] || stop "$name ($O/$name.log; rerun resumes)"
}
evalblock fresh 950000 1000 AO
evalblock panel 100000 300 A AO
for b in fresh panel; do
  $PE scripts/shop19_check.py validity --block $b --results $O/$b/results.json --expected $O/E19.json \
      --json-out $O/validity_$b.json > $O/validity_$b.txt 2>&1; rc=$?
  st "validity $b exit=$rc"; [ $rc -eq 0 ] || stop "validity $b FAIL: INVALID RUN, nothing recorded ($O/validity_$b.txt)"
done
shasum -a 256 $O/fresh/results.json $O/panel/results.json > $O/results.sha256
for b in fresh panel; do      # record_<block>.txt is written only on success (a failed record leaves .err, rerun retries)
  [ -s $O/record_$b.txt ] && continue
  d=data/jackdaw_0.2.3; [ $b = fresh ] && d=data/shop19_fresh950000
  $PE scripts/shop19_check.py record --block $b --validity $O/validity_$b.json --results $O/$b/results.json \
      --data-out $d > $O/record_$b.err 2>&1 || stop "record $b ($O/record_$b.err)"
  mv $O/record_$b.err $O/record_$b.txt
done
st "record ok"
shasum -a 256 -c $O/results.sha256 >> "$S" 2>&1 || stop "results.json changed"
if [ ! -s $O/readout.json ]; then
  $PE scripts/shop19_check.py readout --lanes $O/lanes.json --fresh-validity $O/validity_fresh.json --fresh-results $O/fresh/results.json \
      --panel-validity $O/validity_panel.json --panel-results $O/panel/results.json \
      --out $O/readout.json > $O/readout.log 2>&1 || stop "readout refused ($O/readout.log)"
fi
st "readout $(grep 'VERDICT S' $O/readout.txt)"
git status --porcelain -- data >> "$S"
st "ALLDONE"
