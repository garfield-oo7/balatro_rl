"""Unit 6.2 (`notes/decisions/upstream/jackdaw_130/adapter_design.md` section 5 and its amendments): the native face
`scripts/native_eval.py` against the crate and against the trainer's vector.

- T0 no drift: the scoring env (`native_eval.make_env`) and the trainer's one-env `NativeVecEnv`
  (`train_ppo_baseline.native_vec_env`), both built from one parsed No-AO baseline launch (`unit6_support`), step
  the same seeded deals with the driver's actions; observation, mask, reward, end flags, end info and state hash are
  equal at every step (the vector's last step through its `terminal_observation`).
- T1 face against the game, on 20 driver games through run_job's reader stack and `play_seed`: `beaten` blinds equal
  `run/blinds_beaten`; `hands` rows equal `run/action_counts["PlayHand"]`; `game_end` matches the end flags,
  `run/won` and the final phase; the mechanics counts equal `run/action_counts`.
- T2 committed actions: one `hands` row per executed PlayHand, at its step; one mechanics count per agent action.
- `last_score` non-finite (amendment): the face's `view("last_score")` decodes an infinite total, and `BlindRecorder`
  writes it as a float.
- The face: no catch-all attribute, `run_of` finds it, a new `cache.state` per step.
Deals 1098500-1098519 (T1, T2) and 1098520-1098522 (T0): outside every panel and v3 block.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import asdict

import gymnasium as gym
import numpy as np
import pytest

import unit6_support as u

pytest.importorskip("balatro_native")

import native_eval as ne  # noqa: E402

T1_DEALS = range(1098500, 1098520)
T0_DEALS = range(1098520, 1098523)


# --------------------------------------------------------------------------------------------------------- T0
def test_t0_scoring_env_equals_the_trainers_vector_every_step():
    import train_ppo_baseline as tpb
    args = u.no_ao_args(n_envs=1)
    venv = tpb.native_vec_env(args, "TRAIN")
    env = ne.make_env(**u.scoring_flags(args))
    model = u.driver()
    steps = 0
    try:
        for deal in T0_DEALS:
            venv.seed(deal)
            vobs = venv.reset()
            obs, _ = env.reset(seed=deal)
            assert_obs_equal(obs, vobs, f"deal {deal} reset")
            done = False
            while not done:
                assert env.native.state_hash() == venv.envs[0].native.state_hash(), f"deal {deal} step {steps}"
                mask = env.action_masks()
                assert np.array_equal(mask, venv.action_masks()[0]), f"deal {deal} step {steps}: mask"
                a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
                obs, r, term, trunc, info = env.step(a)
                vobs, vr, vdone, vinfo = venv.step(np.array([a]))
                done = term or trunc
                assert bool(vdone[0]) == done and np.float32(r) == vr[0], f"deal {deal} step {steps}: reward or end"
                assert bool(vinfo[0].get("TimeLimit.truncated", False)) == bool(trunc and not term)
                if done:
                    assert_obs_equal(obs, vinfo[0]["terminal_observation"], f"deal {deal} last step", batched=False)
                    assert_info_equal(info, vinfo[0], f"deal {deal} last step")
                else:
                    assert_obs_equal(obs, vobs, f"deal {deal} step {steps}")
                steps += 1
    finally:
        venv.close()
    print(f"T0: {steps} steps on deals {T0_DEALS.start}..{T0_DEALS.stop - 1}, every output equal")
    assert steps > 300


def assert_obs_equal(obs: dict, other: dict, where: str, batched: bool = True) -> None:
    assert set(obs) == set(other), f"{where}: keys {sorted(set(obs) ^ set(other))}"
    for k, v in obs.items():
        w = other[k][0] if batched else other[k]
        assert np.array_equal(v, w), f"{where}: obs[{k!r}] differs"


def assert_info_equal(info: dict, vinfo: dict, where: str) -> None:
    keys = set(info) | (set(vinfo) - {"TimeLimit.truncated", "terminal_observation"})
    for k in keys:
        a, b = info.get(k), vinfo.get(k)
        same = np.array_equal(a, b) if isinstance(a, np.ndarray) or isinstance(b, np.ndarray) else a == b
        assert same, f"{where}: info[{k!r}] {a!r} != {b!r}"


# ------------------------------------------------------------------------------------------------------ T1, T2
class Tap(gym.Wrapper):
    """Directly over the face: each step's action type (read before the step), the step number and the info."""

    def __init__(self, env):
        super().__init__(env)
        self.log: list[tuple[int, int, dict]] = []

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.log = []
        return self.env.reset(**kw)

    def step(self, action):
        table = self.env.action_table
        t = int(table[int(action)].action_type) if int(action) < len(table) else -1
        out = self.env.step(action)
        self.log.append((t, len(self.log) + 1, out[4]))
        return out


@pytest.fixture(scope="module")
def driver_games():
    """20 driver games through run_job's reader stack on the native face, with play_seed's trace."""
    import rust_scripted_shop as rss
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from rust_shop_panel import HandEventWrapper
    from v3_eval import MechanicsWrapper
    face = ne.make_env(**u.scoring_flags())
    tap = Tap(face)
    rec = BlindRecorder(CrashCaptureWrapper(tap, source="test_native_eval"))
    mech = MechanicsWrapper(rec)
    env = HandEventWrapper(mech)
    ctrl = rss.ShopController("V3", rss.Thresholds(**asdict(rss.THRESHOLDS)), agent="unit6_driver")
    model, games = u.driver(), []
    for deal in T1_DEALS:
        env.events, trace, ev = [], [], []
        row = rss.play_seed(env, model, ctrl, deal, ev, trace=trace)
        games.append({"deal": deal, "row": row, "trace": trace, "tap": list(tap.log), "mech": mech.game_row(deal),
                      "streams": rec.streams(), "hand_events": list(env.events), "phase": face._phase(),
                      "hash": face.cache.game.state_hash(), "jokers": len(face.cache.game.to_dict()["areas"]["jokers"])})
    return games


