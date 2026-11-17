#!/bin/bash
# shop10 module (training route, obs v2; plan shop09_next_plan.md 5 step 4): one build from a clean git clone of jackdaw-rust-upgrade (wt/), fresh target dir, new venv.
# Same recipe as ~/jru/native_obs/campaign/build.sh (copy of rust_port/shop08/build/module_build.sh with the work dir changed).
# Mac: cd ~/jru/shop10_work/module && bash build.sh   (wt/ = git clone of the branch bundle at the commit to build)
set -u
cd ~/jru/shop10_work/module
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$PWD/target UV_CACHE_DIR=$PWD/uvcache
S=STATUS; : > $S; log() { echo "$(date -u +%FT%TZ) $*" >> $S; }
log "commit $(cd wt && git rev-parse HEAD) native_tree $(cd wt && git rev-parse HEAD:native) dirty $(cd wt && git status --porcelain | wc -l)"
(cd wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src) > build.log 2>&1 || { log FAIL fetch; exit 1; }
rm -rf venv dist
/opt/homebrew/bin/uv venv -q venv --python 3.13 && /opt/homebrew/bin/uv pip install -q --python venv/bin/python -r ~/jru/req_nojd.txt maturin==1.16.0 pytest && /opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps ~/jru/native_obs/wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl; log "venv rc=$?"
(cd wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist) >> build.log 2>&1; log "maturin rc=$?"
/opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps --force-reinstall dist/*.whl >> build.log 2>&1; log "install rc=$?"
log "so $(shasum -a 256 venv/lib/python3.13/site-packages/balatro_native/_native.abi3.so)"
log "jackdaw_core $(shasum -a 256 venv/lib/python3.13/site-packages/jackdaw/_core*.so)"
(cd wt && ../venv/bin/python -c "import balatro_native as bn; print('JACKDAW_SHA', bn.JACKDAW_SHA); import sys; sys.path.insert(0, 'scripts'); import public_view; print('V2_DIGEST', public_view.digest())") >> $S 2>&1
log DONE
