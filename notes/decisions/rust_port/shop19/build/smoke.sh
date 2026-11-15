#!/bin/bash
# shop19 build smoke (minimum list items 1-3; plan section 5), on the Mac in a scratch clone of the branch
# (~/jru/shop19_work/build/clone):
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/build/smoke.sh > ~/jru/shop19_work/build/smoke.nohup 2>&1 &
# 1. links: the shop13c finals read-only from ~/jru/shop18_work/run (pins checked), drift states.
# 2. refusals: --deal-seed without --seed-in-prefix, --reseed without --init-from (argument errors, nothing written).
# 3. lanes at a small budget (51,200 steps, one gate at +50,000) with BALATRO_DEAL_LOG=8 (the deals each env plays, to
#    deal_names.txt in the run folder): shop19ra_s1 and shop19fa_s1 side by side, then shop19rb_s1 (same stream as ra,
#    other PPO seed: its policy must differ from ra's now that --reseed is on).
# 4. DRY=1 lines: the fresh commands of all six runs at K = 1, and a recovery line of shop19ra (a scratch copy of
#    ra_s1's checkpoint folder as shop19ra_s3, removed after).
# 5. seeds: manifest args.seed / deal_seed / reseed / effective.seed and the final zip's saved "seed"; policy.pth sha256.
# 6. the fresh prefixes TRAIN{51,61,71,52,62,72,53,63,73}x: no manifest in the Mac's run clones (shop03..shop18 chains)
#    has one of those seeds (grep, read-only).
# 7. a 10-deal AO panel on 960000-960009 (never the reserved 950000 block) with shop19ra_s1 and shop19fa_s1, then
#    shop19_check lanes / expected --agents / validity --block smoke / readout --block smoke.
# 8. the unit tests of the changed files.
# Status file ~/jru/shop19_work/build/smoke_status.txt: one line per step; ALLDONE or STOP. Outputs under
# notes/decisions/rust_port/shop19/build/smoke/.
cd "$(dirname "$0")/../../../../.." || exit 1
S=~/jru/shop19_work/build/smoke_status.txt; O=notes/decisions/rust_port/shop19/build/smoke
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; cp "$S" $O/smoke_status.txt 2>/dev/null; exit 1; }
mkdir -p $O
st "start head=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')"
SRC=~/jru/shop18_work/run; F=runs/jackdaw_0.2.3+scoreapi.597d581
PE=~/jru/venvs/py-rust023/bin/python
mkdir -p $F runs/jackdaw_0.2.3/drift_states logs/shop19
for k in 1 2 3; do
  mkdir -p $F/shop13c_s$k
  [ -e $F/shop13c_s$k/final.zip ] || ln -s $SRC/$F/shop13c_s$k/final.zip $F/shop13c_s$k/final.zip
  [ -e runs/jackdaw_0.2.3/drift_states/s$k.npz ] || ln -s $SRC/runs/jackdaw_0.2.3/drift_states/s$k.npz runs/jackdaw_0.2.3/drift_states/s$k.npz
done
shasum -a 256 $F/shop13c_s*/final.zip > $O/start_sha256.txt
grep shop13c notes/decisions/rust_port/shop13/results/out/finals.sha256 | sort | diff - <(sort $O/start_sha256.txt) > /dev/null \
  || stop "start model pins"
