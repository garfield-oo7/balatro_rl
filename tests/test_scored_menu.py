"""The scored menu must put the right score on the right action slot, leave the game untouched,
and the bias-head policy must survive save/load (notebook entry 19)."""
import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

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


def _live_snapshot(raw: dict):
    hl = raw["hand_levels"]
    levels = {ht: (h.level, h.chips, h.mult, h.played, h.played_this_round, h.visible) for ht, h in hl._hands.items()}  # noqa: SLF001
    cards = [(c.center_key, repr(getattr(c, "ability", None)), repr(getattr(c, "edition", None)), getattr(c, "seal", None),
              getattr(c, "vampired", None), getattr(c, "lucky_trigger", None)) for c in raw["hand"]]
    blind = (getattr(raw["blind"], "triggered", None), getattr(raw["blind"], "chips", None))
    return levels, cards, blind


def test_scoring_for_the_observation_never_writes_to_the_live_game():
    """Entry 19: score_hand's record_play, The Arm, Space Joker, blind.triggered, Vampire and Midas
    Mask wrote through the hand summary's shallow view into the real game from run05 on."""
    from jackdaw.engine.card_factory import create_joker

    from hand_features import compute_menu, compute_features, score_structural
    for jokers in ([], ["j_midas_mask", "j_vampire", "j_space", "j_supernova"]):
        env, _ = _menu_env(100002)
        raw = env.raw_state
        raw["jokers"] = [create_joker(k) for k in jokers]
        before = _live_snapshot(raw)
        for _ in range(3):
            sc = score_structural(raw, env._phase())  # noqa: SLF001
            compute_features(raw, env._phase(), sc)  # noqa: SLF001
            compute_menu(env.action_table, sc)
        assert _live_snapshot(raw) == before, jokers


def test_exhaustive_scores_do_not_depend_on_scoring_order():
    from jackdaw.engine.card_factory import create_joker
    env, _ = _menu_env(100004)
    raw = env.raw_state
    raw["jokers"] = [create_joker("j_supernova")]
    gs = prepare_state(raw)
    combo = tuple(range(5))
    assert len({score_combo(gs, combo) for _ in range(4)}) == 1


def test_honest_policy_starts_at_run06_scale_trains_all_three_weights_and_reloads(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv

    from evaluate import make_env
    from scored_menu import ScoredMenuPolicy

    model = MaskablePPO(ScoredMenuPolicy, DummyVecEnv([lambda: make_env(honest_menu=True)]), n_steps=64, batch_size=64, n_epochs=1, seed=0, verbose=0)
    w0 = model.policy.menu_weights.detach().clone()
    assert w0.tolist() == [0.5, 0.5, 0.0] and not hasattr(model.policy, "menu_weight")
    assert any(p is model.policy.menu_weights for g in model.policy.optimizer.param_groups for p in g["params"])
    model.learn(128)
    assert (model.policy.menu_weights.detach()[:2] != w0[:2]).all()   # no face-down card in 128 Ante 1 steps, so w_hidden waits
    import torch as th
    env, obs = _menu_env(100004)
    honest_env = make_env(honest_menu=True)
    obs, _ = honest_env.reset(seed=100004)
    obs, *_ = honest_env.step(next(i for i, a in enumerate(honest_env.action_table) if a.action_type == ActionType.SelectBlind))
    slot = int(np.flatnonzero(honest_env.action_masks())[0])
    obs["menu_hidden"][slot] = 1.0
    t, _ = model.policy.obs_to_tensor(obs)
    model.policy.zero_grad()
    _, logp, _ = model.policy.evaluate_actions(t, th.tensor([slot]), action_masks=honest_env.action_masks()[None])
    logp.sum().backward()
    assert model.policy.menu_weights.grad[2] != 0                      # the hidden flag reaches its weight
    model.save(str(tmp_path / "h.zip"))
    loaded = MaskablePPO.load(str(tmp_path / "h.zip"), device="cpu")
    assert loaded.policy.menu_weights.detach().tolist() == model.policy.menu_weights.detach().tolist()


def test_run06_still_loads_with_the_single_weight_head():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(ROOT / "runs" / "run06_s1" / "final.zip"), device="cpu")
    assert not model.policy.honest and abs(float(model.policy.menu_weight) - 8.4) < 1.0
