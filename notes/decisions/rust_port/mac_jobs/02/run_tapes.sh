#!/bin/bash
# Mac job 02, step 1.1: P1 tapes, seeds 710001-710030 x 4 configs, 8 processes (seed shards), 1 thread each.
set -u; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
J=~/jru/stage1_testdata; C=$J/code/rust_port/stage1/testdata; PY=~/.cache/jdvenvs/py-42404f6/bin/python
mkdir -p $J/tapes $J/logtxt
shards="710001:710004 710005:710008 710009:710012 710013:710016 710017:710020 710021:710023 710024:710027 710028:710030"
for sh in $shards; do lo=${sh%:*}; hi=${sh#*:}
  ( /usr/bin/time -p $PY -I $C/tapes_py.py $J/tapes $lo $hi > $J/logtxt/tapes_$lo.txt 2> $J/logtxt/tapes_$lo.err.txt; echo "rc $?" >> $J/logtxt/tapes_$lo.err.txt ) &
done
wait; echo ALLDONE > $J/logtxt/tapes_done.txt
