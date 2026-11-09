"""Native-obs oracle recorder (plan.md 3.1-3.2): one record per observation point (reset and every step) of a run07 or
run10 env, on the Python route (this checkout's scripts on whichever jackdaw wheel the venv holds) or the native route
(scripts/native_env.py, once it exists).

Per record: game k, step t, action, per-key sha256 of the observation (key|dtype|shape|bytes), sha256 of
action_masks() bytes, sha256 of the action table, reward repr, term, trunc, canonical info (arrays by hash).
Python route only: class flags (face-down in play, non-deterministic board, discard menu drawn, Hook/Bell/Tooth,
9+ card hand, table overflow, dead end, not_ported). With --fixtures, also the post-step game snapshot, the raw
observation arrays, the table, both masks, the honest bounds, the discard seed, and the state carried across steps
(ObsCompat, discard memo, numpy table RNG, episode/step counters, RunWrapper fields), for the pieces' Rust tests.

Drivers: ckpt:<path> (MaskablePPO deterministic), sampled:<path> (deterministic=False, torch.manual_seed(SEED0)),
random (uniform over the mask, numpy default_rng(SEED0)). --chain K: reset(seed) then K-1 unseeded resets per chain
(training's pattern: game seeds f"{prefix}_{n}", the table RNG continuing).

Usage: record_steps.py ROUTE ENV DRIVER SEED0 NGAMES OUT.jsonl.gz [--fixtures] [--prefix P] [--chain K] [--port DIR]
  ROUTE python|native; ENV run07|run10|shop03 (shop03 = run10 + shop_actions, piece S: the Python route needs --port at
  a checkout whose scripts/ has rust_shop_view.py, e.g. the jackdaw-rust-upgrade 9a990be export). Seeds asserted in 785001-789999 (never panel, pilot, 780001-784999, 790001+),
  or --reuse LO-HI for recorded inputs (e.g. C's 761001-761300)."""
from __future__ import annotations

import argparse
import base64
import dataclasses
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("route", choices=["python", "native"])
ap.add_argument("env", choices=["run07", "run10", "shop03"])
ap.add_argument("driver")
ap.add_argument("seed0", type=int)
ap.add_argument("ngames", type=int)
ap.add_argument("out")
ap.add_argument("--fixtures", action="store_true")
ap.add_argument("--prefix", default="NOBS")
ap.add_argument("--chain", type=int, default=1)
ap.add_argument("--port", default=str(Path(__file__).resolve().parents[5]))
ap.add_argument("--reuse", default=None)
ap.add_argument("--raw-every", type=int, default=20)
ap.add_argument("--factory", choices=["eval", "train"], default="eval", help="train: train_ppo_baseline.make_env, reward_shaping=True, prefix f'{prefix}{index}'")
ap.add_argument("--index", type=int, default=0)
ap.add_argument("--max-steps", type=int, default=600, help="the base env's step cap (G9: a short cap exercises truncation)")
ap.add_argument("--dead-prob", type=float, default=0.0, help="random driver: chance of an out-of-table action (G9 dead end)")
ap.add_argument("--tape", default=None, help="replay the actions of an earlier recording instead of a driver")
args = ap.parse_args()

sys.path.insert(0, str(Path(args.port) / "scripts"))
FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640),
         "shop03": dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)}
SHOP = FLAGS[args.env].get("shop_actions", False)
SHOP_PHASES = ("shop", "pack_opening")


def check_seed(s: int) -> int:
    if args.reuse:
        lo, hi = (int(x) for x in args.reuse.split("-"))
        assert lo <= s <= hi, s
    else:
        assert 785001 <= s <= 789999, s
    assert not (100000 <= s <= 100299 or 200000 <= s <= 200029 or 780001 <= s <= 784999 or 790001 <= s <= 799999), s
    return s


def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def arr_hash(key: str, a: np.ndarray) -> str:
    a = np.ascontiguousarray(a)
    return h(f"{key}|{a.dtype.str}|{a.shape}|".encode() + a.tobytes())


