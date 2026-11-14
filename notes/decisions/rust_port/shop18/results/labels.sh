#!/bin/bash
# shop18 labels (plan section 3 step 2; Round 19 Q3): shadow LH labels, arm AOS (the network plays AO, LH labels every
# routed decision without acting), on shop13c_sK+ov2, deals 94K000-94K599 (600 per copy; deal % 10 == 9 held out).
# On the Mac in the production clone ~/jru/shop18_work/run:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop18/results/labels.sh > ~/jru/shop18_work/labels.nohup 2>&1 &
# Models linked read-only from ~/jru/shop13_run; sha256 checked against the shop13 pins. recording.json pins agent,
# model sha, arm, LH config and range; a rerun resumes (finished deals skipped). Status file
# ~/jru/shop18_work/labels_status.txt: ALLDONE or STOP. Workers: W (default 8, the rest left for the lane smoke).
W=~/jru/shop18_work; P=~/jru/venvs/py-rust023/bin/python; S=$W/labels_status.txt
F=runs/jackdaw_0.2.3+scoreapi.597d581; L=runs/shop18_labels
WK=${WK:-8}
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
guard() {   # never a deal of the panel or a reserved block
  local lo=$1 hi=$(( $1 + $2 - 1 ))
  for r in 100000:100299 900000:900499 910000:910299 920000:921999 930000:931999; do
    [ $hi -lt ${r%%:*} ] || [ $lo -gt ${r##*:} ] || stop "deals $lo-$hi overlap the reserved or seen block $r"
  done
}
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd $W/run || stop "no production clone"
mkdir -p $F $L
for k in 1 2 3; do [ -e $F/shop13c_s$k ] || ln -s ~/jru/shop13_run/$F/shop13c_s$k $F/shop13c_s$k; done
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ') workers=$WK"
shasum -a 256 $F/shop13c_s{1,2,3}/final.zip > $W/labels_models.sha256
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $W/labels_models.sha256) > /dev/null \
  || stop "start model pins differ ($W/labels_models.sha256)"
st "model pins ok (shop13c_s1-s3)"
for k in 1 2 3; do
  first=$(( 940000 + 1000 * k )); guard $first 600
  d=$L/s$k
  if [ ! -s $d/complete.json ]; then
    st "labels s$k start deals $first-$(( first + 599 ))"
    /usr/bin/time -p $P scripts/lh_teacher.py record --agent shop13c_s$k+ov2 --arm AOS --first $first --games 600 \
        --workers $WK --chunk 2 --out $d >> $W/labels_s$k.log 2>&1; rc=$?
    st "labels s$k exit=$rc $(grep real $W/labels_s$k.log | tail -1)"; [ $rc -eq 0 ] || stop "labels s$k (rerun resumes)"
  fi
  $P scripts/lh_teacher.py summary --dirs $d --out $W/labels_summary_s$k.json > /dev/null 2>&1 || stop "summary s$k"
done
st "ALLDONE"
