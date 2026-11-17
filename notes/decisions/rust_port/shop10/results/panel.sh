#!/bin/bash
# shop10 after training: stage two, panel, validity, record, readout (pre-registration section 3; the concrete commands
# of amendment row "shop10 AM1", Sol freeze r1 finding 3). Run on the Mac in the production clone ~/jru/shop10_run at the
# freeze commit after the three lanes exit 0:   bash panel.sh [fresh|resume]
# Status file ~/jru/shop10_run/panel_status.txt: one line per step with its exit code; ALLDONE or STOP at the end.
MODE=${1:-fresh}
R=~/jru/shop10_run; S=$R/panel_status.txt; P=~/jru/venvs/py-rust023/bin/python; O=$R/out
cd $R || exit 1; mkdir -p $O
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> $S; }
stop() { st "STOP $*"; exit 1; }
st "start mode=$MODE head=$(git rev-parse HEAD) dirty=$(git status --porcelain | wc -l | tr -d ' ')"
F=runs/jackdaw_0.2.3+scoreapi.597d581
for k in 1 2 3; do [ -e $F/shop08c_s$k ] || ln -s ~/jru/wt_launch/$F/shop08c_s$k $F/shop08c_s$k; done
$P scripts/shop10_check.py verify-pins > $O/verify_pins.txt 2>&1 || stop "verify-pins"
st "verify-pins ok"
if [ "$MODE" = fresh ] || [ ! -s $O/E.json ]; then
  $P scripts/shop10_check.py finals --out $O/E.json --report $O/finals_report.txt > $O/finals.txt 2>&1; rc=$?
  st "finals exit=$rc"; [ $rc -eq 0 ] || stop "stage two refused (see $O/finals_report.txt): owner"
fi
A="shop10v_s1+ov2 shop10v_s2+ov2 shop10v_s3+ov2 shop08c_s1+ov2 shop08c_s2+ov2 shop08c_s3+ov2"
W=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8
st "panel workers=$W"
if [ "$MODE" = fresh ]; then
  $P scripts/rust_shop_panel.py --agents $A --arms A AO --workers $W --out $O/panel --fresh > $O/panel.log 2>&1; rc=$?
else
  $P scripts/rust_shop_panel.py --agents $A --arms A AO --workers $W --out $O/panel >> $O/panel.log 2>&1; rc=$?
fi
st "panel exit=$rc"; [ $rc -eq 0 ] || stop "panel failed (resume with: bash panel.sh resume)"
$P scripts/shop10_check.py validity --expected $O/E.json --results $O/panel/results.json --json-out $O/validity.json \
    > $O/validity.txt 2>&1; rc=$?
st "validity exit=$rc"; [ $rc -eq 0 ] || stop "validity FAIL: nothing recorded; the copy stops (section 6): owner"
shasum -a 256 $O/panel/results.json > $O/results.sha256; st "results sha256=$(cut -d' ' -f1 $O/results.sha256)"
$P scripts/shop10_check.py record --validity $O/validity.json --results $O/panel/results.json \
    --data-out data/jackdaw_0.2.3 --entry "shop10 obs v2 continuation" > $O/record.txt 2>&1; rc=$?
st "record exit=$rc"; [ $rc -eq 0 ] || stop "record failed"
shasum -a 256 -c $O/results.sha256 >> $S 2>&1 || stop "results.json changed"
$P scripts/shop10_check.py readout --validity $O/validity.json --expected $O/E.json --results $O/panel/results.json \
    --out $O/readout > $O/readout.txt 2>&1; rc=$?
st "readout exit=$rc"; [ $rc -eq 0 ] || stop "readout refused"
git diff --stat -- data >> $S
st "ALLDONE"
