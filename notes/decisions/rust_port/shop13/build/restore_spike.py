"""shop13 restore spike (Mac only): is snapshot -> restore -> continue an exact round trip on the native route?

For each deal: env X plays the model greedily from a fresh reset; at the first step whose phase equals the reset phase
(blind select) with ante >= MIN_ANTE it saves the game snapshot, wrapper_state_json and np_rng_state, then plays on
for up to N steps, logging action, state_hash and an obs digest per step. Env Y (a fresh env, same config) resets on
the same deal, injects the snapshot with the existing API (inject_snapshot; np rng set), and replays X's actions.
Reports per deal: phase names, the first step where hash or obs digest differ, and which wrapper_state_json fields
differ between X at the boundary and Y after the injection (what a restore must also carry).

    PY restore_spike.py <model.zip> <out.json> [deal ...]      (cwd = repo root; scripts/ on sys.path)
"""
import hashlib, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd() / "scripts"))
from native_env import make_native_env  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

MIN_ANTE, N = 4, 400
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, max_steps=600, shop_actions=True, obs_version="v2")


def digest(obs):
    h = hashlib.sha256()
    for k in sorted(obs):
        h.update(k.encode()); h.update(np.ascontiguousarray(obs[k]).tobytes())
    return h.hexdigest()[:16]


def flat_diff(a, b, pre=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            out += flat_diff(a.get(k), b.get(k), f"{pre}.{k}" if pre else k)
    elif a != b:
        out.append(pre)
    return out


def act(model, env, obs):
    a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
    return int(a)


def one(model, deal):
    x = make_native_env(seed_prefix="SPIKE", **FLAGS)
    obs, _ = x.reset(seed=deal)
    p0 = x.native.phase
    saved = None
    for t in range(600):
        if x.native.phase == p0 and x.native.episode_ante >= MIN_ANTE:
            saved = dict(t=t, snap=x.native.snapshot(), ws=json.loads(x.native.wrapper_state_json()),
                         rng=x.native.np_rng_state, ante=x.native.episode_ante, obs=digest(obs))
            break
        obs, r, term, trunc, _ = x.step(act(model, x, obs))
        if term or trunc:
            return dict(deal=deal, reached=False, reset_phase=p0, steps=t + 1)
    if saved is None:
        return dict(deal=deal, reached=False, reset_phase=p0)
    trace = []
    for _ in range(N):
        a = act(model, x, obs)
        obs, r, term, trunc, _ = x.step(a)
        trace.append((a, x.native.state_hash(), digest(obs), float(r), bool(term), bool(trunc)))
        if term or trunc:
            break
    y = make_native_env(seed_prefix="SPIKE", **FLAGS)
    y.reset(seed=deal)
    res = dict(deal=deal, reached=True, reset_phase=p0, boundary_step=saved["t"], ante=saved["ante"], replay_len=len(trace))
    try:
        yobs = y.inject_snapshot(saved["snap"])
    except Exception as e:                                   # phase mismatch or bad snapshot
        return {**res, "inject_error": str(e)}
    y.native.np_rng_state = saved["rng"]
    res["obs_match_at_boundary"] = digest(yobs) == saved["obs"]
    res["ws_fields_differ"] = flat_diff(saved["ws"], json.loads(y.native.wrapper_state_json()))
    res["first_divergence"] = None
    res["hash_mismatches"] = 0
    for i, (a, h, d, r, term, trunc) in enumerate(trace):
        try:
            yobs, yr, yterm, ytrunc, _ = y.step(a)
        except Exception as e:
            res["first_divergence"] = dict(step=i, kind="error", err=str(e)); break
        got = (y.native.state_hash(), digest(yobs), float(yr), bool(yterm), bool(ytrunc))
        res["hash_mismatches"] += int(got[0] != h)
        if got != (h, d, r, term, trunc) and res["first_divergence"] is None:
            res["first_divergence"] = dict(step=i, hash=got[0] == h, obs=got[1] == d, reward=(r, got[2]),
                                           term=(term, got[3]), trunc=(trunc, got[4]))
    return res


if __name__ == "__main__":
    model = MaskablePPO.load(sys.argv[1], device="cpu")
    deals = [int(s) for s in sys.argv[3:]] or [990001, 990002, 990003, 990004, 990005, 990006]
    out = [one(model, d) for d in deals]
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
    for r in out:
        print(json.dumps(r))
