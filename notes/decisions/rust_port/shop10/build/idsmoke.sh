#!/bin/bash
# shop10 plan 4.3a: identity and readout smoke on 10 non-panel deals (909600-909609), isolated clone, smoke models from
# A's lane smoke (~/jru/shop10_work/smoke/wt), shop08c finals read-only from ~/jru/wt_launch. Commands from B_report.md.
# Mac: bash idsmoke.sh BUNDLE   (writes ~/jru/shop10_work/idsmoke/STATUS, one line per step, ALLDONE at the end)
set -u
BUNDLE=${1:?bundle}
R=~/jru/shop10_work/idsmoke; rm -rf $R; mkdir -p $R; S=$R/STATUS; : > $S
st() { echo "$(date -u +%FT%TZ) $1 rc=$2" >> $S; }
cd $R && git clone -q -b jackdaw-rust-upgrade "$BUNDLE" wt && cd wt || { st clone 1; exit 1; }
echo "commit $(git rev-parse HEAD) dirty $(git status --porcelain | wc -l)" >> $S
F=runs/jackdaw_0.2.3+scoreapi.597d581; mkdir -p $F
for k in 1 2 3; do ln -s ~/jru/shop10_work/smoke/wt/$F/shop10v_s$k $F/shop10v_s$k; ln -s ~/jru/wt_launch/$F/shop08c_s$k $F/shop08c_s$k; done
P=~/jru/venvs/py-rust023/bin/python
$P scripts/shop10_check.py verify-pins > $R/verify_pins.txt 2>&1; st verify-pins $?
$P scripts/shop10_check.py expect-smoke --out $R/smoke_expected.json > $R/expect_smoke.txt 2>&1; st expect-smoke $?
A="shop10v_s1+ov2 shop10v_s2+ov2 shop10v_s3+ov2 shop08c_s1+ov2 shop08c_s2+ov2 shop08c_s3+ov2"
$P scripts/rust_shop_panel.py --agents $A --arms A AO --seeds 10 --seed-offset 909600 --workers 4 --out $R/panel --fresh > $R/panel.log 2>&1; st panel $?
$P scripts/shop10_check.py validity --expected $R/smoke_expected.json --results $R/panel/results.json --seeds 10 --seed-offset 909600 --json-out $R/validity.json > $R/validity.txt 2>&1; st validity $?
shasum -a 256 $R/panel/results.json > $R/results.sha256
$P scripts/shop10_check.py record --validity $R/validity.json --results $R/panel/results.json --data-out $R/data --entry "shop10 4.3a smoke" > $R/record.txt 2>&1; st record $?
shasum -a 256 -c $R/results.sha256 > $R/bytes_kept.txt 2>&1; st bytes-kept $?
$P scripts/shop10_check.py readout --validity $R/validity.json --expected $R/smoke_expected.json --results $R/panel/results.json --out $R/readout > $R/readout.txt 2>&1; st readout-expect-refusal $?
$P -c 'import json, sys; sys.path.insert(0, "scripts"); import shop10_check as s; import shop09_check as c
for j in json.load(open(sys.argv[1]))["results"]: print("\n".join(s.diagnostics(c.cell_name(j["agent"], j["arm"]), j)))' $R/panel/results.json > $R/r4.txt 2>&1; st r4-diagnostics $?
# negative: a shop10v link whose manifest lacks obs_version (args and engine) must be refused by expect-smoke.
# (Fixed after the first run, 921e91d: that run popped a top-level key the manifest does not have, so it refused nothing.)
N=$R/neg_s1; mkdir -p $N; cp -R ~/jru/shop10_work/smoke/wt/$F/shop10v_s1/. $N/
$P -c 'import json,sys; m=json.load(open(sys.argv[1])); es=[m,*m.get("recoveries",[])]; [e.get(k,{}).pop("obs_version",None) for e in es for k in ("args","engine")]; json.dump(m,open(sys.argv[1],"w"),indent=2)' $N/manifest.json
rm $F/shop10v_s1; ln -s $N $F/shop10v_s1
$P scripts/shop10_check.py expect-smoke --out $R/neg_expected.json > $R/neg_expect_smoke.txt 2>&1; st neg-expect-smoke-expect-refusal $?
rm $F/shop10v_s1; ln -s ~/jru/shop10_work/smoke/wt/$F/shop10v_s1 $F/shop10v_s1
echo "dirty_after $(git status --porcelain | grep -v '^?? runs/' | wc -l)" >> $S
echo ALLDONE >> $S
