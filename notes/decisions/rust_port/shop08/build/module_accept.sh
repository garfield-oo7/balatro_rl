#!/bin/bash
# shop08 formal acceptance on the acceptance module (venv/ here, built from the clean clone wt/):
#  A1 native: E_fixtures (natural fixtures vs c3ba9118 reference), cargo test all, native pytest suites, the six mask tests
#  A5 parity and the shop08 suites (incl. test_shop08_layer, Sol code r1 F1) on the module venv
#  A1 Python route: shop04c_s1 arms A and AO on deals 797500-797519 at the candidate commit (wt/) vs the pre-shop08 run
#   out_old (765ebbc, ~/jru/shop08_work/a1py/out_old), official 0.2.3 wheel venv, shop07_check same
cd ~/jru/shop08_work/module/wt
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=~/jru/shop08_work/module/target OMP_NUM_THREADS=1
export NOBS_FX_DIR=~/jru/native_obs/data/fx1 NOBS_E_CKPT_DIR=~/jru/stage2_1113/ckpt NOBS_CKPT_DIR=~/jru/stage2_1113/ckpt
O=~/jru/shop08_work/module/accept.out; : > $O
log() { echo "$(date -u +%FT%TZ) $*" >> $O; }
log "commit $(git rev-parse HEAD) dirty $(git status --porcelain | wc -l | tr -d " ")"
log "so $(shasum -a 256 ../venv/lib/python3.13/site-packages/balatro_native/_native.abi3.so)"
# Python-route A1 in parallel (3 workers)
(PY=~/jru/venvs/py-rust023/bin/python; rm -rf ../a1_out; $PY scripts/rust_shop_panel.py --agents shop04c_s1 --arms A AO --seeds 20 --seed-offset 797500 --workers 3 --fresh --out ../a1_out > ../a1_panel.log 2>&1; echo "A1PY_PANEL rc=$?" > ../a1_status; $PY scripts/shop07_check.py same --results ~/jru/shop08_work/a1py/out_old/results.json --other ../a1_out/results.json > ../a1_same.txt 2>&1; echo "A1PY_SAME rc=$?" >> ../a1_status) &
(cd native && cargo test --release -p balatro_native --test E_fixtures -- --nocapture --test-threads 1) >> $O 2>&1; log "E_FIXTURES rc=$?"
(cd native && cargo test --release -p balatro_native) >> $O 2>&1; log "CARGO_ALL rc=$?"
mkdir -p runs && { [ -e runs/shop02_s1 ] || ln -sfn ~/jru/wt_launch/runs/shop02_s1 runs/shop02_s1; }
../venv/bin/python -m pytest -q -p no:cacheprovider tests/test_native_*.py tests/test_shop05_bell_guard.py tests/test_shop05_search_layer.py tests/test_shop05_search_rule.py >> $O 2>&1; log "PYTEST_NATIVE rc=$?"
../venv/bin/python -m pytest -q -p no:cacheprovider tests/test_rs_run_wrapper.py tests/test_wrapper_terminals.py tests/test_rs_p1_replay.py tests/test_rs_cap_refusal.py >> $O 2>&1; log "MASK_TESTS rc=$?"
../venv/bin/python -m pytest -q -p no:cacheprovider tests/test_shop08_*.py tests/test_shop01c_primary_suffix.py tests/test_shop03_checks.py >> $O 2>&1; log "SHOP08_SUITES rc=$?"
wait
cat ../a1_status >> $O; tail -3 ../a1_same.txt >> $O
log ALLDONE
