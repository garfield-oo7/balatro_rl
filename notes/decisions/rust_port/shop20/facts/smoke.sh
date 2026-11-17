#!/bin/bash
# shop20 facts, Part B timing smoke, on the Mac in the scratch clone ~/jru/shop20_work/facts/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/facts/smoke.sh > ~/jru/shop20_work/facts/smoke.nohup 2>&1 &
# 1. the new arms' unit tests (tests/test_shop20_arms.py);
# 2. 5 games per arm (AO, LH2AO and the six shop20 variants) on shop13c_s1+ov2, deals 933000-933004 only, one game
#    per chunk, W from scripts/machine.py capped at 12, a 40 min wall limit. Smoke games are timing only, never results.
# Status file ~/jru/shop20_work/facts/smoke_status.txt: one line per step; ALLDONE or STOP.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop20_work/facts; S=$W0/smoke_status.txt; G=$W0/smoke_out
P=~/jru/venvs/py-rust023/bin/python
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
FIRST=933000; N=5
[ $FIRST -ge 933000 ] && [ $(( FIRST + N - 1 )) -le 933149 ] || stop "deals outside 933000-933149"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
$P -m pytest -q -p no:cacheprovider tests/test_shop20_arms.py > $W0/smoke_pytest.txt 2>&1; rc=$?
st "pytest exit=$rc $(tail -1 $W0/smoke_pytest.txt)"; [ $rc -eq 0 ] || stop "unit tests"
WK=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$WK" ] || WK=8; [ "$WK" -gt 12 ] && WK=12
ARMS="AO LH2AO LH2AOd16 LH2AOd4 LH2AOa4 LH2AOa1 LH2AOpk LH2AOpk3"
st "games start workers=$WK arms $ARMS deals $FIRST+$N"
/usr/bin/time -p perl -e 'alarm shift; exec @ARGV' 2400 $P scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms $ARMS \
    --seed-offset $FIRST --seeds $N --workers $WK --chunks $N --out $G --fresh > $W0/smoke_games.log 2>&1; rc=$?
st "games exit=$rc $(grep real $W0/smoke_games.log | tail -1)"; [ $rc -eq 0 ] || stop "games ($W0/smoke_games.log)"
st "ALLDONE"
