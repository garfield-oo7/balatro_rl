#!/bin/bash
# shop20 build smoke (shop20_plan.md section 7; notes/minimum_tests.md items 1-3), on the Mac in the scratch clone
# ~/jru/shop20_work/build at a committed head:
#   cd ~/jru/shop20_work/build && nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/build/smoke.sh > ~/jru/shop20_work/smoke.nohup 2>&1 &
# 1. the unit tests of the files this build changed or added, plus tests/test_shop20_arms.py, once;
# 2. `pipeline.sh smoke`: the production path on deals 976000-976009, shop13c_s1, both arms (timing, provenance,
#    gates, prefix identity; no reading).
# Status ~/jru/shop20_work/smoke_status.txt: the LAST line is exactly `Z ALLDONE` or `Z STOP <reason>`.
cd "$(dirname "$0")/../../../../.." || exit 1
W0=~/jru/shop20_work; S=$W0/smoke_status.txt; PE=~/jru/venvs/py-rust023/bin/python
O=notes/decisions/rust_port/shop20/build/smoke_out
mkdir -p $W0 $O
[ -e "$S" ] && mv "$S" "$S.$(date -u +%Y%m%dT%H%M%SZ)"
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; echo "Z STOP $*" >> "$S"; exit 1; }
trap 'tail -1 "$S" 2>/dev/null | grep -qE "^Z (ALLDONE|STOP)" || echo "Z STOP exited without a final line" >> "$S"' EXIT
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
T="tests/test_shop20_check.py tests/test_shop20_arms.py tests/test_shop19_voucher.py"
/usr/bin/time -p $PE -m pytest -q -p no:cacheprovider $T > $O/pytest.txt 2>&1; rc=$?
st "pytest exit=$rc $(grep -E 'passed|failed|error' $O/pytest.txt | tail -1) ($(grep '^real' $O/pytest.txt))"
[ $rc -eq 0 ] || stop "unit tests ($O/pytest.txt)"
# pins of all three copies (the smoke pipeline pins copy 1 only), to a scratch path
$PE scripts/shop20_check.py pins --copies 1 2 3 --out $W0/pins_all/E20.json > $O/pins_all.txt 2>&1 || stop "pins 1-3 ($O/pins_all.txt)"
st "pins copies 1-3: $(tail -1 $O/pins_all.txt)"
# the prefix check's ended-before-Ante-4 branch on the facts games (read-only, no new deals)
FG=~/jru/shop20_work/facts/games
$PE notes/decisions/rust_port/shop20/build/prefix_probe.py $FG/inv1/results.json LH2AO $FG/inv2/results.json LH2AOa4only \
    933000 94 > $O/prefix_probe.txt 2>&1 || stop "prefix probe ($O/prefix_probe.txt)"
st "$(tail -1 $O/prefix_probe.txt); $(grep -o "'ended_before_ante4': [0-9]*" $O/prefix_probe.txt | tr '\n' ' ')"
t0=$(date +%s)
bash notes/decisions/rust_port/shop20/results/pipeline.sh smoke; rc=$?
P=$W0/smoke_pipeline_status.txt
st "pipeline smoke exit=$rc wall $(( $(date +%s) - t0 )) s; its last line: $(tail -1 $P)"
tail -1 $P | grep -q "^Z ALLDONE" || stop "pipeline smoke ($P)"
cp "$S" $O/smoke_status.txt
echo "Z ALLDONE" >> "$S"