def canon(v):
    """JSON-able canonical form that keeps Python types: arrays by dtype/shape/hash, numpy scalars with their dtype,
    floats by repr, tuples apart from lists, dict subclasses (Counter) by type name."""
    if isinstance(v, np.ndarray):
        return {"__nd__": [v.dtype.str, list(v.shape), arr_hash("", v)]}
    if isinstance(v, np.generic):
        return {"__np__": [v.dtype.str, repr(v.item())]}
    if isinstance(v, float):
        return {"__f__": repr(v)}
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    if isinstance(v, dict):
        d = {str(k): canon(v[k]) for k in sorted(v, key=str)}
        return d if type(v) is dict else {"__type__": type(v).__name__, "items": d}
    if isinstance(v, tuple):
        return {"__tuple__": [canon(x) for x in v]}
    if isinstance(v, list):
        return [canon(x) for x in v]
    if dataclasses.is_dataclass(v):
        return {"__dc__": type(v).__name__, **{f.name: canon(getattr(v, f.name)) for f in dataclasses.fields(v)}}
    if hasattr(v, "value") and type(v).__module__.startswith("enum"):
        return canon(v.value)
    return {"__repr__": repr(v)}


def fa_tuple(fa) -> list:
    ct = getattr(fa, "card_target", None)
    return [int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
            None if ct is None else [int(i) for i in ct]]


# ---------------------------------------------------------------- env
cap = {"bounds": None, "dseed": None, "subsample": []}
if args.route == "python":
    from balatro_wrappers import run_wrapper_of  # noqa: E402
    from evaluate import make_env  # noqa: E402
    import compat_env  # noqa: E402
    import discard_menu  # noqa: E402
    import honest_view  # noqa: E402
    import rust_score as rs  # noqa: E402

    _sb = honest_view.score_bounds

    def _score_bounds(cache, phase):
        b = _sb(cache, phase)
        cap["bounds"] = b
        return b
    honest_view.score_bounds = _score_bounds
    _ss = discard_menu._state_seed

    def _state_seed(*a, **k):
        s = _ss(*a, **k)
        cap["dseed"] = s
        return s
    discard_menu._state_seed = _state_seed
    _sub = compat_env._subsample

    def _subsample(items, budget, rng):
        if len(items) > budget:
            cap["subsample"].append([len(items), budget])
        return _sub(items, budget, rng)
    compat_env._subsample = _subsample
    if SHOP:                      # piece S: count rows where PER_FRAME_FIELDS changed an encoded joker (observational)
        import rust_shop_view
        _ab = rust_shop_view._ability

        def _ability(card):
            if card.center_key in rust_shop_view.PER_FRAME_FIELDS:
                cap.setdefault("perframe", []).append(card.center_key)
            return _ab(card)
        rust_shop_view._ability = _ability
    rs.set_rng_mode("copy")
    if args.factory == "train":
        import train_ppo_baseline as tpb
        env = tpb.make_env(args.index, True, args.max_steps, wrapped=True, seed_prefix=args.prefix, **FLAGS[args.env])()
    else:
        env = make_env(seed_prefix=args.prefix, max_steps=args.max_steps, **FLAGS[args.env])
    rw = run_wrapper_of(env)
    base = rw.env
    hs = env.env if SHOP else env    # the HandSummaryWrapper (gymnasium 1.x wrappers do not forward attributes)
    # the 9a990be reference's rust_score has the dict route only (no api_available)
    route_label = f"python:{'api' if getattr(rs, 'api_available', lambda: False)() and rs._route != 'dict' else 'dict'}"
else:
    from native_env import make_native_env  # noqa: E402
    env = make_native_env(seed_prefix=args.prefix + (str(args.index) if args.factory == "train" else ""), max_steps=args.max_steps, **FLAGS[args.env])
    rw = base = hs = None
    route_label = "native"

# ---------------------------------------------------------------- driver
model = None
if args.driver.startswith(("ckpt:", "sampled:")):
    import torch
    from sb3_contrib import MaskablePPO
    torch.set_num_threads(1)
    torch.manual_seed(args.seed0)
    model = MaskablePPO.load(args.driver.split(":", 1)[1], device="cpu")
    deterministic = args.driver.startswith("ckpt:")
elif args.driver == "tape":
    assert args.tape, "--tape FILE"
    _tape: dict = {}
    for _l in gzip.open(args.tape, "rt"):
        _r = json.loads(_l)
        if "obs" in _r and _r.get("a") is not None:
            _tape.setdefault(_r["k"], []).append(_r["a"])
else:
    assert args.driver == "random"
    drv_rng = np.random.default_rng(args.seed0)


