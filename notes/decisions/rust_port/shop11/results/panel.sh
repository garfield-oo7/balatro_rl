#!/bin/bash
# shop11 panel: pins, expected identities, the six LH v2 cells, validity, record, readout (shop11_plan.md sections 4.5,
# 5). Run on the Mac in the production clone ~/jru/shop11_run (a clone of a bundle of jackdaw-rust-upgrade at the run
# commit):   bash notes/decisions/rust_port/shop11/results/panel.sh [fresh|resume]
# The shop10v finals and shop10's validated results.json are read from ~/jru/shop10_run through symlinks (read-only).
# Two panel invocations, LH2AO (the primary) first, then LH2, each into its own out folder: the driver rewrites
# results.json at the end of every invocation with that invocation's jobs only (rust_shop_panel.py main), so the two
# results files are kept apart and validity, record and readout read both (Sol plan r1). --chunks K with K = W: three
# jobs per invocation give 3W contiguous chunks, three full waves of W workers. K is written to out/chunks.txt in fresh
# mode and read back on resume, because the checkpoint files are named _part<c>of<K> and W from machine.py moves with
# free memory (a different K would replay every game). resume skips an arm whose results.json exists and resumes the
# other from its checkpoints.
# Status file ~/jru/shop11_run/panel_status.txt: one line per step with its exit code; ALLDONE or STOP at the end.
MODE=${1:-fresh}
R=~/jru/shop11_run; S=$R/panel_status.txt; P=~/jru/venvs/py-rust023/bin/python; O=$R/out; SRC=~/jru/shop10_run
cd $R || exit 1; mkdir -p $O
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> $S; }
stop() { st "STOP $*"; exit 1; }
st "start mode=$MODE head=$(git rev-parse HEAD) dirty=$(git status --porcelain | wc -l | tr -d ' ')"
F=runs/jackdaw_0.2.3+scoreapi.597d581; mkdir -p $F
for k in 1 2 3; do [ -e $F/shop10v_s$k ] || ln -s $SRC/$F/shop10v_s$k $F/shop10v_s$k; done
[ -e $O/shop10_results.json ] || ln -s $SRC/out/panel/results.json $O/shop10_results.json
C="--shop10-results $O/shop10_results.json"
$P scripts/shop11_check.py verify-pins $C > $O/verify_pins.txt 2>&1 || stop "verify-pins (see $O/verify_pins.txt)"
st "verify-pins ok"
if [ "$MODE" = fresh ] || [ ! -s $O/E11.json ]; then
  $P scripts/shop11_check.py expected --out $O/E11.json $C > $O/expected.txt 2>&1; rc=$?
  st "expected exit=$rc"; [ $rc -eq 0 ] || stop "expected identities refused (see $O/expected.txt)"
fi
A="shop10v_s1+ov2 shop10v_s2+ov2 shop10v_s3+ov2"
W=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8
if [ "$MODE" = fresh ] || [ ! -s $O/chunks.txt ]; then echo $W > $O/chunks.txt; fi
K=$(cat $O/chunks.txt)
st "panel workers=$W chunks=$K"
for ARM in LH2AO LH2; do
  D=$O/panel_$ARM
  if [ "$MODE" = resume ] && [ -s $D/results.json ]; then st "panel $ARM already done"; continue; fi
  if [ "$MODE" = fresh ]; then
    $P scripts/rust_shop_panel.py --agents $A --arms $ARM --workers $W --chunks $K --out $D --fresh > $O/panel_$ARM.log 2>&1; rc=$?
  else
    $P scripts/rust_shop_panel.py --agents $A --arms $ARM --workers $W --chunks $K --out $D >> $O/panel_$ARM.log 2>&1; rc=$?
  fi
  st "panel $ARM exit=$rc"; [ $rc -eq 0 ] || stop "panel $ARM failed (resume with: bash panel.sh resume)"
done
RES="$O/panel_LH2AO/results.json $O/panel_LH2/results.json"
$P scripts/shop11_check.py validity --expected $O/E11.json --results $RES --json-out $O/validity.json $C \
    > $O/validity.txt 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: nothing recorded (plan section 6): owner"
shasum -a 256 $RES > $O/results.sha256; st "results sha256 $(cut -c1-16 $O/results.sha256 | tr '\n' ' ')"
$P scripts/shop11_check.py record --validity $O/validity.json --results $RES --data-out data/jackdaw_0.2.3 \
    --entry "shop11 LH v2 + AO" $C > $O/record.txt 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record failed"
shasum -a 256 -c $O/results.sha256 >> $S 2>&1 || stop "results.json changed"
$P scripts/shop11_check.py readout --validity $O/validity.json --results $RES --out $O/readout.json $C \
    > $O/readout.txt 2>&1; rc=$?
st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused"
git diff --stat -- data >> $S
st "ALLDONE"
