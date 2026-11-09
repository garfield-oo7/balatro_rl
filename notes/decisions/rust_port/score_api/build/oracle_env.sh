# Source me: point every Stage 2 test input at the data copy, never /tmp/jru.
# Usage: JRU_PORT=<checkout> OUT=<dir> [ORACLE=<copy>/jru] . oracle_env.sh
# The variables come from the checkout's own defaults: each `os.environ.get("JRU_X", "/tmp/jru/<rest>")` in its tests,
# scripts and Stage 2 build notes becomes JRU_X=$ORACLE/<rest>, so a later commit's new inputs (e.g. 612cb85's
# JRU_S2OBSREC, JRU_FD, cases_obs_r1) are covered. Defaults derived in code (JRU_FIXTURES, JRU_S0_WALKS, JRU_TAPES)
# follow their bases. JRU_OUT gets the tests' own outputs.
O=${ORACLE:-$HOME/.cache/jru_score_api/oracle/jru}
while read -r name rest; do
  export "$name=$O/$rest"
done < <(grep -rhoE 'environ\.get\("JRU_[A-Z0-9_]+", *"/tmp/jru/[^"]*"' "${JRU_PORT:?set JRU_PORT}/tests" "$JRU_PORT/scripts" \
           "$JRU_PORT/notes/decisions/rust_port/stage2/build" 2>/dev/null \
         | sed -E 's/environ\.get\("(JRU_[A-Z0-9_]+)", *"\/tmp\/jru\/([^"]*)"/\1 \2/' | sort -u)
export JRU_OUT=${OUT:?set OUT}
mkdir -p "$JRU_OUT"
export JRU_P1_STRICT=1 OMP_NUM_THREADS=1
