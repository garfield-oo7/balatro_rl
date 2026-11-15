#!/bin/bash
# shop20 facts, second smoke (after the a4only arm and the best_value log), in the scratch clone
# ~/jru/shop20_work/facts/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/facts/smoke2.sh > ~/jru/shop20_work/facts/smoke2.nohup 2>&1 &
# 1. every existing test file that imports a changed module (lookahead_hand_rule, rust_scripted_shop, rust_shop_panel),
#    plus tests/test_shop20_arms.py, once, at the final code (in the background while 2 runs);
# 2. 5 games of LH2AOa4only on shop13c_s1+ov2, deals 933000-933004 (timing; its Ante 1-4 rows must equal the first
#    smoke's LH2AOa4 rows), then the arms readout over both smokes.
# Status ~/jru/shop20_work/facts/smoke2_status.txt: ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop20_work/facts; S=$W0/smoke2_status.txt; G=$W0/smoke2_out
P=~/jru/venvs/py-rust023/bin/python
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
shasum -a 256 scripts/lookahead_hand_rule.py scripts/rust_scripted_shop.py scripts/rust_shop_panel.py scripts/shop20_facts.py \
    tests/test_shop20_arms.py >> "$S"
T=$(grep -l "lookahead_hand_rule\|rust_scripted_shop\|rust_shop_panel" tests/*.py | tr '\n' ' ')
( /usr/bin/time -p $P -m pytest -q -p no:cacheprovider $T > $W0/smoke2_pytest.txt 2>&1; echo "rc=$?" >> $W0/smoke2_pytest.txt ) &
TP=$!
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 12 ] && WK=12
st "games start workers=$WK arm LH2AOa4only deals 933000+5"
/usr/bin/time -p perl -e 'alarm shift; exec @ARGV' 1200 $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2AOa4only \
    --seed-offset 933000 --seeds 5 --workers $WK --chunks 5 --out $G --fresh > $W0/smoke2_games.log 2>&1; rc=$?
st "games exit=$rc $(grep real $W0/smoke2_games.log | tail -1)"; [ $rc -eq 0 ] || stop "games"
$P scripts/shop20_facts.py arms --results $W0/smoke_out/results.json $G/results.json --out-json $W0/smoke2_readout.json \
    --match LH2AOa4only:LH2AOa4:4 LH2AOa4only:AO:3 > $W0/smoke2_readout.log 2>&1; rc=$?
st "readout exit=$rc $(grep -o 'mismatches.: [0-9]*' $W0/smoke2_readout.txt | tr '\n' ' ')"; [ $rc -eq 0 ] || stop "readout"
wait $TP
st "pytest $(grep -E '^rc=|passed|failed|error' $W0/smoke2_pytest.txt | tail -3 | tr '\n' ' ')"
grep -q "^rc=0" $W0/smoke2_pytest.txt || stop "tests"
st "ALLDONE"
