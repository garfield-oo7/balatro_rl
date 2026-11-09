"""Where do 42404f6 and Rust split under a checkpoint driver? (A5 speed run, 9 Nov: run07_s1 gave different trajectory
hashes on 42404f6 and on every Rust arm.) Diagnosis only; changes nothing.

Plays GAMES games from reset seed 780001 (asserted in this thread's block) with the driver of bench_driver.py
(MaskablePPO.load(device="cpu"), predict(deterministic=True), torch 1 thread) and writes, per game, per step: the action,
the sha256 of every observation key's bytes, the reward, terminated/truncated, and the info keys that differ from {}.
Usage: traj_split.py PORT ENV CKPT GAMES OUT.jsonl     (then compare two outputs with --cmp A.jsonl B.jsonl)"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

if sys.argv[1] == "--cmp":
    A = [json.loads(x) for x in open(sys.argv[2])]
    B = [json.loads(x) for x in open(sys.argv[3])]
    for ga, gb in zip(A, B):
        for i, (sa, sb) in enumerate(zip(ga["steps"], gb["steps"])):
            if sa != sb:
                keys = sorted(k for k in sa["obs"] if sa["obs"][k] != sb["obs"].get(k))
                print(json.dumps({"seed": ga["seed"], "step": i, "of": [len(ga["steps"]), len(gb["steps"])],
                                  "obs_keys_differ": keys, "a": {k: v for k, v in sa.items() if k != "obs"},
                                  "b": {k: v for k, v in sb.items() if k != "obs"}}))
                break
        else:
            if len(ga["steps"]) != len(gb["steps"]):
                print(json.dumps({"seed": ga["seed"], "length": [len(ga["steps"]), len(gb["steps"])]}))
    sys.exit(0)

import numpy as np  # noqa: E402

port, kind, ckpt, games, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, str(port / "scripts"))
import torch  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

from evaluate import make_env  # noqa: E402

torch.set_num_threads(1)
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
try:
    import rust_score as rs
    rs.set_rng_mode("copy")
except ImportError:
    pass
env = make_env(seed_prefix="SAPI", **FLAGS[kind])
model = MaskablePPO.load(ckpt, device="cpu")


def ohash(obs):
    return {k: hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest()[:12] for k, v in sorted(obs.items())}


with open(out, "w") as f:
    for seed in range(780001, 780001 + games):
        assert 780001 <= seed <= 789999
        obs, _ = env.reset(seed=seed)
        steps, done = [], False
        while not done:
            mask = env.action_masks()
            act, _ = model.predict(obs, action_masks=mask, deterministic=True)
            act = int(act)
            o = ohash(obs)
            obs, r, term, trunc, info = env.step(act)
            steps.append({"obs": o, "mask": hashlib.sha256(np.packbits(mask).tobytes()).hexdigest()[:12], "act": act,
                          "r": round(float(r), 9), "term": bool(term), "trunc": bool(trunc),
                          "info": {k: str(v)[:80] for k, v in info.items() if not isinstance(v, (dict, list))}})
            done = term or trunc
        f.write(json.dumps({"seed": seed, "steps": steps}) + "\n")
