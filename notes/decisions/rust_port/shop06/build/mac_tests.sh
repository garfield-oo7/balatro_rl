#!/usr/bin/env bash
# shop06 build (plan section 4, steps 1-2): the tests and the non-panel timing check, on the Mac, in a scratch clone.
# ~/jru/wt_launch is never changed here (it is the launch checkout for the frozen commit).
#   Linux:  git bundle create /tmp/shop06.bundle BASE..jackdaw-rust-upgrade   (BASE = the Mac wt_launch HEAD)
#           scp /tmp/shop06.bundle mac:jru/shop06_work/
#   Mac:    bash ~/jru/shop06_work/mac_tests.sh COMMIT tests|timing
# The clone is made from ~/jru/wt_launch (local, no network) and fetches the bundle; runs/ is a symlink to the launch
# checkout's runs/ (models are read only; tests write to pytest tmp dirs). Interpreter: the official 0.2.3 wheel venv
# ~/jru/venvs/py-rust023 (the panel route's, as in shop05 step 1).
set -uo pipefail
COMMIT=${1:?commit}; WHAT=${2:?tests or timing}
W=$HOME/jru/shop06_work; PY=$HOME/jru/venvs/py-rust023/bin/python
C=$W/clone_${COMMIT:0:7}
if [ ! -d "$C" ]; then
  git clone -q "$HOME/jru/wt_launch" "$C" && git -C "$C" fetch -q "$W/shop06.bundle" "jackdaw-rust-upgrade:shop06" \
    && git -C "$C" checkout -q "$COMMIT" && ln -s "$HOME/jru/wt_launch/runs" "$C/runs" || { echo "clone failed"; exit 1; }
fi
cd "$C"
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$COMMIT^{commit}")" ] && [ -z "$(git status --porcelain | grep -v '^?? runs$')" ] \
  || { echo "clone not clean at $COMMIT"; exit 1; }
case $WHAT in
tests)
  OUT=$W/tests_${COMMIT:0:7}.out
  { echo "commit $(git rev-parse HEAD) start $(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)"
    $PY -m pytest -q -rs -p no:cacheprovider tests/test_shop06_check.py tests/test_shop06_af.py tests/test_shop06_recorder.py \
      tests/test_rs_shop_panel.py tests/test_panel_compare.py tests/test_shop05_panel_arms.py tests/test_shop05_search_rule.py \
      tests/test_spectral_layer.py tests/test_shop_offers.py 2>&1
    echo "PYTEST_EXIT $? end $(date -u +%FT%TZ)"; } > "$OUT" 2>&1
  tail -3 "$OUT" ;;
timing)
  # 20 non-panel deals (796801-796820), arm A, shop04c_s1, with the recorder; same workers as a panel row
  OUT=$W/timing_${COMMIT:0:7}; rm -rf "$OUT"; mkdir -p "$OUT"
  { echo "commit $(git rev-parse HEAD) start $(date -u +%FT%TZ) load $(sysctl -n vm.loadavg)"
    /usr/bin/time -p $PY scripts/rust_shop_panel.py --agents shop04c_s1 --arms A --seeds 20 --seed-offset 796801 \
      --workers 10 --worker-threads 1 --chunks 10 --out "$OUT/run" 2>&1
    echo "TIMING_EXIT $? end $(date -u +%FT%TZ)"; } > "$OUT/timing.log" 2>&1
  tail -5 "$OUT/timing.log" ;;
esac
