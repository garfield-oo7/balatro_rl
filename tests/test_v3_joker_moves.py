"""Comprehensive tests for `--joker-moves` (arm J — network-learned joker reordering, zero scripted play).

Covers:
1. Rust state machine & wrapper invariants (3-step Move->From->To, multi-slot shift, Rule (d) undo/block/2-joker
   exhaustion, move cap max(10, 2*n_jokers), pinned jokers, Amber Acorn face-down masking, BlindSelect Ceremonial
   Dagger, shop visit cap & max_steps non-consumption on sub-steps, mid-pending-move exact snapshot/resume replay).
2. 10,000-step random-policy fuzz test across all phases (0 dead ends, 0 masked actions, 0 infinite loops,
   0 move_ref_overflow).
3. Sub-step GAE exactness (`gamma=1.0, gae_lambda=1.0` on Move/From/To sub-steps, normal discount on committing steps).
4. Exact FP32 parity (`max diff < 1e-5`):
   - CPU PyTorch vs AMXRolloutActor (direct + bound-slab) vs FastCPURolloutActor
   - CPU `model.predict` vs AMXEvalActor (exact & `--fast-amx`)
   - CPU PyTorch PPO vs V3MetalTrainer (forward, backward, Adam weights/steps/moments) on mixed, move-only-no-shop,
     and zero-move minibatches, plus fail-fast NaN/Inf guard.
5. Flag-OFF compatibility with an existing `v3_noao100m` checkpoint.
6. End-to-end `v3_play` / `v3_eval` / `joker_order_check` / `ao_check` round-trip on deals 1098950..1098952
   (outside all V3_* evaluation blocks).
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import balatro_native as bn  # noqa: E402
import native_env  # noqa: E402
import native_vec_env  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
import v3_play  # noqa: E402
import v3_policy  # noqa: E402
import ao_check  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

V3_BASE = dict(
    obs_version="v3",
    actions=2304,
    honest_menu=True,
    discard_menu=True,
    shop_actions=True,
    max_steps=1000,
    reward_mode="v3",
    shop_visit_cap=30,
)


def _make_env(joker_moves: bool = True, **kw):
    return native_env.NativeEnv(**{**V3_BASE, "joker_moves": joker_moves, **kw})


def _make_joker_dict(center: str, sort_id: int, *, pinned: bool = False, facing: str = "front") -> dict:
    return {
        "center": center,
        "sort_id": sort_id,
        "facing": facing,
        "front": None,
        "base": None,
        "added_to_deck": True,
        "debuff": False,
        "edition": None,
        "seal": None,
        "stickers": {
            "eternal": False,
            "perish_tally": None,
            "perishable": False,
            "pinned": pinned,
            "rental": False,
        },
        "costs": {"base_cost": 4, "cost": 4, "extra_cost": 0, "sell_cost": 2},
        "ability": {
            "bonus": 0, "d_size": 0, "extra": None, "extra_value": 0, "forced_selection": None,
            "h_dollars": 0, "h_mult": 0, "h_size": 0, "h_x_mult": 0, "hands_played_at_create": 0,
            "mult": 4, "p_dollars": 0, "perma_bonus": 0, "t_chips": 0, "t_mult": 0, "x_mult": 1,
        },
    }


def _inject_jokers(env: native_env.NativeEnv, jokers: list[dict], *, phase_check: str | None = None) -> tuple[dict, np.ndarray]:
    """Inject a custom joker list into the live NativeEnv via inject_snapshot and return (obs, mask)."""
    snap = json.loads(env.native.snapshot())
    if phase_check is not None:
        assert snap["phase"] == phase_check, f"expected {phase_check}, got {snap['phase']}"
    snap["areas"]["jokers"] = jokers
    if jokers:
        snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), max(j["sort_id"] for j in jokers) + 1)
    raw = env.native.inject_snapshot(json.dumps(snap))
    obs = bn.as_arrays(raw, env._shapes)
    mask = env.action_masks()
    return obs, mask


def _find_move_begin(obs: dict, mask: np.ndarray) -> int | None:
    refs = obs["move_refs"]
    for r in range(refs.shape[0]):
        if int(round(float(refs[r, 0]))) == 1:
            a = int(round(float(refs[r, 1])))
            assert mask[a], f"MoveBegin ref at action {a} is not legal in mask"
            return a
    return None


def _joker_centers(env: native_env.NativeEnv) -> list[str]:
    snap = json.loads(env.native.snapshot())
    return [j["center"] for j in snap["areas"]["jokers"]]


def _obs_digest(obs: dict, mask: np.ndarray) -> str:
    h = hashlib.sha256()
    for k in sorted(obs):
        arr = np.ascontiguousarray(obs[k])
        h.update(k.encode())
        h.update(arr.tobytes())
    h.update(np.ascontiguousarray(mask, dtype=np.uint8).tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------- 1. State Machine
def test_flag_off_has_no_move_keys():
    env_off = _make_env(joker_moves=False)
    env_on = _make_env(joker_moves=True)
    assert "pending" not in env_off.observation_space.spaces
    assert "move_jokers" not in env_off.observation_space.spaces
    assert "move_refs" not in env_off.observation_space.spaces
    assert env_on.observation_space.spaces["pending"].shape == (16,)
    assert env_on.observation_space.spaces["move_jokers"].shape == (16, 15)
    assert env_on.observation_space.spaces["move_refs"].shape == (32, 5)


def test_three_step_move_shift_rule_d_and_2joker_exhaustion():
    env = _make_env(joker_moves=True)
    obs, _ = env.reset(seed=1098950)
    # BlindSelect with 0 jokers -> no Move Joker
    assert _find_move_begin(obs, env.action_masks()) is None

    # Inject 3 jokers on BlindSelect (Ceremonial Dagger scenario!)
    obs, mask = _inject_jokers(env, [
        _make_joker_dict("j_ceremonial", 101),
        _make_joker_dict("j_joker", 102),
        _make_joker_dict("j_blueprint", 103),
    ], phase_check="blind_select")
    assert obs["pending"][0] == 1.0 and obs["pending"][1] == 0.0 and obs["pending"][2] == 0.0
    a_move = _find_move_begin(obs, mask)
    assert a_move is not None

    # Step 1: Move -> PickFrom
    obs1, r1, term1, trunc1, info1 = env.step(a_move)
    assert not term1 and not trunc1 and r1 == 0.0
    assert obs1["pending"][1] == 1.0
    mask1 = env.action_masks()
    # All 3 jokers movable -> indices 0, 1, 2 legal
    assert list(np.flatnonzero(mask1)) == [0, 1, 2]
    assert int(round(float(obs1["move_refs"][0, 0]))) == 2  # PickFrom

    # Step 2: PickFrom(slot=2 -> j_blueprint) -> PickTo
    obs2, r2, term2, trunc2, _ = env.step(2)
    assert not term2 and not trunc2 and r2 == 0.0
    assert obs2["pending"][2] == 1.0
    mask2 = env.action_masks()
    # Legal destinations for slot 2: slots 0 and 1 (not 2 itself)
    assert list(np.flatnonzero(mask2)) == [0, 1]
    assert int(round(float(obs2["move_refs"][0, 0]))) == 3  # PickTo

    # Step 3: PickTo(slot=0) -> multi-slot leftward shift [0,1,2] -> [2,0,1]
    obs3, r3, term3, trunc3, _ = env.step(0)
    assert not term3 and not trunc3 and r3 == 0.0
    assert obs3["pending"][0] == 1.0
    assert _joker_centers(env) == ["j_blueprint", "j_ceremonial", "j_joker"]
    assert obs3["pending"][6] == 1.0  # can_undo == 1

    # Verify Rule (d): undo back to original order [j_ceremonial, j_joker, j_blueprint] via Move -> From(0) -> To(2)
    a_move = _find_move_begin(obs3, env.action_masks())
    assert a_move is not None
    obs_f, *_ = env.step(a_move)
    obs_t, *_ = env.step(0)
    # Check is_undo flag on To(2)
    refs_t = obs_t["move_refs"]
    to2_row = [refs_t[i] for i in range(32) if int(round(float(refs_t[i, 0]))) == 3 and int(round(float(refs_t[i, 1]))) == 2]
    assert len(to2_row) == 1 and int(round(float(to2_row[0][4]))) == 1
    obs_back, *_ = env.step(2)
    assert _joker_centers(env) == ["j_ceremonial", "j_joker", "j_blueprint"]
    assert obs_back["pending"][6] == 0.0  # back at root, can_undo == 0
    assert obs_back["pending"][7] > 0.0   # blocked.len() == 1

    # Verify blocked order [j_blueprint, j_ceremonial, j_joker] is NOW masked out (From=2 -> To=0 blocked)!
    a_move = _find_move_begin(obs_back, env.action_masks())
    assert a_move is not None
    env.step(a_move)
    env.step(2)
    mask_t_blocked = env.action_masks()
    assert not mask_t_blocked[0], "Rule (d) failed to block undone order [2, 0, 1]!"
    assert mask_t_blocked[1], "Unvisited order [0, 2, 1] should still be legal!"
    env.step(1)
    assert _joker_centers(env) == ["j_ceremonial", "j_blueprint", "j_joker"]

    # 2-joker board exhaustion: 1 move + 1 undo leaves NO legal moves -> Move Joker disappears cleanly (no dead end!)
    obs2j, mask2j = _inject_jokers(env, [
        _make_joker_dict("j_joker", 201),
        _make_joker_dict("j_blueprint", 202),
    ])
    # Take a committing SelectBlind action to reset per-decision move state cleanly
    a_sel = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 2 and mask2j[i])
    obs_h, *_ = env.step(a_sel)
    assert env.native.phase == "selecting_hand"
    a_m = _find_move_begin(obs_h, env.action_masks())
    assert a_m is not None
    env.step(a_m)
    env.step(0)
    obs_after1, *_ = env.step(1)
    assert _joker_centers(env) == ["j_blueprint", "j_joker"]
    # Only undo is legal now
    a_m2 = _find_move_begin(obs_after1, env.action_masks())
    assert a_m2 is not None
    env.step(a_m2)
    env.step(1)
    obs_exhausted, *_ = env.step(0)
    assert _joker_centers(env) == ["j_joker", "j_blueprint"]
    # Both orders visited/blocked -> Move Joker MUST be absent (no dead end!)
    assert _find_move_begin(obs_exhausted, env.action_masks()) is None
    assert env.action_masks().any()


def test_pinned_jokers_and_amber_acorn_and_move_cap():
    env = _make_env(joker_moves=True)
    obs, _ = env.reset(seed=1098951)
    # Enter SelectingHand
    mask = env.action_masks()
    a_sel = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 2 and mask[i])
    env.step(a_sel)

    # 1. Pinned joker at slot 0 + 1 unpinned joker at slot 1 -> only 1 movable joker -> Move Joker absent!
    obs, mask = _inject_jokers(env, [
        _make_joker_dict("j_joker", 301, pinned=True),
        _make_joker_dict("j_blueprint", 302, pinned=False),
    ])
    assert _find_move_begin(obs, mask) is None

    # 2. Pinned at slot 0 + 2 unpinned at slots 1, 2 -> slot 0 unmovable, only 1<->2 legal
    obs, mask = _inject_jokers(env, [
        _make_joker_dict("j_joker", 301, pinned=True),
        _make_joker_dict("j_blueprint", 302, pinned=False),
        _make_joker_dict("j_brainstorm", 303, pinned=False),
    ])
    a_m = _find_move_begin(obs, mask)
    assert a_m is not None
    env.step(a_m)
    m_from = env.action_masks()
    assert not m_from[0] and m_from[1] and m_from[2]
    env.step(1)
    m_to = env.action_masks()
    assert not m_to[0] and not m_to[1] and m_to[2]
    env.step(2)
    assert _joker_centers(env) == ["j_joker", "j_brainstorm", "j_blueprint"]

    # 3. Amber Acorn (face-down jokers): move_jokers rows have zeroed center key (col 0 == 0), still movable!
    obs_aa, mask_aa = _inject_jokers(env, [
        _make_joker_dict("j_blueprint", 401, facing="back"),
        _make_joker_dict("j_joker", 402, facing="back"),
        _make_joker_dict("j_brainstorm", 403, facing="back"),
    ])
    # Verify face-down jokers have col 0 == 0 (no identity leak)
    assert np.allclose(obs_aa["move_jokers"][:3, 0], 0.0)
    a_m = _find_move_begin(obs_aa, mask_aa)
    assert a_m is not None

    # 4. Move cap max(10, 2*n_jokers) = 10 for 4 jokers; never consumes max_steps
    env_cap = _make_env(joker_moves=True, max_steps=12)
    obs, _ = env_cap.reset(seed=1098952)
    mask = env_cap.action_masks()
    a_sel = next(i for i, (t, _e, _c) in enumerate(env_cap.native.table_tuples()) if t == 2 and mask[i])
    env_cap.step(a_sel)
    obs, mask = _inject_jokers(env_cap, [
        _make_joker_dict("j_joker", 501),
        _make_joker_dict("j_blueprint", 502),
        _make_joker_dict("j_brainstorm", 503),
        _make_joker_dict("j_sly", 504),
    ])
    rng = np.random.default_rng(42)
    moves_done = 0
    while True:
        a_m = _find_move_begin(obs, env_cap.action_masks())
        if a_m is None:
            break
        obs, _, term, trunc, _ = env_cap.step(a_m)
        assert not term and not trunc
        f_leg = np.flatnonzero(env_cap.action_masks())
        obs, _, term, trunc, _ = env_cap.step(int(rng.choice(f_leg)))
        assert not term and not trunc
        t_leg = np.flatnonzero(env_cap.action_masks())
        # Pick non-undo if possible to reach cap=10 cleanly
        refs_t = obs["move_refs"]
        non_undo = [
            int(round(float(refs_t[i, 1])))
            for i in range(32)
            if int(round(float(refs_t[i, 0]))) == 3 and int(round(float(refs_t[i, 4]))) == 0
        ]
        choice = int(rng.choice(non_undo)) if non_undo else int(rng.choice(t_leg))
        obs, _, term, trunc, _ = env_cap.step(choice)
        assert not term and not trunc, "Sub-steps must not trip max_steps=12!"
        moves_done += 1
        assert moves_done <= 10
    assert moves_done == 10, f"Expected cap of 10 moves, got {moves_done}"


def test_mid_pending_move_exact_resume_replay():
    """Verify real RecordingNativeVecEnv.env_record() + replay() reproduces state_hash, wrapper_state_json,
    obs, and masks identically when a checkpoint lands mid-PickFrom and mid-PickTo!"""
    import v3_train
    venv1 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "joker_moves": True, "threads": 1})
    venv2 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "joker_moves": True, "threads": 1})
    try:
        obs = venv1.reset()
        rng = np.random.default_rng(12345)
        # Play forward on venv1 until the agent naturally holds >= 2 jokers and can enter Move Joker!
        found_move = False
        for _ in range(1500):
            o0 = {k: v[0] for k, v in obs.items()}
            mk = venv1.action_masks()[0]
            a_m = _find_move_begin(o0, mk)
            if a_m is not None:
                found_move = True
                # Step 1: enter PickFrom
                obs, _, dones, _ = venv1.step(np.array([a_m], dtype=np.int64))
                assert not dones[0] and obs["pending"][0, 1] == 1.0
                rec_from = venv1.env_record(0)
                obs_rep = venv2.replay(0, rec_from)
                assert v3_train.digest(obs_rep) == v3_train.digest({k: v[0] for k, v in obs.items()})
                assert np.array_equal(venv2.action_masks()[0], venv1.action_masks()[0])

                # Step 2: pick first legal From -> enter PickTo
                a_from = int(np.flatnonzero(venv1.action_masks()[0])[0])
                obs, _, dones, _ = venv1.step(np.array([a_from], dtype=np.int64))
                assert not dones[0] and obs["pending"][0, 2] == 1.0
                rec_to = venv1.env_record(0)
                obs_rep2 = venv2.replay(0, rec_to)
                assert v3_train.digest(obs_rep2) == v3_train.digest({k: v[0] for k, v in obs.items()})
                assert np.array_equal(venv2.action_masks()[0], venv1.action_masks()[0])

                # Step 3: complete To on both venv1 and venv2 -> identical post-move state!
                a_to = int(np.flatnonzero(venv1.action_masks()[0])[0])
                obs1_after, _, _, _ = venv1.step(np.array([a_to], dtype=np.int64))
                obs2_after, _, _, _ = venv2.step(np.array([a_to], dtype=np.int64))
                assert obs1_after["pending"][0, 0] == 1.0
                assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
                assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
                assert v3_train.digest({k: v[0] for k, v in obs2_after.items()}) == v3_train.digest(
                    {k: v[0] for k, v in obs1_after.items()}
                )
                break
            # Play highest-scoring hand (menu) to beat blinds quickly, buy jokers in shop (type 8, 13, 14)
            table = venv1._vec.table_tuples_one(0)
            leg = np.flatnonzero(mk)
            buys = [a for a in leg if a < len(table) and table[a][0] in (8, 13, 14)]
            sel = [a for a in leg if a < len(table) and table[a][0] in (2, 4)]
            if buys:
                a = int(buys[0])
            elif sel:
                a = int(sel[0])
            elif o0["global"][1] > 0.5:
                plays = [a for a in leg if a < len(table) and table[a][0] == 0]
                a = int(max(plays, key=lambda idx: float(o0["menu"][idx]))) if plays else int(rng.choice(leg))
            else:
                a = int(rng.choice(leg))
            obs, _, _, _ = venv1.step(np.array([a], dtype=np.int64))
        assert found_move, "Did not naturally acquire >=2 jokers within 1500 steps to test mid-pending-move replay"
    finally:
        venv1.close()
        venv2.close()


# ---------------------------------------------------------------------------------------------------- 2. Random Fuzz
def test_random_policy_10k_step_fuzz():
    env = _make_env(joker_moves=True)
    rng = np.random.default_rng(20261219)
    seed_counter = 1098960
    obs, _ = env.reset(seed=seed_counter)
    # Also inject a 4-joker board on every 5th episode to exercise multi-joker moves heavily across all phases
    total_steps = 0
    total_moves = 0
    total_undos = 0
    total_cap_hits = 0
    total_overflows = 0
    dead_ends = 0
    episodes = 0
    substep_steps = 0

    while total_steps < 10_000:
        mask = env.action_masks()
        legal = np.flatnonzero(mask)
        assert len(legal) > 0, f"Empty legal mask at step {total_steps}, phase={env.native.phase}, pending={obs['pending'][:3]}"
        if obs["pending"][0] <= 0.5:
            substep_steps += 1
        # Bias MoveJoker slightly (25%) when present so we hammer the 3-step state machine in every phase
        a_m = _find_move_begin(obs, mask)
        if a_m is not None and rng.random() < 0.25:
            a = a_m
        else:
            a = int(rng.choice(legal))
        assert mask[a]
        obs, _r, term, trunc, info = env.step(a)
        total_steps += 1
        if "run/dead_end" in info:
            dead_ends += 1
        if term or trunc:
            episodes += 1
            total_moves += int(info.get("move/moves", 0))
            total_undos += int(info.get("move/undos", 0))
            total_cap_hits += int(info.get("move/cap_hits", 0))
            total_overflows += int(info.get("move/ref_overflow", 0))
            seed_counter += 1
            obs, _ = env.reset(seed=seed_counter)
            if episodes % 3 == 0:
                obs, _ = _inject_jokers(env, [
                    _make_joker_dict("j_ceremonial", 701),
                    _make_joker_dict("j_joker", 702),
                    _make_joker_dict("j_blueprint", 703),
                    _make_joker_dict("j_sly", 704),
                ])

    assert dead_ends == 0
    assert total_overflows == 0
    assert total_moves > 50, f"Expected heavy move coverage, got {total_moves}"
    assert total_undos > 5, f"Expected undo coverage, got {total_undos}"
    assert substep_steps > 100


# ---------------------------------------------------------------------------------------------------- 3. Sub-step GAE
def test_substep_gae_exact_telescoping():
    env = _make_env(joker_moves=True)
    buf = v3_buffer.V3RolloutBuffer(
        buffer_size=5,
        observation_space=env.observation_space,
        action_space=env.action_space,
        device="cpu",
        gae_lambda=0.95,
        gamma=0.99,
        n_envs=1,
    )
    # Steps 0 (commit, r=0), 1 (Move, sub=True, r=0), 2 (From, sub=True, r=0), 3 (To, sub=True, r=0), 4 (Play, commit, r=10)
    rewards = [0.0, 0.0, 0.0, 0.0, 10.0]
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    substeps = [False, True, True, True, False]
    dummy_obs = {k: np.zeros((1, *sp.shape), dtype=sp.dtype) for k, sp in env.observation_space.spaces.items()}
    dummy_mask = np.ones((1, 2304), dtype=bool)
    for t in range(5):
        buf.add(
            dummy_obs,
            np.array([0], dtype=np.int64),
            np.array([rewards[t]], dtype=np.float32),
            np.array([False], dtype=bool),
            th.tensor([values[t]], dtype=th.float32),
            th.tensor([0.0], dtype=th.float32),
            action_masks=dummy_mask,
            _substep=np.array([substeps[t]], dtype=bool),
        )
    last_val = th.tensor([6.0], dtype=th.float32)
    buf.compute_returns_and_advantage(last_val, np.array([False], dtype=bool))

    # Hand-compute exact expected GAE backward from t=4 down to t=0:
    # t=4 (commit): delta4 = 10 + 0.99*6 - 5 = 10.94; A4 = 10.94
    # t=3 (sub):    delta3 = 0 + 1.0*5 - 4 = 1.0;     A3 = 1.0 + 1.0*1.0*10.94 = 11.94 -> ret3 = 15.94 (== ret4!)
    # t=2 (sub):    delta2 = 0 + 1.0*4 - 3 = 1.0;     A2 = 1.0 + 1.0*1.0*11.94 = 12.94 -> ret2 = 15.94 (== ret4!)
    # t=1 (sub):    delta1 = 0 + 1.0*3 - 2 = 1.0;     A1 = 1.0 + 1.0*1.0*12.94 = 13.94 -> ret1 = 15.94 (== ret4!)
    # t=0 (commit): delta0 = 0 + 0.99*2 - 1 = 0.98;   A0 = 0.98 + 0.99*0.95*13.94 = 14.09057
    expected_adv = np.array([0.98 + 0.99 * 0.95 * 13.94, 13.94, 12.94, 11.94, 10.94], dtype=np.float32)
    expected_ret = expected_adv + np.array(values, dtype=np.float32)
    np.testing.assert_allclose(buf.advantages[:, 0], expected_adv, rtol=1e-5, atol=1e-5)
    np.testing.assert_allclose(buf.returns[:, 0], expected_ret, rtol=1e-5, atol=1e-5)
    # Key telescoping invariant: all sub-steps leading into step 4 have IDENTICAL undiscounted return!
    np.testing.assert_allclose(buf.returns[1:5, 0], buf.returns[4, 0], rtol=1e-6, atol=1e-6)


# ---------------------------------------------------------------------------------------------------- 4. Parity Suite
def _make_nonzero_jm_policy(env: native_env.NativeEnv, seed: int = 123) -> tuple[MaskablePPO, v3_policy.V3Policy]:
    th.manual_seed(seed)
    np.random.seed(seed)
    model = MaskablePPO(
        v3_policy.V3Policy,
        env,
        learning_rate=3e-4,
        n_steps=64,
        batch_size=32,
        n_epochs=2,
        gamma=0.99,
        gae_lambda=0.95,
        ent_coef=0.01,
        vf_coef=0.5,
        max_grad_norm=0.5,
        device="cpu",
        seed=seed,
    )
    pol: v3_policy.V3Policy = model.policy
    assert pol.joker_moves is True
    # Give move_out non-zero random weights so forward & backward exercise every move_head & key_emb gradient!
    with th.no_grad():
        pol.move_out.weight.normal_(0.0, 0.2)
        pol.move_out.bias.normal_(0.0, 0.1)
    return model, pol


def _collect_diverse_rollout(n_steps: int = 64, n_envs: int = 2) -> tuple[v3_buffer.V3RolloutBuffer, list[dict], list[np.ndarray]]:
    """Collect a real rollout with top-level hand, shop, blind_select, Move, PickFrom, and PickTo decisions."""
    env = _make_env(joker_moves=True)
    buf = v3_buffer.V3RolloutBuffer(
        buffer_size=n_steps,
        observation_space=env.observation_space,
        action_space=env.action_space,
        device="cpu",
        gae_lambda=0.95,
        gamma=0.99,
        n_envs=n_envs,
    )
    envs = [_make_env(joker_moves=True) for _ in range(n_envs)]
    obs_e = []
    for i, e in enumerate(envs):
        o, _ = e.reset(seed=1098970 + i)
        o, _ = _inject_jokers(e, [
            _make_joker_dict("j_ceremonial", 801 + i * 10),
            _make_joker_dict("j_joker", 802 + i * 10),
            _make_joker_dict("j_blueprint", 803 + i * 10),
        ])
        obs_e.append(o)
    rng = np.random.default_rng(777)
    samples_obs: list[dict] = []
    samples_mask: list[np.ndarray] = []

    for t in range(n_steps):
        masks = np.stack([e.action_masks() for e in envs], axis=0)
        obs_batch = {k: np.stack([o[k] for o in obs_e], axis=0) for k in env.observation_space.spaces}
        acts = np.zeros(n_envs, dtype=np.int64)
        subs = np.zeros(n_envs, dtype=bool)
        for i, e in enumerate(envs):
            samples_obs.append({k: v.copy() for k, v in obs_e[i].items()})
            samples_mask.append(masks[i].copy())
            a_m = _find_move_begin(obs_e[i], masks[i])
            if a_m is not None and rng.random() < 0.35:
                a = a_m
            else:
                legal = np.flatnonzero(masks[i])
                a = int(rng.choice(legal))
            acts[i] = a
            if obs_e[i]["pending"][0] <= 0.5 or (a_m is not None and a == a_m):
                subs[i] = True
        buf.add(
            obs_batch,
            acts,
            rng.normal(0.0, 0.5, size=n_envs).astype(np.float32),
            np.zeros(n_envs, dtype=bool),
            th.from_numpy(rng.normal(0.0, 1.0, size=n_envs).astype(np.float32)),
            th.from_numpy(rng.uniform(-3.0, -0.1, size=n_envs).astype(np.float32)),
            action_masks=masks,
            _substep=subs,
        )
        for i, e in enumerate(envs):
            o, _r, term, trunc, _info = e.step(int(acts[i]))
            if term or trunc:
                o, _ = e.reset(seed=1098980 + t * n_envs + i)
                o, _ = _inject_jokers(e, [
                    _make_joker_dict("j_ceremonial", 901),
                    _make_joker_dict("j_joker", 902),
                    _make_joker_dict("j_blueprint", 903),
                ])
            obs_e[i] = o
    buf.compute_returns_and_advantage(th.zeros(n_envs, dtype=th.float32), np.zeros(n_envs, dtype=bool))
    return buf, samples_obs, samples_mask


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_amx_rollout_and_eval_actor_parity():
    env = _make_env(joker_moves=True)
    model, pol = _make_nonzero_jm_policy(env, seed=321)
    pol.set_training_mode(False)
    buf, samples_obs, samples_mask = _collect_diverse_rollout(n_steps=48, n_envs=2)

    # Verify we actually have substeps and top-level move rows in the sample set
    n_sub = sum(1 for o in samples_obs if o["pending"][0] <= 0.5)
    n_top_mv = sum(1 for o in samples_obs if o["pending"][0] > 0.5 and (o["move_refs"][:, 0] > 0.5).any())
    assert n_sub > 5 and n_top_mv > 5

    # 1. AMXRolloutActor & FastCPURolloutActor vs canonical CPU V3Policy (B=8 chunks)
    assert v3_amx.can_use_amx_actor(pol, buf)
    amx_actor = v3_amx.AMXRolloutActor(pol)
    fast_cpu = v3_mps.FastCPURolloutActor(pol)
    max_v_amx = 0.0
    max_lp_amx = 0.0
    max_v_fast = 0.0
    max_lp_fast = 0.0

    for start in range(0, 64, 8):
        obs_b = {k: np.stack([samples_obs[i][k] for i in range(start, start + 8)], axis=0) for k in samples_obs[0]}
        mk_b = np.stack([samples_mask[i] for i in range(start, start + 8)], axis=0)

        with th.no_grad():
            th.manual_seed(9000 + start)
            a_amx, v_amx, lp_amx = amx_actor.forward_rollout_np(obs_b, mk_b)
            obs_t = {k: th.from_numpy(v) for k, v in obs_b.items()}
            mk_t = th.from_numpy(mk_b)
            v_ref, lp_ref, _ = pol.evaluate_actions(obs_t, th.from_numpy(a_amx), action_masks=mk_t)
            max_v_amx = max(max_v_amx, float((th.from_numpy(v_amx).squeeze(-1) - v_ref.squeeze(-1)).abs().max().item()))
            max_lp_amx = max(max_lp_amx, float((th.from_numpy(lp_amx) - lp_ref).abs().max().item()))

            a_fc, v_fc, lp_fc = fast_cpu.forward_rollout(obs_b, mk_b)
            v_ref2, lp_ref2, _ = pol.evaluate_actions(obs_t, a_fc, action_masks=mk_t)
            max_v_fast = max(max_v_fast, float((v_fc.squeeze(-1) - v_ref2.squeeze(-1)).abs().max().item()))
            max_lp_fast = max(max_lp_fast, float((lp_fc - lp_ref2).abs().max().item()))

    assert max_v_amx < 1e-5, f"AMX value mismatch: {max_v_amx}"
    assert max_lp_amx < 1e-5, f"AMX log_prob mismatch: {max_lp_amx}"
    assert max_v_fast < 1e-5, f"FastCPU value mismatch: {max_v_fast}"
    assert max_lp_fast < 1e-5, f"FastCPU log_prob mismatch: {max_lp_fast}"

    # 2. Bound-slab AMX rollout path parity against direct AMX path (across all 48 buffer rows!)
    assert amx_actor.bind_buffer(buf)
    u_rand = np.array([0.37, 0.73], dtype=np.float32)
    v_slab = np.empty(2, dtype=np.float32)
    a_slab = np.empty(2, dtype=np.int64)
    lp_slab = np.empty(2, dtype=np.float32)
    for pos in range(0, 48, 3):
        amx_actor.forward_rollout_buf_row(
            2, pos, u_rand.ctypes.data, v_slab.ctypes.data, a_slab.ctypes.data, lp_slab.ctypes.data,
        )
        obs_p = {}
        for k, v in buf.observations.items():
            if k in buf._menu_prefix:
                full = np.zeros((2, 2304), dtype=np.float32)
                full[:, : v.shape[-1]] = v[pos]
                obs_p[k] = full
            elif k == "shop_refs" and v.dtype == np.uint8:
                obs_p[k] = v[pos].astype(np.float32)
            else:
                obs_p[k] = v[pos]
        mk_p = buf.action_masks[pos]
        with th.no_grad():
            obs_pt = {k: th.from_numpy(v) for k, v in obs_p.items()}
            v_sref, lp_sref, _ = pol.evaluate_actions(obs_pt, th.from_numpy(a_slab), action_masks=th.from_numpy(mk_p))
        assert float((th.from_numpy(v_slab).squeeze(-1) - v_sref.squeeze(-1)).abs().max().item()) < 1e-5
        assert float((th.from_numpy(lp_slab) - lp_sref).abs().max().item()) < 1e-5

    # 3. AMXEvalActor (both exact and fast_amx) vs canonical model.predict(..., deterministic=True)
    assert v3_eval_amx.can_use_eval_amx(model)
    eval_exact = v3_eval_amx.AMXEvalActor(model, fast_amx=False)
    eval_fast = v3_eval_amx.AMXEvalActor(model, fast_amx=True)
    for o, m in zip(samples_obs[:48], samples_mask[:48]):
        ref_a = int(model.predict(o, action_masks=m, deterministic=True)[0])
        assert eval_exact.predict_one(o, m) == ref_a
        assert eval_fast.predict_one(o, m) == ref_a


def _run_cpu_ppo_epochs(pol: v3_policy.V3Policy, buf: v3_buffer.V3RolloutBuffer, perms: list[np.ndarray],
                        batch_size: int, clip_range: float, ent_coef: float, vf_coef: float,
                        max_grad_norm: float) -> list[dict]:
    """Reference CPU PyTorch PPO minibatch loop matching SB3 MaskablePPO exactly."""
    pol.set_training_mode(True)
    bs_steps, n_envs = buf.buffer_size, buf.n_envs
    total = bs_steps * n_envs
    buf.generator_ready = True

    stats = []
    for perm in perms:
        for start in range(0, total, batch_size):
            bi = perm[start : start + batch_size]
            rd = buf._get_samples(bi)
            obs_b = rd.observations
            mk_b = rd.action_masks
            act_b = rd.actions.long().flatten()
            olp_b = rd.old_log_prob
            adv_b = rd.advantages
            ret_b = rd.returns
            if len(bi) > 1:
                adv_b = (adv_b - adv_b.mean()) / (adv_b.std() + 1e-8)

            pol.optimizer.zero_grad(set_to_none=True)
            values, log_prob, entropy = pol.evaluate_actions(obs_b, act_b, action_masks=mk_b)
            values = values.flatten()
            log_ratio = log_prob - olp_b
            ratio = th.exp(log_ratio)
            pg_loss = -th.min(adv_b * ratio, adv_b * th.clamp(ratio, 1 - clip_range, 1 + clip_range)).mean()
            vf_loss = F.mse_loss(ret_b, values)
            ent_loss = -entropy.mean()
            loss = pg_loss + ent_coef * ent_loss + vf_coef * vf_loss
            loss.backward()
            th.nn.utils.clip_grad_norm_(pol.parameters(), max_grad_norm)
            pol.optimizer.step()
            with th.no_grad():
                stats.append({
                    "pg_loss": float(pg_loss.item()),
                    "ent_loss": float(ent_loss.item()),
                    "vf_loss": float(vf_loss.item()),
                    "clip_frac": float((th.abs(ratio - 1) > clip_range).float().mean().item()),
                    "approx_kl": float(th.mean((ratio - 1) - log_ratio).item()),
                    "total_loss": float(loss.item()),
                })
    return stats


def _assert_metal_matches_cpu(buf: v3_buffer.V3RolloutBuffer, label: str, seed: int = 555) -> None:
    if not v3_metal_train.metal_train_available():
        pytest.skip("Metal 4 trainer unavailable")
    env = _make_env(joker_moves=True)
    _, pol_cpu = _make_nonzero_jm_policy(env, seed=seed)
    _, pol_mtl = _make_nonzero_jm_policy(env, seed=seed)
    pol_mtl.load_state_dict(copy.deepcopy(pol_cpu.state_dict()))

    assert v3_metal_train.can_use_metal_train(pol_mtl, buf)
    trainer = v3_metal_train.V3MetalTrainer(pol_mtl)

    # Fix numpy permutation RNG so CPU and Metal run the EXACT same minibatches!
    total = buf.buffer_size * buf.n_envs
    batch_size = min(32, total)
    n_epochs = 2
    np.random.seed(7777)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(n_epochs)]

    cpu_stats = _run_cpu_ppo_epochs(
        pol_cpu, buf, perms, batch_size=batch_size, clip_range=0.2, ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5,
    )

    np.random.seed(7777)
    mtl_res = trainer.train_epochs(
        buf, batch_size=batch_size, n_epochs=n_epochs, clip_range=0.2, clip_range_vf=None,
        ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
    )
    trainer.sync_weights_to_cpu()
    trainer.sync_optimizer_to_cpu()

    # Compare minibatch losses (rel_tol=1e-5, abs_tol=1e-5 for exact FP32 parity)
    import math
    for i, cs in enumerate(cpu_stats):
        assert math.isclose(mtl_res["pg_losses"][i], cs["pg_loss"], rel_tol=1e-5, abs_tol=1e-5), f"{label} mb {i} pg_loss mismatch"
        assert math.isclose(mtl_res["value_losses"][i], cs["vf_loss"], rel_tol=1e-5, abs_tol=1e-5), f"{label} mb {i} vf_loss mismatch"
        assert math.isclose(mtl_res["entropy_losses"][i], cs["ent_loss"], rel_tol=1e-5, abs_tol=1e-5), f"{label} mb {i} ent_loss mismatch"
        assert math.isclose(mtl_res["clip_fractions"][i], cs["clip_frac"], rel_tol=1e-5, abs_tol=1e-5), f"{label} mb {i} clip_frac mismatch"

    # Compare every single parameter and Adam optimizer state (step, exp_avg, exp_avg_sq)
    cpu_state = pol_cpu.optimizer.state
    mtl_state = pol_mtl.optimizer.state
    max_w_diff = 0.0
    max_m_diff = 0.0
    for (name, p_c), (_, p_m) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
        wd = float((p_c.detach() - p_m.detach()).abs().max().item())
        max_w_diff = max(max_w_diff, wd)
        assert wd < 1e-5, f"{label} param {name} max diff {wd}"
        st_c = cpu_state.get(p_c)
        st_m = mtl_state.get(p_m)
        step_c = 0 if not st_c else int(st_c["step"].item())
        step_m = 0 if not st_m else int(st_m["step"].item())
        assert step_c == step_m, f"{label} Adam step mismatch on {name}: cpu={step_c} mtl={step_m}"
        if step_c > 0:
            md = float((st_c["exp_avg"] - st_m["exp_avg"]).abs().max().item())
            vd = float((st_c["exp_avg_sq"] - st_m["exp_avg_sq"]).abs().max().item())
            max_m_diff = max(max_m_diff, md, vd)
            assert md < 1e-5, f"{label} exp_avg mismatch on {name}: {md}"
            assert vd < 1e-5, f"{label} exp_avg_sq mismatch on {name}: {vd}"


def test_metal4_trainer_parity_mixed_move_only_and_zero_move():
    # Case A: Mixed rollout (hand + shop + blind_select + move + substeps)
    buf_mixed, _, _ = _collect_diverse_rollout(n_steps=48, n_envs=2)
    # Swap-and-flatten flat vectors (matching MaskablePPO.train)
    for k in ("actions", "values", "log_probs", "advantages", "returns"):
        arr = getattr(buf_mixed, k)
        setattr(buf_mixed, k, np.ascontiguousarray(arr.swapaxes(0, 1).reshape(-1)))
    _assert_metal_matches_cpu(buf_mixed, label="mixed", seed=555)

    # Case B: Move rows present, ZERO shop decisions (tests P_KEY_EMB active via move_head alone!)
    buf_noshop = copy.deepcopy(buf_mixed)
    buf_noshop.observations["global"][..., 3] = 0.0
    buf_noshop.observations["global"][..., 4] = 0.0
    buf_noshop.observations["shop_refs"][...] = 0
    _assert_metal_matches_cpu(buf_noshop, label="move_only_no_shop", seed=556)

    # Case C: ZERO move rows (tests P_MOVE_* inactive Adam step skipping!)
    buf_nomove = copy.deepcopy(buf_mixed)
    buf_nomove.observations["move_refs"][...] = 0.0
    buf_nomove.observations["pending"][..., 0] = 1.0
    buf_nomove.observations["pending"][..., 1:] = 0.0
    _assert_metal_matches_cpu(buf_nomove, label="zero_move", seed=557)


def test_metal4_trainer_nan_fail_fast_with_joker_moves():
    if not v3_metal_train.metal_train_available():
        pytest.skip("Metal 4 trainer unavailable")
    env = _make_env(joker_moves=True)
    _, pol = _make_nonzero_jm_policy(env, seed=888)
    buf, _, _ = _collect_diverse_rollout(n_steps=16, n_envs=2)
    for k in ("actions", "values", "log_probs", "advantages", "returns"):
        arr = getattr(buf, k)
        setattr(buf, k, np.ascontiguousarray(arr.swapaxes(0, 1).reshape(-1)))
    buf.advantages[0] = np.nan

    trainer = v3_metal_train.V3MetalTrainer(pol)
    before = {k: v.clone() for k, v in pol.state_dict().items()}
    with pytest.raises(FloatingPointError):
        trainer.train_epochs(
            buf, batch_size=32, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=False, target_kl=None,
        )
    # Trainer must remain poisoned and CPU weights untouched
    assert trainer._poisoned is True
    for k, v in pol.state_dict().items():
        assert th.equal(v, before[k])


# ---------------------------------------------------------------------------------------------------- 5. Flag-OFF Ckpt
def test_flag_off_noao100m_checkpoint_compat():
    ckpt = Path.home() / "personal_projects/balatro_rl/jobs/v3noao100m/run/runs/jackdaw_1.3.0/v3_noao100m_s1/final.zip"
    if not ckpt.is_file():
        pytest.skip(f"Baseline checkpoint not present at {ckpt}")
    model = MaskablePPO.load(str(ckpt), device="cpu")
    assert getattr(model.policy, "joker_moves", False) is False
    assert not any(n.startswith("move_") for n, _ in model.policy.named_parameters())
    assert v3_eval_amx.can_use_eval_amx(model)
    assert v3_metal_train.can_use_metal_train(model.policy)

    env = _make_env(joker_moves=False)
    obs, _ = env.reset(seed=1098990)
    actor = v3_eval_amx.AMXEvalActor(model)
    for _ in range(15):
        mask = env.action_masks()
        ref = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
        assert actor.predict_one(obs, mask) == ref
        obs, _, term, trunc, _ = env.step(ref)
        if term or trunc:
            break


# ---------------------------------------------------------------------------------------------------- 6. Eval Round-Trip
def test_v3_eval_and_recorders_roundtrip_joker_moves(tmp_path: Path):
    env = _make_env(joker_moves=True)
    model, _ = _make_nonzero_jm_policy(env, seed=999)
    run_dir = tmp_path / "jm_test_s1"
    run_dir.mkdir()
    model_path = run_dir / "final.zip"
    model.save(str(model_path))

    import public_view as pv
    manifest = {
        "args": {
            "native": True, "obs_version": "v3", "actions": 2304, "discard_menu": True, "shop_actions": True,
            "shop_swaps": False, "max_steps": 1000, "discard_draws": 6, "reward": "v3", "shop_visit_cap": 30,
            "joker_moves": True,
        },
        "engine": {
            "route": "native", "obs_version": "v3", "v2_digest": pv.digest(),
            "jackdaw_source_commit": bn.JACKDAW_SHA, "module_sha256": "0" * 64,
        },
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest))

    spec = v3_eval.copy_spec(model_path)
    assert spec["flags"].get("joker_moves") is True
    assert spec["arm"] == "V3"

    source = {
        "model": str(model_path),
        "flags": spec["flags"],
        "trained_obs_version": "v3",
        "joker_order": True,
        "batch_size": 1,
        "fast_amx": False,
    }
    res = v3_play.run_job(("jm_test_s1", 3, 1098950), str(tmp_path / "ckpt"), "", source)
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": 1098950, "n": 3, "block": "TEST", "results": [res]}
    summary = v3_eval.summarize(data)

    assert ao_check.failures(data) == []
    c = summary["copies"]["jm_test_s1"]
    assert c["games"] == 3
    assert c["dead_ends"] == 0
    assert c["masked_taken"] == 0
    assert c["joker_order"] is not None
    assert c["joker_order"]["selfcheck_mismatch"] == 0
    assert "joker_moves" in c
    assert c["joker_moves"]["ref_overflow_total"] == 0


# -------------------------------------------------------------------------------------- 7. Review Blocker Regressions
def test_visit_cap_exit_still_allows_blind_select_move():
    """Astra blocker #2 regression: exiting Shop on the visit cap action must NOT suppress Move Joker on BlindSelect."""
    env = _make_env(joker_moves=True, shop_visit_cap=1)
    env.reset(seed=1098955)
    # Enter BlindSelect -> SelectBlind -> beat Small Blind by injecting huge chips & playing a hand -> CashOut -> Shop
    mask = env.action_masks()
    a_sel = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 2 and mask[i])
    env.step(a_sel)
    # Inject 2 jokers + high chips (299/300) so any PlayHand beats Small Blind immediately
    snap = json.loads(env.native.snapshot())
    snap["areas"]["jokers"] = [
        _make_joker_dict("j_ceremonial", 951),
        _make_joker_dict("j_joker", 952),
    ]
    snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), 953)
    snap["game"]["chips"] = 299
    env.native.inject_snapshot(json.dumps(snap))
    # Play first legal hand -> beats blind -> RoundEval -> CashOut -> Shop
    mask = env.action_masks()
    a_play = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 0 and mask[i])
    env.step(a_play)
    assert env.native.phase == "round_eval"
    mask = env.action_masks()
    a_co = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 4 and mask[i])
    obs_shop, *_ = env.step(a_co)
    assert env.native.phase == "shop"
    assert _find_move_begin(obs_shop, env.action_masks()) is not None

    # Take NextRound (action 1 == shop_visit_cap=1!) -> transitions Shop -> BlindSelect with visit_actions == 1
    mask = env.action_masks()
    a_next = next(i for i, (t, _e, _c) in enumerate(env.native.table_tuples()) if t == 6 and mask[i])
    obs_bs, *_ = env.step(a_next)
    assert env.native.phase == "blind_select"
    # Before fix, visit_actions was still 1 during enumerate() so Move Joker was wrongly suppressed!
    assert _find_move_begin(obs_bs, env.action_masks()) is not None, (
        "Shop visit cap wrongly leaked into BlindSelect and suppressed Move Joker!"
    )


@pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")
def test_fast_vecnorm_cpp_substep_aliasing_parity():
    """Astra + Opus blocker #1 regression: C++ vecnorm_step_reward + Python substep updates must stay aliased on
    `vn.returns` and match reference Python FastVecNormalize bit-for-bit across mixed substeps & episode resets."""
    import v3_train
    from stable_baselines3.common.callbacks import CallbackList

    base = v3_train.RecordingNativeVecEnv(
        [f"TRAIN1x{i}" for i in range(8)],
        **{**V3_BASE, "joker_moves": True, "threads": 2},
    )
    vn = v3_buffer.FastVecNormalize(base, norm_obs=False, norm_reward=True, gamma=0.99, clip_reward=10.0)
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            vn,
            n_steps=64,
            batch_size=64,
            n_epochs=1,
            seed=7,
            device="cpu",
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            microbatch_size=0,
            mps_hybrid=True,
            amx_actor=True,
        )
        # Encourage MoveJoker selection so we mix substep and non-substep rows in the same 64-step rollout
        with th.no_grad():
            model.policy.move_out.bias.fill_(1.5)
        model._setup_learn(total_timesteps=512, callback=None)
        # Inject 3 jokers AFTER _setup_learn (which calls vn.reset()) so MoveJoker triggers immediately!
        for i in range(8):
            snap = json.loads(base._vec.snapshot(i))
            snap["areas"]["jokers"] = [
                _make_joker_dict("j_ceremonial", 961 + i * 10),
                _make_joker_dict("j_joker", 962 + i * 10),
                _make_joker_dict("j_blueprint", 963 + i * 10),
            ]
            snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), 970 + i * 10)
            base._vec.inject_snapshot_one(i, json.dumps(snap))
        model._last_obs = base._stacked(base._vec.current_obs())
        vn.old_obs = model._last_obs

        # Run fast bound rollout (n_envs=8 -> use_cpp_vn=True!)
        cb = CallbackList([])
        cb.init_callback(model)
        buf = model.rollout_buffer
        vn.returns = np.ascontiguousarray(vn.returns, dtype=np.float64)
        ret_ref = vn.returns
        model.collect_rollouts(vn, cb, buf, 64, use_masking=True)

        assert hasattr(model, "_rollout_binding_cache"), "Expected fast bound C++ VecNormalize rollout path!"
        assert buf.substeps.any(), "Expected at least one substep row in rollout"
        assert (~buf.substeps.any(axis=1)).any(), "Expected at least one pure-C++ non-substep row in rollout"
        assert vn.returns is ret_ref, "Fast C++ VecNormalize detached vn.returns from vn_ret_ptr!"
        assert np.isfinite(vn.returns).all() and float(vn.ret_rms.count) > 64
    finally:
        vn.close()

    # Deterministic exact trace check: interleave C++ vecnorm_step_reward and in-place substep branch vs pure Python!
    amx_lib = v3_amx._load_amx_lib()
    assert amx_lib is not None
    rng = np.random.default_rng(2026)
    T, N = 80, 8
    raw_rews = rng.normal(0.5, 2.0, size=(T, N)).astype(np.float32)
    dones_all = rng.random(size=(T, N)) < 0.12
    subs_all = rng.random(size=(T, N)) < 0.15
    # Ensure both pure-C++ rows (no env substep) and mixed substep rows occur repeatedly
    subs_all[::3] = False
    subs_all[1::5, 0] = True
    # Substeps have 0 raw reward and done=False in the real env
    raw_rews[subs_all] = 0.0
    dones_all[subs_all] = False

    # Reference pure Python
    from stable_baselines3.common.running_mean_std import RunningMeanStd
    ref_rms = RunningMeanStd(shape=())
    ref_ret = np.zeros(N, dtype=np.float64)
    ref_out = np.zeros((T, N), dtype=np.float32)
    for t in range(T):
        g = np.where(subs_all[t], 1.0, 0.99)
        ref_ret = ref_ret * g + raw_rews[t]
        ref_rms.update(ref_ret)
        ref_out[t] = np.clip(raw_rews[t] / np.sqrt(ref_rms.var + 1e-8), -10.0, 10.0)
        ref_ret[dones_all[t]] = 0.0

    # Fast C++ + in-place substep path (exact code from v3_buffer.py)
    cpp_rms = RunningMeanStd(shape=())
    vn_returns = np.zeros(N, dtype=np.float64)
    vn_ret_alias = vn_returns
    rms_m = np.array(cpp_rms.mean, dtype=np.float64)
    rms_v = np.array(cpp_rms.var, dtype=np.float64)
    rms_c = np.array(cpp_rms.count, dtype=np.float64)
    cpp_out = np.zeros((T, N), dtype=np.float32)
    for t in range(T):
        rw_t = np.ascontiguousarray(raw_rews[t], dtype=np.float32)
        dn_t = np.ascontiguousarray(dones_all[t], dtype=np.uint8)
        sb_t = subs_all[t]
        if not sb_t.any():
            amx_lib.vecnorm_step_reward(
                N, rw_t.ctypes.data, dn_t.ctypes.data, vn_returns.ctypes.data,
                rms_m.ctypes.data, rms_v.ctypes.data, rms_c.ctypes.data,
                0.99, 10.0, 1e-8, 1, 1, cpp_out[t].ctypes.data,
            )
        else:
            cpp_rms.mean = rms_m.copy()
            cpp_rms.var = rms_v.copy()
            cpp_rms.count = float(rms_c)
            g_sub = np.where(sb_t, 1.0, 0.99)
            vn_returns *= g_sub
            vn_returns += rw_t
            cpp_rms.update(vn_returns)
            cpp_out[t] = np.clip(rw_t / np.sqrt(cpp_rms.var + 1e-8), -10.0, 10.0)
            vn_returns[dones_all[t]] = 0.0
            rms_m[...] = cpp_rms.mean
            rms_v[...] = cpp_rms.var
            rms_c[...] = cpp_rms.count
        assert vn_returns is vn_ret_alias

    np.testing.assert_allclose(vn_returns, ref_ret, rtol=1e-6, atol=1e-6)
    np.testing.assert_allclose(cpp_out, ref_out, rtol=1e-5, atol=1e-5)
    assert abs(float(rms_m) - float(ref_rms.mean)) < 1e-6
    assert abs(float(rms_v) - float(ref_rms.var)) < 1e-6
    assert abs(float(rms_c) - float(ref_rms.count)) < 1e-6


