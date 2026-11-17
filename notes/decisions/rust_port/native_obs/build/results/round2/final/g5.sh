#!/bin/bash
cd ~/jru/native_obs/final
Q=~/jru/native_obs/q.sh
for t in wt wt_jru; do
 ( $Q G5_$t bash -c "cd $t && ../venv/bin/python -m pytest -q -rs -p no:cacheprovider --continue-on-collection-errors tests 2>&1" > g5_$t.log 2>&1; echo "$t rc=$?" >> G5STATUS ) &
done
wait; echo ALLDONE >> G5STATUS
