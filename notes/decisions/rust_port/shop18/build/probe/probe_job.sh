#!/bin/bash
# shop18 build: unit tests then the probe, in ~/jru/shop18_work/build2. Status: ~/jru/shop18_work/probe_status.txt
W=~/jru/shop18_work; P=~/jru/venvs/py-rust023/bin/python; S=$W/probe_status.txt; O=$W/probe_out
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd $W/build2 || { st "STOP no clone"; exit 1; }
mkdir -p $O
st "start build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d " ")"
/usr/bin/time -p $P -m pytest -q -p no:cacheprovider tests/test_shop18_teacher.py tests/test_shop18.py tests/test_shop12.py > $O/pytest.txt 2>&1; rc=$?
st "pytest exit=$rc $(grep -E "passed|failed" $O/pytest.txt | tail -1)"; [ $rc -eq 0 ] || { st "STOP pytest"; exit 1; }
/usr/bin/time -p $P scripts/shop18_probe.py --labels ~/jru/shop12_run/runs/shop12_labels --out $O --threads 4 > $O/probe.log 2>&1; rc=$?
st "probe exit=$rc $(grep real $O/probe.log | tail -1)"; [ $rc -eq 0 ] || { st "STOP probe"; exit 1; }
st ALLDONE
