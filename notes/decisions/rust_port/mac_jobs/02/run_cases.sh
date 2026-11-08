#!/bin/bash
# Mac job 02, steps 1.2 + 1.3: case builder (P1 6 shards of 5 seeds, Stage 0 tapes 2 shards), the unchanged
# stage0/vi/export_py.py on the 43 Stage 0 tapes, the fixtures; then the Rust load check on everything. 8 processes.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
J=~/jru/stage1_testdata; C=$J/code/rust_port/stage1/testdata; S0=$J/code/rust_port/stage0
PY=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python
mkdir -p $J/cases $J/logtxt
run() { local tag=$1; shift; ( /usr/bin/time -p "$@" > $J/logtxt/$tag.txt 2> $J/logtxt/$tag.err.txt; echo "rc $?" >> $J/logtxt/$tag.err.txt ) & }
for lo in 710001 710006 710011 710016 710021 710026; do hi=$((lo+4))
  run cases_p1_$lo $PY -I $C/cases_py.py $J/cases/p1_${lo}_${hi}.jsonl.gz p1 $lo $hi $J/tapes; done
run cases_s0_a $PY -I $C/cases_py.py $J/cases/s0gap_700101_700121.jsonl.gz stage0 700101 700121
run cases_s0_b $PY -I $C/cases_py.py $J/cases/s0gap_700122_700143.jsonl.gz stage0 700122 700143
( /usr/bin/time -p $PY -I $S0/vi/export_py.py $J/cases/s0vi_700101_700143.jsonl.gz > $J/logtxt/s0vi.txt 2> $J/logtxt/s0vi.err.txt; echo "rc $?" >> $J/logtxt/s0vi.err.txt
  /usr/bin/time -p $PY -I $C/fixtures_py.py $J/cases/fixtures.jsonl.gz 710002 $J/tapes > $J/logtxt/fixtures.txt 2> $J/logtxt/fixtures.err.txt; echo "rc $?" >> $J/logtxt/fixtures.err.txt ) &
wait
/usr/bin/time -p $RS -I $C/load_rs.py $J/cases/load_rs.json --cases $J/cases/p1_*.jsonl.gz $J/cases/s0gap_*.jsonl.gz --fixtures $J/cases/fixtures.jsonl.gz --tapes $J/tapes > $J/logtxt/load_rs.txt 2> $J/logtxt/load_rs.err.txt; echo "rc $?" >> $J/logtxt/load_rs.err.txt
echo ALLDONE > $J/logtxt/cases_done.txt
