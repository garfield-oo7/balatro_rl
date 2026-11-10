#!/bin/bash
# W1: build balatro_native from the W1 mirror and install it into W1's own venv (int_build.sh layout).
set -u
cd ~/jru/native_obs/agents/W1
export CARGO_TARGET_DIR=$HOME/jru/native_obs/agents/W1/target UV_CACHE_DIR=$HOME/jru/native_obs/agents/W1/uvcache
(cd wt/native && ./fetch_jackdaw.sh ~/jru/native_obs/jackdaw-src) > build.log 2>&1 || { echo FAIL fetch > STATUS; exit 1; }
if [ ! -x venv/bin/python ]; then
  /opt/homebrew/bin/uv venv -q venv --python 3.13 && /opt/homebrew/bin/uv pip install -q --python venv/bin/python -r ../../req_nojd.txt maturin==1.16.0 pytest && /opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps ../../wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl
fi
echo "venv rc=$?" > STATUS
rm -rf dist; ../../q.sh W1 bash -c "cd wt/native && ../../venv/bin/maturin build --release -i ../../venv/bin/python --out ../../dist" >> build.log 2>&1; echo "maturin rc=$?" >> STATUS
/opt/homebrew/bin/uv pip install -q --python venv/bin/python --no-deps --force-reinstall dist/*.whl >> build.log 2>&1; echo "install rc=$?" >> STATUS
shasum -a 256 venv/lib/python3.13/site-packages/balatro_native/*.so dist/*.whl >> STATUS 2>&1
echo DONE >> STATUS
