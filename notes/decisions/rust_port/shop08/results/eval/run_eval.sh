#!/usr/bin/env bash
# shop08 evaluation driver (run thread). Runs the frozen pre-registration's "The runs" steps 2-5 and the
# "Verdict tools" exactly as written, in order, from ~/jru/wt_launch:
#   bash run_eval.sh PANEL_DIR "entry 48"            (STOPPED empty: T passed for all six copies)
# Stops at the first failure and prints EVAL_EXIT <step> (EVAL_EXIT 0 only when every step returned 0, exposure 2
# being the one allowed nonzero: prereg step 4). V exit 1 (INVALID RUN) stops before recording. Each step's command,
# times and exit code go to logs/shop08/eval_<panel>.driver.txt (copied to PANEL_DIR/driver.txt); output to
# logs/shop08/eval_<panel>.<step>.txt. Hardened after Sol treatment r1 finding 8-9: preflight of the six finals'
# hashes, plain rows fail on any skipped model, zero-replay proof for the record pass (hashes of every cache file
# before and after).
set -u
PANEL_DIR=${1:?PANEL_DIR}; ENTRY=${2:?entry}
cd ~/jru/wt_launch
PY=$HOME/jru/venvs/py-rust023/bin/python
R=runs/jackdaw_0.2.3+scoreapi.597d581
AGENTS="shop08c_s1 shop08c_s2 shop08c_s3 shop08r_s1 shop08r_s2 shop08r_s3"
STOPPED=""
[ ! -e "$PANEL_DIR" ] || { echo "$PANEL_DIR exists: refuse"; exit 1; }
mkdir -p "$(dirname "$PANEL_DIR")" logs/shop08
P=logs/shop08/eval_$(basename "$PANEL_DIR")
DRV=$P.driver.txt
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$DRV"; }
fail() { say "STOP $1"; [ -d "$PANEL_DIR" ] && cp "$DRV" "$PANEL_DIR/driver.txt"; echo "EVAL_EXIT $2"; exit 1; }
run() { local name=$1; shift; say "START $name: $*"; "$@" > "$P.$name.txt" 2>&1; local rc=$?; say "END $name exit $rc"; return $rc; }
shasum -a 256 -c - > "$P.finals_check.txt" 2>&1 <<SHA || fail "final model hashes differ (see $P.finals_check.txt)" finals
b4386e22aaab60e44d69432bc54467029fb2fe60520840c1b7bdd51a6d407e7d  $R/shop08c_s1/final.zip
5f6b72ca8ab35ff8d43f23acfc9be0b828fa037d2a1090d78934b266191aaa4a  $R/shop08c_s2/final.zip
07e9e70363a086f729cf139ae1337107327c03c5f33c0d39dbc7b36b1acf2d99  $R/shop08c_s3/final.zip
87a44e2ca2756645ed897a01c6886d396700aa26077e1c7c0c295860a2dac0c2  $R/shop08r_s1/final.zip
02b9b351fe9e47fde96ec58ab02da8f74f114416fe5a904172cfb4615179cab2  $R/shop08r_s2/final.zip
9d66092228b17b878aee240d88865cf7722cf11ac99c7d67a0d35a6510bfca9a  $R/shop08r_s3/final.zip
SHA
shasum -a 256 -c notes/decisions/rust_port/shop08/freeze.sha256 > "$P.freeze_check.txt" 2>&1 || fail "frozen files differ" freeze
W=$("$PY" scripts/machine.py | sed -n 's/.*-> \([0-9][0-9]*\) workers.*/\1/p' | tail -n 1)
[ -n "$W" ] || fail "cannot read workers from machine.py" workers
say "driver: repo $(git rev-parse HEAD) dirty $(git status --porcelain | wc -l | tr -d ' ') W=$W PANEL_DIR=$PANEL_DIR entry=$ENTRY finals 6/6 OK freeze OK; machine: $("$PY" scripts/machine.py | tail -n 1)"
run plain_rows "$PY" scripts/reevaluate.py --agents $AGENTS --workers "$W" --worker-threads 1 || fail "plain rows exit nonzero" plain_rows
! grep -q "skipped" "$P.plain_rows.txt" || fail "plain rows skipped a model" plain_rows_skip
run panel "$PY" scripts/rust_shop_panel.py --agents $AGENTS --arms A AO --workers "$W" --worker-threads 1 --chunks 4 --fresh --out "$PANEL_DIR" || fail "panel exit nonzero (INVALID RUN if incomplete)" panel
cp -p "$PANEL_DIR/results.json" "$PANEL_DIR/results.validated.json" && chmod a-w "$PANEL_DIR/results.validated.json" || fail "snapshot" snapshot
say "snapshot results.validated.json sha256 $(shasum -a 256 "$PANEL_DIR/results.validated.json" | cut -d' ' -f1)"
run validity "$PY" scripts/shop08_check.py validity --results "$PANEL_DIR/results.validated.json" $STOPPED --json-out "$PANEL_DIR/V.json"
rc=$?; cp "$P.validity.txt" "$PANEL_DIR/validity.txt"
[ "$rc" -eq 0 ] || fail "validity exit $rc: INVALID RUN, nothing recorded" "validity_$rc"
run exposure "$PY" scripts/shop08_check.py exposure --results "$PANEL_DIR/results.validated.json" $STOPPED --json-out "$PANEL_DIR/E.json"
rc=$?; cp "$P.exposure.txt" "$PANEL_DIR/exposure.txt"
[ "$rc" -eq 0 ] || [ "$rc" -eq 2 ] || fail "exposure exit $rc (invalid input)" "exposure_$rc"
cache() { find "$PANEL_DIR" -type f ! -name 'results.json' ! -name 'results.validated.json' ! -name '*.txt' ! -name 'V.json' ! -name 'E.json' -print0 | sort -z | xargs -0 shasum -a 256; }
cache > "$P.cache_before.txt"
say "cache files before record: $(wc -l < "$P.cache_before.txt" | tr -d ' ')"
run record "$PY" scripts/rust_shop_panel.py --agents $AGENTS --arms A AO --workers "$W" --worker-threads 1 --chunks 4 --out "$PANEL_DIR" --record --entry "$ENTRY"
rc=$?; cp "$P.record.txt" "$PANEL_DIR/record.txt"
cache > "$P.cache_after.txt"
if cmp -s "$P.cache_before.txt" "$P.cache_after.txt"; then say "zero replay: cache files identical before and after record"; else fail "cache changed during record (a game was played)" record_replay; fi
[ "$rc" -eq 0 ] || fail "record exit $rc" "record_$rc"
run verdict "$PY" scripts/shop08_check.py verdict --validity "$PANEL_DIR/V.json" --exposure "$PANEL_DIR/E.json" --per-seed data/jackdaw_0.2.3/per_seed.csv $STOPPED --out "$PANEL_DIR/verdict.txt" || fail "verdict exit nonzero (INVALID RUN or refused input)" verdict
run primary_ungated "$PY" logs/shop01c_primary.py --arm shop08r --suffix +shopAO --base shop08c --base-suffix +shopAO --label-ungated --data data/jackdaw_0.2.3/per_seed.csv --out "$PANEL_DIR/primary_ungated.txt" || fail "primary_ungated exit nonzero" primary_ungated
run readouts "$PY" scripts/shop08_check.py readouts --results "$PANEL_DIR/results.validated.json" $STOPPED --per-seed data/jackdaw_0.2.3/per_seed.csv --out "$PANEL_DIR/readouts.txt" || fail "readouts exit nonzero" readouts
run secondary_r "$PY" logs/shop01c_primary.py --arm shop08r --suffix +shopAO --base shop04c --base-suffix +shopAO --label-ungated --data data/jackdaw_0.2.3/per_seed.csv --out "$PANEL_DIR/secondary_r_vs_shop04c.txt" || fail "secondary_r exit nonzero" secondary_r
run secondary_c "$PY" logs/shop01c_primary.py --arm shop08c --suffix +shopAO --base shop04c --base-suffix +shopAO --label-ungated --data data/jackdaw_0.2.3/per_seed.csv --out "$PANEL_DIR/secondary_c_vs_shop04c.txt" || fail "secondary_c exit nonzero" secondary_c
say "done"; cp "$DRV" "$PANEL_DIR/driver.txt"
echo "EVAL_EXIT 0"