st "start pins ok"
export PY=~/jru/shop10_work/module/venv/bin/python MODULE_SHA256=a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
# 2. refusals
BASE="--shop-actions --discard-menu --actions 640 --native --native-threads 4 --obs-version v2 --n-envs 5 --timesteps 1 --run-name shop19_refuse"
$PY scripts/train_ppo_baseline.py --init-from $F/shop13c_s1/final.zip $BASE --seed 21 --deal-seed 1 > $O/refuse_deal_seed.out 2>&1; r1=$?
$PY scripts/train_ppo_baseline.py $BASE --seed-in-prefix --seed 21 --reseed > $O/refuse_reseed.out 2>&1; r2=$?
st "refusals: --deal-seed without --seed-in-prefix exit=$r1, --reseed without --init-from exit=$r2 (want 2, 2); folder $( [ -e $F/shop19_refuse ] && echo PRESENT || echo absent)"
[ $r1 -eq 2 ] && [ $r2 -eq 2 ] && [ ! -e $F/shop19_refuse ] || stop "refusals"
# 3. lanes
export LANE_STEPS=51200 GATE_EVERY=50000 BALATRO_DEAL_LOG=8
bash scripts/shop19_mac_lanes.sh shop19ra 1 > $O/lane_ra.out 2>&1 & A=$!
bash scripts/shop19_mac_lanes.sh shop19fa 1 > $O/lane_fa.out 2>&1 & B=$!
wait $A; ra=$?; wait $B; fa=$?
st "lanes shop19ra_s1 exit=$ra shop19fa_s1 exit=$fa"
[ $ra -eq 0 ] && [ $fa -eq 0 ] || stop "lanes (see $O/lane_*.out, logs/shop19/)"
bash scripts/shop19_mac_lanes.sh shop19rb 1 > $O/lane_rb.out 2>&1; rb=$?
st "lane shop19rb_s1 exit=$rb"; [ $rb -eq 0 ] || stop "lane rb"
unset BALATRO_DEAL_LOG
# 4. DRY lines
for r in shop19ra shop19rb shop19rc shop19fa shop19fb shop19fc; do DRY=1 bash scripts/shop19_mac_lanes.sh $r 2; done > $O/dry_fresh.txt 2>&1
mkdir -p $F/shop19ra_s3/ckpt && cp $F/shop19ra_s1/ckpt/* $F/shop19ra_s3/ckpt/
DRY=1 RECOVER=1 bash scripts/shop19_mac_lanes.sh shop19ra 3 > $O/dry_recover.txt 2>&1
rm -r $F/shop19ra_s3
st "dry lines: $(wc -l < $O/dry_fresh.txt | tr -d ' ') fresh, recover: $(cat $O/dry_recover.txt)"
grep -q -- "--deal-seed 3 --seed 23" $O/dry_recover.txt && grep -q -- "--reseed" $O/dry_recover.txt || stop "recovery line lacks --deal-seed/--reseed"
# 5. seeds and policies
for r in shop19ra shop19fa shop19rb; do
  d=$F/${r}_s1
  cp $d/manifest.json $O/manifest_${r}_s1.json
  cp $d/deal_names.txt $O/deal_names_${r}_s1.txt 2>/dev/null
  cp logs/shop19/${r}_lanes.log $O/ 2>/dev/null
  echo "$r: args $($PE -c 'import json,sys; m=json.load(open(sys.argv[1])); a=m["args"]; print({k: a.get(k) for k in ("seed","deal_seed","reseed","seed_in_prefix")}, "effective.seed", m["effective"].get("seed"))' $d/manifest.json); zip $(unzip -p $d/final.zip data | grep -o '"seed": *[0-9]*' | head -1); policy.pth $(unzip -p $d/final.zip policy.pth | shasum -a 256 | cut -c1-16)" >> $O/seeds.txt
done
echo "shop13c_s1 (start): zip $(unzip -p $F/shop13c_s1/final.zip data | grep -o '"seed": *[0-9]*' | head -1)" >> $O/seeds.txt
cp logs/shop19/checks.jsonl $O/checks.jsonl 2>/dev/null
for g in $F/shop19*_s1.gates; do ls $g > $O/$(basename $g).txt; done
st "seeds recorded ($O/seeds.txt)"
# 6. the fresh prefixes in the Mac's earlier manifests
{ for m in $(ls ~/jru/shop1[0-7]_run/$F/*/manifest.json $SRC/$F/*/manifest.json 2>/dev/null); do
    echo "$m $(grep -m1 -oE '"seed": *[0-9]+' $m) $(grep -m1 -oE '"deal_seed": *[0-9]+' $m)"; done; } > $O/lineage_manifest_seeds.txt
hits=$(grep -cE '"seed": *(51|61|71|52|62|72|53|63|73)$|"seed": *(51|61|71|52|62|72|53|63|73) ' $O/lineage_manifest_seeds.txt)
st "lineage manifests read: $(wc -l < $O/lineage_manifest_seeds.txt | tr -d ' '); with a fresh-prefix seed: $hits"
[ "$hits" -eq 0 ] || stop "a fresh prefix seed appears in an earlier manifest"
# 7. 10-deal AO panel on non-panel deals and the check's code paths
P=$O/panel_smoke
rm -rf $P
$PE scripts/rust_shop_panel.py --agents shop19ra_s1+ov2 shop19fa_s1+ov2 --arms AO --seed-offset 960000 --seeds 10 --workers 2 \
    --out $P --fresh > $O/panel_smoke.log 2>&1 || stop "smoke panel ($O/panel_smoke.log)"
$PE scripts/shop19_check.py lanes --json-out $O/lanes.json > $O/lanes.txt 2>&1 || stop "lanes ($O/lanes.txt)"
$PE scripts/shop19_check.py expected --agents shop19ra_s1+ov2 shop19fa_s1+ov2 --out $O/E19.json > $O/expected.txt 2>&1 || stop "expected ($O/expected.txt)"
$PE scripts/shop19_check.py validity --block smoke --results $P/results.json --expected $O/E19.json --json-out $O/validity_smoke.json \
    > $O/validity_smoke.txt 2>&1 || stop "validity ($O/validity_smoke.txt)"
rm -f $O/readout.json $O/readout.txt
$PE scripts/shop19_check.py readout --block smoke --lanes $O/lanes.json --fresh-validity $O/validity_smoke.json \
    --fresh-results $P/results.json --out $O/readout.json > $O/readout.log 2>&1 || stop "readout ($O/readout.log)"
$PE scripts/shop19_check.py validity --block fresh --results $P/results.json --expected $O/E19.json --json-out $O/validity_reserved.json \
    > $O/validity_reserved.txt 2>&1; rr=$?
st "smoke panel, lanes, expected, validity, readout ok; the same results as the fresh block: validity exit=$rr (want 1)"
[ $rr -eq 1 ] || stop "validity accepted smoke deals as the fresh block"
shasum -a 256 $P/results.json > $O/panel_smoke_results.sha256; du -k $P/results.json >> $O/panel_smoke_results.sha256
mv $P ~/jru/shop19_work/build/panel_smoke_$(date -u +%H%M%S)   # kept outside the repository (size)
# 8. unit tests of the changed files
$PE -m pytest -q tests/test_shop19.py tests/test_shop18_check.py tests/test_shop10_registry.py tests/test_shop09_versioning.py \
    tests/test_shop13.py tests/test_shop12.py tests/test_shop18_teacher.py tests/test_shop02.py > $O/pytest.txt 2>&1
# (test_run09_flags.py was in the first run's list: it imports the legacy engine (jackdaw.engine.card), absent from
#  this venv, so its collection error stopped pytest; dropped and the list rerun by hand, see smoke.txt)
st "pytest: $(tail -1 $O/pytest.txt)"
st "ALLDONE"
cp "$S" $O/smoke_status.txt
