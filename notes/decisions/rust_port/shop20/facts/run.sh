#!/bin/bash
# shop20 facts, Part B games, on the Mac in the scratch clone ~/jru/shop20_work/facts/run (committed code, dirty 0):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/facts/run.sh MINUTES > ~/jru/shop20_work/facts/run.nohup 2>&1 &
# MINUTES = the Part B wall budget left at launch (2.5 h minus the smokes). shop13c_s1-s3+ov2, deals 933000-933149 only.
# Sizing rule (fixed before any result is read): the deal count of a later invocation comes from the wall time left,
# never from results. Cost per game (worker-seconds, the smoke's mean x 1.43, the shop18 LH2AO / smoke LH2AO ratio):
# d4 23, a4only 40, d16 330; 15% for chunk tails.
#   1. AO LH2AO LH2AOpk LH2AOpk3 on all 150 deals (the reference, the peek ceiling at depth 2 and 3).
#   2. LH2AOd4 (the search-budget slope below LH v2) and LH2AOa4only (B3: LH at Ante 4 only) on the first N2 deals,
#      N2 = min(100, the deals the time left allows).
#   3. LH2AOd16 (budget above LH v2) on the first N3 deals, N3 = min(10, the deals the time left allows), skipped below 3.
#   4. Readout (scripts/shop20_facts.py arms), slim exports, results sha256, and Part A rerun (records.sh) at this code.
# Each invocation is resumable (an existing out folder is resumed). Status ~/jru/shop20_work/facts/run_status.txt.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop20_work/facts; S=$W0/run_status.txt; G=$W0/games; O=notes/decisions/rust_port/shop20/facts/out
P=~/jru/venvs/py-rust023/bin/python
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
MIN=${1:?minutes}
END=$(( $(date +%s) + MIN * 60 ))
FIRST=933000; NMAX=150
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p $G $O
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ') budget ${MIN} min"
[ "$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')" = 0 ] || stop "dirty code"
F=runs/jackdaw_0.2.3+scoreapi.597d581
shasum -a 256 $F/shop13c_s*/final.zip > $O/models.sha256
for h in 164f0d2c e0a25f7e 68de30e4; do grep -q "^$h" $O/models.sha256 || stop "model pin $h"; done
st "models pinned"
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
workers() { local w; w=$($P scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$w" ] || w=8; [ "$w" -gt 12 ] && w=12; echo $w; }
run() {   # run NAME N ARMS...
  local name=$1 n=$2; shift 2
  [ $n -ge 1 ] && [ $FIRST -ge 933000 ] && [ $(( FIRST + n - 1 )) -le 933149 ] || stop "$name: deals $FIRST+$n outside 933000-933149"
  local out=$G/$name wk; wk=$(workers)
  local k=$(( n / 3 )); [ $k -lt 1 ] && k=1; [ $k -gt 50 ] && k=50
  [ -s $out/results.json ] && { st "$name done earlier"; return 0; }
  st "$name start workers=$wk chunks=$k deals $FIRST+$n arms $*"
  if [ -d $out ]; then
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $FIRST --seeds $n --workers $wk \
        --chunks $(cat $out.chunks) --out $out >> $out.log 2>&1; rc=$?
  else
    echo $k > $out.chunks
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms "$@" --seed-offset $FIRST --seeds $n --workers $wk \
        --chunks $k --out $out --fresh > $out.log 2>&1; rc=$?
  fi
  st "$name exit=$rc $(grep real $out.log | tail -1)"; [ $rc -eq 0 ] || stop "$name ($out.log; rerun resumes)"
  shasum -a 256 $out/results.json >> $O/results.sha256
}
deals_for() {   # deals_for WS_PER_DEAL_COPY CAP -> deals the time left allows (3 copies, 15% tails)
  local left=$(( END - $(date +%s) )) wk; wk=$(workers)
  local n=$(( left * wk * 85 / 100 / ($1 * 3) )); [ $n -gt $2 ] && n=$2; [ $n -lt 0 ] && n=0; echo $n
}
run inv1 $NMAX AO LH2AO LH2AOpk LH2AOpk3
N2=$(deals_for 63 100); st "time left $(( END - $(date +%s) )) s -> N2 $N2"
R="$G/inv1/results.json"
if [ $N2 -ge 3 ]; then run inv2 $N2 LH2AOd4 LH2AOa4only; R="$R $G/inv2/results.json"; else st "inv2 skipped (time)"; fi
N3=$(deals_for 330 10); st "time left $(( END - $(date +%s) )) s -> N3 $N3"
if [ $N3 -ge 3 ]; then run inv3 $N3 LH2AOd16; R="$R $G/inv3/results.json"; else st "inv3 (d16) skipped (time)"; fi
$P scripts/shop20_facts.py arms --results $R --out-json $O/arms.json --match LH2AOa4only:AO:3 > $W0/arms_readout.log 2>&1 \
  || stop "arms readout ($W0/arms_readout.log)"
st "arms readout ok"
$P scripts/shop20_facts.py export --results $R --out-dir $O/games > $W0/export.log 2>&1 || stop "export"
st "export ok ($(wc -l < $W0/export.log) files)"
[ -e $W0/records_status.txt ] && mv $W0/records_status.txt $W0/records_status_build.txt
bash notes/decisions/rust_port/shop20/facts/records.sh || stop "records.sh"
grep -q "ALLDONE" $W0/records_status.txt || stop "records.sh did not finish"
cp $S $O/run_status.txt
st "ALLDONE"
cp $S $O/run_status.txt
