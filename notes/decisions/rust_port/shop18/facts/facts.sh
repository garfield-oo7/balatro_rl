#!/bin/bash
# shop18 facts job, on the Mac in the scratch clone ~/jru/shop18_work/build (after build/smoke.sh ALLDONE):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop18/facts/facts.sh > ~/jru/shop18_work/facts.nohup 2>&1 &
# (c) labels-split on shop12's labels (no games; first, so an analysis bug shows before the games);
# (a) arms AO LH2AO LHK on shop13c_s1-s3+ov2, deals 930000-930149 (resumable; --chunks fixed at the first start);
# (e) the arms readout; (b) shadow recordings (arm AOS) of shop12t, shop12c, shop13c (s1-s3), deals 931000-931049;
# (d) shadow-split. Models linked read-only (build/smoke.sh links them); shop12 labels read in place. Outputs: text and
# JSON into notes/decisions/rust_port/shop18/facts/out/, games under ~/jru/shop18_work/facts/. Each step skips when its
# output exists, so a rerun resumes. Status file ~/jru/shop18_work/facts_status.txt: ALLDONE or STOP.
W=~/jru/shop18_work; P=~/jru/venvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581
G=$W/facts; S=$W/facts_status.txt; O=notes/decisions/rust_port/shop18/facts/out
L=~/jru/shop12_run/runs/shop12_labels
ARMS_FIRST=930000; ARMS_N=150; SHADOW_FIRST=931000; SHADOW_N=50
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; cp "$S" $O/facts_status.txt 2>/dev/null; exit 1; }
guard() {   # never a deal of the panel or a reserved block
  local lo=$1 hi=$(( $1 + $2 - 1 ))
  for r in 100000:100299 900000:900499 910000:910299 920000:920999; do
    [ $hi -lt ${r%%:*} ] || [ $lo -gt ${r##*:} ] || stop "deals $lo-$hi overlap the reserved block $r"
  done
}
guard $ARMS_FIRST $ARMS_N; guard $SHADOW_FIRST $SHADOW_N
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd $W/build || stop "no build clone"
mkdir -p $G $O
for k in 1 2 3; do for m in shop10v shop12t shop12c shop13c; do [ -e $F/${m}_s$k ] || stop "model link $F/${m}_s$k missing (run build/smoke.sh first)"; done; done
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/{shop10v,shop12t,shop12c,shop13c}_s{1,2,3}/final.zip >> "$S"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 9 ] && WK=9
# (c)
if [ ! -s $O/labels_split.json ]; then
  st "labels-split start"
  /usr/bin/time -p $P scripts/shop18_facts.py labels-split --dirs $L/s1 $L/s2 $L/s3 --out-json $O/labels_split.json \
      > $G/labels_split.log 2>&1; rc=$?
  st "labels-split exit=$rc $(grep real $G/labels_split.log | tail -1)"; [ $rc -eq 0 ] || stop "labels-split gates or error ($G/labels_split.log)"
fi
# (a)
[ -s $G/chunks.txt ] || echo $WK > $G/chunks.txt
K=$(cat $G/chunks.txt)
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
if [ ! -s $G/arms/results.json ]; then
  st "arms start workers=$WK chunks=$K"
  if [ -d $G/arms ]; then
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms AO LH2AO LHK --seed-offset $ARMS_FIRST --seeds $ARMS_N \
        --workers $WK --chunks $K --out $G/arms >> $G/arms.log 2>&1; rc=$?
  else
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms AO LH2AO LHK --seed-offset $ARMS_FIRST --seeds $ARMS_N \
        --workers $WK --chunks $K --out $G/arms --fresh > $G/arms.log 2>&1; rc=$?
  fi
  st "arms exit=$rc $(grep real $G/arms.log | tail -1)"; [ $rc -eq 0 ] || stop "arms ($G/arms.log; rerun resumes)"
  shasum -a 256 $G/arms/results.json > $O/arms_results.sha256
fi
# (e)
if [ ! -s $O/arms.json ]; then
  $P scripts/shop18_facts.py arms --results $G/arms/results.json --out-json $O/arms.json > $G/arms_readout.log 2>&1; rc=$?
  st "arms readout exit=$rc"; [ $rc -eq 0 ] || stop "arms readout checks ($G/arms_readout.log)"
fi
# (b)
D=""
for m in shop12t shop12c shop13c; do
  for k in 1 2 3; do
    d=$G/shadow/${m}_s$k; D="$D $d"
    if [ ! -s $d/complete.json ]; then
      st "shadow ${m}_s$k start"
      /usr/bin/time -p $P scripts/lh_teacher.py record --agent ${m}_s$k+ov2 --arm AOS --first $SHADOW_FIRST --games $SHADOW_N \
          --workers $WK --chunk 2 --out $d >> $G/shadow_${m}_s$k.log 2>&1; rc=$?
      st "shadow ${m}_s$k exit=$rc $(grep real $G/shadow_${m}_s$k.log | tail -1)"; [ $rc -eq 0 ] || stop "shadow ${m}_s$k (rerun resumes)"
    fi
  done
done
for m in shop12t shop12c shop13c; do
  $P scripts/lh_teacher.py summary --dirs $G/shadow/${m}_s1 $G/shadow/${m}_s2 $G/shadow/${m}_s3 --out $O/shadow_summary_$m.json \
      > /dev/null 2>&1 || stop "shadow summary $m"
done
# (d)
if [ ! -s $O/shadow_split.json ]; then
  $P scripts/shop18_facts.py shadow-split --dirs $D --lh-results $G/arms/results.json --lh-labels $L/s1 $L/s2 $L/s3 \
      --out-json $O/shadow_split.json > $G/shadow_split.log 2>&1; rc=$?
  st "shadow-split exit=$rc"; [ $rc -eq 0 ] || stop "shadow-split ($G/shadow_split.log)"
fi
st "ALLDONE"
cp "$S" $O/facts_status.txt
