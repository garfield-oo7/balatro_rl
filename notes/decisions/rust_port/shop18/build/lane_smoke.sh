#!/bin/bash
# shop18 lane smoke (minimum list item 2; plan section 3 step 3), on the Mac in a clone of the branch
# (~/jru/shop18_work/lsmoke), beside the label recording:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop18/build/lane_smoke.sh > ~/jru/shop18_work/lsmoke.nohup 2>&1 &
# 1. links: shop13c_s1-s3 finals read-only from ~/jru/shop13_run (pins checked), drift states; smoke labels =
#    the facts stage's shadow labels of shop13c_s1 (deals 931000-931049, ~/jru/shop18_work/facts/shadow/shop13c_s1).
# 2. refusals: a shop18t lane with TEACH_TARGET v1 or unset exits 2 before anything is written.
# 3. shop18t_s1 and shop18c_s1 side by side at 102,400 steps, gates every 50,000 (the 50k checkpoint grid, shop13 AM1);
#    the shop18t trainer is killed once its first milestone (START + 50,000) exists and the lane recovered (RECOVER=1);
#    a recovery with --teacher-target v1 is refused with the manifest unchanged; then shop18d_s1 (seed 11).
# 4. lane_smoke_check.py (hook not saved, records per update, KL logged, v2 readouts, manifest target pinned, controls
#    clean, shop18c = shop13c's recipe, shop18d = seed 11 only).
# Status file ~/jru/shop18_work/lsmoke_status.txt: one line per step; ALLDONE or STOP. Outputs under
# notes/decisions/rust_port/shop18/build/lane_smoke/.
cd "$(dirname "$0")/../../../../.." || exit 1
S=~/jru/shop18_work/lsmoke_status.txt; O=notes/decisions/rust_port/shop18/build/lane_smoke
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; cp "$S" $O/lsmoke_status.txt 2>/dev/null; exit 1; }
mkdir -p $O
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests notes/decisions/rust_port/shop18/build | wc -l | tr -d ' ')"
SRC=~/jru/shop13_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
PE=~/jru/venvs/py-rust023/bin/python
mkdir -p $F runs/jackdaw_0.2.3/drift_states runs/shop18_smoke_labels
for k in 1 2 3; do
  mkdir -p $F/shop13c_s$k
  [ -e $F/shop13c_s$k/final.zip ] || ln -s $SRC/$F/shop13c_s$k/final.zip $F/shop13c_s$k/final.zip
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || ln -s $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz
done
[ -e runs/shop18_smoke_labels/s1 ] || ln -s ~/jru/shop18_work/facts/shadow/shop13c_s1 runs/shop18_smoke_labels/s1
[ -s runs/shop18_smoke_labels/s1/complete.json ] || stop "no smoke labels"
shasum -a 256 $F/shop13c_s*/final.zip > $O/start_sha256.txt
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $O/start_sha256.txt) > /dev/null \
  || stop "start model pins"
