"""Piece O (native observation): the Python facts the Rust port hard-codes, and a reference recorder for the
branches the fx1 fixtures do not reach.

1. `pytest tests/test_native_O_ref.py`: pins the constants `native/crates/balatro_native/src/obscompat.rs` copies
   from `scripts/` (reward table, SCORE_KEYS, HAND_BASE and its order, BLIND_COLS, the slot maps, the [21] action
   types, `run/action_counts` being a plain dict). A change on the Python side fails here first.
2. `python tests/test_native_O_ref.py OUT.jsonl.gz [SEED0 NGAMES MAX_STEPS]`: plays the run07 Python stack
   (`evaluate.make_env(honest_menu=True)`) with a uniform random driver and writes records in the format of
   `notes/decisions/rust_port/native_obs/build/record_steps.py --fixtures` (only the fields piece O's replay reads),
   so `tests/O_fixtures.rs` replays it with `NOBS_FX_DIR`. On top of natural play it adds, on the live Python stack:
   * dead-end probes: `env.step(A + 7)` every 7th step (side-effect free in Python: RunWrapper returns before any
     change, HandSummaryWrapper's pending check is None and the memo is untouched; the episode then continues);
   * the D6 Tag's `temp_reroll_cost = 0` written at every blind select of odd games (and `free_rerolls = 1` in every
     third such game), so the [21] rule writes in hand play and at a game over reached from it;
   * face-down and debuffed hand cards (`replace_state` in hand play of even games, then a dead-end probe, which
     re-augments the unchanged `_last_obs` on the edited state): [232] with face-up debuffed cards, and all cards
     face down; the episode continues from the edited state.
   After each edit the stack's per-step caches are cleared (`_hand_memo`, `StateCache`), as a step would.
   Game seeds 785901+ (the project's native-obs range)."""
from __future__ import annotations

import base64
import dataclasses
import gzip
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


# ---------------------------------------------------------------- 1. the pinned constants (pytest)

def test_reward_constants_and_score_keys():
    import inspect

    from balatro_wrappers import REWARD_TABLES, RunWrapper
    from hand_features import HandSummaryWrapper
    p = inspect.signature(RunWrapper.__init__).parameters
    # v3 S3 moved the r_* defaults into one table per mode; the legacy (default) table holds the same values
    got = {k: p[k].default for k in ("mask_idle", "max_agent_steps", "reward_mode")}
    assert got == {"mask_idle": True, "max_agent_steps": None, "reward_mode": "legacy"}
    assert REWARD_TABLES["legacy"]._asdict() == {"step": -0.02, "blind": 1.0, "ante": 1.0, "win": 10.0, "loss": -1.0,
                                                 "truncation": 0.0, "ladder": False}
    assert HandSummaryWrapper.SCORE_KEYS == ("checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained")


def test_obs_compat_constants():
    import obs_compat as oc
    assert oc.BLIND_COLS == (18, 122, 123, 124, 125, 126, 127, 128, 129)
    assert oc.REROLL_COL == 21 and oc.HAND_TYPE_COL == 211
    assert (oc.REDEEM_VOUCHER, oc.SELECT_BLIND, oc.SELL_JOKER, oc.USE_CONSUMABLE) == (12, 2, 9, 11)
    assert oc._BOD_INDEX == {None: 0, "Small": 1, "Big": 2, "Boss": 3}
    assert oc._NEXT_BLIND == {"Small": "Big", "Big": "Boss", "Boss": "Small"}
    assert oc.OUT_OF_ROUND == {"round_eval", "shop", "pack_opening", "blind_select"}
    assert oc.POST_ROUND == {"round_eval", "shop", "pack_opening"}
    assert list(oc.HAND_BASE.items()) == [
        ("Flush Five", (160, 16, 50, 3)), ("Flush House", (140, 14, 40, 4)), ("Five of a Kind", (120, 12, 35, 3)),
        ("Straight Flush", (100, 8, 40, 4)), ("Four of a Kind", (60, 7, 30, 3)), ("Full House", (40, 4, 25, 2)),
        ("Flush", (35, 4, 15, 2)), ("Straight", (30, 4, 30, 3)), ("Three of a Kind", (30, 3, 20, 2)),
        ("Two Pair", (20, 2, 20, 1)), ("Pair", (10, 2, 15, 1)), ("High Card", (5, 1, 10, 1))]


def test_action_counts_info_is_a_plain_dict():
    """`run/action_counts` is `dict(Counter)` (balatro_wrappers.py:249): a plain dict in first-seen order."""
    from balatro_wrappers import RunWrapper
    from collections import Counter

    class _Stub:
        _blinds, _max_ante, _agent_steps = 0, 1, 2
        _action_counts = Counter(["SelectBlind", "PlayHand", "SelectBlind"])
    info = RunWrapper._episode_end_info(_Stub(), {}, False)
    assert type(info["run/action_counts"]) is dict
    assert list(info["run/action_counts"].items()) == [("SelectBlind", 2), ("PlayHand", 1)]
    assert list(info) == ["run/blinds_beaten", "run/ante", "run/won", "run/agent_steps", "run/action_counts"]


def test_hook_is_the_only_blind_named_the_hook():
    from rust_view import _blinds
    assert [k for k, v in _blinds().items() if v["name"] == "The Hook"] == ["bl_hook"]


# ---------------------------------------------------------------- 2. the reference recorder (CLI)

def canon(v):
    """record_steps.canon (tuples kept apart from lists, Counter by type name, floats by repr)."""
    if isinstance(v, np.ndarray):
        a = np.ascontiguousarray(v)
        import hashlib
        return {"__nd__": [a.dtype.str, list(a.shape),
                           hashlib.sha256(f"|{a.dtype.str}|{a.shape}|".encode() + a.tobytes()).hexdigest()]}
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
    return {"__repr__": repr(v)}


