#!/bin/bash
# shop20 facts, Part A (no games), on the Mac in a scratch clone under ~/jru/shop20_work/facts:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/facts/records.sh > ~/jru/shop20_work/facts/records.nohup 2>&1 &
# records (A1-A3): data/shop17_confirm910000 (AO, LH2AO; 910000-910299) and shop18's facts arms results.json
# (930000-930149, read in place); shadow (A4): shop18's AOS labels 941000-943599 (read in place, read-only).
# Outputs: notes/decisions/rust_port/shop20/facts/out/{records,shadow}.json. Status ~/jru/shop20_work/facts/records_status.txt.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop20_work/facts; S=$W0/records_status.txt; O=notes/decisions/rust_port/shop20/facts/out
P=~/jru/venvs/py-rust023/bin/python
R930=~/jru/shop18_work/facts/arms/results.json; L=~/jru/shop18_work/run/runs/shop18_labels
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $O
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts | wc -l | tr -d ' ')"
shasum -a 256 $R930 > $O/inputs.sha256
/usr/bin/time -p $P scripts/shop20_facts.py records --csv-root data/shop17_confirm910000/shop_baseline --results930 $R930 \
    --out-json $O/records.json > $W0/records.log 2>&1; rc=$?
st "records exit=$rc $(grep real $W0/records.log | tail -1)"; [ $rc -eq 0 ] || stop "records ($W0/records.log)"
/usr/bin/time -p $P scripts/shop20_facts.py shadow --dirs $L/s1 $L/s2 $L/s3 --out-json $O/shadow.json > $W0/shadow.log 2>&1; rc=$?
st "shadow exit=$rc $(grep real $W0/shadow.log | tail -1)"; [ $rc -eq 0 ] || stop "shadow ($W0/shadow.log)"
st "ALLDONE"
