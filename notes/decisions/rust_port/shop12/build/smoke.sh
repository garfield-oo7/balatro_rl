#!/bin/bash
# shop12 smoke (plan section 5.3), on the Mac in a clone of the branch (~/jru/shop12_work/smoke):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop12/build/smoke.sh > smoke.nohup 2>&1 &
# (its own process group: stop the whole tree with `kill -- -<pid>`). Steps: link the start models read-only from
# ~/jru/shop10_run; record 40 games of copy 1 on deals 319000-319039 (outside the production range); then the teacher
# and the control lane of copy 1 side by side at 51,200 steps with gates every 25,600; then the summaries.
# Status file smoke_status.txt: one line per step with its exit code; ALLDONE or STOP at the end.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/smoke_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain | wc -l | tr -d ' ')"
SRC=~/jru/shop10_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
mkdir -p $F runs/jackdaw_0.2.3/drift_states
for k in 1 2 3; do
  mkdir -p $F/shop10v_s$k
  for f in final.zip manifest.json; do [ -e $F/shop10v_s$k/$f ] || ln -s $SRC/$F/shop10v_s$k/$f $F/shop10v_s$k/$f; done
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || ln -s $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz
done
shasum -a 256 $F/shop10v_s*/final.zip >> "$S"
PE=~/jru/venvs/py-rust023/bin/python
PT=~/jru/shop10_work/module/venv/bin/python
$PE scripts/lh_teacher.py record --agent shop10v_s1+ov2 --first 319000 --games 40 --workers 9 --chunk 1 \
    --out runs/shop12_smoke_labels/s1 > smoke_record.log 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record"
$PE scripts/lh_teacher.py summary --dirs runs/shop12_smoke_labels/s1 --out smoke_labels_summary.json > /dev/null 2>&1
st "summary exit=$?"
export PY=$PT MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export LANE_STEPS=51200 GATE_EVERY=25600 TEACH_COEF=${TEACH_COEF:-1.0} TEACH_STEPS=1 TEACH_BATCH=256
export LABELS=runs/shop12_smoke_labels
bash scripts/shop12_mac_lanes.sh shop12t 1 > smoke_lane_t.out 2>&1 & T=$!
bash scripts/shop12_mac_lanes.sh shop12c 1 > smoke_lane_c.out 2>&1 & C=$!
wait $T; rt=$?; wait $C; rc=$?
st "lane shop12t exit=$rt lane shop12c exit=$rc"
[ $rt -eq 0 ] && [ $rc -eq 0 ] || stop "lanes (see smoke_lane_*.out, logs/shop12/)"
for r in shop12t shop12c; do
  d=runs/jackdaw_0.2.3+scoreapi.597d581/${r}_s1
  [ -s $d/final.zip ] || stop "$r final.zip missing"
  shasum -a 256 $d/final.zip >> "$S"
done
[ -s runs/jackdaw_0.2.3+scoreapi.597d581/shop12t_s1/teacher.jsonl ] || stop "teacher.jsonl missing"
[ -e runs/jackdaw_0.2.3+scoreapi.597d581/shop12c_s1/teacher.jsonl ] && stop "the control wrote teacher.jsonl"
for r in shop12t shop12c; do
  $PE scripts/lh_teacher.py agree --model runs/jackdaw_0.2.3+scoreapi.597d581/${r}_s1/final.zip \
      --dirs runs/shop12_smoke_labels/s1 --out smoke_agree.jsonl >> smoke_agree.log 2>&1 || stop "agree $r"
done
$PE scripts/lh_teacher.py agree --model $F/shop10v_s1/final.zip --dirs runs/shop12_smoke_labels/s1 --out smoke_agree.jsonl >> smoke_agree.log 2>&1
st "ALLDONE"
