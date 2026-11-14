#!/bin/bash
# shop12 smoke, lanes part (Sol plan r1 findings 1 and 3), on the Mac in the smoke clone after smoke.sh recorded the
# smoke labels (runs/shop12_smoke_labels/s1):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop12/build/smoke2.sh > smoke2.nohup 2>&1 &
# The teacher and control lanes of copy 1 at shop10's smoke profile (102,400 steps, gates every 50,000); the teacher
# trainer is killed once its first milestone checkpoint (START + 50,000) exists and the lane is recovered (RECOVER=1);
# then smoke_check.py (hook not saved, one imitation step per update across the recovery, manifest, control clean,
# KL calibration) and the agreement of the three models on the smoke labels' held-out deals.
# Status file smoke2_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/smoke2_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD)"
PE=~/jru/venvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581
[ -s runs/shop12_smoke_labels/s1/complete.json ] || stop "no smoke labels"
rm -rf $F/shop12t_s1 $F/shop12c_s1 $F/shop12t_s1.* $F/shop12c_s1.* logs/shop12
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export LANE_STEPS=102400 GATE_EVERY=50000 TEACH_COEF=1.0 TEACH_STEPS=1 TEACH_BATCH=256 LABELS=runs/shop12_smoke_labels
START=$(unzip -p $F/shop10v_s1/final.zip data | $PE -c 'import json, sys; print(json.load(sys.stdin)["num_timesteps"])')
TOTAL=$((START + 102400)); MS=$((START + 50000))
st "START=$START TOTAL=$TOTAL kill at ckpt ppo_${MS}_steps.zip"
bash scripts/shop12_mac_lanes.sh shop12c 1 > smoke2_lane_c.out 2>&1 & C=$!
bash scripts/shop12_mac_lanes.sh shop12t 1 > smoke2_lane_t.out 2>&1 & T=$!
until [ -s $F/shop12t_s1/ckpt/ppo_${MS}_steps.zip ] || ! kill -0 $T 2> /dev/null; do sleep 2; done
sleep 3
PAT="run-name shop12t""_s1"
pkill -TERM -f "$PAT" && st "killed the teacher trainer after ppo_${MS}_steps.zip" || stop "no teacher trainer to kill (finished early?)"
wait $T; st "teacher lane exit=$? (expected non-zero)"
RECOVER=1 bash scripts/shop12_mac_lanes.sh shop12t 1 > smoke2_lane_t_recover.out 2>&1; rt=$?
wait $C; rc=$?
st "recovered teacher lane exit=$rt control lane exit=$rc"
[ $rt -eq 0 ] && [ $rc -eq 0 ] || stop "lanes (see smoke2_lane_*.out, logs/shop12/)"
# a recovery with other settings is refused before anything is written (Sol plan r1 finding 4)
cp $F/shop12t_s1/manifest.json smoke2_manifest_before.json
$PY scripts/train_ppo_baseline.py --resume $F/shop12t_s1/ckpt/ppo_${MS}_steps.zip --shop-actions --discard-menu --actions 640 \
    --seed-in-prefix --native --native-threads 4 --obs-version v2 --n-envs 5 --torch-threads 2 --timesteps $TOTAL --seed 1 \
    --run-name shop12t_s1 --teacher-labels $LABELS/s1 --teacher-coef 0.5 --teacher-steps 1 --teacher-batch 256 > smoke2_refusal.out 2>&1
rr=$?; cmp -s smoke2_manifest_before.json $F/shop12t_s1/manifest.json; same=$?
st "mismatched recovery exit=$rr (want non-zero) manifest unchanged=$([ $same -eq 0 ] && echo yes || echo NO)"
[ $rr -ne 0 ] && [ $same -eq 0 ] || stop "mismatched recovery not refused cleanly"
$PE notes/decisions/rust_port/shop12/build/smoke_check.py $F $START $TOTAL > smoke2_check.json 2> smoke2_check.err
rc=$?; st "smoke_check exit=$rc"; [ $rc -eq 0 ] || stop "smoke_check FAIL (smoke2_check.json)"   # Sol eval r1 note 8
for m in $F/shop12t_s1/final.zip $F/shop12c_s1/final.zip $F/shop10v_s1/final.zip; do
  $PE scripts/lh_teacher.py agree --model $m --dirs runs/shop12_smoke_labels/s1 --out smoke2_agree.jsonl >> smoke2_agree.log 2>&1 || stop "agree $m"
done
st "ALLDONE"
