"""Stage 1 C1 and T9 (jackdaw 0.2.3, py-rust023).

C1 cap tape: with max_free_moves=None more than 10 free moves in a row stay legal, as on 42404f6 (which had no cap);
upstream's default (10) would drop them. Refusal tape: a Cerulean Bell combo without the forced card, on the unfiltered
table, raises out of `step` with the run unchanged, as 42404f6 raised its own IllegalActionError (the behaviour is
compared, not the exception class across engines).
T9: a NotPortedError in the adapter's step reaches `info["not_ported"]` and `not_ported_count`; upstream's Python-path
step drops it (facts F7), shown as the control."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import compat_env as ce  # noqa: E402


def test_cap_tape_more_than_ten_free_moves_stay_legal():
    fx = S.fixtures()["cap_tape"]
    assert fx["py_result"]["idle_in_a_row"] > 10
    env = bw.make_base_env()
    env.reset(seed=fx["seed"])
    for st in fx["steps"]:
        assert [S.fa(a) for a in env._action_table] == st["table"]  # noqa: SLF001
        assert int(env._action_table[st["action"]].action_type) == st["want_type"]  # noqa: SLF001
        _, _, term, trunc, _ = env.step(st["action"])
        assert (term, trunc) == (st["terminated"], st["truncated"])


def test_upstream_default_cap_would_differ():
    """Control: with upstream's default max_free_moves=10 the engine's mask stops offering free moves after ten in a
    row; with None it keeps offering them. (The table itself does not change: edit (b) enumerates the idle types from
    42404f6's legality, so under CompatGymEnv the cap only reaches the raw mask.)"""
    fx = S.fixtures()["cap_tape"]
    idle_bits = {}
    for cap in (None, 10):
        env = ce.CompatGymEnv(back_keys=["b_red"], stakes=[1], max_steps=600, max_free_moves=cap)
        bw.set_combo_budget(True)
        bw.install_full_card_table()
        env.reset(seed=fx["seed"])
        bits = []
        for st in fx["steps"][:-1]:
            env.step(st["action"])
            bits.append(any(bool(env.last_mask.type_mask[t]) for t in (17, 18, 19, 20)))
        idle_bits[cap] = bits
    assert all(idle_bits[None])
    assert idle_bits[10][:9] == [True] * 9 and not any(idle_bits[10][10:12])


def test_refused_bell_combo_raises_and_leaves_the_run_unchanged():
    from jackdaw.core.game import IllegalActionError
    fx = S.fixtures()["refusal_bell_unfiltered"]
    env = bw.RunWrapper(bw.make_base_env())
    env.reset(seed=710032)
    S.install_game(env, S.game_from_snap(fx["snap"]))
    base = env.unwrapped
    bad = tuple(fx["py_result"]["bad_combo"])
    idx = next(i for i, a in enumerate(base._action_table) if a.action_type == 0 and tuple(a.card_target) == bad)  # noqa: SLF001
    assert idx == fx["py_result"]["table_index_b218_a500_seed710032"]
    assert env.forced_card_index() == fx["py_result"]["forced"]
    assert not env.action_masks()[idx]                     # the wrapper masks it; the engine refuses it
    before = base.live_game.to_dict()
    with pytest.raises(IllegalActionError, match="(?i)forced card"):
        base.step(idx)
    assert base.live_game.to_dict() == before


class _NotPortedAdapter(ce.PyAdapter):
    def step(self, action):
        from jackdaw.core.game import NotPortedError
        raise NotPortedError("test: not ported")


def _first_step(cls):
    env = cls(adapter_factory=_NotPortedAdapter, back_keys=["b_red"], stakes=[1], max_steps=600,
              max_free_moves=None, on_refusal="raise")
    env.reset(seed=710033)
    return env, env.step(0)


def test_not_ported_is_surfaced_and_counted():
    env, (_, _, term, trunc, info) = _first_step(ce.CompatGymEnv)
    assert trunc and not term
    assert info["not_ported"] == "test: not ported" and env.not_ported_count == 1


def test_upstream_python_path_drops_not_ported():
    """Control for T9 (facts F7)."""
    import jackdaw.env.gymnasium_wrapper as jw
    _, (_, _, _, trunc, info) = _first_step(jw.BalatroGymnasiumEnv)
    assert trunc and "not_ported" not in info and "balatro/not_ported" not in info


def test_parity_runs_have_no_not_ported():
    """T9 on real play: random legal play on 20 non-panel seeds, 0 not_ported truncations."""
    env = bw.RunWrapper(bw.make_base_env())
    rng = np.random.default_rng(710040)
    for seed in range(710040, 710060):
        env.reset(seed=seed)
        done = False
        while not done:
            _, _, term, trunc, info = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
            done = term or trunc
            assert "not_ported" not in info
    assert env.unwrapped.not_ported_count == 0
