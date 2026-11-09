"""A5 step 3 cross-check: the profile's shares without cProfile (whose per-call overhead inflates the many tiny calls).
Measurement only; changes no behaviour (the wrapped functions are called unchanged; the trajectory hash must equal
bench_driver.py's for the same driver).

The bench_driver.py loop (checkpoint, predict deterministic, torch 1 thread, reset seeds 780001.., asserted), with
perf_counter wrappers around: env.step, predict, and inside the step jackdaw's Game._view (JSON view decode),
Game.deck, Game.to_dict, Game.replace_state, rust_score.Scorer.__init__, honest_view.compute_honest_features,
honest_view.score_bounds and discard_menu.compute_discard_menu. Rows overlap (a wrapper's time includes the wrapped
calls below it); each is reported as total seconds, share of env.step time, and calls per env step. Also counts the
Python -> Rust crossings: every call of a jackdaw._core.Game method, per method, per env step.
Usage: timer_step.py PORT ENV CKPT STEPS [OUT.json]"""
from __future__ import annotations

import collections
import functools
import hashlib
import json
import sys
import time
from pathlib import Path

port, kind, ckpt, steps = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
out = sys.argv[5] if len(sys.argv) > 5 else None
sys.path.insert(0, str(port / "scripts"))
import torch  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

import discard_menu  # noqa: E402
import honest_view  # noqa: E402
import jackdaw.core.game as jg  # noqa: E402
import rust_score as rs  # noqa: E402
from evaluate import make_env  # noqa: E402

torch.set_num_threads(1)
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
T = collections.defaultdict(float)
N = collections.Counter()


rs.set_rng_mode("copy")
env = make_env(seed_prefix="SAPI", **FLAGS[kind])
model = MaskablePPO.load(ckpt, device="cpu")


def timed(label, fn):
    @functools.wraps(fn)
    def w(*a, **k):
        t = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            T[label] += time.perf_counter() - t
            N[label] += 1
    return w


jg.Game._view = timed("Game._view (JSON view decode)", jg.Game._view)
jg.Game.deck = property(timed("Game.deck", jg.Game.deck.fget))
jg.Game.to_dict = timed("Game.to_dict", jg.Game.to_dict)
jg.Game.replace_state = timed("Game.replace_state", jg.Game.replace_state)
rs.Scorer.__init__ = timed("Scorer.__init__", rs.Scorer.__init__)
honest_view.compute_honest_features = timed("compute_honest_features", honest_view.compute_honest_features)
honest_view.score_bounds = timed("score_bounds", honest_view.score_bounds)
discard_menu.compute_discard_menu = timed("compute_discard_menu", discard_menu.compute_discard_menu)
# modules that imported these names directly keep the old binding: rebind them where they are imported
for modname in list(sys.modules):
    m = sys.modules[modname]
    if m is not None and Path(getattr(m, "__file__", "") or "").parent == port / "scripts":
        for name, new in (("compute_honest_features", honest_view.compute_honest_features),
                          ("score_bounds", honest_view.score_bounds),
                          ("compute_discard_menu", discard_menu.compute_discard_menu)):
            if hasattr(m, name) and m is not honest_view and m is not discard_menu:
                setattr(m, name, new)


h = hashlib.sha256()
n, seed = 0, 780001
t_step = t_pred = 0.0
while n < steps:
    assert 780001 <= seed <= 789999
    obs, _ = env.reset(seed=seed)
    seed += 1
    done = False
    while not done:
        mask = env.action_masks()
        a = time.perf_counter()
        act, _ = model.predict(obs, action_masks=mask, deterministic=True)
        t_pred += time.perf_counter() - a
        act = int(act)
        h.update(act.to_bytes(2, "little"))
        b = time.perf_counter()
        obs, _, term, trunc, _ = env.step(act)
        t_step += time.perf_counter() - b
        n += 1
        done = term or trunc
row = {"env": kind, "engine": rs.__name__, "route_setting": rs.score_route() if hasattr(rs, "score_route") else "head",
       "steps": n, "traj": h.hexdigest()[:16], "env_step_s": round(t_step, 2), "predict_s": round(t_pred, 2),
       "steps_per_s_with_policy": round(n / (t_step + t_pred), 1),
       "rows": {k: {"s": round(v, 2), "share_of_env_step": round(v / t_step, 3), "calls_per_step": round(N[k] / n, 2)}
                for k, v in sorted(T.items(), key=lambda kv: -kv[1])}}
print(json.dumps(row))
if out:
    Path(out).write_text(json.dumps(row, indent=1))
