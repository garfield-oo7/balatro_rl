#!/usr/bin/env bash
# The fix round 2 end-to-end check: manifest, commit and push the reservation, the watched run, certify, receipt.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PY=/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/.venvs/py-rust023/bin/python
SCRIPTS=/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts
S=$1                                                    # scratch folder (never jobs/)
G=(-c user.name=e2e -c user.email=e2e@example.invalid)
rm -rf "$S"; mkdir -p "$S"
git init -q --bare -b round34-run "$S/remote.git"
git clone -q "$S/remote.git" "$S/evidence"
git -C "$S/evidence" "${G[@]}" commit -q --allow-empty -m base
git -C "$S/evidence" push -q origin round34-run
OUT="$S/smoke_linux"
"$PY" "$HERE/harness.py" "$S/evidence" manifest --out "$OUT" --stage smoke | tee "$S/manifest.log"
SHA=$(sed -n 's/^round34 manifest .* sha256 \([0-9a-f]*\)$/\1/p' "$S/manifest.log")
CAPS=$("$PY" -c "import json,sys; c=json.load(open('$OUT/manifest.json'))['caps']; print(c['time_seconds'], c['disk_bytes'])")
git -C "$S/evidence" add round34_launches.tsv
git -C "$S/evidence" "${G[@]}" commit -qm "reserve smoke_linux"
git -C "$S/evidence" push -q origin round34-run
set +e
"$PY" "$SCRIPTS/round33_watchdog.py" --out "$OUT" --time-cap ${CAPS% *} --disk-cap ${CAPS#* } -- \
  "$PY" "$HERE/harness.py" "$S/evidence" run --out "$OUT" --manifest-sha256 "$SHA" > "$S/run.log" 2>&1
echo "exit $?" >> "$S/run.log"
set -e
"$PY" "$HERE/harness.py" "$S/evidence" certify --out "$OUT" > "$S/certify.json"
"$PY" "$HERE/harness.py" "$S/evidence" receipt "$OUT" > "$S/receipt.log"
git -C "$S/evidence" add receipts
git -C "$S/evidence" "${G[@]}" commit -qm "receipt smoke_linux"
echo done
