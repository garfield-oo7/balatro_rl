"""run08's training env (scripts/shop_in_loop.py): the agent never observes a shop phase; a game
driven through the wrapper is the game scripted_shop.play_seed plays at evaluation (same shop
visits, purchases, blinds, total reward); a controller failure ends the episode as a dead end; the
pool changes nothing; run07's network loads on the wrapped env; training seeds stay off the panel."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import scripted_shop as ss  # noqa: E402
from evaluate import make_env  # noqa: E402
from shop_in_loop import ScriptedShopWrapper  # noqa: E402
from test_scripted_shop import MODEL, needs_model  # noqa: E402

TIMING = ("valuation_seconds", "decision_seconds")


def _visits(ctrl):
    from dataclasses import asdict
    return [{k: ("nan" if isinstance(v, float) and math.isnan(v) else v) for k, v in asdict(vis).items() if k not in TIMING} for vis in ctrl.visits]


def _wrapped_game(model, seed, pool=0, max_steps=600):
    env = ScriptedShopWrapper(make_env(honest_menu=True, max_steps=max_steps), index=0, pool=pool)
    obs, _ = env.reset(seed=seed)
    total, done, info, phases = 0.0, False, {}, set()
    while not done:
        phases.add(env._phase())  # noqa: SLF001
        a = int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0])
        obs, r, term, trunc, info = env.step(a)
        total += r
        done = term or trunc
    out = (info, total, phases, _visits(env.ctrl), list(env.ctrl.interest), [ss.item(j)[0] for j in env.raw_state.get("jokers") or []])
    env.close()
    return out


def _play_seed_game(model, seed):
    """scripted_shop.play_seed's loop with the reward summed (the evaluation path)."""
    env, ctrl = make_env(honest_menu=True), ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    total, done, steps = 0.0, False, 0
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        d = ctrl.act(raw, phase, mask, table)
        a, rule = d if d is not None else (int(model.predict(obs, action_masks=mask, deterministic=True)[0]), "")
        ctrl.record_action(raw, phase, table[a], rule)
        obs, r, term, trunc, info = env.step(a)
        total += r
        steps += 1
        done = term or trunc
    return info, total, steps, _visits(ctrl), list(ctrl.interest), [ss.item(j)[0] for j in env.raw_state.get("jokers") or []]


@needs_model
def test_wrapped_game_is_the_evaluation_game_and_the_agent_never_sees_a_shop():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    for seed in (200000, 200001, 200002):
        info, total, phases, visits, interest, jokers = _wrapped_game(model, seed)
        e_info, e_total, e_steps, e_visits, e_interest, e_jokers = _play_seed_game(model, seed)
        assert not phases & set(ss.SHOP_PHASES)
        assert info["run/blinds_beaten"] == e_info["run/blinds_beaten"]
        assert info["run/agent_steps"] + info["shop/scripted_steps"] == e_steps
        assert (visits, interest, jokers) == (e_visits, e_interest, e_jokers)
        # wrapper note 8: scripted steps cost nothing in training; play_seed (evaluation) still pays -0.02 for each
        assert math.isclose(total, e_total + 0.02 * info["shop/scripted_steps"], abs_tol=1e-9)
        assert info["shop/visits"] == len(e_visits) and info["shop/fallbacks"] == 0
        row = ss.play_seed(make_env(honest_menu=True), model, ss.ShopController("C"), seed)   # the real evaluation function
        assert (row["blinds"], row["steps"], row["jokers_at_end"].split(), row["interest"]) == (
            info["run/blinds_beaten"], e_steps, jokers, " ".join(map(str, interest)))


@needs_model
def test_the_pool_changes_nothing_in_the_wrapped_game():
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(MODEL), device="cpu")
    serial = _wrapped_game(model, 200003)
    pooled = _wrapped_game(model, 200003, pool=2)
    assert ss.Valuation.pool is None                    # closed with the env
    assert serial[0]["run/blinds_beaten"] == pooled[0]["run/blinds_beaten"]
    assert serial[1:] == pooled[1:]


@pytest.mark.parametrize("broken", [None, (None, "leave")])
def test_a_controller_failure_ends_the_episode_as_a_dead_end(broken):
    """No decision, or a rule whose action is missing (first(NEXT_ROUND) is None), ends the episode
    through RunWrapper's dead-end path instead of crashing a training worker."""
    from honest_view import score_bounds
    from jackdaw.env import ActionType
    for seed in range(200000, 200020):                   # a seed where best-bound play clears the first blind
        env = ScriptedShopWrapper(make_env(honest_menu=True), index=0)
        env.ctrl.act = lambda *a, **k: broken            # a broken controller
        env.reset(seed=seed)
        done, info = False, {}
        while not done:
            table, mask = env.action_table, env.action_masks()
            if env._phase() == "selecting_hand":  # noqa: SLF001
                combo = max(score_bounds(env.raw_state, "selecting_hand")[1], key=lambda t: t[1])[0]
                a = next(i for i, fa in enumerate(table) if mask[i] and fa.action_type == ActionType.PlayHand and tuple(fa.card_target) == combo)
            else:
                a = next(i for i, fa in enumerate(table) if mask[i] and fa.action_type in (ActionType.SelectBlind, ActionType.CashOut))
            _, _, term, trunc, info = env.step(a)
            done = term or trunc
        if info["run/blinds_beaten"] > 0:
            assert "run/dead_end" in info and trunc and info["shop/fallbacks"] == 1
            return
    raise AssertionError("no seed reached a shop")


def test_a_random_policy_never_sees_a_shop_and_episodes_end_with_counts():
    env = ScriptedShopWrapper(make_env(honest_menu=True, max_steps=80), index=3)
    rng = np.random.default_rng(1)
    for _ in range(3):
        obs, _ = env.reset()
        done = False
        while not done:
            assert env._phase() not in ss.SHOP_PHASES  # noqa: SLF001
            obs, r, term, trunc, info = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
            done = term or trunc
        assert {"run/blinds_beaten", "shop/visits", "shop/scripted_steps", "run/agent_steps"} <= set(info)


@needs_model
def test_run07_network_loads_on_the_wrapped_env():
    from sb3_contrib import MaskablePPO
    env = ScriptedShopWrapper(make_env(honest_menu=True))
    model = MaskablePPO.load(str(MODEL), env=env, device="cpu")       # SB3 checks the spaces against the env
    obs, _ = env.reset(seed=200000)
    a = int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0])
    assert env.action_masks()[a]


def test_training_seeds_stay_off_the_panel():
    """Drive the training env factory's real resets and record the game seed jackdaw receives: the
    first reset (SB3 passes seed + k) and later ones (TRAIN<k>_<n>) never hit a panel seed."""
    import train_ppo_baseline as tpb
    panel = {str(s) for s in range(100_000, 100_300)}
    for seed in (1, 2, 3):
        for k in (0, 7):
            env = tpb.make_env(k, True, 600, wrapped=True, honest_menu=True, shop="C")()
            inner = env.unwrapped._inner  # noqa: SLF001
            seen, orig = [], inner.reset
            inner.reset = lambda **kw: (seen.append(str(kw.get("seed", f"{inner._seed_prefix}_{inner._episode_count}"))), orig(**kw))[1]  # noqa: SLF001
            env.reset(seed=seed + k)
            env.reset()
            env.reset()
            assert seen == [str(seed + k), f"TRAIN{k}_1", f"TRAIN{k}_2"], seen
            assert not set(seen) & panel
