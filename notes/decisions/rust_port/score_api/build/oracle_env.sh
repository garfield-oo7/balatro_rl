# Source me: the Stage 2 test inputs from the copy (~/.cache/jru_score_api/oracle/jru, MANIFEST.sha256), never /tmp.
# Usage: OUT=<dir> . oracle_env.sh   (JRU_OUT gets the tests' own outputs)
O=${ORACLE:-$HOME/.cache/jru_score_api/oracle/jru}       # ORACLE: another copy (the 612cb85 one)
export JRU_TESTDATA=$O/stage1_testdata JRU_TAPES=$O/stage1_testdata/tapes JRU_S0_TAPES=$O/wb
export JRU_S2DATA=$O/stage2_testdata JRU_S0_WALKS=$O/stage2_testdata/classes JRU_S54DATA=$O/stage2_54
export JRU_S678DATA=$O/stage2_678 JRU_S2REGEN=$O/stage2_910/regen JRU_FIXTURES=$O/stage2_910/regen/fixtures.jsonl.gz
export JRU_S9DATA=$O/stage2_910/rf/rulefix.jsonl.gz JRU_S9G40=$O/stage2_910/rf/g40_native.jsonl.gz
export JRU_OBS_CASES=$O/stage2_910/obs/cases_obs.jsonl.gz JRU_OBS_CASES_S1=$O/obsdiff/cases_obs.jsonl.gz
export JRU_LOCK=$O/obsdiff/lock43.jsonl.gz JRU_SAVEDDATA=$O/stage2_saved JRU_C2_DATA=$O/stage2_1113
export JRU_T2_TAPES=$O/stage2_1113/t11
export JRU_OUT=${OUT:?set OUT}
mkdir -p "$JRU_OUT"
export JRU_P1_STRICT=1 OMP_NUM_THREADS=1
