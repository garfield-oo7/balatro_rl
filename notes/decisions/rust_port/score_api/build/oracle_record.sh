#!/bin/bash
# Score API oracle: record every Scorer call and env step of the Stage 2 runs (plan 4.0), through scorer_tap.py.
# Usage: oracle_record.sh VENV_PYTHON PORT_CHECKOUT OUTDIR CORE [PARTS]   (CORE "-": no taskset, e.g. on the Mac)
#   PARTS: any of suite t c (default "suite t c"). Inputs from the oracle copy (oracle_env.sh), never /tmp.
#   suite  JRU_P1_STRICT=1 pytest tests/test_rs_*.py with the tap as a plugin -> suite.tap.jsonl, suite.log
#   t      t11_rs.py on the T tapes (stage2_1113/t11)                        -> t.tap.jsonl, t11_replay.json
#   c      c12_run.py, 6 configs x 300 games (seeds 761001-761300, Stage 2's C) -> c_<env>_<drv>.tap.jsonl, .jsonl.gz
set -u
PY=$1; PORT=$2; OUT=$3; CORE=$4; PARTS=${5:-suite t c}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
export JRU_PORT=$PORT PYTHONPATH=$HERE PYTHONHASHSEED=0
OUT=$OUT/testout . "$HERE/oracle_env.sh"
O=${ORACLE:-$HOME/.cache/jru_score_api/oracle/jru}
if [ "$CORE" = "-" ]; then R="$PY"; else R="taskset -c $CORE $PY"; fi    # "-": no pinning (the Mac)
cd "$PORT"
{
  echo "port $(cat "$PORT/COMMIT" 2>/dev/null || git -C "$PORT" rev-parse HEAD) python $PY core $CORE parts $PARTS"
  $PY -c "import jackdaw, jackdaw._core as c; from importlib.metadata import version; print('jackdaw', version('jackdaw'), c._build_info(), jackdaw.__file__)"
  date "+%FT%T%z"
} > "$OUT/RUN.txt"
for part in $PARTS; do
  case $part in
  suite)
    rm -f "$OUT/suite.tap.jsonl"
    ( time JRU_TAP=$OUT/suite.tap.jsonl $R -m pytest -q -p no:cacheprovider -p scorer_tap -rs tests/test_rs_*.py ) > "$OUT/suite.log" 2>&1
    ;;
  t)
    rm -f "$OUT/t.tap.jsonl"
    ( time $R -I "$HERE/tap_run.py" "$OUT/t.tap.jsonl" notes/decisions/rust_port/stage2/build/t11/t11_rs.py \
        "$O/stage2_1113/t11" "$OUT/t11_replay.json" ) > "$OUT/t.log" 2>&1
    ;;
  c)
    C=notes/decisions/rust_port/stage2/build/c12/c12_run.py; K=$O/stage2_1113/ckpt
    for cfg in "lf B" "lm B" "ho B" "dm B" "ho D $K/run07_s1_final.zip" "dm D $K/run10_s1_final.zip"; do
      set -- $cfg
      rm -f "$OUT/c_${1}_${2}.tap.jsonl"
      ( time $R -I "$HERE/tap_run.py" "$OUT/c_${1}_${2}.tap.jsonl" $C $1 $2 761001 761300 "$OUT/c_${1}_${2}.jsonl.gz" ${3:-} ) \
        > "$OUT/c_${1}_${2}.log" 2>&1
    done
    ;;
  esac
  echo "$part done $(date "+%FT%T%z")" >> "$OUT/RUN.txt"
done
( cd "$OUT" && if command -v sha256sum >/dev/null; then sha256sum *.tap.jsonl; else shasum -a 256 *.tap.jsonl; fi > TAP.sha256 )
echo ALLDONE >> "$OUT/RUN.txt"
