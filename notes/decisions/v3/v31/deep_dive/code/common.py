"""Shared helpers for the v3.1 code audit probes (README.md in this folder).

Everything runs on CPU with 2 torch threads. Models are read from the job copies (read-only); the env is the run's own
stack from `kl_analysis/probe.py` (NativeVecEnv with the run's flags, then the AO1 joker layer), on non-panel deals
with the prefix AUDIT<seed>x.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import torch as th

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes/decisions/v3/v31/kl_analysis"))
th.set_num_threads(2)

import probe  # noqa: E402  (kl_analysis/probe.py: make_env, load)

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
V31 = JOBS / "v31/run/runs/jackdaw_0.2.3"
A2 = JOBS / "v3a2/run/runs/jackdaw_0.2.3"
DATA = HERE / "data"
SCRATCH = Path(os.environ.get("AUDIT_SCRATCH", "/tmp"))
N_SLOTS = 436


def path(kind: str, seed: int, step: str | int = "final") -> Path:
    d = (V31 / f"v3_1_s{seed}") if kind == "v31" else (A2 / f"v3_0_short_s{seed}")
    return d / "final.zip" if step == "final" else d / "ckpt" / f"ppo_{step}_steps.zip"


def load(kind: str, seed: int, step: str | int = "final"):
    return probe.load(str(path(kind, seed, step)))


def fresh(kind: str, seed: int = 1):
    """A model built as the trainer builds it at step 0 (same flags, same seed), on a 1-env stack."""
    from sb3_contrib import MaskablePPO
    import train_ppo_baseline as tpb
    env, args = probe.make_env(kind, "AUDITFRESHx", seed, 1, SCRATCH, norm=False)
    pol = __import__(tpb.V3_POLICIES[kind][0]).__dict__[tpb.V3_POLICIES[kind][1]]
    m = MaskablePPO(pol, env, n_steps=args.n_steps, batch_size=args.batch_size, learning_rate=args.lr, ent_coef=args.ent_coef,
                    gamma=args.gamma, n_epochs=args.n_epochs, seed=seed, verbose=0, device="cpu",
                    policy_kwargs=tpb.policy_kwargs_of(args) or None, gae_lambda=args.gae_lambda)
    return m, env


def a2_obs(obs: dict) -> dict:
    """The hand_cap=8 observation of a hand_cap=32 state: hand_card rows 1-8, the hand count capped at 8, no hand_refs
    (v3.1 build plan section 2: every other key is identical; checked by probe_align.py lockstep)."""
    out = {k: v for k, v in obs.items() if k != "hand_refs"}
    out["hand_card"] = obs["hand_card"][:, :8]
    ec = obs["entity_counts"].copy() if isinstance(obs["entity_counts"], np.ndarray) else obs["entity_counts"].clone()
    ec[:, 0] = np.minimum(ec[:, 0], 8) if isinstance(ec, np.ndarray) else ec[:, 0].clamp(max=8)
    out["entity_counts"] = ec
    return out


def obs_for(kind: str, obs: dict) -> dict:
    return a2_obs(obs) if kind == "v3" else obs


def collect(model, kind: str, steps: int, seed: int, n_envs: int = 8, deterministic: bool = False, tables: bool = True):
    """Decisions from `model`'s own play on a hand_cap=32 env (A2 sees the derived hand_cap=8 obs). Returns
    (obs dict of float32 arrays, masks, phase names, hand-phase tables {row: table tuples})."""
    from sb3_contrib.common.maskable.utils import get_action_masks
    th.manual_seed(seed)
    np.random.seed(seed)
    env, _ = probe.make_env("v31", f"AUDIT{seed}x", seed, n_envs, SCRATCH, norm=False)
    base = env.venv
    obs = env.reset()
    store = {k: np.empty((steps * n_envs, *v.shape[1:]), np.float32) for k, v in obs.items()}
    masks = np.empty((steps * n_envs, model.action_space.n), bool)
    names, tabs = [], {}
    for t in range(steps):
        m = get_action_masks(env)
        for i in range(n_envs):
            names.append(base.phase_of(i))
            if tables and names[-1] == "selecting_hand":
                tabs[t * n_envs + i] = base.table_of(i)
        for k, v in obs.items():
            store[k][t * n_envs:(t + 1) * n_envs] = v
        masks[t * n_envs:(t + 1) * n_envs] = m
        act, _ = model.predict(obs_for(kind, obs), action_masks=m, deterministic=deterministic)
        obs, _r, _d, _i = env.step(act)
    env.close()
    return store, masks, names, tabs


def save_states(name: str, store, masks, names, tabs) -> Path:
    DATA.mkdir(exist_ok=True)
    p = SCRATCH / f"{name}.npz"
    np.savez_compressed(p, masks=masks, names=np.array(names), **{f"obs_{k}": v for k, v in store.items()})
    import pickle
    (SCRATCH / f"{name}.tabs.pkl").write_bytes(pickle.dumps(tabs))
    return p


def load_states(name: str):
    import pickle
    z = np.load(SCRATCH / f"{name}.npz")
    store = {k[4:]: z[k] for k in z.files if k.startswith("obs_")}
    tabs = pickle.loads((SCRATCH / f"{name}.tabs.pkl").read_bytes())
    return store, z["masks"], list(z["names"]), tabs


def tens(store: dict, idx=None) -> dict:
    return {k: th.as_tensor(v if idx is None else v[idx]) for k, v in store.items()}


def batches(n: int, size: int = 256):
    for s in range(0, n, size):
        yield np.arange(s, min(n, s + size))
