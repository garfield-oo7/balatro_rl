#!/bin/bash
# shop08 plan step 8: clean-clone regression of the affected suites at the freeze candidate (Sol freeze r1 F1).
# Module venv (a29e497e): native, mask, shop05 native-layer and shop08 suites. Official wheel venv (py-rust023): the
# evaluation-route suites of the shop05/shop07 precedents, shop08 suites, and test_rs_shop_decisions with JRU_S3_EVERY=1.
# Each file runs in its own process (OMP_NUM_THREADS=1), log per file under logs/; summary in SUMMARY.
cd ~/jru/shop08_work/regress/wt
export PATH=$HOME/.cargo/bin:$PATH OMP_NUM_THREADS=1 JRU_S3_EVERY=1
export NOBS_FX_DIR=~/jru/native_obs/data/fx1 NOBS_E_CKPT_DIR=~/jru/stage2_1113/ckpt NOBS_CKPT_DIR=~/jru/stage2_1113/ckpt
MOD=~/jru/shop08_work/module/venv/bin/python; WHL=~/jru/venvs/py-rust023/bin/python
L=../logs; mkdir -p $L; S=../SUMMARY; : > $S
echo "start $(date -u +%FT%TZ) commit $(git rev-parse HEAD) dirty $(git status --porcelain | wc -l | tr -d ' ') module $(shasum -a 256 ~/jru/shop08_work/module/venv/lib/python3.13/site-packages/balatro_native/_native.abi3.so | cut -c1-16)" >> $S
run() { local py=$1 tag=$2; shift 2; ( $py -m pytest -q -p no:cacheprovider -rfs "$@" > $L/$tag.log 2>&1; echo "$tag rc=$? $(grep -E '(passed|failed|error)' $L/$tag.log | tail -1)" >> $S ) & }
run $MOD mod_native tests/test_native_*.py tests/test_shop05_bell_guard.py tests/test_shop05_search_layer.py tests/test_shop05_search_rule.py
run $MOD mod_masks tests/test_rs_run_wrapper.py tests/test_wrapper_terminals.py tests/test_rs_p1_replay.py tests/test_rs_cap_refusal.py
run $MOD mod_shop08 tests/test_shop08_*.py tests/test_shop01c_primary_suffix.py tests/test_shop03_checks.py
for f in rs_shop_panel shop_offers spectral_layer rs_shop_decisions rs_scripts rs_first_campaign shop07_ao shop07_lh shop06_check shop06_af shop06_recorder panel_compare shop05_panel_arms shop05_search_rule rs_lookahead; do
  run $WHL whl_$f tests/test_$f.py
done
run $WHL whl_shop08 tests/test_shop08_rule.py tests/test_shop08_eval.py tests/test_shop08_check.py tests/test_shop08_migrate.py tests/test_shop08_calibrate.py tests/test_shop01c_primary_suffix.py tests/test_shop03_checks.py
wait
echo "end $(date -u +%FT%TZ)" >> $S; echo REGRESS_DONE >> $S
