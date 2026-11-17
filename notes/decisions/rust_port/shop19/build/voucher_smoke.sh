#!/bin/bash
# shop19 arm AOV smoke, on the Mac in the scratch clone ~/jru/shop19_work/voucher/build (never the production folder
# ~/jru/shop19_work/run):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/build/voucher_smoke.sh > ~/jru/shop19_work/voucher/smoke.nohup 2>&1 &
# 1. models: copies of shop13c_s{1,2,3}/final.zip (+ manifest.json) from ~/jru/shop18_work/run (read only), sha256 pins
#    164f0d2c / e0a25f7e / 68de30e4, in the build clone and in the old tree ($OLD by git archive, the parent of the AOV
#    build).
# 2. arm AO at the old tree, then arms AO and AOV at the new tree, shop13c_s1-s3+ov2 on deals 975000-975029 (non-panel,
#    never played), 3 workers; voucher_smoke_check.py reads both results.json into voucher_smoke_check.txt.
# 3. the refusal: arm AOV on deal 970000 without --aov-production must stop before any game.
# 4. the unit tests of the changed files (test_shop10_registry and test_shop09_versioning fail on stale counts already).
# Status file ~/jru/shop19_work/voucher/status.txt: one line per step; ALLDONE or STOP.
W=~/jru/shop19_work/voucher; P=~/jru/venvs/py-rust023/bin/python; S=$W/status.txt
SRC=~/jru/shop18_work/run; F=runs/jackdaw_0.2.3+scoreapi.597d581; OLD=${OLD:-c57cf0b80}
O=notes/decisions/rust_port/shop19/build
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd $W/build || stop "no build clone"
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ') old=$OLD"
if [ ! -d $W/old ]; then
  mkdir -p $W/old && git archive $OLD | tar -x -C $W/old || stop "old tree"
fi
for tree in $W/build $W/old; do
  for k in 1 2 3; do
    mkdir -p $tree/$F/shop13c_s$k
    [ -e $tree/$F/shop13c_s$k/final.zip ] || cp $SRC/$F/shop13c_s$k/final.zip $tree/$F/shop13c_s$k/final.zip || stop "copy s$k"
    [ -e $tree/$F/shop13c_s$k/manifest.json ] || cp $SRC/$F/shop13c_s$k/manifest.json $tree/$F/shop13c_s$k/manifest.json
  done
  for pin in 164f0d2c:1 e0a25f7e:2 68de30e4:3; do
    h=$(shasum -a 256 $tree/$F/shop13c_s${pin##*:}/final.zip | cut -c1-8)
    [ "$h" = "${pin%%:*}" ] || stop "model s${pin##*:} in $tree: sha256 $h != ${pin%%:*}"
  done
done
st "models match the pins (build and old tree)"
if [ ! -s $W/old_ao/results.json ]; then
  (cd $W/old && /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms AO --seed-offset 975000 --seeds 30 \
      --workers 3 --out $W/old_ao) > $W/old_ao.log 2>&1 || stop "old-tree AO ($W/old_ao.log)"
fi
st "old-tree AO done $(grep real $W/old_ao.log | tail -1)"
if [ ! -s $W/new/results.json ]; then
  /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms AO AOV --seed-offset 975000 --seeds 30 --workers 3 \
      --out $W/new > $W/new.log 2>&1 || stop "new-tree AO + AOV ($W/new.log)"
fi
st "new-tree AO + AOV done $(grep real $W/new.log | tail -1)"
$P $O/voucher_smoke_check.py $W/old_ao/results.json $W/new/results.json > $O/voucher_smoke_check.txt 2>&1
st "check rc=$? $(grep -m1 RESULT $O/voucher_smoke_check.txt)"
rm -rf $W/refused
if $P scripts/rust_shop_panel.py --agents $A --arms AOV --seed-offset 970000 --seeds 1 --workers 1 --out $W/refused \
    > $W/refused.log 2>&1; then
  stop "deal 970000 was not refused"
fi
grep -q "reserved" $W/refused.log || stop "refusal message ($W/refused.log)"
[ -e $W/refused ] && stop "the refused run wrote $W/refused"
st "refusal ok: $(grep -m1 reserved $W/refused.log | cut -c1-160)"
{ echo "# tests at $(git rev-parse --short HEAD), $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  /usr/bin/time -p $P -m pytest -q -p no:cacheprovider tests/test_shop19_voucher.py tests/test_shop18.py tests/test_shop16.py \
      tests/test_shop15.py tests/test_shop14.py tests/test_shop11.py tests/test_shop07_ao.py tests/test_shop06_af.py \
      tests/test_rs_shop_panel.py tests/test_shop10_registry.py tests/test_shop09_versioning.py 2>&1 | tail -40
} > $O/voucher_tests.txt 2>&1
st "tests $(grep -E 'passed|failed' $O/voucher_tests.txt | tail -1)"
st "ALLDONE"
