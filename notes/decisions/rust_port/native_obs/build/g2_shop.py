"""G2-S (piece S): the native shop03 env's spaces equal the Python reference stack's, and the shop02 checkpoints load and
predict on both, giving the same action on the same observations.

Python reference: `evaluate.make_env(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)` from REF
(the jackdaw-rust-upgrade 9a990be export, which has `rust_shop_view.py`); native: `scripts/native_env.py` of this
checkout. Each checkpoint: `MaskablePPO.load(zip, env=<env>)` with no `custom_objects`, then deterministic `predict` on
every observation of one game per env (game seeds 787901-787903, driven by the checkpoint on the Python env), the
native env stepped with the same actions; the two envs' observations and the two predictions must be equal.

Usage: g2_shop.py REF_DIR CKPT_DIR [--seed0 787901]"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("ref")
ap.add_argument("ckpt_dir")
ap.add_argument("--seed0", type=int, default=787901)
args = ap.parse_args()
assert 787001 <= args.seed0 and args.seed0 + 2 <= 787999

sys.path.insert(0, str(Path(args.ref) / "scripts"))
from evaluate import make_env  # noqa: E402  (the reference's)

here = Path(__file__).resolve().parents[5] / "scripts" / "native_env.py"
spec = importlib.util.spec_from_file_location("native_env_s", here)
ne = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ne)

import torch  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

torch.set_num_threads(1)
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
py = make_env(seed_prefix="NOBS", **FLAGS)
nat = ne.make_native_env(seed_prefix="NOBS", **FLAGS)
out = {"obs_space_equal": py.observation_space == nat.observation_space,
       "action_space_equal": py.action_space == nat.action_space,
       "keys": list(nat.observation_space.spaces)}
print(json.dumps(out))
assert out["obs_space_equal"] and out["action_space_equal"], (py.observation_space, nat.observation_space)

for j, s in enumerate((1, 2, 3)):
    z = Path(args.ckpt_dir) / f"shop02_s{s}_final.zip"
    seed = args.seed0 + j
    res = {"ckpt": z.name, "seed": seed}
    m_py = MaskablePPO.load(str(z), env=py, device="cpu")
    m_nat = MaskablePPO.load(str(z), env=nat, device="cpu")
    res["policy"] = type(m_nat.policy).__name__
    o1, _ = py.reset(seed=seed)
    o2, _ = nat.reset(seed=seed)
    steps = same_obs = same_act = shop_steps = 0
    done = False
    while not done:
        m1, m2 = py.action_masks(), nat.action_masks()
        eq = all(np.array_equal(o1[k], o2[k]) for k in o1) and set(o1) == set(o2) and np.array_equal(m1, m2)
        a1, _ = m_py.predict(o1, action_masks=m1, deterministic=True)
        a2, _ = m_nat.predict(o2, action_masks=m2, deterministic=True)
        same_obs += eq
        same_act += int(a1) == int(a2)
        shop_steps += bool(o1["shop_actions"].any())
        o1, _, t1, u1, _ = py.step(int(a1))
        o2, _, t2, u2, _ = nat.step(int(a1))
        steps += 1
        done = t1 or u1
        assert (t1, u1) == (t2, u2)
    res.update(steps=steps, obs_equal=same_obs, actions_equal=same_act, shop_steps=shop_steps)
    print(json.dumps(res))
    assert same_obs == steps and same_act == steps, res
print("G2-S PASS")
