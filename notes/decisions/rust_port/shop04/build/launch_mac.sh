#!/usr/bin/env bash
# shop04 launch on the Mac (notes/decisions/rust_port/shop04/preregistration.md "Machine, lanes and launch"). Run from
# the bundle clone at the frozen commit, ~/jru/wt_launch:
#   bash notes/decisions/rust_port/shop04/build/launch_mac.sh FROZEN_SHA [K ...]        (default K = 1 2 3)
#   RECOVER=1 bash notes/.../launch_mac.sh FROZEN_SHA K      crash recovery of lane K, after the amendment log row
#
# A copy of the shop03 launcher (notes/decisions/rust_port/first_campaign/build/launch_mac.sh) with these changes only:
# lane K = `shop04_mac_lanes.sh shop04c K && shop04_mac_lanes.sh shop04s K`; the start models (shop03_sK finals) and
# drift states are checked against notes/decisions/rust_port/shop04/start_models.sha256 (any mismatch stops the
# launch); locks shop04c_sK / shop04s_sK; logs, attempt files, launch.txt and launch.lock under logs/shop04/.
# Everything else is shop03's: preflight (HEAD = FROZEN_SHA, clean checkout, campaign interpreter loads balatro_native
# with sha256 c25bdbf6, registered run folder), one attempt file per lane per launch (noclobber), one launcher at a
# time, the wrapper prints LANE_EXIT <status>; LANE_EXIT 0 does not mean the copies trained (read RUN_sK.gates/lane_done,
# RUN_gate_*.fired, RUN_sK_stopped_* in runs/jackdaw_0.2.3+scoreapi.597d581/). Stale lock (only after a reboot, and only
# when no launch_mac.sh process exists): rmdir logs/shop04/launch.lock.
set -euo pipefail
FROZEN=${1:?frozen commit sha}; shift
LANES=${*:-1 2 3}
MODULE=c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7
PY=$HOME/jru/native_obs/campaign/venv/bin/python
cd ~/jru/wt_launch
mkdir -p logs/shop04
mkdir logs/shop04/launch.lock 2>/dev/null || { echo "another launcher is running (logs/shop04/launch.lock)"; exit 1; }
trap 'rmdir logs/shop04/launch.lock' EXIT
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN^{commit}")" ] || { echo "HEAD $(git rev-parse HEAD) is not $FROZEN"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "checkout not clean"; git status --porcelain; exit 1; }
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())')
[ "$GOT" = "$MODULE" ] || { echo "module $GOT is not $MODULE"; exit 1; }
RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$RUNS" = "runs/jackdaw_0.2.3+scoreapi.597d581" ] || { echo "run folder $RUNS is not the registered one"; exit 1; }
shasum -a 256 -c notes/decisions/rust_port/shop04/start_models.sha256 || { echo "start models or drift states differ from the frozen hashes"; exit 1; }
for k in $LANES; do
  for run in shop04c shop04s; do
    [ ! -e "$RUNS/${run}_s$k.lock" ] || { echo "$RUNS/${run}_s$k.lock exists (pid $(cat "$RUNS/${run}_s$k.lock/pid" 2>/dev/null))"; exit 1; }
  done
done
ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
set -C                              # noclobber: creating an attempt file that exists fails
for k in $LANES; do : > "logs/shop04/lane_${k}_$ATTEMPT.out" || { echo "lane_${k}_$ATTEMPT.out exists"; exit 1; }; done
set +C
{ echo "launch $ATTEMPT lanes $LANES recover ${RECOVER:-no} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT load $(sysctl -n vm.loadavg)"
  shasum -a 256 runs/jackdaw_0.2.3+scoreapi.597d581/shop03_s{1,2,3}/final.zip; } >> logs/shop04/launch.txt
for k in $LANES; do
  env -u LANE_TOTAL -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER \
      NATIVE=1 PY="$PY" K="$k" ${RECOVER:+RECOVER="$RECOVER"} \
      nohup caffeinate -i bash -c 'rc=0; scripts/shop04_mac_lanes.sh shop04c "$K" && scripts/shop04_mac_lanes.sh shop04s "$K" || rc=$?; echo "LANE_EXIT $rc"; exit "$rc"' \
      >> "logs/shop04/lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "lane $k attempt $ATTEMPT pid $! out logs/shop04/lane_${k}_$ATTEMPT.out" | tee -a logs/shop04/launch.txt
done
