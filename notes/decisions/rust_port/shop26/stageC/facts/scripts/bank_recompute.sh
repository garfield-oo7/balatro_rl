#!/bin/bash
# Recompute the Stage B fitting bank sha256 with the frozen readout (scripts/shop26_readout.py, identical to 97fa9d015).
# Reads results.json and side files only; writes nothing but stdout. Usage: bash bank_recompute.sh > out/bank_recompute.json
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
for f in shop26_readout.py shop26_check.py shop26_stage_b.py copier_trade_rule.py; do
  diff -q <(git show 97fa9d015:scripts/$f) scripts/$f >&2
done
O=$HOME/personal_projects/balatro_rl/jobs/shop26/run/out
exec $HOME/.cache/jdvenvs/py-rust023/bin/python scripts/shop26_readout.py bank AO2 --scan $O/scan_initial \
  --ao2 $O/ao2_initial --kk $O/KkAO2_tranche $O/KkAO2_rest \
  --o2-record notes/decisions/rust_port/shop26/stageB/records/o2.json