def choose(obs, mask) -> int:
    if args.driver == "tape":
        return _tape[cur["k"]][cur["t"]]
    if model is not None:
        a, _ = model.predict(obs, action_masks=mask, deterministic=deterministic)
        return int(a)
    if args.dead_prob and drv_rng.random() < args.dead_prob:
        return int(np.flatnonzero(mask).max() + 1 + drv_rng.integers(0, 3)) % len(mask)
    return int(drv_rng.choice(np.flatnonzero(mask)))


# ---------------------------------------------------------------- per-record extras (python route)
def flags_and_fixture(want_fixture: bool) -> tuple[dict, dict]:
    g = rw.cache.game
    st = rw.cache.state
    phase = rw.cache.phase
    fl = {}
    if phase == "selecting_hand":
        hand = g._view("hand") or []
        fl["n_hand"] = len(hand)
        fl["facedown"] = any(c.get("facing") == "back" for c in hand)
        fl["all_facedown"] = bool(hand) and all(c.get("facing") == "back" for c in hand)
        fl["hand_enh"] = sorted({str(c.get("center")) for c in hand if c.get("center") in ("m_lucky", "m_glass")})
        try:
            fl["jokers"] = sorted(str(j.get("center")) for j in (g._view("jokers") or []))
        except Exception as e:  # noqa: BLE001
            fl["jokers_err"] = repr(e)
        bl = g._view("blind")
        if bl:
            fl["blind"] = bl.get("key")
        try:
            fl["det"] = bool(rs.Scorer(g.clone(), view="honest").deterministic)
        except Exception as e:  # noqa: BLE001 (recorded, not hidden)
            fl["det_err"] = repr(e)
    if cap["dseed"] is not None:
        fl["discard_drawn"] = True
    if cap["subsample"]:
        fl["subsample"] = cap["subsample"]
    if SHOP and phase in SHOP_PHASES:
        fl["shop"] = phase
        fl["shop_table"] = len(base._action_table)
        if cap.get("perframe"):
            fl["perframe"] = sorted(cap["perframe"])
    fx = {}
    if want_fixture:
        try:
            fx["snap"] = g._g.snapshot()
        except Exception as e:  # noqa: BLE001
            fx["snap_err"] = repr(e)
        fx["table"] = [fa_tuple(fa) for fa in base._action_table]
        fx["base_mask"] = base.action_masks().astype(np.uint8).tobytes().hex()
        lm = base.last_mask
        fx["forced_card"] = None if lm is None else lm.forced_card
        b = cap["bounds"]
        fx["bounds"] = None if b is None else [b[0], [[list(c), lo, hi, t] for c, lo, hi, t in b[1]]]
        fx["dseed"] = cap["dseed"]
        oc = base.obs_compat
        fx["obs_compat"] = canon({k: getattr(oc, k) for k in vars(oc)})
        fx["memo"] = hs.memo.value
        fx["np_rng"] = canon(base._np_rng.bit_generator.state)
        inner = base._inner
        fx["counters"] = {"episode_count": inner._episode_count, "step_count": inner._step_count,
                          "ep_max_ante": base._episode_max_ante, "ep_blinds": base._episode_blinds_beaten,
                          "rw_blinds": rw._blinds, "rw_max_ante": rw._max_ante, "rw_prev_phase": rw._prev_phase,
                          "rw_won": rw._won, "rw_agent_steps": rw._agent_steps,
                          "rw_action_counts": dict(rw._action_counts), "not_ported_count": base.not_ported_count,
                          "score_check": dict(hs.score_check),
                          "scored": [[list(k), list(v)] for k, v in hs._scored.items()]}
        fx["state"] = canon(st)
    return fl, fx


def wstate() -> dict:
    """Carried state in one normalized form on both routes (G8)."""
    if args.route == "python":
        st = base._np_rng.bit_generator.state
        inner = base._inner
        return {"game_seed": game_seed(), "episode_count": int(inner._episode_count), "step_count": int(inner._step_count),
                "np_rng": [str(st["state"]["state"]), str(st["state"]["inc"]), int(st["has_uint32"]), int(st["uinteger"])],
                "memo": hs.memo.value, "rw": [rw._blinds, rw._max_ante, rw._prev_phase, bool(rw._won), rw._agent_steps,
                                               sorted(dict(rw._action_counts).items())],
                "score_check": dict(hs.score_check)}
    n = env.native
    w = json.loads(n.wrapper_state_json())
    rs_ = w["wrapper"]["run"]
    t = n.np_rng_state
    return {"game_seed": n.game_seed, "episode_count": int(n.episode_count), "step_count": int(n.step_count),
            "np_rng": [str(t[0]), str(t[1]), int(t[2]), int(t[3])], "memo": w["wrapper"]["memo"].get("value"),
            "rw": [rs_.get("blinds"), rs_.get("max_ante"), rs_.get("prev_phase"), bool(rs_.get("won")), rs_.get("agent_steps"),
                   sorted((k, v) for k, v in rs_.get("action_counts", []))],
            "score_check": w["wrapper"]["score_check"]}


