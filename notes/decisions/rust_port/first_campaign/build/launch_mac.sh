#!/usr/bin/env bash
# shop03 pass 1 launch on the Mac (preregistration.md "Machine, lanes and launch"). Run from the bundle clone at the
# frozen commit, ~/jru/wt_launch:
#   bash notes/decisions/rust_port/first_campaign/build/launch_mac.sh FROZEN_SHA [K ...]        (default K = 1 2 3)
#   RECOVER=1 bash notes/.../launch_mac.sh FROZEN_SHA K      crash recovery of lane K, after the amendment log row
#
# Preflight, before any trainer starts (Sol freeze r1 B1): HEAD is FROZEN_SHA and the checkout is clean; the campaign
# interpreter loads balatro_native with sha256 c25bdbf6; the start models and drift states are present; lane K holds no
# lock. Any failure exits 1 and starts nothing.
#
# Lane K = `shop03_mac_lanes.sh shop03 K && shop02x K` in one wrapper under nohup + caffeinate. The wrapper's environment
# is set here explicitly: NATIVE=1, PY = the campaign interpreter (absolute), RECOVER only when given; the smoke-only
# overrides LANE_TOTAL, GATE_EVERY, NENVS, TORCH_THREADS, NATIVE_THREADS, ALLOW_RESTART and DRY are removed. The
# wrapper prints `LANE_EXIT <status>` and exits with that status (B2).
# One output file per launch attempt (Sol freeze r2): logs/first_campaign/lane_K_<attempt>.out, attempt = UTC time
# stamp, created new (an existing file stops the launch); earlier attempts' files stay as evidence. launch.txt gets one
# line per lane: "lane K attempt <attempt> pid <pid> out <file>". A watcher binds to that attempt's file and pid only.
# One launcher at a time (Sol freeze r3): an atomic lock logs/first_campaign/launch.lock (mkdir) is held across the
# preflight, the attempt allocation and the backgrounding; a second launcher fails before starting anything. Each
# attempt's file is created by this script with noclobber before its wrapper starts, so a collision fails before any
# wrapper starts or any launch.txt line is written. Stale lock (only after a reboot, and only when no launch_mac.sh
# process exists): rmdir logs/first_campaign/launch.lock.
#
# The end marker is written when the lane script returns (normal end, a fired gate, a broken check, a trainer error,
# a TERM to the lane PID in its lock, which is the supported way to stop a lane). It is NOT written if the wrapper
# itself is killed, on SIGKILL, a crash or a reboot: the watcher therefore also ends when that attempt's pid (in
# launch.txt; the env/nohup/caffeinate supervisor, not the trainer's process group) is gone without a marker. LANE_EXIT 0 does not mean the copies trained: the outcome is read from
# RUN_sK.gates/lane_done, RUN_gate_*.fired and RUN_sK_stopped_* in runs/jackdaw_0.2.3+scoreapi.597d581/.
set -euo pipefail
FROZEN=${1:?frozen commit sha}; shift
LANES=${*:-1 2 3}
MODULE=c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7
PY=$HOME/jru/native_obs/campaign/venv/bin/python
cd ~/jru/wt_launch
mkdir -p logs/first_campaign
mkdir logs/first_campaign/launch.lock 2>/dev/null || { echo "another launcher is running (logs/first_campaign/launch.lock)"; exit 1; }
trap 'rmdir logs/first_campaign/launch.lock' EXIT
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$FROZEN^{commit}")" ] || { echo "HEAD $(git rev-parse HEAD) is not $FROZEN"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "checkout not clean"; git status --porcelain; exit 1; }
GOT=$("$PY" -c 'import hashlib; from balatro_native import _native; print(hashlib.sha256(open(_native.__file__,"rb").read()).hexdigest())')
[ "$GOT" = "$MODULE" ] || { echo "module $GOT is not $MODULE"; exit 1; }
RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')"
[ "$RUNS" = "runs/jackdaw_0.2.3+scoreapi.597d581" ] || { echo "run folder $RUNS is not the registered one"; exit 1; }
for k in $LANES; do
  [ -e "runs/shop02_s$k/final.zip" ] && [ -e "runs/jackdaw_0.2.3/drift_states/s$k.npz" ] || { echo "start model or drift states for s$k missing"; exit 1; }
  for run in shop03 shop02x; do
    [ ! -e "$RUNS/${run}_s$k.lock" ] || { echo "$RUNS/${run}_s$k.lock exists (pid $(cat "$RUNS/${run}_s$k.lock/pid" 2>/dev/null))"; exit 1; }
  done
done
ATTEMPT=$(date -u +%Y%m%dT%H%M%SZ)
set -C                              # noclobber: creating an attempt file that exists fails
for k in $LANES; do : > "logs/first_campaign/lane_${k}_$ATTEMPT.out" || { echo "lane_${k}_$ATTEMPT.out exists"; exit 1; }; done
set +C
{ echo "launch $ATTEMPT lanes $LANES recover ${RECOVER:-no} repo $(git rev-parse HEAD) native_tree $(git rev-parse HEAD:native) module $GOT load $(sysctl -n vm.loadavg)"
  shasum -a 256 runs/shop02_s{1,2,3}/final.zip; } >> logs/first_campaign/launch.txt
for k in $LANES; do
  env -u LANE_TOTAL -u GATE_EVERY -u NENVS -u TORCH_THREADS -u NATIVE_THREADS -u ALLOW_RESTART -u DRY -u RECOVER \
      NATIVE=1 PY="$PY" K="$k" ${RECOVER:+RECOVER="$RECOVER"} \
      nohup caffeinate -i bash -c 'rc=0; scripts/shop03_mac_lanes.sh shop03 "$K" && scripts/shop03_mac_lanes.sh shop02x "$K" || rc=$?; echo "LANE_EXIT $rc"; exit "$rc"' \
      >> "logs/first_campaign/lane_${k}_$ATTEMPT.out" 2>&1 &
  echo "lane $k attempt $ATTEMPT pid $! out logs/first_campaign/lane_${k}_$ATTEMPT.out" | tee -a logs/first_campaign/launch.txt
done
