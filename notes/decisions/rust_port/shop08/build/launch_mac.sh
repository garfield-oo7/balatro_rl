#!/usr/bin/env bash
# shop08 launch on the Mac (notes/decisions/shop08_plan.md sections 3.8 and 6 step 9; pre-registration
# notes/decisions/rust_port/shop08/preregistration.md). Run from ~/jru/wt_launch at the frozen commit:
#   bash notes/decisions/rust_port/shop08/build/launch_mac.sh FROZEN_SHA [K ...]        (default K = 1 2 3)
#   RECOVER=1 bash notes/.../launch_mac.sh FROZEN_SHA K      crash recovery of lane K, after the amendment log row
#
# A copy of the shop05 launcher (notes/decisions/rust_port/shop05/build/launch_mac.sh) with these changes only:
# lane K = `shop08_mac_lanes.sh shop08c K && shop08_mac_lanes.sh shop08r K`; the interpreter is the shop08 module venv
# and MODULE its frozen balatro_native digest (both from the pre-registration, section 3.9: the acceptance module built
# once from a clean clone of 5093ba5); PY, MODULE_SHA256 and SHOP08R_INIT_DIR are passed to every lane (the lane
# requires the first two and checks the migrated start models itself); the frozen hashes in
# notes/decisions/rust_port/shop08/freeze.sha256 are required (a missing or empty file refuses the launch) and verified; the shop04c finals and drift
# states are checked against notes/decisions/rust_port/shop05/start_models.sha256 (plan 3.1) and the migrated start
# models shop08r_init_sK.zip against notes/decisions/rust_port/shop08/start_models.sha256 (sha and parent = the
# shop04c_sK final's sha); locks shop08c_sK / shop08r_sK; logs, attempt files, launch.txt and launch.lock under
# logs/shop08/; launch.txt also records the migrated zips' hashes. Everything else is shop05's.
set -euo pipefail
FROZEN=${1:?frozen commit sha}; shift
LANES=${*:-1 2 3}
MODULE=a29e497e503d99ea16d4ac2a33f9d0be81624a5c374c1c1ca5a028fc869138a5   # the frozen _native.abi3.so sha256 (pre-registration, 3.9; module built 2026-11-12T05:52Z from 5093ba5)
PY=$HOME/jru/shop08_work/module/venv/bin/python   # the frozen module venv (pre-registration, 3.9)
SHOP08R_INIT_DIR=$HOME/jru/shop08_work/migrated_am1   # shop08r_init_s{1,2,3}.zip (plan 3.5, AM1-calibrated)
cd ~/jru/wt_launch
mkdir -p logs/shop08
mkdir logs/shop08/launch.lock 2>/dev/null || { echo "another launcher is running (logs/shop08/launch.lock)"; exit 1; }
trap 'rmdir logs/shop08/launch.lock' EXIT
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN^{commit}")" ] || { echo "HEAD $(git rev-parse HEAD) is not $FROZEN"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "checkout not clean"; git status --porcelain; exit 1; }
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())')
[ "$GOT" = "$MODULE" ] || { echo "module $GOT is not $MODULE"; exit 1; }
RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$RUNS" = "runs/jackdaw_0.2.3+scoreapi.597d581" ] || { echo "run folder $RUNS is not the registered one"; exit 1; }
FZ=notes/decisions/rust_port/shop08/freeze.sha256
[ -s "$FZ" ] || { echo "$FZ is missing or empty: the pre-registration is not frozen"; exit 1; }
shasum -a 256 -c "$FZ" || { echo "files differ from the frozen hashes ($FZ)"; exit 1; }
shasum -a 256 -c notes/decisions/rust_port/shop05/start_models.sha256 || { echo "start models or drift states differ from the frozen hashes"; exit 1; }
for k in $LANES; do                 # the migrated start models: <sha256>  shop08r_init_sK.zip  parent <shop04c sha256>
  f="shop08r_init_s$k.zip"
  n=$(awk -v f="$f" '$2 == f' notes/decisions/rust_port/shop08/start_models.sha256 | wc -l | tr -d ' ')
  [ "$n" = 1 ] || { echo "shop08/start_models.sha256 has $n lines for $f (need exactly 1)"; exit 1; }
  want=$(awk -v f="$f" '$2 == f {print $1}' notes/decisions/rust_port/shop08/start_models.sha256)
  parent=$(awk -v f="$f" '$2 == f && $3 == "parent" {print $4}' notes/decisions/rust_port/shop08/start_models.sha256)
  got=$(shasum -a 256 "$SHOP08R_INIT_DIR/$f" | cut -d' ' -f1) || { echo "cannot hash $SHOP08R_INIT_DIR/$f"; exit 1; }
  [ "$got" = "$want" ] || { echo "$SHOP08R_INIT_DIR/$f sha256 $got is not the frozen $want"; exit 1; }
  base=$(shasum -a 256 "$RUNS/shop04c_s$k/final.zip" | cut -d' ' -f1)
  [ "$parent" = "$base" ] || { echo "$f parent ${parent:-missing} is not shop04c_s$k's $base"; exit 1; }
done
for k in $LANES; do
  for run in shop08c shop08r; do
    [ ! -e "$RUNS/${run}_s$k.lock" ] || { echo "$RUNS/${run}_s$k.lock exists (pid $(cat "$RUNS/${run}_s$k.lock/pid" 2>/dev/null))"; exit 1; }
  done
done
ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
set -C                              # noclobber: creating an attempt file that exists fails
for k in $LANES; do : > "logs/shop08/lane_${k}_$ATTEMPT.out" || { echo "lane_${k}_$ATTEMPT.out exists"; exit 1; }; done
set +C
{ echo "launch $ATTEMPT lanes $LANES recover ${RECOVER:-no} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT load $(sysctl -n vm.loadavg)"
  shasum -a 256 runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip
  for k in $LANES; do shasum -a 256 "$SHOP08R_INIT_DIR/shop08r_init_s$k.zip"; done; } >> logs/shop08/launch.txt
for k in $LANES; do
  env -u LANE_STEPS -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER \
      NATIVE=1 PY="$PY" MODULE_SHA256="$MODULE" SHOP08R_INIT_DIR="$SHOP08R_INIT_DIR" K="$k" ${RECOVER:+RECOVER="$RECOVER"} \
      nohup caffeinate -i bash -c 'rc=0; scripts/shop08_mac_lanes.sh shop08c "$K" && scripts/shop08_mac_lanes.sh shop08r "$K" || rc=$?; echo "LANE_EXIT $rc"; exit "$rc"' \
      >> "logs/shop08/lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "lane $k attempt $ATTEMPT pid $! out logs/shop08/lane_${k}_$ATTEMPT.out" | tee -a logs/shop08/launch.txt
done
