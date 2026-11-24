#!/bin/bash
# shop26 Stage C, Mac: the job copy at a pushed head, the module builds (Stage C and base), the clean-clone tests and
# the T6 golden records (AGENTS.md "Tests": native/ changed). Recipe of rust_port/shop10/build/module_build.sh with
# today's paths (archive/jru for the jackdaw bundle, the score-API wheel and req_nojd.txt). Nothing outside
# jobs/shop26c/ is written; the shared .venvs/ and the home checkout are not touched.
#   bash mac_build.sh <full commit sha of shop26-stageC-build>
# Steps write one line each to jobs/shop26c/module/STATUS.
set -euo pipefail
SHA=${1:?usage: mac_build.sh <commit>}
BASE=948b553ba                                  # the W1 starting commit: native/ as before Stage C
H=$HOME/personal_projects/balatro_rl
J=$H/jobs/shop26c/build
M=$H/jobs/shop26c/module
A=$H/archive/jru
UV=/opt/homebrew/bin/uv
export PATH=$HOME/.cargo/bin:$PATH UV_CACHE_DIR=$M/uvcache
mkdir -p "$M"
S=$M/STATUS; log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$S"; }

# 1. job copy (move_home.md recipe), then the build head inside the copy only
if [ ! -d "$J" ]; then
  mkdir -p "$J"; cd "$H"
  git ls-tree --name-only HEAD | while read -r e; do cp -cR "$e" "$J/"; done
  cp -cR .git "$J/"
fi
cd "$J"
git fetch -q origin shop26-stageC-build
git checkout -q --detach "$SHA"
[ "$(git status --porcelain | wc -l | tr -d ' ')" = 0 ] || { log "FAIL job copy dirty"; exit 1; }
log "job copy $J at $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native)"

# 2. venv (req_nojd + the score-API jackdaw wheel, as the shop19 lanes) and the Stage C module
(cd native && ./fetch_jackdaw.sh "$A/native_obs/jd_cb107f4.bundle") >> "$M/build.log" 2>&1
if [ ! -x "$M/venv/bin/python" ]; then
  $UV venv -q "$M/venv" --python 3.13
  $UV pip install -q --python "$M/venv/bin/python" -r "$A/req_nojd.txt" maturin==1.16.0
  $UV pip install -q --python "$M/venv/bin/python" --no-deps "$A/native_obs/wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl"
fi
rm -rf "$M/dist_c"
(cd native && CARGO_TARGET_DIR=$M/target "$M/venv/bin/maturin" build --release -i "$M/venv/bin/python" --out "$M/dist_c") >> "$M/build.log" 2>&1
rm -rf "$M/pyroot_c"; mkdir -p "$M/pyroot_c"
(cd "$M/pyroot_c" && "$M/venv/bin/python" -m zipfile -e "$M"/dist_c/*.whl .)
$UV pip uninstall -q --python "$M/venv/bin/python" balatro_native >/dev/null 2>&1 || true   # the venv holds no module until T6 passes
SO_C=$(shasum -a 256 "$M"/pyroot_c/balatro_native/_native*.so | cut -c1-64)
log "stageC module $SO_C"
log "jackdaw_core $(shasum -a 256 "$M"/venv/lib/python3.13/site-packages/jackdaw/_core*.so | cut -c1-64)"
PYTHONPATH=$M/pyroot_c "$M/venv/bin/python" -c "import sys; sys.path.insert(0,'scripts'); import public_view as pv, balatro_native as bn; print('V2_DIGEST', pv.digest(), 'JACKDAW_SHA', bn.JACKDAW_SHA)" | tee -a "$S"

# 3. base module (native/ at BASE) into its own folder, for the T6 golden
rm -rf "$M/base_src" "$M/dist_base" "$M/pyroot_base"; mkdir -p "$M/base_src" "$M/pyroot_base"
git archive "$BASE" native | tar -x -C "$M/base_src"
(cd "$M/base_src/native" && ./fetch_jackdaw.sh "$A/native_obs/jd_cb107f4.bundle" && CARGO_TARGET_DIR=$M/target_base \
  "$M/venv/bin/maturin" build --release -i "$M/venv/bin/python" --out "$M/dist_base") >> "$M/build.log" 2>&1
(cd "$M/pyroot_base" && "$M/venv/bin/python" -m zipfile -e "$M"/dist_base/*.whl .)
SO_BASE=$(shasum -a 256 "$M"/pyroot_base/balatro_native/_native*.so | cut -c1-64)
log "base module $SO_BASE"
[ "$SO_BASE" != "$SO_C" ] || { log "FAIL base and Stage C modules are the same file"; exit 1; }

# 4. parents into the job copy (explicit copy, pinned sha256)
for k in 1 2 3; do
  d=runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s$k; mkdir -p "$d"
  [ -e "$d/final.zip" ] || cp "$A/shop19_work/aov/$d/final.zip" "$A/shop19_work/aov/$d/manifest.json" "$d/"
done
shasum -a 256 runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s*/final.zip | tee -a "$S"
shasum -a 256 runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s*/final.zip | awk '{print $1}' | tr '\n' ' ' | grep -q \
  "^164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20 e0a25f7e0112" || { log "FAIL parent sha256"; exit 1; }

# 5. T6 golden: base vs Stage C module, same checkout and driver
G=notes/decisions/rust_port/shop26/stageC/build/golden_w1.py
M1=runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip
# Sol code r3 finding 1: no `python -I` (it drops PYTHONPATH); each run asserts the extension it imports is its pin.
which_so() {   # $1 pyroot, $2 expected sha256 of the extension imported from it
  PYTHONPATH=$1 "$M/venv/bin/python" -c "import hashlib, sys, balatro_native._native as n; f=n.__file__; \
h=hashlib.sha256(open(f,'rb').read()).hexdigest(); sys.exit(0 if f.startswith('$1') and h=='$2' else 'imported '+f+' '+h)"
}
which_so "$M/pyroot_base" "$SO_BASE" || { log "FAIL base run would not import the base module"; exit 1; }
which_so "$M/pyroot_c" "$SO_C" || { log "FAIL Stage C run would not import the Stage C module"; exit 1; }
PYTHONPATH=$M/pyroot_base nice "$M/venv/bin/python" "$G" "$J" "$M1" "$M/golden_base.jsonl" >> "$M/build.log" 2>&1
PYTHONPATH=$M/pyroot_c nice "$M/venv/bin/python" "$G" "$J" "$M1" "$M/golden_c.jsonl" >> "$M/build.log" 2>&1
log "golden base $(shasum -a 256 "$M/golden_base.jsonl" | cut -c1-64) $(wc -l < "$M/golden_base.jsonl" | tr -d ' ') records (module $SO_BASE)"
log "golden c    $(shasum -a 256 "$M/golden_c.jsonl" | cut -c1-64) $(wc -l < "$M/golden_c.jsonl" | tr -d ' ') records (module $SO_C)"
cmp -s "$M/golden_base.jsonl" "$M/golden_c.jsonl" || { log "FAIL golden differs"; exit 1; }
log "GOLDEN IDENTICAL"

# 6. the training venv gets the Stage C module only now
$UV pip install -q --python "$M/venv/bin/python" --no-deps --force-reinstall "$M"/dist_c/*.whl
SO_V=$(shasum -a 256 "$M"/venv/lib/python3.13/site-packages/balatro_native/_native*.so | cut -c1-64)
[ "$SO_V" = "$SO_C" ] || { log "FAIL venv module $SO_V is not $SO_C"; exit 1; }
log "venv module $SO_V (MODULE_SHA256 for the lanes)"
log DONE
