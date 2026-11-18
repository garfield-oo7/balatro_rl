#!/bin/bash
# shop10 plan (rust_port/shop09_next_plan.md) 4.5: clean-clone regression at the last code commit 1bbf7ce.
# Modelled on shop09 gate I.2 (campaign row 2026-11-13T08:04:25Z) and shop08's regression_run.sh; module recipe of
# shop10/build/module_build.sh, but in ~/jru/shop10_work/clean1 (the pinned ~/jru/shop10_work/module is only read).
# Mac: W=~/jru/shop10_work/clean1, wt/ = git clone of the branch bundle, checked out at 1bbf7ce.
#   cd ~/jru/shop10_work/clean1 && nohup bash regression_run.sh > run.nohup 2>&1 &
# STATUS: one line per step with its rc, ALLDONE at the end. Logs per step under logs/. At most ~6 cores.
set -u
W=~/jru/shop10_work/clean1; cd $W
COMMIT=1bbf7ce5fba4df8e6c9b7100004c905b33b1c87b; NTREE=b41afca8c4e682ee1e5788da1b560d391d0160ac
DIGEST=7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$W/target UV_CACHE_DIR=$W/uvcache CARGO_BUILD_JOBS=6
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export NOBS_FX_DIR=~/jru/native_obs/data/fx1 NOBS_E_CKPT_DIR=~/jru/stage2_1113/ckpt NOBS_CKPT_DIR=~/jru/stage2_1113/ckpt NOBS_REQUIRE=1
S=$W/STATUS; L=$W/logs; mkdir -p $L; : > $S
log() { echo "$(date -u +%FT%TZ) $*" >> $S; }
SP=lib/python3.13/site-packages
MOD=$W/venv/bin/python                         # the module built here
PIN=~/jru/shop10_work/module/venv/bin/python   # the pinned shop10 module a6471310 (read only)
S08=~/jru/shop08_work/module/venv/bin/python   # the shop08 module a29e497e (golden_nat baseline, read only)
WHL=~/jru/venvs/py-rust023/bin/python          # official jackdaw 0.2.3 wheel (evaluation route)
F=runs/jackdaw_0.2.3+scoreapi.597d581
MODEL=~/jru/wt_launch/$F/shop04c_s1/final.zip
G=$W/wt/notes/decisions/rust_port/shop09/build
touch $W/marker; sleep 1
log "start host $(hostname -s) $($WHL $W/wt/scripts/machine.py 2>&1)"
log "pinned so $(shasum -a 256 ~/jru/shop10_work/module/venv/$SP/balatro_native/_native.abi3.so | cut -c1-64); shop08 so $(shasum -a 256 ~/jru/shop08_work/module/venv/$SP/balatro_native/_native.abi3.so | cut -c1-64); wt_launch $(git -C ~/jru/wt_launch rev-parse --short HEAD) dirty $(git -C ~/jru/wt_launch status --porcelain | wc -l | tr -d ' ')"

# 1. commit, native tree, dirty 0
cd $W/wt
H=$(git rev-parse HEAD); T=$(git rev-parse HEAD:native); D=$(git status --porcelain | wc -l | tr -d ' ')
log "S1 commit $H native_tree $T dirty $D"
if [ "$H" != "$COMMIT" ] || [ "$T" != "$NTREE" ] || [ "$D" != 0 ]; then log "S1 FAIL"; log ALLDONE; exit 1; fi
log "S1 rc=0"