def fa_tuple(fa) -> list:
    ct = getattr(fa, "card_target", None)
    return [int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
            None if ct is None else [int(i) for i in ct]]


def main(out: str, seed0: int = 785901, ngames: int = 20, max_steps_short: int = 40) -> None:
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    import rust_score as rs
    rs.set_rng_mode("copy")
    assert 785001 <= seed0 and seed0 + ngames - 1 <= 789999

    def build(max_steps):
        env = make_env(seed_prefix="NOBSO", honest_menu=True, max_steps=max_steps)
        rw = run_wrapper_of(env)
        return env, rw, rw.env

    A = 500
    counts = {"records": 0, "dead_end_probes": 0, "d6": 0, "facedown_edits": 0, "exceptions": 0}
    with gzip.open(out, "wt") as f:
        f.write(json.dumps({"header": {"env": "run07", "prefix": "NOBSO", "max_steps": "per game: fx.counters.max_steps",
                                       "seed0": seed0, "ngames": ngames, "generator": "tests/test_native_O_ref.py"},
                            "route": f"python:{'api' if rs.api_available() and rs._route != 'dict' else 'dict'}"}) + "\n")

        def record(k, t, seed, a, obs, r, term, trunc, info, env, rw, base):
            g = rw.cache.game
            oc = base.obs_compat
            inner = base._inner
            fx = {"snap": g._g.snapshot(), "table": [fa_tuple(fa) for fa in base._action_table],
                  "obs_compat": canon({k2: getattr(oc, k2) for k2 in vars(oc)}),
                  "counters": {"episode_count": inner._episode_count, "step_count": inner._step_count,
                               "ep_max_ante": base._episode_max_ante, "ep_blinds": base._episode_blinds_beaten,
                               "rw_blinds": rw._blinds, "rw_max_ante": rw._max_ante, "rw_prev_phase": rw._prev_phase,
                               "rw_won": rw._won, "rw_agent_steps": rw._agent_steps,
                               "rw_action_counts": dict(rw._action_counts), "not_ported_count": base.not_ported_count,
                               "score_check": dict(env.score_check),
                               "scored": [[list(kk), list(v)] for kk, v in env._scored.items()],
                               "max_steps": inner._max_steps if hasattr(inner, "_max_steps") else None}}
            gl = np.ascontiguousarray(obs["global"])
            rec = {"k": k, "t": t, "seed": seed, "a": a, "obs": {}, "r": None if r is None else repr(float(r)),
                   "term": bool(term), "trunc": bool(trunc), "info": canon(info), "fx": fx,
                   "raw": {"global": [gl.dtype.str, list(gl.shape), base64.b64encode(gl.tobytes()).decode()]}}
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            counts["records"] += 1

        def clear_caches(rw, base):
            base._hand_memo = None
            rw.cache.invalidate()

        for k in range(ngames):
            seed = seed0 + k
            max_steps = max_steps_short if k % 4 in (0, 1) else 600
            env, rw, base = build(max_steps)
            drv = np.random.default_rng(seed)
            obs, info = env.reset(seed=seed)
            record(k, 0, seed, None, obs, None, False, False, info, env, rw, base)
            t, done = 0, False
            while not done:
                game = base.live_game
                phase = rw.cache.phase
                # D6 Tag at blind select (odd games); free rerolls in every third.
                if k % 2 == 1 and phase == "blind_select":
                    d = game.to_dict()
                    if d["round_resets"]["temp_reroll_cost"] is None:
                        d["round_resets"]["temp_reroll_cost"] = 0
                        if k % 3 == 0:
                            d["current_round"]["free_rerolls"] = 1
                        game.replace_state(d)
                        clear_caches(rw, base)
                        counts["d6"] += 1
                probe = False
                # Face-down and debuffed hand cards (even games, every 5th step in hand play).
                if k % 2 == 0 and phase == "selecting_hand" and t % 5 == 2:
                    d = game.to_dict()
                    hand = d["areas"]["hand"]
                    if len(hand) >= 3:
                        if t % 10 == 2:
                            for c in hand:
                                c["facing"] = "back"            # all face down
                        else:
                            hand[0]["facing"] = "back"
                            hand[1]["debuff"] = True            # a face-up debuffed card
                            hand[-1]["facing"] = "back"
                        game.replace_state(d)
                        clear_caches(rw, base)
                        counts["facedown_edits"] += 1
                        probe = True
                if probe or t % 7 == 3:
                    try:
                        o2, r2, te2, tr2, i2 = env.step(A + 7)
                    except Exception as e:  # noqa: BLE001 (recorded; the replay stops this game)
                        f.write(json.dumps({"k": k, "t": t + 1, "a": A + 7, "exc": [type(e).__name__, str(e)[:500]]}) + "\n")
                        counts["exceptions"] += 1
                        break
                    t += 1
                    record(k, t, None, A + 7, o2, r2, te2, tr2, i2, env, rw, base)
                    counts["dead_end_probes"] += 1
                mask = env.action_masks()
                a = int(drv.choice(np.flatnonzero(mask)))
                try:
                    obs, r, term, trunc, info = env.step(a)
                except Exception as e:  # noqa: BLE001
                    f.write(json.dumps({"k": k, "t": t + 1, "a": a, "exc": [type(e).__name__, str(e)[:500]]}) + "\n")
                    counts["exceptions"] += 1
                    break
                t += 1
                done = term or trunc
                record(k, t, None, a, obs, r, term, trunc, info, env, rw, base)
    print(json.dumps({"out": out, **counts}))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], *(int(x) for x in a[1:]))
