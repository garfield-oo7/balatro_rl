#!/bin/bash
# --native wiring check: one shop03 warm-start rollout + update from shop02_s1, Python route vs --native; params bit-equal.
# Round 2: the accepted binary (final/venv, 85ddeed4) from a git clone of native-wire (manifest provenance).
cd ~/jru/native_obs/final/wire2/wt
PY=~/jru/native_obs/final/venv/bin/python
CK=~/jru/native_obs/ckpt/shop02_s1_final.zip
N=$($PY -c "import zipfile,json;print(json.loads(zipfile.ZipFile('$CK').read('data'))['num_timesteps'])")
NS=$($PY -c "import zipfile,json;print(json.loads(zipfile.ZipFile('$CK').read('data'))['n_steps'])")
T=$((N + 2*NS))
echo "num_timesteps=$N n_steps=$NS total=$T" > ../check.txt
COMMON="--init-from $CK --shop-actions --discard-menu --actions 640 --seed-in-prefix --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 2 --torch-threads 1 --seed 1 --timesteps $T"
rm -rf runs/*/wirecheck_py runs/*/wirecheck_native
export OMP_NUM_THREADS=1
~/jru/native_obs/q.sh wire $PY scripts/train_ppo_baseline.py $COMMON --subproc --run-name wirecheck_py > ../py.log 2>&1; echo "py rc=$?" >> ../check.txt
~/jru/native_obs/q.sh wire $PY scripts/train_ppo_baseline.py $COMMON --subproc --native --run-name wirecheck_native > ../native.log 2>&1; echo "native rc=$?" >> ../check.txt
$PY - >> ../check.txt 2>&1 <<'PYC'
import glob, json, torch
from sb3_contrib import MaskablePPO
import sys; sys.path.insert(0, "scripts")
a = glob.glob("runs/*/wirecheck_py/final.zip"); b = glob.glob("runs/*/wirecheck_native/final.zip")
print("zips", a, b)
ma, mb = MaskablePPO.load(a[0], device="cpu"), MaskablePPO.load(b[0], device="cpu")
sa, sb = ma.policy.state_dict(), mb.policy.state_dict()
diff = [k for k in sa if not torch.equal(sa[k], sb[k])]
init = MaskablePPO.load("%s" % __import__("os").path.expanduser("~/jru/native_obs/ckpt/shop02_s1_final.zip"), device="cpu").policy.state_dict()
changed = [k for k in sa if not torch.equal(sa[k], init[k])]
print("num_timesteps", ma.num_timesteps, mb.num_timesteps)
print("tensors", len(sa), "differing", diff, "changed_by_update", len(changed))
oa, ob = ma.policy.optimizer.state_dict(), mb.policy.optimizer.state_dict()
od = [i for i in oa["state"] if any(not torch.equal(oa["state"][i][k], ob["state"][i][k]) for k in oa["state"][i] if torch.is_tensor(oa["state"][i][k]))]
print("optimizer states differing", od)
for d in ("wirecheck_py", "wirecheck_native"):
    m = json.load(open(glob.glob(f"runs/*/{d}/manifest.json")[0]))
    print(d, m["vec_env"], json.dumps(m["engine"]))
PYC
echo DONE >> ../check.txt
