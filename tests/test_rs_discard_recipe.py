"""Stage 2 step 8 on jackdaw 0.2.3 (py-rust023): the menu part of 42404f6's test_run10_recipe.py, ported (slots,
purity, guard; zero outside hand play; cost; the 640-wide action space; the training seed in the deal prefix, read
from the hand; the five-weight head), and scripts/discard_fixture.py on Rust against the committed
tests/fixtures/discard_menu.pkl (recorded on 42404f6 at 6cf8a0b), random part (seeds 11-40), bit for bit.
"Discard left" is 42404f6's stale top-level value, the wrapper's memo (`env.memo`). Game seeds 757601-757699 where the
originals used 3, 5, 11-13 and 21 (non-panel; the fixture keeps its own 11-40)."""
from __future__ import annotations

import pickle
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

import test_rs_feat_support as F

ROOT = Path(__file__).resolve().parent.parent
rs = F.rs
from balatro_wrappers import make_base_env  # noqa: E402
from discard_menu import DISCARD_TYPE, compute_discard_menu  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402
from honest_view import score_bounds  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "discard_menu.pkl"


def _walk_hand_states(env, seed, check, want=6):
    """Random legal play; `check(obs)` at each hand-play state with a discard left (the memo), while the state is
    live."""
    rng = np.random.default_rng(seed)
    obs, _ = env.reset(seed=seed)
    n, done = 0, False
    while not done and n < want:
        if env._phase() == PLAYING_PHASE and env.memo.get(0) > 0:  # noqa: SLF001
            check(obs)
            n += 1
        obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        done = term or trunc


def test_discard_menu_sits_on_discard_slots_is_pure_and_leaves_the_game_alone():
    env = make_env(discard_menu=True)
    assert set(env.observation_space.spaces) >= {"menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"}
    seen = {"nonzero": 0}

    def check(obs):
        cache, table = env.cache, env.action_table
        p, r = obs["menu_discard"], obs["menu_discard_ratio"]
        assert p.shape == (500,) and r.shape == (500,) and p.min() >= 0 and p.max() <= 1 and r.min() >= 0 and r.max() <= 3
        for i in np.flatnonzero(p + r):
            assert int(table[i].action_type) == DISCARD_TYPE
        if obs["menu"].max() >= 1.0:
            assert not (p + r).any()
        seen["nonzero"] += int((p + r).any())
        bounds = score_bounds(cache, PLAYING_PHASE)
        with rs.score_guard(cache):                      # the live game must not change (entry 19)
            p2, r2 = compute_discard_menu(cache, PLAYING_PHASE, bounds, table, 500, memo=env.memo)
        assert np.array_equal(p, p2) and np.array_equal(r, r2)

    for seed in (757601, 757602, 757603):
        _walk_hand_states(env, seed, check)
    assert seen["nonzero"] >= 3


def test_discard_menu_guard_holds_with_the_guard_on():
    """The same walk with the process-wide guard on: every board build and preview inside the menu is checked."""
    prev = rs.set_guard(True)
    try:
        env = make_env(discard_menu=True)
        hits = []
        _walk_hand_states(env, 757604, lambda obs: hits.append(bool(obs["menu_discard_ratio"].any())), want=4)
        assert hits
    finally:
        rs.set_guard(prev)


def test_discard_menu_is_zero_outside_hand_play_and_without_discards():
    env = make_env(discard_menu=True)
    obs, _ = env.reset(seed=757605)                           # blind select
    assert not obs["menu_discard"].any() and not obs["menu_discard_ratio"].any()
    assert not compute_discard_menu(env.cache, "shop", None, env.action_table, 500, memo=env.memo)[0].any()
    obs = F.to_hand(env)                                       # first hand: the memo is absent, so the menu is zero
    assert env.memo.value is None and env.cache.game.discards_left > 0
    assert not obs["menu_discard"].any() and not obs["menu_discard_ratio"].any()


def test_discard_menu_memo_control():
    """Control: the same first-hand state with the memo set to the live counter gives a menu where no play clears."""
    env = make_env(discard_menu=True)
    for seed in range(757606, 757626):
        env.reset(seed=seed)
        obs = F.to_hand(env)
        if obs["menu"].max() >= 1.0:
            continue
        cache = env.cache
        p, r = compute_discard_menu(cache, PLAYING_PHASE, score_bounds(cache, PLAYING_PHASE), env.action_table, 500,
                                    memo=cache.game.discards_left)
        assert r.any() and not obs["menu_discard_ratio"].any()
        return
    pytest.fail("no first hand without a clearing play in 20 seeds")


