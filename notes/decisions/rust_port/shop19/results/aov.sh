#!/bin/bash
# shop19 AM1 (shop19_plan.md section 10): the voucher arm AOV vs AO on the shop13c finals, block 970000-970999, in the
# production clone ~/jru/shop19_work/run, after the stream pipeline:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/results/aov.sh > ~/jru/shop19_work/aov.nohup 2>&1 &
# 1. Waits (300 s polls) until ~/jru/shop19_work/pipeline_status.txt has ALLDONE; a STOP there stops this script.
# 2. The shop13c start models (copied by pipeline.sh into runs/) against shop13's finals.sha256 pins.
# 3. rust_shop_panel.py --aov-production, arms AO AOV, agents shop13c_s1-3+ov2, deals 970000+1000, W from
#    scripts/machine.py capped at 12, resumable (an existing out folder is resumed, a finished results.json skipped).
# 4. shop19_aov_check.py aov-validity, record (data/shop19_aov970000/), aov-readout. Each stage is skipped when its
#    output exists, so a rerun resumes.
# Status file ~/jru/shop19_work/aov_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop19_work; S=$W0/aov_status.txt; O=notes/decisions/rust_port/shop19/results/out; R=$O/aov970000
P0=$W0/pipeline_status.txt
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
mkdir -p $O $W0
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
F=runs/jackdaw_0.2.3+scoreapi.597d581
PE=~/jru/venvs/py-rust023/bin/python
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
# 1. wait for the stream pipeline
st "waiting for $P0 ALLDONE"
while ! grep -q "ALLDONE" $P0 2>/dev/null; do
  grep -q "STOP" $P0 2>/dev/null && stop "the stream pipeline stopped ($(grep STOP $P0 | tail -1)); AOV not run"
  sleep 300
done
st "stream pipeline ALLDONE"
# 2. start models
shasum -a 256 $F/shop13c_s*/final.zip > $O/aov_start_models.sha256 || stop "start models missing"
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $O/aov_start_models.sha256) > /dev/null \
  || stop "start models off their pins ($O/aov_start_models.sha256)"
st "start models pinned"
# 3. games
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8; [ "$W" -gt 12 ] && W=12
K=4
if [ ! -s $R/results.json ]; then
  st "AOV games start workers=$W chunks=$K deals 970000+1000 arms AO AOV"
  if [ -d $R ]; then
    $PE scripts/rust_shop_panel.py --aov-production --agents $A --arms AO AOV --seed-offset 970000 --seeds 1000 \
        --workers $W --chunks $K --out $R >> $R.log 2>&1; rc=$?
  else
    $PE scripts/rust_shop_panel.py --aov-production --agents $A --arms AO AOV --seed-offset 970000 --seeds 1000 \
        --workers $W --chunks $K --out $R --fresh > $R.log 2>&1; rc=$?
  fi
  st "AOV games exit=$rc"; [ $rc -eq 0 ] || stop "games ($R.log; rerun resumes)"
fi
# 4. validity, record, readout
$PE scripts/shop19_aov_check.py aov-validity --results $R/results.json --json-out $O/aov_validity.json \
    > $O/aov_validity.txt 2>&1; rc=$?
st "aov-validity exit=$rc $(tail -1 $O/aov_validity.txt)"
[ $rc -eq 0 ] || stop "aov-validity FAIL: INVALID RUN, nothing recorded ($O/aov_validity.txt)"
if [ ! -s $O/aov_record.txt ]; then
  $PE scripts/shop19_aov_check.py record --validity $O/aov_validity.json --results $R/results.json \
      > $O/aov_record.txt 2>&1 || { mv $O/aov_record.txt $O/aov_record_failed.txt; stop "record ($O/aov_record_failed.txt)"; }
fi
st "record ok"
if [ ! -s $O/aov_readout.json ]; then
  $PE scripts/shop19_aov_check.py aov-readout --validity $O/aov_validity.json --results $R/results.json \
      --out $O/aov_readout.json > $O/aov_readout_stdout.txt 2>&1 || stop "aov-readout ($O/aov_readout_stdout.txt)"
fi
st "readout: $(grep -m1 'VERDICT' $O/aov_readout.txt)"
st "ALLDONE"
