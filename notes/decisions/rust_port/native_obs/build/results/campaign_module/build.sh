#!/bin/bash
# Campaign module: one build from jackdaw-rust-upgrade 7b436e5 native/ (tree 12dde6fc) in a git clone, fresh target dir.
set -u
cd ~/jru/native_obs/campaign
export CARGO_TARGET_DIR=$PWD/target UV_CACHE_DIR=$PWD/uvcache
S=STATUS; : > $S; log() { echo "$(date +%T) $*" >> $S; }
log "commit $(cd wt && git rev-parse HEAD) native_tree $(cd wt && git rev-parse HEAD:native)"
(cd wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src) > build.log 2>&1 || { log FAIL fetch; exit 1; }
/opt/homebrew/bin/uv venv -q venv --python 3.13 && /opt/homebrew/bin/uv pip install -q --python venv/bin/python -r ../req_nojd.txt maturin==1.16.0 pytest && /opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps ../wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl; log "venv rc=$?"
../q.sh CAMPAIGN bash -c "cd wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist" >> build.log 2>&1; log "maturin rc=$?"
/opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps --force-reinstall dist/*.whl >> build.log 2>&1; log "install rc=$?"
log "so $(shasum -a 256 venv/lib/python3.13/site-packages/balatro_native/_native.abi3.so)"
log "jackdaw_core $(shasum -a 256 venv/lib/python3.13/site-packages/jackdaw/_core*.so)"
(cd wt && ../venv/bin/python -c "import sys;sys.path.insert(0,\"scripts\");import balatro_native as bn;print(\"JACKDAW_SHA\",bn.JACKDAW_SHA)") >> $S 2>&1
log DONE
