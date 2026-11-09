"""Native-obs oracle recorder (plan.md 3.1-3.2): one record per observation point (reset and every step) of a run07 or
run10 env, on the Python route (this checkout's scripts on whichever jackdaw wheel the venv holds) or the native route
(scripts/native_env.py, once it exists).

Per record: game k, step t, action, per-key sha256 of the observation (key|dtype|shape|bytes), sha256 of
action_masks() bytes, sha256 of the action table, reward repr, term, trunc, canonical info (arrays by hash).
Python route only: class flags (face-down in play, non-deterministic board, discard menu drawn, Hook/Bell/Tooth,
9+ card hand, table overflow, dead end, not_ported). With --fixtures, also the post-step game snapshot, the raw
observation arrays, the table, both masks, the honest bounds, the discard seed, and the state carried across steps
(ObsCompat, discard memo, numpy table RNG, episode/step counters, RunWrapper fields), for the pieces' Rust tests.

Format 2 (W1, round 2; Sol build r1 findings 2 and 4): the header carries "format": 2; `canon` tags bools apart from
ints (and int/str subclasses by type name); every record carries the full normalized carried state before (`ws_pre`)
and after (`ws`) the reset or step: base counters and episode stats, the table RNG (PCG64 + buffered u32), ObsCompat's
fields, the discard memo, `_scored`, the score counters, RunWrapper's fields, not_ported_count, and for shop03 the
over-cap counters (floats by their bits, `float.hex`). An exception record carries the action, `ws_pre` and the state
after the exception. A footer `{"end": true, "games": N}` closes a complete recording. Format-1 recordings (everything
before round 2) must be re-recorded: the comparator refuses to mix formats.

--seq U (G8, plan 10.3): per sequence c (seeds s1 = SEED0+2c, s2 = SEED0+2c+1): reset(seed=s1) and play; while the
table RNG has not been consumed in an episode (state at the episode end != state at its start: default_rng(s1) for the
seeded reset, the pre-reset state for an unseeded one), unseeded resets and play, at most --search-max episodes; then
U unseeded resets, each played to the end; then reset(seed=s2) (explicit reseed) and one unseeded reset, played. A
`{"seq": c, ...}` record lists the games and where the RNG was consumed (None: not within the cap).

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
ap.add_argument("--seq", type=int, default=0, help="G8 sequence mode: U unseeded resets after the RNG-consuming episode")
ap.add_argument("--search-max", type=int, default=25, help="--seq: episodes searched for RNG consumption")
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
    if type(v) is bool:                 # format 2: True != 1 (Sol build r1 finding 4)
        return {"__bool__": v}
    if type(v) is float:
        return {"__f__": repr(v)}
    if type(v) in (int, str) or v is None:
        return v
    if isinstance(v, (int, float, str)) and not (hasattr(v, "value") and type(v).__module__.startswith("enum")):
        kind = int if isinstance(v, int) else float if isinstance(v, float) else str
        return {"__sub__": [type(v).__name__, canon(kind(v))]}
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


def fb(x):
    """A float by its bits (float.hex), None kept."""
    return None if x is None else float(x).hex()


def pint(v):
    """A Python int as itself; any other type tagged so a type change shows."""
    return v if type(v) is int or v is None else {"__type__": type(v).__name__, "v": repr(v)}


def pstr(v):
    return v if v is None or type(v) is str else {"__type__": type(v).__name__, "v": str(v)}


def rng_list(st) -> list:
    return [str(st["state"]["state"]), str(st["state"]["inc"]), int(st["has_uint32"]), int(st["uinteger"])]


def wstate() -> dict:
    """Carried state in one normalized form on both routes (G8, plan 10.3; Sol build r1 finding 2). Not included:
    ObsCompat.enabled (always True), BalatroEnvironment.episode_length/_free_moves (Python only; step_count is),
    RunWrapper._last_obs (an observation: returned, and compared, as the dead-end observation)."""
    if args.route == "python":
        inner = base._inner
        oc = base.obs_compat
        r = oc._rec
        lh, pv = oc._last_hand, oc._prev
        out = {"game_seed": game_seed(), "episode_count": pint(inner._episode_count), "step_count": pint(inner._step_count),
               "np_rng": rng_list(base._np_rng.bit_generator.state),
               "ep_max_ante": fb(base._episode_max_ante), "ep_blinds": pint(base._episode_blinds_beaten),
               "episode_ante": fb(inner.episode_ante), "episode_won": inner.episode_won,
               "not_ported_count": pint(base.not_ported_count),
               "oc": {"rec": [[fb(x) for x in r.blind_cols], fb(r.blind_chips), fb(r.chips), pint(r.hands_left),
                              pint(r.discards_left), pstr(r.next_on_deck), r.after_boss],
                      "active": oc._active, "post_round": oc._post_round,
                      "last_hand": None if lh is None else [[fb(x) for x in lh[0]], fb(lh[1]), pstr(lh[2])],
                      "prev": None if pv is None else [pstr(pv[0]), pint(pv[1]), pint(pv[2])],
                      "rr": fb(oc._rr), "rr_read": oc._rr_read},
               "memo": pint(hs.memo.value),
               "scored": [[[pint(i) for i in c], [pint(v[0]), pint(v[1])]] for c, v in hs._scored.items()],
               "score_check": [[k_, pint(v)] for k_, v in hs.score_check.items()],
               "rw": [pint(rw._blinds), pint(rw._max_ante), pstr(rw._prev_phase), rw._won, pint(rw._agent_steps),
                      [[k_, pint(v)] for k_, v in getattr(rw, "_action_counts", {}).items()]]}
        if SHOP:
            oc_ = env.over_cap
            out["over_cap"] = [pint(oc_["shop"]), pint(oc_["pack_opening"]), sorted(set(oc_) - {"shop", "pack_opening"})]
        return canon(out)
    n = env.native
    w = json.loads(n.wrapper_state_json())
    b, wr = w["base"], w["wrapper"]
    oc, rs_ = wr["obs_compat"], wr["run"]
    r, lh, pv = oc["rec"], oc["last_hand"], oc["prev"]
    t = n.np_rng_state
    out = {"game_seed": n.game_seed, "episode_count": b["episode_count"], "step_count": b["step_count"],
           "np_rng": [str(t[0]), str(t[1]), int(t[2]), int(t[3])],
           "ep_max_ante": fb(b["ep_max_ante"]), "ep_blinds": b["ep_blinds"], "episode_ante": fb(n.episode_ante),
           "episode_won": b["episode_won"], "not_ported_count": b["not_ported_count"],
           "oc": {"rec": [[fb(x) for x in r["blind_cols"]], fb(r["blind_chips"]), fb(r["chips"]), r["hands_left"],
                          r["discards_left"], r["next_on_deck"], r["after_boss"]],
                  "active": oc["active"], "post_round": oc["post_round"],
                  "last_hand": None if lh is None else [[fb(x) for x in lh["cols"]], fb(lh["blind_chips"]), lh["on_deck"]],
                  "prev": None if pv is None else [pv["phase"], pv["hands"], pv["discards"]],
                  "rr": fb(oc["rr"]), "rr_read": oc["rr_read"]},
           "memo": wr["memo"]["value"],
           # Python's _scored is a dict: a repeated combo keeps its first position and its last value
           "scored": [[list(c), list(v)] for c, v in dict((tuple(c), tuple(v)) for c, v in wr["scored"]).items()],
           "score_check": [[k_, wr["score_check"][k_]] for k_ in ("checks", "matches", "mismatch_random", "mismatch_view",
                                                                   "mismatch_unexplained")],
           "rw": [rs_["blinds"], rs_["max_ante"], rs_["prev_phase"], rs_["won"], rs_["agent_steps"],
                  [[k_, v] for k_, v in rs_["action_counts"]]]}
    if SHOP:
        s_, p_ = n.over_cap
        out["over_cap"] = [s_, p_, []]
    return canon(out)


def wstate_safe() -> dict:
    try:
        return wstate()
    except Exception as e:  # noqa: BLE001 (recorded; a difference between routes then shows)
        return {"__err__": f"{type(e).__name__}: {e}"[:300]}


def record(f, k, t, seed, a, obs, mask, r, term, trunc, info, raw: bool, ws_pre=None):
    keys = sorted(obs)
    rec = {"k": k, "t": t, "seed": seed, "a": a,
           "obs": {key: arr_hash(key, obs[key]) for key in keys},
           "mask": h(np.ascontiguousarray(mask, dtype=bool).tobytes()),
           "r": None if r is None else repr(float(r)), "term": bool(term), "trunc": bool(trunc),
           "info": canon(info), "ws_pre": ws_pre, "ws": wstate_safe()}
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


def rng_now() -> list:
    if args.route == "python":
        return rng_list(base._np_rng.bit_generator.state)
    t = env.native.np_rng_state
    return [str(t[0]), str(t[1]), int(t[2]), int(t[3])]


def play(f, k: int, seed, label) -> bool:
    """One reset (seeded when `seed` is given) and its episode to the end or an exception. Returns whether the table
    RNG was consumed in it (start: default_rng(seed) for a seeded reset, the pre-reset state otherwise)."""
    cap.update(bounds=None, dseed=None, subsample=[], perframe=[])
    pre = wstate_safe()
    start = rng_list(np.random.default_rng(seed).bit_generator.state) if seed is not None else rng_now()
    obs, info = env.reset(seed=seed) if seed is not None else env.reset()
    raw = (k % args.raw_every == 0)
    record(f, k, 0, label, None, obs, env.action_masks(), None, False, False, info, raw, ws_pre=pre)
    f.write(json.dumps({"k": k, "game_seed": game_seed()}) + "\n")
    t, done = 0, False
    while not done:
        mask = env.action_masks()
        cur.update(k=k, t=t)
        a = choose(obs, mask)
        cap.update(bounds=None, dseed=None, subsample=[], perframe=[])
        pre = wstate_safe()
        try:
            obs, r, term, trunc, info = env.step(a)
        except Exception as e:  # noqa: BLE001 (recorded: the native route must raise the same)
            f.write(json.dumps({"k": k, "t": t + 1, "a": a, "exc": [type(e).__name__, str(e)[:500]],
                                "ws_pre": pre, "ws": wstate_safe()}) + "\n")
            break
        t += 1
        done = term or trunc
        record(f, k, t, None, a, obs, env.action_masks(), r, term, trunc, info, raw, ws_pre=pre)
    return rng_now() != start


# ---------------------------------------------------------------- main loop
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
with gzip.open(out, "wt") as f:
    f.write(json.dumps({"header": vars(args), "format": 2, "route": route_label, "provenance": provenance()}) + "\n")
    k = 0
    if args.seq:
        for c in range(args.ngames):
            s1, s2 = check_seed(args.seed0 + 2 * c), check_seed(args.seed0 + 2 * c + 1)
            games, cons = [], []

            def run(seed, label):
                global k
                games.append(k)
                cons.append(play(f, k, seed, label))
                k += 1
            run(s1, s1)
            i = 0
            while not cons[-1] and i < args.search_max:
                i += 1
                run(None, f"search{i}")
            at = i if cons[-1] else None
            for j in range(args.seq):
                run(None, f"unseeded{j + 1}")
            run(s2, s2)
            run(None, "after_reseed")
            f.write(json.dumps({"seq": c, "seeds": [s1, s2], "games": games, "consumed_at": at, "consumed": cons}) + "\n")
    else:
        for c in range(args.ngames):
            seed = check_seed(args.seed0 + c)
            for j in range(args.chain):
                play(f, k, seed if j == 0 else None, seed if j == 0 else f"chain{j}")
                k += 1
    f.write(json.dumps({"end": True, "games": k}) + "\n")
print(json.dumps({"out": str(out), "games": k, "route": route_label}))
