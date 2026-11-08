"""Stage 1 step 2 seams (jackdaw 0.2.3, py-rust023): the project's settings patch the CompatGymEnv copy, not upstream.

set_action_space rebinds both _jw.MAX_ACTIONS and _jw._MASK_TABLE (upstream's action_masks reads both; F2), and back;
set_combo_budget and install_full_card_table change the copy's globals and leave upstream's alone (F1);
install_fast_enumeration stays a documented no-op (upstream caches its own card actions)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import compat_env as ce  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

_jw = ce._jw  # noqa: SLF001


def _to_hand(env):
    env.step(next(i for i, a in enumerate(env._action_table) if a.action_type == 2))  # SelectBlind  # noqa: SLF001


@pytest.mark.parametrize("n", [640, 500])
def test_set_action_space_rebinds_mask_table(n):
    env = bw.make_base_env(actions=n)
    assert env.action_space.n == n and _jw.MAX_ACTIONS == n and _jw._MASK_TABLE.shape == (n + 1, n)  # noqa: SLF001
    env.reset(seed=710001)
    assert len(env.action_masks()) == n
    _to_hand(env)
    m = env.action_masks()
    assert len(m) == n and m.sum() == len(env._action_table)  # noqa: SLF001


def test_640_then_500_restores_both():
    bw.make_base_env(actions=640)
    env = bw.make_base_env(actions=500)
    assert _jw.MAX_ACTIONS == 500 and _jw._MASK_TABLE.shape == (501, 500)  # noqa: SLF001
    env.reset(seed=710002)
    assert env.action_masks().shape == (500,)


def test_combo_budget_patches_the_copy_only():
    up = _jw.CARD_COMBO_BUDGET
    bw.set_combo_budget(False)
    assert ce.CARD_COMBO_BUDGET == 200 and _jw.CARD_COMBO_BUDGET == up
    bw.set_combo_budget(True)
    assert ce.CARD_COMBO_BUDGET == 218 and _jw.CARD_COMBO_BUDGET == up


def test_full_card_table_patches_the_copy_only():
    up = _jw._card_actions  # noqa: SLF001
    bw.install_full_card_table()
    assert ce._card_actions is ce._unfiltered_card_actions  # noqa: SLF001
    assert _jw._card_actions is up  # noqa: SLF001


def test_full_table_is_every_combo_in_order_and_legacy_drops():
    """test_full_combo_table.py on 0.2.3 (seeds moved off the panel)."""
    from itertools import combinations
    env = bw.make_base_env(full_combos=True)
    env.reset(seed=710001)
    _to_hand(env)
    plays = [tuple(a.card_target) for a in env._action_table if a.action_type == 0]  # noqa: SLF001
    assert plays == [c for k in range(1, 6) for c in combinations(range(8), k)]
    assert len(env._action_table) == 452  # noqa: SLF001
    env = bw.make_base_env(full_combos=False)
    env.reset(seed=710001)
    _to_hand(env)
    assert sum(a.action_type == 0 for a in env._action_table) == 200  # noqa: SLF001
    bw.make_base_env()


def test_make_base_env_is_the_compat_env_on_the_python_table_path():
    env = bw.make_base_env()
    assert isinstance(env, ce.CompatGymEnv) and env._core is None  # noqa: SLF001
    assert env.max_free_moves is None and env.on_refusal == "raise"
    assert isinstance(env._inner._adapter, ce.PyAdapter)  # noqa: SLF001


def test_fast_enumeration_is_a_no_op():
    before = (_jw._card_combos, _jw.FactoredAction)  # noqa: SLF001
    bw.install_fast_enumeration()
    assert (_jw._card_combos, _jw.FactoredAction) == before  # noqa: SLF001


def test_seeded_reset_reseeds_the_numpy_table_generator_and_unseeded_keeps_it():
    env = bw.make_base_env()
    env.reset(seed=710003)
    assert env._np_rng.bit_generator.state == np.random.default_rng(710003).bit_generator.state  # noqa: SLF001
    g = env._np_rng  # noqa: SLF001
    env.reset()
    assert env._np_rng is g  # noqa: SLF001