def test_real_action_entropy_excludes_move_and_substeps_zero_grad():
    """H_eff = (1 - p_M) * H_real: exact 0 entropy & 0 grad on PickFrom/PickTo substeps; on top-level MoveJoker states
    the bonus equals (1 - p_M) * H_real and its gradient pushes every move logit DOWN (Fix A gave it exactly 0)."""
    env = _make_env(joker_moves=True)
    _, pol = _make_nonzero_jm_policy(env, seed=404)
    buf, samples_obs, samples_mask = _collect_diverse_rollout(n_steps=48, n_envs=2)

    sub_idx = [i for i, o in enumerate(samples_obs) if o["pending"][0] <= 0.5]
    top_mv_idx = [i for i, o in enumerate(samples_obs) if o["pending"][0] > 0.5 and (o["move_refs"][:, 0] > 0.5).any()]
    assert len(sub_idx) >= 4 and len(top_mv_idx) >= 4

    def _stack(idxs):
        obs_t = {k: th.from_numpy(np.stack([samples_obs[i][k] for i in idxs])).float() for k in samples_obs[0]}
        mk_t = th.from_numpy(np.stack([samples_mask[i] for i in idxs])).bool()
        acts = th.tensor([int(np.flatnonzero(samples_mask[i])[0]) for i in idxs], dtype=th.long)
        return obs_t, mk_t, acts

    # 1. All-substep batch: entropy MUST be exact 0 with exact 0 finite gradients everywhere!
    obs_sub, mk_sub, act_sub = _stack(sub_idx[:8])
    pol.zero_grad(set_to_none=True)
    _, _, ent_sub = pol.evaluate_actions(obs_sub, act_sub, action_masks=mk_sub)
    assert th.all(ent_sub == 0.0), f"Expected 0 entropy on move substeps, got {ent_sub}"
    (-ent_sub.mean()).backward()
    for n, p in pol.named_parameters():
        if p.grad is not None:
            assert th.isfinite(p.grad).all(), f"Non-finite grad on {n}"
            assert float(p.grad.abs().max().item()) == 0.0, f"Non-zero substep entropy grad on {n}"

    # 2. Top-level MoveJoker batch: entropy == (1 - p_M) * H_real, and d(-H_eff)/d z_move > 0 on every legal move
    obs_top, mk_top, act_top = _stack(top_mv_idx[:8])
    pol._capture_raw_logits = True
    try:
        logits = pol.get_distribution(obs_top, action_masks=mk_top).distribution.logits.detach()
    finally:
        pol._capture_raw_logits = False
        pol._last_raw_logits = None
    move = th.zeros_like(mk_top)
    rows, refs = (obs_top["move_refs"][:, :, 0] > 0.5).nonzero(as_tuple=True)
    move[rows, obs_top["move_refs"][rows, refs, 1].round().long()] = True
    move &= mk_top
    real = mk_top & ~move
    p_full = th.softmax(logits, dim=-1)
    p_m = (p_full * move).sum(-1)
    q = th.softmax(logits.masked_fill(~real, -float("inf")), dim=-1)
    h_real = -(q * th.where(real, q.log(), th.zeros_like(q))).sum(-1)
    _, _, ent_top = pol.evaluate_actions(obs_top, act_top, action_masks=mk_top)
    assert th.allclose(ent_top, (1.0 - p_m) * h_real, atol=1e-5), (ent_top, (1.0 - p_m) * h_real)
    assert (ent_top > 0.0).any(), "Expected positive real-action entropy on top-level states"

    raw = pol._logits_from_latent  # gradient wrt the move logits themselves, through the same evaluate_actions path
    captured = {}

    def _hook(latent):
        out = raw(latent)
        out.retain_grad()
        captured["z"] = out
        return out

    pol._logits_from_latent = _hook
    try:
        pol.zero_grad(set_to_none=True)
        _, _, ent_top = pol.evaluate_actions(obs_top, act_top, action_masks=mk_top)
        (-ent_top.sum()).backward()
    finally:
        del pol._logits_from_latent
    g = captured["z"].grad
    assert th.isfinite(g).all()
    want_move = p_full * (1.0 - p_m).unsqueeze(-1) * h_real.unsqueeze(-1)   # d(-H_eff)/dz_k = p_k (1 - p_M) H_real
    assert th.allclose(g[move], want_move[move], atol=1e-6), (g[move], want_move[move])
    assert (g[move] > 0.0).all(), "-H_eff must push every legal move logit down"
    assert float(pol.move_out.weight.grad.abs().max()) > 0.0, "H_eff must reach the move head"

    # 3. Flag-OFF policy keeps exact standard MaskableCategorical entropy
    env_off = _make_env(joker_moves=False)
    o_off, _ = env_off.reset()
    mk_off = env_off.action_masks()
    m_off = MaskablePPO(v3_policy.V3Policy, env_off, n_steps=8, batch_size=8, seed=11, device="cpu")
    p_off = m_off.policy
    obs_t = {k: th.from_numpy(v[None]).float() for k, v in o_off.items()}
    mk_t = th.from_numpy(mk_off[None]).bool()
    a0 = th.tensor([int(np.flatnonzero(mk_off)[0])], dtype=th.long)
    _, _, e_eval = p_off.evaluate_actions(obs_t, a0, action_masks=mk_t)
    dist = p_off.get_distribution(obs_t, action_masks=mk_t)
    assert th.allclose(e_eval, dist.entropy(), atol=1e-6)


