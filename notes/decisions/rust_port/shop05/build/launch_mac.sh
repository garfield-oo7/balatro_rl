#!/usr/bin/env bash
# shop05 step 2 launch on the Mac (notes/decisions/rust_port/shop05/preregistration.md "Step 2: machine, lanes and
# launch"). Run from ~/jru/wt_launch at the frozen commit:
#   bash notes/decisions/rust_port/shop05/build/launch_mac.sh FROZEN_SHA [K ...]        (default K = 1 2 3)
#   RECOVER=1 bash notes/.../launch_mac.sh FROZEN_SHA K      crash recovery of lane K, after the amendment log row
#
# A copy of the shop04 launcher (notes/decisions/rust_port/shop04/build/launch_mac.sh) with these changes only:
# lane K = `shop05_mac_lanes.sh shop05c K && shop05_mac_lanes.sh shop05m K`; the interpreter is the shop05 module venv
# (~/jru/shop05_work/module/venv, balatro_native sha256 c3ba9118..., built from native tree 3407e4f1; the shop04 campaign
# venv c25bdbf6 is not used); the start models (shop04c_sK finals) and drift states are checked against
# notes/decisions/rust_port/shop05/start_models.sha256; locks shop05c_sK / shop05m_sK; logs, attempt files, launch.txt
# and launch.lock under logs/shop05/. Everything else is shop04's.
set -euo pipefail
FROZEN=${1:?frozen commit sha}; shift
LANES=${*:-1 2 3}
MODULE=c3ba911872c3b3e3dad8a04c1cf29b1a2deefe6d670e7cf0fbd63771d4f99a71
PY=$HOME/jru/shop05_work/module/venv/bin/python
cd ~/jru/wt_launch
mkdir -p logs/shop05
mkdir logs/shop05/launch.lock 2>/dev/null || { echo "another launcher is running (logs/shop05/launch.lock)"; exit 1; }
trap 'rmdir logs/shop05/launch.lock' EXIT
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN^{commit}")" ] || { echo "HEAD $(git rev-parse HEAD) is not $FROZEN"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "checkout not clean"; git status --porcelain; exit 1; }
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())')
[ "$GOT" = "$MODULE" ] || { echo "module $GOT is not $MODULE"; exit 1; }
RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$RUNS" = "runs/jackdaw_0.2.3+scoreapi.597d581" ] || { echo "run folder $RUNS is not the registered one"; exit 1; }
shasum -a 256 -c notes/decisions/rust_port/shop05/start_models.sha256 || { echo "start models or drift states differ from the frozen hashes"; exit 1; }
for k in $LANES; do
  for run in shop05c shop05m; do
    [ ! -e "$RUNS/${run}_s$k.lock" ] || { echo "$RUNS/${run}_s$k.lock exists (pid $(cat "$RUNS/${run}_s$k.lock/pid" 2>/dev/null))"; exit 1; }
  done
done
ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
set -C                              # noclobber: creating an attempt file that exists fails
for k in $LANES; do : > "logs/shop05/lane_${k}_$ATTEMPT.out" || { echo "lane_${k}_$ATTEMPT.out exists"; exit 1; }; done
set +C
{ echo "launch $ATTEMPT lanes $LANES recover ${RECOVER:-no} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT load $(sysctl -n vm.loadavg)"
  shasum -a 256 runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip; } >> logs/shop05/launch.txt
for k in $LANES; do
  env -u LANE_STEPS -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER \
      NATIVE=1 PY="$PY" K="$k" ${RECOVER:+RECOVER="$RECOVER"} \
      nohup caffeinate -i bash -c 'rc=0; scripts/shop05_mac_lanes.sh shop05c "$K" && scripts/shop05_mac_lanes.sh shop05m "$K" || rc=$?; echo "LANE_EXIT $rc"; exit "$rc"' \
      >> "logs/shop05/lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "lane $k attempt $ATTEMPT pid $! out logs/shop05/lane_${k}_$ATTEMPT.out" | tee -a logs/shop05/launch.txt
done