# 2. module from scratch (module_build.sh recipe; fresh target dir and venv here)
cd $W
(cd wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src) > $L/build.log 2>&1; log "S2 fetch rc=$?"
rm -rf venv dist
/opt/homebrew/bin/uv venv -q venv --python 3.13 && /opt/homebrew/bin/uv pip install -q --python venv/bin/python -r ~/jru/req_nojd.txt maturin==1.16.0 pytest && /opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps ~/jru/native_obs/wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl; log "S2 venv rc=$?"
(cd wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist) >> $L/build.log 2>&1; log "S2 maturin rc=$?"
/opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps --force-reinstall dist/*.whl >> $L/build.log 2>&1; log "S2 install rc=$?"
log "S2 so $(shasum -a 256 venv/$SP/balatro_native/_native.abi3.so | cut -c1-64)"
log "S2 jackdaw_core $(shasum -a 256 venv/$SP/jackdaw/_core*.so | cut -c1-64)"
(cd wt && $MOD -B -c "import balatro_native as bn; print('JACKDAW_SHA', bn.JACKDAW_SHA)") >> $S 2>&1
log "S2 dirty after build $(cd wt && git status --porcelain | wc -l | tr -d ' ')"

# links (read only, as the B and devFix clones): the jackdaw runs folder and shop02_s1 (native suites)
cd $W/wt; mkdir -p runs; ln -sfn ~/jru/wt_launch/$F $F; ln -sfn ~/jru/wt_launch/runs/shop02_s1 runs/shop02_s1
log "links $(ls -la runs | grep -c -- '->')"

# 3a. cargo (alone): E_fixtures, then all
(cd native && cargo test --release -p balatro_native --test E_fixtures -- --nocapture --test-threads 1) > $L/cargo_E.log 2>&1; log "S3 E_fixtures rc=$? $(grep -E '^test result' $L/cargo_E.log | tail -1)"
(cd native && cargo test --release -p balatro_native -- --nocapture --test-threads 6) > $L/cargo_all.log 2>&1; log "S3 cargo_all rc=$? binaries $(grep -c '^test result' $L/cargo_all.log) failed_lines $(grep -E '^test result' $L/cargo_all.log | grep -vc ' 0 failed') skip_lines $(grep -ci 'skip' $L/cargo_all.log)"

# 3b. pytest, at most 4 processes at a time
run() { local py=$1 tag=$2; shift 2; ( $py -B -m pytest -q -p no:cacheprovider -rfs "$@" > $L/$tag.log 2>&1; echo "$(date -u +%FT%TZ) S3 $tag rc=$? $(grep -E '(passed|failed|error)' $L/$tag.log | tail -1)" >> $S ) & }
run $MOD mod_native tests/test_native_*.py tests/test_shop05_bell_guard.py tests/test_shop05_search_layer.py tests/test_shop05_search_rule.py
run $MOD mod_masks tests/test_rs_run_wrapper.py tests/test_wrapper_terminals.py tests/test_rs_p1_replay.py tests/test_rs_cap_refusal.py
run $MOD mod_shop08 tests/test_shop08_*.py tests/test_shop01c_primary_suffix.py tests/test_shop03_checks.py
run $WHL whl_shop07 tests/test_shop07_ao.py tests/test_shop07_lh.py
wait
# shop09: every file under both interpreters, one process per file, sequential per interpreter (the split is read from the logs)
( for f in tests/test_shop09_*.py; do b=$(basename $f .py); $WHL -B -m pytest -q -p no:cacheprovider -rfs $f > $L/whl_$b.log 2>&1; echo "$(date -u +%FT%TZ) S3 whl_$b rc=$? $(grep -E '(passed|failed|error|skipped)' $L/whl_$b.log | tail -1)" >> $S; done ) &
( for f in tests/test_shop09_*.py; do b=$(basename $f .py); $MOD -B -m pytest -q -p no:cacheprovider -rfs $f > $L/mod_$b.log 2>&1; echo "$(date -u +%FT%TZ) S3 mod_$b rc=$? $(grep -E '(passed|failed|error|skipped)' $L/mod_$b.log | tail -1)" >> $S; done ) &
run $WHL whl_shop10_check tests/test_shop10_check.py
run $WHL whl_shop10_registry tests/test_shop10_registry.py
wait
run $PIN pin_shop10_lanes tests/test_shop10_lanes.py
run $MOD mod_shop10_lanes tests/test_shop10_lanes.py
wait

# 4. H4 goldens (outputs outside wt); golden_py baseline = full tree of 4217981 with this commit's tests/
cd $W; rm -rf base_py && mkdir base_py && git -C wt archive 4217981 | tar -x -C base_py && rm -rf base_py/tests && git -C wt archive HEAD tests | tar -x -C base_py; log "S4 base_py tree rc=$?"
( $WHL -I -B $G/golden_py.py $W/base_py $MODEL $W/golden_py_base.jsonl > $L/golden_py_base.log 2>&1; log "S4 golden_py_base rc=$? $(wc -l < golden_py_base.jsonl | tr -d ' ') records" ) &
( $WHL -I -B $G/golden_py.py $W/wt $MODEL $W/golden_py_new.jsonl > $L/golden_py_new.log 2>&1; log "S4 golden_py_new rc=$? $(wc -l < golden_py_new.jsonl | tr -d ' ') records" ) &
( $S08 -I -B $G/golden_nat.py $W/wt $MODEL $W/golden_nat_base.jsonl > $L/golden_nat_base.log 2>&1; log "S4 golden_nat_base rc=$? $(wc -l < golden_nat_base.jsonl | tr -d ' ') records" ) &
( $MOD -I -B $G/golden_nat.py $W/wt $MODEL $W/golden_nat_new.jsonl > $L/golden_nat_new.log 2>&1; log "S4 golden_nat_new rc=$? $(wc -l < golden_nat_new.jsonl | tr -d ' ') records" ) &
wait
for k in py nat; do
  if cmp -s golden_${k}_base.jsonl golden_${k}_new.jsonl; then v=IDENTICAL; else v=DIFFERENT; fi
  log "S4 golden_$k $v base $(shasum -a 256 golden_${k}_base.jsonl | cut -c1-16) new $(shasum -a 256 golden_${k}_new.jsonl | cut -c1-16)"
done

# 5. v2 digest (both interpreters)
cd $W/wt
for py in $WHL $MOD; do d=$($py -B -c 'import sys; sys.path.insert(0, "scripts"); import public_view as pv; print(pv.digest())' 2>&1); [ "$d" = "$DIGEST" ] && v=MATCH || v=MISMATCH; log "S5 digest $v $d ($py)"; done

# 6. shop10 pins and the shop09 freeze check
$WHL -B scripts/shop10_check.py verify-pins > $L/verify_pins.log 2>&1; log "S6 verify-pins rc=$? $(tail -1 $L/verify_pins.log)"
$WHL -B scripts/shop10_check.py freeze-check > $L/freeze_check.log 2>&1; log "S6 freeze-check rc=$? $(tail -1 $L/freeze_check.log)"

# 7. the shop09 expected identities regenerated (outside wt), byte-compared with the committed file
rm -f $W/expected_regen.json
$WHL -B scripts/shop09_check.py expect --out $W/expected_regen.json > $L/expect.log 2>&1; log "S7 expect rc=$?"
if cmp -s $W/expected_regen.json notes/decisions/rust_port/shop09/expected_identities.json; then v=IDENTICAL; else v=DIFFERENT; fi
log "S7 expected_identities $v $(shasum -a 256 $W/expected_regen.json | cut -c1-64)"

# 8. dirty after, and nothing written to the read-only places
log "S8 dirty $(git status --porcelain | wc -l | tr -d ' ') (ignored: $(git status --porcelain --ignored | grep -c '^!!'))"
log "S8 newer-than-marker: wt_launch $(find ~/jru/wt_launch -newer $W/marker 2>/dev/null | wc -l | tr -d ' ') shop10_module $(find ~/jru/shop10_work/module -newer $W/marker 2>/dev/null | wc -l | tr -d ' ') shop08_module $(find ~/jru/shop08_work/module -newer $W/marker 2>/dev/null | wc -l | tr -d ' ')"
log "S8 pinned so $(shasum -a 256 ~/jru/shop10_work/module/venv/$SP/balatro_native/_native.abi3.so | cut -c1-64); wt_launch $(git -C ~/jru/wt_launch rev-parse --short HEAD) dirty $(git -C ~/jru/wt_launch status --porcelain | wc -l | tr -d ' ')"
log ALLDONE