def test_metal4_trainer_parity_unfused_target_kl_and_all_substep_batch():
    """Fix A Metal 4 parity: verify unfused (target_kl != None), all-substep batch (zero NaNs, ent_loss == 0),
    and fast_tanh=True all match PyTorch CPU V3Policy."""
    if not v3_metal_train.metal_train_available():
        pytest.skip("Metal 4 trainer unavailable")
    buf_mixed, _, _ = _collect_diverse_rollout(n_steps=48, n_envs=2)
    for k in ("actions", "values", "log_probs", "advantages", "returns"):
        arr = getattr(buf_mixed, k)
        setattr(buf_mixed, k, np.ascontiguousarray(arr.swapaxes(0, 1).reshape(-1)))

    # 1. Unfused path (target_kl=10.0 exercises fused_logits_cat_ppo_fwd + fused_logits_cat_ppo_bwd!)
    env = _make_env(joker_moves=True)
    _, pol_cpu = _make_nonzero_jm_policy(env, seed=606)
    _, pol_mtl = _make_nonzero_jm_policy(env, seed=606)
    pol_mtl.load_state_dict(copy.deepcopy(pol_cpu.state_dict()))
    trainer = v3_metal_train.V3MetalTrainer(pol_mtl)
    total = buf_mixed.buffer_size * buf_mixed.n_envs
    np.random.seed(8888)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(2)]
    cpu_stats = _run_cpu_ppo_epochs(
        pol_cpu, buf_mixed, perms, batch_size=32, clip_range=0.2, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5,
    )
    np.random.seed(8888)
    mtl_res = trainer.train_epochs(
        buf_mixed, batch_size=32, n_epochs=2, clip_range=0.2, clip_range_vf=None,
        ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=10.0,
    )
    trainer.sync_weights_to_cpu()
    import math
    for i, cs in enumerate(cpu_stats):
        assert math.isclose(mtl_res["pg_losses"][i], cs["pg_loss"], rel_tol=1e-5, abs_tol=1e-5)
        assert math.isclose(mtl_res["entropy_losses"][i], cs["ent_loss"], rel_tol=1e-5, abs_tol=1e-5)
        assert math.isclose(mtl_res["value_losses"][i], cs["vf_loss"], rel_tol=1e-5, abs_tol=1e-5)
    for (n, pc), (_, pm) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
        d = float((pc.detach() - pm.detach()).abs().max().item())
        assert d < 1e-5, f"unfused target_kl weight mismatch on {n}: {d}"

    # 2. All-substep batch on BOTH fused (target_kl=None) and unfused (target_kl=10.0)
    sub_buf = copy.deepcopy(buf_mixed)
    sub_mask_flat = sub_buf.observations["pending"][..., 0] <= 0.5
    sub_coords = np.argwhere(sub_mask_flat)
    assert len(sub_coords) >= 1, "Need at least one substep row"
    t0, e0 = int(sub_coords[0, 0]), int(sub_coords[0, 1])
    for k, arr in sub_buf.observations.items():
        arr[...] = arr[t0, e0]
    sub_buf.action_masks[...] = sub_buf.action_masks[t0, e0]
    sub_buf.substeps[...] = True
    act0 = int(np.flatnonzero(sub_buf.action_masks[0, 0])[0])
    sub_buf.actions[...] = act0
    for tkl in (None, 10.0):
        _, pc2 = _make_nonzero_jm_policy(env, seed=607)
        _, pm2 = _make_nonzero_jm_policy(env, seed=607)
        pm2.load_state_dict(copy.deepcopy(pc2.state_dict()))
        tr2 = v3_metal_train.V3MetalTrainer(pm2)
        np.random.seed(9999)
        p2 = [np.random.permutation(total).astype(np.int32)]
        cs2 = _run_cpu_ppo_epochs(pc2, sub_buf, p2, batch_size=32, clip_range=0.2, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5)
        np.random.seed(9999)
        mr2 = tr2.train_epochs(
            sub_buf, batch_size=32, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=tkl,
        )
        tr2.sync_weights_to_cpu()
        assert all(x == 0.0 for x in mr2["entropy_losses"]), f"Expected exact 0 ent_loss on all-substep batch: {mr2['entropy_losses']}"
        for i, cs in enumerate(cs2):
            assert cs["ent_loss"] == 0.0
            assert math.isclose(mr2["pg_losses"][i], cs["pg_loss"], rel_tol=1e-5, abs_tol=1e-5)
        for (n, pc), (_, pm) in zip(pc2.named_parameters(), pm2.named_parameters()):
            assert th.isfinite(pm).all()
            d = float((pc.detach() - pm.detach()).abs().max().item())
            assert d < 1e-5, f"all-substep tkl={tkl} weight mismatch on {n}: {d}"


