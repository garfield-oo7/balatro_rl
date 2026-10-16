"""The scored menu must put the right score on the right action slot, leave the game untouched,
and the bias-head policy must survive save/load (notebook entry 19)."""
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from diagnose_hand_play import prepare_state, score_combo  # noqa: E402
from hand_features import MENU_SIZE, HandSummaryWrapper  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def _menu_env(seed: int):
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="MENU")), scored_menu=True)
    obs, _ = env.reset(seed=seed)
    sel = next(i for i, a in enumerate(env.action_table) if a.action_type == ActionType.SelectBlind)
    obs, *_ = env.step(sel)
    return env, obs


def test_menu_slots_match_the_exhaustive_scorer_and_argmax_is_the_best_play():
    for seed in (100000, 100001, 100002, 100003, 100004, 100005):
        env, obs = _menu_env(seed)
        menu, table = obs["menu"], env.action_table
        gs = prepare_state(env.raw_state)
        need = int(gs["blind"].chips) - int(gs.get("chips", 0))
        nonzero = np.flatnonzero(menu)
        assert len(nonzero) >= 2, seed
        for i in nonzero:                                     # each scored slot is a PlayHand with the right score
            fa = table[i]
            assert fa.action_type == ActionType.PlayHand
            assert abs(menu[i] - min(3.0, score_combo(gs, tuple(fa.card_target)) / need)) < 1e-5, (seed, i)
        hand = gs["hand"]
        best = max(score_combo(gs, c) for n in range(1, 6) for c in combinations(range(len(hand)), n))
        assert abs(menu.max() - min(3.0, best / need)) < 1e-5, (seed, menu.max(), best, need)


def test_menu_is_zero_outside_hand_play_and_in_the_observation_space():
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="MENU")), scored_menu=True)
    obs, _ = env.reset(seed=100001)                           # blind_select phase
    assert obs["menu"].shape == (MENU_SIZE,) and obs["menu"].sum() == 0.0
    assert env.observation_space.contains(obs)


def test_menu_wrapper_leaves_the_game_unchanged():
    def trace(menu: bool):
        base = RunWrapper(make_base_env(seed_prefix="LOCK"))
        env = HandSummaryWrapper(base, scored_menu=True) if menu else base
        rng = np.random.default_rng(7)
        env.reset(seed=100003)
        out = []
        for _ in range(120):
            a = int(rng.choice(np.flatnonzero(env.action_masks())))
            _, r, term, trunc, _ = env.step(a)
            rs = base.raw_state
            out.append((a, r, base._phase(), rs.get("chips"), rs.get("dollars"), len(rs.get("hand") or [])))  # noqa: SLF001
            if term or trunc:
                break
        return out
    assert trace(False) == trace(True)


SAVE_LOAD = r"""
import sys, numpy as np
sys.path.insert(0, sys.argv[1])
from sb3_contrib import MaskablePPO
from evaluate import make_env
env = make_env(scored_menu=True)
model = MaskablePPO.load(sys.argv[2], device="cpu")
obs, _ = env.reset(seed=100002)
acts = []
for _ in range(40):
    a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
    acts.append(int(a)); obs, _, te, tr, _ = env.step(int(a))
    if te or tr: break
print(",".join(map(str, acts)), float(model.policy.menu_weight))
"""


def test_policy_trains_the_menu_weight_and_survives_save_load(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    env = DummyVecEnv([lambda: make_env(scored_menu=True)])
    model = MaskablePPO(ScoredMenuPolicy, env, n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0)
    assert any(p is model.policy.menu_weight for g in model.policy.optimizer.param_groups for p in g["params"])
    w0 = float(model.policy.menu_weight)
    model.learn(128)
    assert float(model.policy.menu_weight) != w0             # the gradient reaches w
    path = tmp_path / "m.zip"
    model.save(str(path))
    script = tmp_path / "load.py"
    script.write_text(SAVE_LOAD)
    runs = [subprocess.run([sys.executable, str(script), str(ROOT / "scripts"), str(path)], capture_output=True, text=True, check=True).stdout
            for _ in range(2)]
    assert runs[0] == runs[1]
    assert abs(float(runs[0].split()[-1]) - float(model.policy.menu_weight)) < 1e-6


def test_bias_head_makes_a_dominant_weight_play_the_menu_argmax():
    import torch as th
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    model = MaskablePPO(ScoredMenuPolicy, DummyVecEnv([lambda: make_env(scored_menu=True)]), seed=0, verbose=0)
    with th.no_grad():
        model.policy.menu_weight.fill_(1000.0)
    env, obs = _menu_env(100004)
    a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
    assert int(a) == int(np.argmax(obs["menu"]))