def record(f, k, t, seed, a, obs, mask, r, term, trunc, info, raw: bool):
    keys = sorted(obs)
    rec = {"k": k, "t": t, "seed": seed, "a": a,
           "obs": {key: arr_hash(key, obs[key]) for key in keys},
           "mask": h(np.ascontiguousarray(mask, dtype=bool).tobytes()),
           "r": None if r is None else repr(float(r)), "term": bool(term), "trunc": bool(trunc),
           "info": canon(info), "ws": canon(wstate())}
    if args.route == "python":
        rec["table_h"] = h(json.dumps([fa_tuple(fa) for fa in base._action_table]).encode())
        rec["flags"], fx = flags_and_fixture(args.fixtures)
        if fx:
            rec["fx"] = fx
    else:
        rec["table_h"] = h(json.dumps(env.table_tuples()).encode())
    if raw or args.fixtures:
        rec["raw"] = {key: [obs[key].dtype.str, list(obs[key].shape), base64.b64encode(np.ascontiguousarray(obs[key]).tobytes()).decode()]
                      for key in keys}
        rec["raw_mask"] = np.packbits(np.asarray(mask, dtype=bool)).tobytes().hex()
    f.write(json.dumps(rec, separators=(",", ":")) + "\n")


# ---------------------------------------------------------------- provenance
def provenance() -> dict:
    import importlib.metadata as md
    import platform
    pv = {"platform": platform.platform(), "python": platform.python_version()}
    for pkg in ("numpy", "gymnasium", "torch", "stable_baselines3", "sb3_contrib", "jackdaw", "balatro_native"):
        try:
            pv[pkg] = md.version(pkg)
        except Exception:  # noqa: BLE001
            pv[pkg] = None
    for mod in ("jackdaw._core", "balatro_native._native"):
        try:
            import importlib
            m = importlib.import_module(mod)
            pv[mod + ".sha256"] = h(Path(m.__file__).read_bytes())
        except Exception:  # noqa: BLE001
            pass
    cf = Path(args.port) / "COMMIT"
    pv["port_commit"] = cf.read_text().strip() if cf.exists() else None
    return pv


def game_seed() -> str | None:
    try:
        return rw.cache.game.seed if rw is not None else env.native.game_seed
    except Exception as e:  # noqa: BLE001
        return f"<err {e!r}>"


cur = {"k": 0, "t": 0}
# ---------------------------------------------------------------- main loop
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out, "wt") as f:
    f.write(json.dumps({"header": vars(args), "route": route_label, "provenance": provenance()}) + "\n")
    k = 0
    for c in range(args.ngames):
        seed = check_seed(args.seed0 + c)
        for j in range(args.chain):
            cap.update(bounds=None, dseed=None, subsample=[], perframe=[])
            obs, info = env.reset(seed=seed) if j == 0 else env.reset()
            raw = (k % args.raw_every == 0)
            record(f, k, 0, seed if j == 0 else f"chain{j}", None, obs, env.action_masks(), None, False, False, info, raw)
            f.write(json.dumps({"k": k, "game_seed": game_seed()}) + "\n")
            t, done = 0, False
            while not done:
                mask = env.action_masks()
                cur.update(k=k, t=t)
                a = choose(obs, mask)
                cap.update(bounds=None, dseed=None, subsample=[], perframe=[])
                try:
                    obs, r, term, trunc, info = env.step(a)
                except Exception as e:  # noqa: BLE001 (recorded: the native route must raise the same)
                    f.write(json.dumps({"k": k, "t": t + 1, "a": a, "exc": [type(e).__name__, str(e)[:500]]}) + "\n")
                    break
                t += 1
                done = term or trunc
                record(f, k, t, None, a, obs, env.action_masks(), r, term, trunc, info, raw)
            k += 1
print(json.dumps({"out": str(out), "games": k, "route": route_label}))