def test_t1_face_against_the_game(driver_games):
    for g in driver_games:
        where, s = f"deal {g['deal']}", g["streams"]
        info = g["tap"][-1][2]
        assert info["run/blinds_beaten"] == g["row"]["blinds"], where
        beaten = [b for b in s["blinds"] if b["outcome"] == "beaten"]
        assert len(beaten) == info["run/blinds_beaten"], where
        assert len(s["hands"]) == info["run/action_counts"].get("PlayHand", 0), where
        (end,) = s["game_end"]
        won = bool(info.get("run/won", False))
        assert end["outcome"] == ("won" if won else "lost" if g["phase"] == "game_over" else "truncated"), where
        assert end["end_phase"] == g["phase"] and bool(g["row"]["won"]) == won, where
        assert g["mech"]["actions"] == info["run/action_counts"], where
        assert g["mech"]["agent_steps"] == info["run/agent_steps"] == sum(info["run/action_counts"].values()), where
    beaten_total = sum(g["row"]["blinds"] for g in driver_games)
    print(f"T1: {len(driver_games)} games, {beaten_total} blinds beaten, "
          f"{sum(len(g['streams']['hands']) for g in driver_games)} hands")
    assert beaten_total >= 20 and max(g["row"]["ante"] for g in driver_games) >= 3


def test_t2_committed_actions(driver_games):
    from jackdaw.env import ActionType
    for g in driver_games:
        where = f"deal {g['deal']}"
        played = [step for t, step, info in g["tap"] if t == u.PLAY_HAND and "run/dead_end" not in info]
        assert [h["step"] for h in g["streams"]["hands"]] == played, where
        counted = Counter(ActionType(t).name if t >= 0 else "out_of_table" for t, _, _ in g["tap"])
        assert dict(counted) == g["mech"]["actions"], where
        assert len(g["trace"]) == g["row"]["steps"] == len(g["tap"]) and g["trace"][-1][2] == g["hash"], where
        for e in g["hand_events"]:
            assert e["key"] and isinstance(e["dollars"], int) and isinstance(e["ante"], int), where


def test_hand_rows_carry_the_live_last_score(driver_games):
    """Every `hands` row's total is a number (a finite float or int on these games), never the empty string of a
    missing `last_score`."""
    rows = [h for g in driver_games for h in g["streams"]["hands"]]
    assert rows and all(h["null"] == 0 and isinstance(h["total"], (int, float)) for h in rows)


# ---------------------------------------------------------------------------------------------------- last_score
def test_last_score_non_finite_total_reaches_blind_recorder_as_a_float():
    import balatro_native as bn
    from blind_recorder import BlindRecorder
    env = ne.make_env(**u.scoring_flags())
    env.reset(seed=1098524)
    env.step(next(i for i, f in enumerate(env.action_table) if f.action_type == u.SELECT_BLIND))
    d = json.loads(env.native.snapshot())
    for h in d["hands"].values():                       # 1e200 chips x 1e200 mult overflows to inf
        h["chips"], h["mult"] = 1e200, 1e200
    text = bn._native._jo_board(json.dumps(d), json.dumps([{"op": "action", "action": ["PlayHand", [0, 1, 2, 3, 4]]}]))
    assert json.loads(text)["sim"]["last_score"]["total"] == {"$f": "inf"}

    class Snap:                                         # the face's reads over the played board's snapshot text
        def snapshot(self):
            return text

        def state_hash(self):
            return "-"
    face = ne.FaceGame(Snap())
    ls = face.view("last_score")
    assert ls["total"] == math.inf and isinstance(ls["chips"], float)
    rec = BlindRecorder(env)
    rec._hand(type("RW", (), {"cache": type("C", (), {"game": face})()})())   # noqa: SLF001
    (row,) = rec.hands
    assert row["total"] == math.inf and row["null"] == 0 and row["hand_type"] == "Pair"
    with pytest.raises(KeyError):
        face.view("jokers")


# ---------------------------------------------------------------------------------------------------------- face
def test_the_face_reads_only_what_arm_v3_reads():
    env = ne.make_env(**u.scoring_flags())
    env.reset(seed=1098525)
    assert ne.run_of(env) is env and env.scripted is False and env.swaps is None
    s0 = env.cache.state
    fa = env.action_table[0]
    assert isinstance(fa, ne.FactoredAction) and isinstance(fa.action_type, int)
    env.step(next(i for i, f in enumerate(env.action_table) if f.action_type == u.SELECT_BLIND))
    assert env.cache.state is not s0 and env._phase() == "selecting_hand" and env._ante() == 1   # noqa: SLF001
    with pytest.raises(AttributeError):
        env.rule_swaps                                  # noqa: B018 (no catch-all attribute)
    with pytest.raises(AttributeError):
        env.cache.game.jokers                           # noqa: B018
    wrapped = gym.Wrapper(gym.Wrapper(env))
    assert ne.run_of(wrapped) is env
