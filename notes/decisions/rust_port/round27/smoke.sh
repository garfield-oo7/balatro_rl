#!/bin/bash
# Round 27 smoke (round27_plan.md section 8), Mac, copy s1: control range 963000-963019, treatment on the derived list,
# smoke check against the archived shop25 smoke and identity records. Starts after the panel row ends.
H=2342c2b9f3bdd293b2734e12015aa1ec6eb0c200
R=$HOME/personal_projects/balatro_rl/jobs/round27; O=$R/out; cd $R/run || exit 1
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 $HOME/personal_projects/balatro_rl/.venvs/py-rust023/bin/python"
AR=$HOME/balatro_backup/from_linux/shop25
st() { echo "$(date -u +%FT%TZ) $*" >> $O/smoke_status.txt; }
fail() { st "FAILED $*"; touch $O/smoke_FAILED; exit 1; }
while [ ! -e $O/panel_LH2RRAOa4/DONE ] && [ ! -e $O/panel_FAILED ]; do sleep 60; done
st "panel ended; $(pmset -g batt | head -1)"
pmset -g batt | head -1 | grep -q "AC Power" || { st "WAIT_AC (not on AC)"; touch $O/smoke_WAIT_AC; exit 2; }
$PY scripts/machine.py >> $O/smoke_status.txt 2>&1
st "control start"
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RRAOa4 --seed-offset 963000 --seeds 20 --workers 10 \
  --out $O/smoke_control --round27-head $H --fresh > $O/smoke_control.log 2>&1 || fail "control rc=$?"
st "control done"
$PY scripts/round27_check.py lists-b --stage smoke --control $O/smoke_control --deals 963000 20 --copies 1 --build-head $H \
  --out $O/smoke_list.txt --platform mac > $O/smoke_lists.log 2>&1 || fail "lists-b rc=$?"
st "list $(wc -l < $O/smoke_list.txt) pairs sha256 $(shasum -a 256 $O/smoke_list.txt | cut -d' ' -f1)"
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78AOa4 --lh-deal-list $O/smoke_list.txt --workers 11 \
  --out $O/smoke_treatment --round27-head $H --fresh > $O/smoke_treatment.log 2>&1 || fail "treatment rc=$?"
st "treatment done"
$PY scripts/round27_check.py pin-archive --set smoke --archive $AR --out $O/smoke_pins.sha256 > $O/smoke_pin.log 2>&1 || fail "pin-archive rc=$?"
$PY scripts/round27_check.py smoke --pins $O/smoke_pins.sha256 --archive $AR --control $O/smoke_control \
  --treatment $O/smoke_treatment --build-head $H --out $O/smoke.json --platform mac > $O/smoke_check.log 2>&1; rc=$?
st "smoke check rc=$rc"; [ $rc -eq 0 ] && touch $O/smoke_DONE || fail "smoke check rc=$rc"
