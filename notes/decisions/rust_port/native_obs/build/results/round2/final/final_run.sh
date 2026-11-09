#!/bin/bash
# Final acceptance run for round 2 on native-wire HEAD (wt/COMMIT). <= 3 Mac processes (three lanes, one job each).
set -u
cd ~/jru/native_obs/final
export CARGO_TARGET_DIR=$PWD/target UV_CACHE_DIR=$PWD/uvcache OMP_NUM_THREADS=1
Q=../q.sh; S=STATUS; : > $S
log() { echo "$(date +%T) $*" >> $S; }
(cd wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src) > build.log 2>&1 || { log FAIL fetch; exit 1; }
if [ ! -x venv/bin/python ]; then
  /opt/homebrew/bin/uv venv -q venv --python 3.13 && /opt/homebrew/bin/uv pip install -q --python venv/bin/python -r ../req_nojd.txt maturin==1.16.0 pytest && /opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps ../wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl
fi
rm -rf dist; $Q FINAL bash -c "cd wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist" >> build.log 2>&1; log "maturin rc=$?"
/opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps --force-reinstall dist/*.whl >> build.log 2>&1; log "install rc=$?"
log "so $(shasum -a 256 venv/lib/python3.13/site-packages/balatro_native/_native.abi3.so)"
# lane 1: tests (crate, native pytest without skips, the whole existing suite)
(
  NOBS_FX_DIR=$HOME/jru/native_obs/data/fx1 $Q FINAL bash -c "cd wt/native && cargo test --release 2>&1" > cargo_test.log 2>&1; log "lane1 cargo_test rc=$?"
  NOBS_FX_DIR=$HOME/jru/native_obs/data/fx1 NOBS_E_CKPT_DIR=$HOME/jru/stage2_1113/ckpt $Q FINAL bash -c "cd wt && ../venv/bin/python -m pytest -q -rs tests/test_native_*.py 2>&1" > pytest_native.log 2>&1; log "lane1 pytest_native rc=$?"
  $Q FINAL bash -c "cd wt && ../venv/bin/python -m pytest -q -rs -p no:cacheprovider tests 2>&1" > pytest_all.log 2>&1; log "lane1 pytest_all rc=$?"
) &
# lane 2: W1's G3 + G8 (three routes) and the controls
(
  mkdir -p w1; rm -rf w1/wt w1/venv; ln -sfn ../wt w1/wt; ln -sfn ../venv w1/venv
  sed -e 's#cd ~/jru/native_obs/agents/W1#cd ~/jru/native_obs/final/w1#' -e 's#q.sh W1#q.sh FINAL#' wt/notes/decisions/rust_port/native_obs/build/w1_round2.sh > w1/round2.sh
  bash w1/round2.sh > w1/round2.out 2>&1; log "lane2 w1_round2 done rc=$?"
) &
# lane 3: W3's injections + natural lockstep, then wins and cap/dead end in the hardened format
(
  mkdir -p w3; cd w3; ln -sfn ../wt wt; ln -sfn ../venv venv
  B=wt/notes/decisions/rust_port/native_obs/build
  ../$Q FINAL venv/bin/python $B/inject_steps.py out/final --port wt --cases all > inject.log 2>&1; echo "$(date +%T) lane3 inject rc=$?" >> ../$S
  ../$Q FINAL venv/bin/python $B/inject_steps.py out/natural --port wt --keep-going --natural shop03:ckpt:$HOME/jru/native_obs/ckpt/shop02_s1_final.zip:789130:20 > natural.log 2>&1; echo "$(date +%T) lane3 natural rc=$?" >> ../$S
  cd ..
  R=wt/notes/decisions/rust_port/native_obs/build/record_steps.py; CMP=wt/notes/decisions/rust_port/native_obs/build/compare_steps.py
  mkdir -p wins cap
  while read k s t; do
    ck=$HOME/jru/native_obs/ckpt/shop02_s${k}_final.zip
    for r in python native; do $Q FINAL venv/bin/python $R $r shop03 ckpt:$ck $s 1 wins/s${k}_${s}_$r.jsonl.gz --port wt > wins/s${k}_${s}_$r.log 2>&1; done
    venv/bin/python $CMP wins/s${k}_${s}_python.jsonl.gz wins/s${k}_${s}_native.jsonl.gz --json wins/cmp_s${k}_${s}.json > /dev/null 2>&1; log "lane3 win s$k $s rc=$?"
  done < ../data/winscan/wins.txt
  for e in run07 run10; do for c in 8 40; do
    s0=789001; [ $e = run10 ] && s0=789201
    for r in python native; do $Q FINAL venv/bin/python $R $r $e random $s0 200 cap/${e}_c${c}_$r.jsonl.gz --port wt --max-steps $c --dead-prob 0.03 --chain 2 > cap/${e}_c${c}_$r.log 2>&1; done
    venv/bin/python $CMP cap/${e}_c${c}_python.jsonl.gz cap/${e}_c${c}_native.jsonl.gz --json cap/cmp_${e}_c${c}.json > /dev/null 2>&1; log "lane3 cap $e c$c rc=$?"
  done; done
) &
wait
log ALLDONE
