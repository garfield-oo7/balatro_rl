#!/bin/bash
# shop13 smoke (plan section 6.4), on the Mac in a clone of the branch (~/jru/shop13_work/smoke):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop13/build/smoke.sh > smoke.nohup 2>&1 &
# Steps: link the shop12c finals read-only from ~/jru/shop13_run; a smoke bank of 1,000 games of copy 1 (bank indices
# 50000-50999, outside the production range 0-9999); the late-start and the control lane of copy 1 side by side at
# 102,400 steps with gates every 51,200; then the checks. Status file smoke_status.txt; ALLDONE or STOP at the end.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/smoke_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain | wc -l | tr -d ' ')"
SRC=~/jru/shop13_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
mkdir -p $F runs/jackdaw_0.2.3/drift_states
for k in 1 2 3; do
  mkdir -p $F/shop12c_s$k
  [ -e $F/shop12c_s$k/final.zip ] || ln -s $SRC/$F/shop12c_s$k/final.zip $F/shop12c_s$k/final.zip
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || ln -s $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz
done
shasum -a 256 $F/shop12c_s*/final.zip >> "$S"
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
$PY scripts/late_starts.py record --model $F/shop12c_s1/final.zip --copy 1 --games 1000 --first 50000 \
    --out runs/shop13_banks/s1 > smoke_bank.log 2>&1; rc=$?
st "bank exit=$rc $(tail -1 smoke_bank.log | cut -c1-400)"; [ $rc -eq 0 ] || stop "bank"
export LANE_STEPS=102400 GATE_EVERY=50000 LATE_FRAC=0.5
bash scripts/shop13_mac_lanes.sh shop13l 1 > smoke_lane_l.out 2>&1 & L=$!
bash scripts/shop13_mac_lanes.sh shop13c 1 > smoke_lane_c.out 2>&1 & C=$!
wait $L; rl=$?; wait $C; rc=$?
st "lane shop13l exit=$rl lane shop13c exit=$rc"
[ $rl -eq 0 ] && [ $rc -eq 0 ] || stop "lanes (see smoke_lane_*.out, logs/shop13/)"
for r in shop13l shop13c; do
  d=$F/${r}_s1
  [ -s $d/final.zip ] || stop "$r final.zip missing"
  shasum -a 256 $d/final.zip >> "$S"
done
[ -s $F/shop13l_s1/late_starts.jsonl ] || stop "late_starts.jsonl missing"
[ -e $F/shop13c_s1/late_starts.jsonl ] && stop "the control wrote late_starts.jsonl"
grep -q '"late_starts"' $F/shop13l_s1/manifest.json || stop "manifest without late_starts"
grep -q '"late_starts"' $F/shop13c_s1/manifest.json && stop "control manifest has late_starts"
st "exposure $($PY scripts/late_starts.py exposure $F/shop13l_s1/late_starts.jsonl)"
st "late starts $(grep -c late_start $F/shop13l_s1/late_starts.jsonl) episode ends late/all $(grep episode_end $F/shop13l_s1/late_starts.jsonl | grep -c '"late": true')/$(grep -c episode_end $F/shop13l_s1/late_starts.jsonl)"
st "ALLDONE"