def test_real_step_budget_counting_checkpoints_and_resume(tmp_path):
    """Fix B: with --joker-moves ON, num_timesteps counts real committing game steps only,
    _total_env_steps tracks total env steps across capture/restore, and V3CheckpointPlan.due handles
    variable real-step rollouts cleanly."""
    import argparse
    import train_ppo_baseline as tpb
    import v3_train
    from stable_baselines3.common.callbacks import CallbackList

    # 1. Fast bound path (mps_hybrid=True) AND CPU fallback path (mps_hybrid=False)
    for use_mps in (True, False):
        base = v3_train.RecordingNativeVecEnv(
            [f"TRAIN1x{i}" for i in range(2)],
            **{**V3_BASE, "joker_moves": True, "threads": 1},
        )
        try:
            model = v3_buffer.V3MaskablePPO(
                v3_policy.V3Policy,
                base,
                n_steps=48,
                batch_size=48,
                n_epochs=1,
                seed=13,
                device="cpu",
                rollout_buffer_class=v3_buffer.V3RolloutBuffer,
                microbatch_size=0,
                mps_hybrid=use_mps,
                amx_actor=use_mps,
            )
            with th.no_grad():
                model.policy.move_out.bias.fill_(1.5)
            model._setup_learn(total_timesteps=500, callback=None)
            for i in range(2):
                snap = json.loads(base._vec.snapshot(i))
                snap["areas"]["jokers"] = [
                    _make_joker_dict("j_ceremonial", 861 + i * 10),
                    _make_joker_dict("j_joker", 862 + i * 10),
                    _make_joker_dict("j_blueprint", 863 + i * 10),
                ]
                snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), 870 + i * 10)
                base._vec.inject_snapshot_one(i, json.dumps(snap))
            model._last_obs = base._stacked(base._vec.current_obs())

            cb = CallbackList([])
            cb.init_callback(model)
            buf = model.rollout_buffer
            model.collect_rollouts(base, cb, buf, 48, use_masking=True)

            n_sub = int(buf.substeps.sum())
            assert n_sub > 0, f"mps={use_mps}: expected move substeps"
            assert model._total_env_steps == 96
            assert model.num_timesteps == 96 - n_sub

            # Verify capture/restore preserves both num_timesteps (real) and total_env_steps
            sched = v3_train.Schedules(3e-4, "linear", 3e-5, 0.03, "linear", 0.005, 1000)
            bun = v3_train.capture(model, sched)
            assert bun["num_timesteps"] == 96 - n_sub
            assert bun["total_env_steps"] == 96
            model._total_env_steps = 0
            v3_train.restore(model, bun)
            assert model._total_env_steps == 96
        finally:
            base.close()

    # 2. V3CheckpointPlan.due with variable real-step rollouts (aligned retention + named milestones)
    args = argparse.Namespace(keep_ckpt=2, keep_ckpt_every=1_000_000, keep_ckpt_at=(30_000_000, 60_000_000))
    plan = tpb.V3CheckpointPlan(args, rollout=8192)
    assert plan.updates is None
    # Simulate rollouts advancing by 5,300 real steps each: early recovery + 1M crossing must fire once each
    fired = []
    prev = 0
    for step in range(5300, 2_100_000, 5300):
        if plan.due(step, 0, prev):
            fired.append(step)
        prev = step
    # Early recovery (~50k = 6*8192=49152), 1M crossing, 2M crossing -> exactly 3 saves!
    early_target = plan.first * plan.rollout
    assert len(fired) == 3, f"Expected 3 milestone saves (early, 1M, 2M), got {fired}"
    assert early_target <= fired[0] < early_target + 5300
    assert fired[1] >= 1_000_000 and fired[1] < 1_000_000 + 5300
    assert fired[2] >= 2_000_000 and fired[2] < 2_000_000 + 5300
    # Named milestone crossing with variable step size
    assert plan.due(30_002_100, 0, 29_996_800) is True
    assert plan.due(30_007_400, 0, 30_002_100) is False


