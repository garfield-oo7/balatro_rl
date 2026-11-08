#!/bin/bash
# tapes3 on the Mac: seeds 710061-710090 x 4 configs, 8 processes
set -u
OUT=/tmp/jru/stage1_testdata/tapes3; LOG=~/jru/tapes3; mkdir -p $OUT $LOG
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
PY=~/.cache/jdvenvs/py-42404f6/bin/python
cd ~/jru/port/notes/decisions/rust_port/stage1/tapes3
date
for s in 710061:710064 710065:710068 710069:710072 710073:710076 710077:710080 710081:710084 710085:710087 710088:710090; do
  lo=${s%:*}; hi=${s#*:}
  $PY -I tapes3_py.py $OUT $lo $hi > $LOG/tapes_$lo.txt 2> $LOG/tapes_$lo.err.txt &
done
wait; date; echo DONE
