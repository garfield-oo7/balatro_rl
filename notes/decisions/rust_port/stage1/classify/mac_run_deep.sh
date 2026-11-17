#!/bin/bash
# Stage 1 step 7 PROTOTYPE, Mac: deeper tapes (seeds 710031-710060 x 4 configs) on 42404f6, then the Rust replay scan.
# Run from ~/jru/port/notes/decisions/rust_port/stage1/classify on the Mac:  nohup ./mac_run_deep.sh > ~/jru/s7deep/run.txt 2>&1 &
# 8 processes at most. Output: ~/jru/s7deep/tapes (tapes + walk sidecars), ~/jru/s7deep/scan_<lo>.json, *.txt logs.
set -u
OUT=~/jru/s7deep
mkdir -p $OUT/tapes
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
PY=~/.cache/jdvenvs/py-42404f6/bin/python
RS=~/.cache/jdvenvs/py-rust023/bin/python
SHARDS="710031:710034 710035:710038 710039:710042 710043:710046 710047:710050 710051:710053 710054:710056 710057:710060"
date
for s in $SHARDS; do
  lo=${s%:*}; hi=${s#*:}
  $PY -I tapes_deep_py.py $OUT/tapes $lo $hi > $OUT/tapes_$lo.txt 2> $OUT/tapes_$lo.err.txt &
done
wait
date
for s in $SHARDS; do
  lo=${s%:*}; hi=${s#*:}
  seeds=$(seq $lo $hi | tr '\n' ' ')
  ( for sd in $seeds; do
      $RS -I scan.py $OUT/scan_$sd.json $OUT/tapes "p1_${sd}_*.jsonl.gz"
    done ) > $OUT/scan_$lo.txt 2> $OUT/scan_$lo.err.txt &
done
wait
date
echo DONE
