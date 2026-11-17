#!/bin/bash
# shop12 production labels (plan section 2), on the Mac in the production clone ~/jru/shop12_run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop12/build/record.sh > record.nohup 2>&1 &
# (own process group: stop with `kill -- -<pid>`; a restart resumes, each finished deal is skipped and the folder's
# recorded identity must match). Copies 1, 2, 3 in turn: deals 31K000-31K599 with shop10v_sK+ov2 (arm LH2AO), workers
# from scripts/machine.py (at most 12), then the summary of each folder. The start models are linked read-only from
# ~/jru/shop10_run. Status file record_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
S=$PWD/record_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l | tr -d ' ')"
SRC=~/jru/shop10_run; F=runs/jackdaw_0.2.3+scoreapi.597d581
mkdir -p $F
for k in 1 2 3; do
  mkdir -p $F/shop10v_s$k
  for f in final.zip manifest.json; do [ -e $F/shop10v_s$k/$f ] || ln -s $SRC/$F/shop10v_s$k/$f $F/shop10v_s$k/$f; done
done
shasum -a 256 -c - >> "$S" 2>&1 <<EOF || stop "start model pins"
a568042cf563e2d6477ecccf25c2f1d8b66e90528e07c964c67089c421956839  $F/shop10v_s1/final.zip
1f1ed510525db6be8dedc5e1d47947c26cdb4604e8ebd7dcfb12ef4e6cb16260  $F/shop10v_s2/final.zip
4c58d5189044f02d32cff12fcbd495b3a6cb2baaa5bbd4f50130351577b67c97  $F/shop10v_s3/final.zip
EOF
P=~/jru/venvs/py-rust023/bin/python
for k in 1 2 3; do
  W=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
  st "copy $k workers=$W"
  $P scripts/lh_teacher.py record --agent shop10v_s$k+ov2 --first 31${k}000 --games 600 --workers $W --chunk 1 \
      --out runs/shop12_labels/s$k > record_s$k.log 2>&1; rc=$?
  st "copy $k record exit=$rc"; [ $rc -eq 0 ] || stop "record copy $k (see record_s$k.log)"
  $P scripts/lh_teacher.py summary --dirs runs/shop12_labels/s$k --out labels_summary_s$k.json > /dev/null 2>&1
  st "copy $k summary exit=$?"
done
st "ALLDONE"