st "start pins ok"
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export LANE_STEPS=102400 GATE_EVERY=50000 TEACH_COEF=1.0 TEACH_STEPS=1 TEACH_BATCH=256 LABELS=runs/shop18_smoke_labels
# 2. refusals
TEACH_TARGET=v1 bash scripts/shop18_mac_lanes.sh shop18t 1 > $O/refuse_v1.out 2>&1; r1=$?
env -u TEACH_TARGET bash scripts/shop18_mac_lanes.sh shop18t 1 > $O/refuse_unset.out 2>&1; r2=$?
st "refusals: TEACH_TARGET=v1 exit=$r1, unset exit=$r2 (want 2, 2); run folder $( [ -e $F/shop18t_s1 ] && echo PRESENT || echo absent)"
[ $r1 -eq 2 ] && [ $r2 -eq 2 ] && [ ! -e $F/shop18t_s1 ] || stop "lane refusals"
export TEACH_TARGET=v2
# 3. lanes
START=$(unzip -p $F/shop13c_s1/final.zip data | $PE -c 'import json, sys; print(json.load(sys.stdin)["num_timesteps"])')
TOTAL=$((START + 102400)); MS=$((START + 50000))
st "START=$START TOTAL=$TOTAL kill at ckpt ppo_${MS}_steps.zip"
bash scripts/shop18_mac_lanes.sh shop18c 1 > $O/lane_c.out 2>&1 & C=$!
bash scripts/shop18_mac_lanes.sh shop18t 1 > $O/lane_t.out 2>&1 & T=$!
until [ -s $F/shop18t_s1/ckpt/ppo_${MS}_steps.json ] || ! kill -0 $T 2> /dev/null; do sleep 2; done
sleep 3
PAT="run-name shop18t""_s1"
pkill -TERM -f "$PAT" && st "killed the teacher trainer after ppo_${MS}_steps" || stop "no teacher trainer to kill (finished early?)"
wait $T; st "teacher lane exit=$? (expected non-zero)"
RECOVER=1 bash scripts/shop18_mac_lanes.sh shop18t 1 > $O/lane_t_recover.out 2>&1; rt=$?
wait $C; rc=$?
st "recovered teacher lane exit=$rt control lane exit=$rc"
[ $rt -eq 0 ] && [ $rc -eq 0 ] || stop "lanes (see $O/lane_*.out, logs/shop18/)"
cp $F/shop18t_s1/manifest.json $O/manifest_t_before_refusal.json
$PY scripts/train_ppo_baseline.py --resume $F/shop18t_s1/ckpt/ppo_${MS}_steps.zip --shop-actions --discard-menu --actions 640 \
    --seed-in-prefix --native --native-threads 4 --obs-version v2 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 \
    --torch-threads 2 --timesteps $TOTAL --seed 1 --run-name shop18t_s1 --teacher-labels $LABELS/s1 --teacher-coef 1.0 \
    --teacher-steps 1 --teacher-batch 256 --teacher-target v1 > $O/refuse_target_resume.out 2>&1
rr=$?; cmp -s $O/manifest_t_before_refusal.json $F/shop18t_s1/manifest.json; same=$?
st "recovery with --teacher-target v1: exit=$rr (want non-zero) manifest unchanged=$([ $same -eq 0 ] && echo yes || echo NO)"
[ $rr -ne 0 ] && [ $same -eq 0 ] || stop "mismatched-target recovery not refused cleanly"
bash scripts/shop18_mac_lanes.sh shop18d 1 > $O/lane_d.out 2>&1; rd=$?
st "shop18d lane exit=$rd"; [ $rd -eq 0 ] || stop "shop18d lane"
# 4. checks
cd ~/jru/shop18_work/lsmoke || stop "cwd"
$PE notes/decisions/rust_port/shop18/build/lane_smoke_check.py $F $START $TOTAL $SRC/$F/shop13c_s1/manifest.json \
    "$(grep shop13c_s1 notes/decisions/rust_port/shop13/results/out/finals.sha256 | cut -d' ' -f1)" > $O/check.json 2> $O/check.err
rc=$?; st "lane_smoke_check exit=$rc"
for r in shop18t shop18c shop18d; do
  cp $F/${r}_s1/manifest.json $O/manifest_${r}_s1.json
  cp logs/shop18/${r}_lanes.log $O/ 2>/dev/null
  shasum -a 256 $F/${r}_s1/final.zip >> $O/finals_sha256.txt
done
cp $F/shop18t_s1/teacher.jsonl $O/teacher_shop18t_s1.jsonl
cp logs/shop18/checks.jsonl $O/checks.jsonl
for g in $F/shop18*_s1.gates; do ls $g > $O/$(basename $g).txt; done
[ $rc -eq 0 ] || stop "lane_smoke_check FAIL ($O/check.json)"
st "ALLDONE"
cp "$S" $O/lsmoke_status.txt
