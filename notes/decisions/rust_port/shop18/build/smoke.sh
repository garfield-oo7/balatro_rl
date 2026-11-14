#!/bin/bash
# shop18 facts build smoke (minimum list items 1-3), on the Mac in the scratch clone ~/jru/shop18_work/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop18/build/smoke.sh > ~/jru/shop18_work/smoke18.nohup 2>&1 &
# 1. unit tests (test_shop18, test_shop17, test_shop12, test_shop09_lh) once at the final code; model pins.
# 2. refactor check: shop13c_s1+ov2 arms LH2AO AO on smoke17's deals 900500-900503 (--chunks 4, as smoke17) equal
#    smoke17's results (identity, rows, every stream; seconds dropped).
# 3. arms AO AOS LHK LH2AO on 930900-930903: AOS equals AO bar the added counters, LHK counters sane; a shadow label
#    recording (lh_teacher record --arm AOS) on 930900-930901 against the AOS rows.
# 4. every facts step on tiny inputs: labels-split (20 games of shop12's s1 labels), shadow-split, arms --copies 1.
# Models linked read-only from ~/jru/shop10_run, shop12_run, shop13_run; shop12 labels and smoke17 read in place.
# Status file ~/jru/shop18_work/smoke18_status.txt: ALLDONE or STOP.
W=~/jru/shop18_work; P=~/jru/venvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581
O=$W/smoke18; S=$W/smoke18_status.txt; B=notes/decisions/rust_port/shop18/build/out
L=~/jru/shop12_run/runs/shop12_labels
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O                      # a rerun skips the steps whose output passed (pytest, the two game runs)
cd $W/build || stop "no build clone"
mkdir -p $F $B
for k in 1 2 3; do
  for r in shop10v:shop10_run shop12t:shop12_run shop12c:shop12_run shop13c:shop13_run; do
    m=${r%%:*}; src=~/jru/${r##*:}/$F/${m}_s$k
    [ -e $F/${m}_s$k ] || ln -s $src $F/${m}_s$k
  done
done
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 $F/{shop10v,shop12t,shop12c,shop13c}_s{1,2,3}/final.zip > $O/model_sha256.txt
cat notes/decisions/rust_port/shop10/results/training/finals_shop10v.sha256 notes/decisions/rust_port/shop12/results/training/finals.sha256 \
    notes/decisions/rust_port/shop13/results/out/finals.sha256 | grep -v shop13l > $O/pins.txt
sort $O/model_sha256.txt | diff - <(sort $O/pins.txt) > $O/pins_diff.txt; rc=$?
st "model pins exit=$rc (12 finals)"; [ $rc -eq 0 ] || stop "model pins ($O/pins_diff.txt)"
if ! grep -q " passed in " $O/pytest.txt 2>/dev/null || grep -qE "failed|error" $O/pytest.txt; then
  $P -m pytest -q tests/test_shop18.py tests/test_shop17.py tests/test_shop12.py tests/test_shop09_lh.py > $O/pytest.txt 2>&1; rc=$?
  st "pytest exit=$rc $(tail -1 $O/pytest.txt)"; [ $rc -eq 0 ] || stop "pytest ($O/pytest.txt)"
else
  st "pytest passed earlier at this build's tests: $(tail -1 $O/pytest.txt) (not rerun)"
fi
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 9 ] && WK=9
if [ ! -s $O/refactor/results.json ]; then
  st "refactor start workers=$WK"
  /usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2AO AO --seed-offset 900500 --seeds 4 \
      --workers $WK --chunks 4 --out $O/refactor --fresh > $O/refactor.log 2>&1; rc=$?
  st "refactor run exit=$rc $(grep real $O/refactor.log | tail -1)"; [ $rc -eq 0 ] || stop "refactor run ($O/refactor.log)"
fi
$P scripts/shop18_facts.py smoke-identity --new $O/refactor/results.json --old ~/jru/shop17_work/smoke17/run/results.json \
    --arms LH2AO AO > $O/refactor_check.txt 2>&1; rc=$?
st "refactor check exit=$rc"; [ $rc -eq 0 ] || stop "refactor identity ($O/refactor_check.txt)"
if [ ! -s $O/arms/results.json ]; then
  st "arms start"
  /usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms AO AOS LHK LH2AO --seed-offset 930900 --seeds 4 \
      --workers $WK --chunks 4 --out $O/arms --fresh > $O/arms.log 2>&1; rc=$?
  st "arms run exit=$rc $(grep real $O/arms.log | tail -1)"; [ $rc -eq 0 ] || stop "arms run ($O/arms.log)"
fi
if [ ! -s $O/shadow/shop13c_s1/complete.json ]; then
  /usr/bin/time -p $P scripts/lh_teacher.py record --agent shop13c_s1+ov2 --arm AOS --first 930900 --games 2 --workers 2 --chunk 1 \
      --out $O/shadow/shop13c_s1 > $O/shadow.log 2>&1; rc=$?
  st "shadow record exit=$rc $(grep real $O/shadow.log | tail -1)"; [ $rc -eq 0 ] || stop "shadow record ($O/shadow.log)"
fi
$P scripts/shop18_facts.py smoke-arms --results $O/arms/results.json --labels $O/shadow/shop13c_s1 > $O/arms_check.txt 2>&1; rc=$?
st "arms check exit=$rc"; [ $rc -eq 0 ] || stop "arms check ($O/arms_check.txt)"
$P scripts/shop18_facts.py labels-split --dirs $L/s1 --max-games 20 --out-json $O/labels_split.json > $O/labels_split.log 2>&1; rc=$?
st "labels-split (20 games) exit=$rc"; [ $rc -eq 0 ] || stop "labels-split ($O/labels_split.log)"
$P scripts/shop18_facts.py shadow-split --dirs $O/shadow/shop13c_s1 --lh-results $O/arms/results.json --lh-labels $L/s1 \
    --out-json $O/shadow_split.json > $O/shadow_split.log 2>&1; rc=$?
st "shadow-split exit=$rc"; [ $rc -eq 0 ] || stop "shadow-split ($O/shadow_split.log)"
$P scripts/shop18_facts.py arms --results $O/arms/results.json --copies 1 --out-json $O/arms_readout.json > $O/arms_readout.log 2>&1; rc=$?
st "arms readout exit=$rc"; [ $rc -eq 0 ] || stop "arms readout ($O/arms_readout.log)"
cp $O/pytest.txt $O/refactor_check.txt $O/arms_check.txt $O/labels_split.txt $O/shadow_split.txt $O/arms_readout.txt \
   $O/model_sha256.txt $B/
cp $S $B/smoke18_status.txt
st "ALLDONE"
cp $S $B/smoke18_status.txt