def test_discard_menu_cost_is_reported():
    env = make_env(discard_menu=True)
    times = []

    def check(obs):
        cache, table = env.cache, env.action_table
        bounds = score_bounds(cache, PLAYING_PHASE)
        t0 = time.perf_counter()
        compute_discard_menu(cache, PLAYING_PHASE, bounds, table, 500, memo=env.memo)
        times.append(time.perf_counter() - t0)

    _walk_hand_states(env, 757621, check, want=8)
    assert times and max(times) < 2.0, max(times)


def test_action_space_can_be_640_wide_and_the_menus_follow():
    env = make_env(honest_menu=True, actions=640)
    assert env.action_space.n == 640 and env.observation_space["menu"].shape == (640,)
    obs, _ = env.reset(seed=757603)
    assert env.action_masks().shape == (640,) and obs["menu"].shape == (640,)
    env.step(int(np.flatnonzero(env.action_masks())[0]))
    assert env.action_masks().shape == (640,)
    make_base_env(actions=500)                                   # restore the process-wide default for the other tests


def test_seed_in_prefix_deals_different_games_to_different_seeds():
    from train_ppo_baseline import make_env as train_make_env
    hands = []
    for seed in (1, 2):
        env = train_make_env(0, True, 600, True, honest_menu=True, seed_prefix=f"TRAIN{seed}x")()
        env.reset()
        inner = env.unwrapped._inner  # noqa: SLF001
        assert inner._seed_prefix == f"TRAIN{seed}x0" and "TRAIN" in inner._seed_prefix  # noqa: SLF001
        env.step(int(np.flatnonzero(env.action_masks())[0]))     # select the blind: a hand is dealt
        hands.append([(str(c.suit), c.rank) for c in env.cache.hand])
    assert hands[0] != hands[1]
    same = train_make_env(0, True, 600, True, honest_menu=True)()
    same.reset()
    assert same.unwrapped._inner._seed_prefix == "TRAIN0"  # noqa: SLF001


LOAD = """
import sys; sys.path.insert(0, sys.argv[1])
from sb3_contrib import MaskablePPO
m = MaskablePPO.load(sys.argv[2], device="cpu")
print(m.policy.menu_weights.detach().tolist(), m.policy.menu_keys)
"""


def test_five_weight_head_trains_and_reloads(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from scored_menu import ScoredMenuPolicy
    env = DummyVecEnv([lambda: make_env(discard_menu=True)])
    m = MaskablePPO(ScoredMenuPolicy, env, n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0)
    assert m.policy.menu_weights.detach().tolist() == [0.5, 0.5, 0.0, 0.0, 0.0] and len(m.policy.menu_keys) == 5
    m.learn(128)
    path = tmp_path / "m.zip"
    m.save(str(path))
    script = tmp_path / "load.py"
    script.write_text(LOAD)
    out = subprocess.run([sys.executable, str(script), str(ROOT / "scripts"), str(path)], capture_output=True, text=True,
                         check=True).stdout
    assert "menu_discard_ratio" in out and out.count(",") >= 4


@pytest.mark.skipif(not FIXTURE.exists(), reason=f"{FIXTURE} missing")
def test_discard_fixture_random_part_bit_equal_on_rust():
    """scripts/discard_fixture.py `check --panel-seeds 0` on Rust: the 133 random-part states (seeds 11-40), arrays and
    every draw, equal to 42404f6's committed fixture. Control: the walk one seed short is refused."""
    cmd = [sys.executable, str(ROOT / "scripts" / "discard_fixture.py"), "check", "--code-dir", str(ROOT / "scripts"),
           "--fixture", str(FIXTURE), "--panel-seeds", "0"]
    out = subprocess.run(cmd, capture_output=True, text=True)
    assert out.returncode == 0 and "IDENTICAL: all 133 states" in out.stdout, out.stdout + out.stderr
    ref = pickle.load(open(FIXTURE, "rb"))
    assert sum(s["tag"].startswith("random ") for s in ref["states"]) == 133
    bad = subprocess.run(cmd + ["--random-seeds", "29"], capture_output=True, text=True)       # one seed short
    assert bad.returncode == 1 and "MISMATCH" in bad.stdout
