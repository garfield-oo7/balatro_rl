#!/bin/bash
cd ~/jru/native_obs/final
Q=~/jru/native_obs/q.sh
T="tests/test_rs_lookahead.py tests/test_rs_first_campaign.py tests/test_machine_and_launch.py tests/test_rs_discard_recipe.py tests/test_rs_scripts.py tests/test_run10_recipe.py tests/test_run09_flags.py tests/test_shop02.py tests/test_wrapper_terminals.py tests/test_shop_in_loop.py"
rm -f G5BSTATUS
( $Q G5B_merged bash -c "cd wt_merged && ../venv/bin/python -m pytest -q -rfEs -p no:cacheprovider --continue-on-collection-errors $T tests/test_native_*.py 2>&1" > g5b_merged.log 2>&1; echo "merged rc=$?" >> G5BSTATUS ) &
( $Q G5B_jru bash -c "cd wt_jru && ../venv/bin/python -m pytest -q -rfEs -p no:cacheprovider --continue-on-collection-errors $T 2>&1" > g5b_jru.log 2>&1; echo "jru rc=$?" >> G5BSTATUS ) &
wait; echo ALLDONE >> G5BSTATUS