def test_astra_blockers_gae_callbacks_ckpt_updates_and_metal_neginf(tmp_path):
    """Regression test for all 4 Astra review blockers:
    1. Production infos_only fast path does not dispatch substep rollouts to C++ AMX GAE.
    2. CPU fallback (_super_collect) updates num_timesteps BEFORE on_step/on_rollout_end.
    3. --ckpt-updates N uses persisted _total_env_steps so rollouts with substeps never skip updates.
    4. Metal 4 distinguishes empty ent_mask from legal -INFINITY real logits (propagates NaN, fail-fast).
    """
    import argparse
    import train_ppo_baseline as tpb
    import v3_amx
    import v3_metal_train
    import v3_train

    # --- Blockers 1, 2, 3: fast infos_only path AND CPU fallback with real boundary_callback ---
    for use_mps in (True, False):
        base = v3_train.RecordingNativeVecEnv(
            [f"TRAIN1x{i}" for i in range(2)],
            **{**V3_BASE, "joker_moves": True, "threads": 1},
        )
        try:
            n_steps = 48
            rollout = n_steps * 2
            model = v3_buffer.V3MaskablePPO(
                v3_policy.V3Policy,
                base,
                n_steps=n_steps,
                batch_size=rollout,
                n_epochs=1,
                seed=29,
                device="cpu",
                rollout_buffer_class=v3_buffer.V3RolloutBuffer,
                microbatch_size=0,
                mps_hybrid=use_mps,
                amx_actor=use_mps,
            )
            with th.no_grad():
                model.policy.move_out.bias.fill_(1.5)

            plan = tpb.V3CheckpointPlan(
                argparse.Namespace(keep_ckpt=0, ckpt_updates=1), rollout=rollout
            )
            assert plan.updates == 1
            sched = v3_train.Schedules(3e-4, "linear", 3e-5, 0.03, "linear", 0.005, 500)
            saved_steps: list[int] = []
            ckpt_dir = tmp_path / f"ckpt_mps_{int(use_mps)}"
            cb = v3_train.boundary_callback(
                ckpt_dir,
                sched,
                lambda t, prev_t=None, env_t=None, prev_env_t=None: plan.due(t, 0, prev_t, env_t, prev_env_t),
                deadline=None,
                on_save=lambda t, _d: saved_steps.append(t),
            )
            _, cb_wrapped = model._setup_learn(total_timesteps=rollout * 2, callback=cb)
            cb_wrapped.on_training_start(locals(), globals())
            for i in range(2):
                snap = json.loads(base._vec.snapshot(i))
                snap["areas"]["jokers"] = [
                    _make_joker_dict("j_ceremonial", 911 + i * 10),
                    _make_joker_dict("j_joker", 912 + i * 10),
                    _make_joker_dict("j_blueprint", 913 + i * 10),
                ]
                snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), 920 + i * 10)
                base._vec.inject_snapshot_one(i, json.dumps(snap))
            model._last_obs = base._stacked(base._vec.current_obs())

            buf = model.rollout_buffer
            model.collect_rollouts(base, cb_wrapped, buf, n_steps, use_masking=True)

            n_sub = int(buf.substeps.sum())
            assert n_sub > 0, f"mps={use_mps}: expected move substeps"
            expected_real = rollout - n_sub
            assert model._total_env_steps == rollout
            assert model.num_timesteps == expected_real
            # Blocker 2: callback.num_timesteps and post-rollout schedule reflect exact real steps
            assert cb.num_timesteps == expected_real
            assert abs(float(model.ent_coef) - sched.ent_at(expected_real)) < 1e-12

            # Blocker 1: advantages & returns match Python substep-aware GAE (gamma=lambda=1 on substeps)
            adv_actual = buf.advantages.copy()
            ret_actual = buf.returns.copy()
            with th.no_grad():
                last_vals = model.policy.predict_values(
                    v3_buffer.obs_as_tensor(model._last_obs, model.device)
                )
            buf.compute_returns_and_advantage(last_values=last_vals, dones=model._last_episode_starts)
            np.testing.assert_allclose(adv_actual, buf.advantages, rtol=0, atol=1e-5)
            np.testing.assert_allclose(ret_actual, buf.returns, rtol=0, atol=1e-5)

            # Defensive guard: v3_amx.compute_gae must refuse buffers containing substeps
            if use_mps and v3_amx.amx_actor_available():
                with pytest.raises(ValueError, match="substeps"):
                    v3_amx.compute_gae(v3_amx._load_amx_lib(), buf, last_vals, model._last_episode_starts)

            # Blocker 3: next rollout boundary must fire --ckpt-updates 1 save under exact real step count
            cb_wrapped.on_rollout_start()
            assert saved_steps == [expected_real], f"mps={use_mps}: expected save at {expected_real}, got {saved_steps}"
            assert (ckpt_dir / f"ppo_{expected_real}_steps.zip").exists()
            assert (ckpt_dir / f"ppo_{expected_real}_steps.resume.pkl").exists()
        finally:
            base.close()

    # Unit check for explicit --ckpt-updates 1 across multiple variable real-step rollouts
    plan_u1 = tpb.V3CheckpointPlan(argparse.Namespace(keep_ckpt=0, ckpt_updates=1), rollout=8192)
    assert plan_u1.due(5300, 0, 0, 8192, 0) is True
    assert plan_u1.due(10600, 0, 5300, 16384, 8192) is True
    plan_u2 = tpb.V3CheckpointPlan(argparse.Namespace(keep_ckpt=0, ckpt_updates=2), rollout=8192)
    assert plan_u2.due(5300, 0, 0, 8192, 0) is False
    assert plan_u2.due(10600, 0, 5300, 16384, 8192) is True

    # --- Blocker 4: Metal legal -INFINITY real logits with finite selected Move Joker logit ---
    if not v3_metal_train.metal_train_available():
        return
    base = v3_train.RecordingNativeVecEnv(
        ["TRAIN1x0"], **{**V3_BASE, "joker_moves": True, "threads": 1}
    )
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            base,
            n_steps=4,
            batch_size=4,
            n_epochs=1,
            ent_coef=0.03,
            seed=31,
            device="cpu",
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            microbatch_size=0,
            mps_hybrid=False,
        )
        obs = base.reset()
        snap = json.loads(base._vec.snapshot(0))
        snap["areas"]["jokers"] = [
            _make_joker_dict("j_ceremonial", 951),
            _make_joker_dict("j_joker", 952),
        ]
        snap["sim"]["next_sort_id"] = max(int(snap["sim"]["next_sort_id"]), 960)
        base._vec.inject_snapshot_one(0, json.dumps(snap))
        obs = base._stacked(base._vec.current_obs())
        mask = np.asarray(base.action_masks(), dtype=bool)
        # Verify row has Move Joker legal AND at least one real legal action
        mv_refs = obs["move_refs"][0]
        mv_idx = int(mv_refs[0, 1])
        assert mv_refs[0, 0] > 0.5 and mask[0, mv_idx]
        real_legal = np.flatnonzero(mask[0])
        real_legal = real_legal[real_legal != mv_idx]
        assert len(real_legal) > 0

        # Construct a 4-row buffer where selected action is Move Joker (finite logit)
        # and every real legal action has -inf logit via action_net.bias
        buf = model.rollout_buffer
        buf.reset()
        for _ in range(4):
            buf.add(
                obs,
                np.array([[mv_idx]], dtype=np.int64),
                np.array([0.0], dtype=np.float32),
                np.array([True], dtype=bool),
                th.zeros(1),
                th.zeros(1),
                action_masks=mask,
                _substep=np.array([False], dtype=bool),
            )
        buf.advantages[:] = 1.0
        buf.returns[:] = 0.0
        with th.no_grad():
            model.policy.action_net.bias[real_legal] = float("-inf")
            model.policy.move_out.bias.fill_(0.0)

        # CPU reference must produce NaN entropy
        obs_t = {k: th.as_tensor(v, dtype=th.float32) for k, v in obs.items()}
        _, _, cpu_ent = model.policy.evaluate_actions(
            obs_t,
            th.tensor([mv_idx], dtype=th.long),
            action_masks=th.as_tensor(mask, dtype=th.bool),
        )
        assert not th.isfinite(cpu_ent).all(), f"Expected nonfinite CPU entropy, got {cpu_ent}"

        # Metal fused AND unfused must both fail-fast (raise FloatingPointError) instead of silently succeeding
        for tkl in (None, 0.05):
            trainer = v3_metal_train.V3MetalTrainer(model.policy)
            with pytest.raises(FloatingPointError, match="ent_loss"):
                trainer.train_epochs(
                    buf,
                    batch_size=4,
                    n_epochs=1,
                    clip_range=0.2,
                    clip_range_vf=None,
                    ent_coef=0.03,
                    vf_coef=0.5,
                    max_grad_norm=0.5,
                    normalize_advantage=True,
                    target_kl=tkl,
                )
    finally:
        base.close()



