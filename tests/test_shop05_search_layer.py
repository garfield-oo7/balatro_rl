"""shop05 AM in training: shop_search_rule.SearchLayer around a vector env.

Fake vector: per env a scripted list of decision states (phase, dollars), a fixed table [NextRound, Reroll, Buy, Sell,
Open]; every step moves to the next state, the end of the list ends the episode (autoreset). Native vector: the real
NativeVecEnv with the shop02_s1 model playing, until the rule has bound in real Ante 4-7 shops.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop_search_rule as sr  # noqa: E402

TYPES = [sr.NEXT_ROUND, sr.REROLL, sr.BUY, sr.SELL_JOKER, sr.OPEN]


def d(dollars, ante=5, cost=5):
    return {"game": {"dollars": dollars}, "round_resets": {"ante": ante}, "current_round": {"reroll_cost": cost, "free_rerolls": 0}}


class FakeVec:
    def __init__(self, scripts):
        self.scripts, self.num_envs = scripts, len(scripts)
        self.pos = [0] * self.num_envs
        self.observation_space = self.action_space = None
        self.render_mode = None
        self.taken: list[list[int]] = []

    def _get_indices(self, indices):
        return range(self.num_envs) if indices is None else ([indices] if isinstance(indices, int) else indices)

    def reset(self):
        self.pos = [0] * self.num_envs
        return np.zeros((self.num_envs, 1))

    def phase_of(self, i):
        return self.scripts[i][self.pos[i]][0]

    def snapshot_of(self, i):
        return d(self.scripts[i][self.pos[i]][1])

    def table_of(self, i):
        return [(t, None, None) for t in TYPES]

    def mask_of(self, i):
        return np.ones(len(TYPES), dtype=bool)

    def action_masks(self, indices=None):
        return np.ones((self.num_envs, len(TYPES)), dtype=bool)

    def env_method(self, name, *a, indices=None, **k):
        return list(self.action_masks())

    def step_async(self, actions):
        self.taken.append([int(a) for a in actions])

    def step_wait(self):
        dones, infos = [], []
        for i in range(self.num_envs):
            self.pos[i] += 1
            done = self.pos[i] >= len(self.scripts[i])
            if done:
                self.pos[i] = 0
            dones.append(done)
            infos.append({})
        return np.zeros((self.num_envs, 1)), np.zeros(self.num_envs, dtype=np.float32), np.array(dones), infos

    def close(self):
        pass


def first_legal(masks):
    return np.array([int(np.flatnonzero(m)[0]) for m in masks])     # NextRound when offered, else Reroll


def test_layer_masks_counts_per_env_and_resets_at_episode_end():
    rich = [("shop", 100)] * 7 + [("blind_select", 100)]
    poor = [("shop", 20)] * 3 + [("blind_select", 20)]
    layer = sr.SearchLayer(FakeVec([rich, poor]))
    layer.reset()
    bound0, bound1, infos_end = [], [], None
    for _ in range(len(rich)):
        masks = np.stack(layer.env_method("action_masks"))
        bound0.append(not masks[0][0])
        bound1.append(not masks[1][0])
        _, _, dones, infos = layer.step(first_legal(masks))
        if dones[0]:
            infos_end = infos[0]
    assert bound0 == [True] * sr.CAP + [False, False, False]      # five bound actions, then released
    assert not any(bound1)                                         # the poor env never binds (its own counter)
    assert infos_end["am/bound"] == sr.CAP and infos_end["am/reroll"] == sr.CAP and infos_end["am/visits_bound"] == 1
    assert layer.counters[0].k == 0 and layer.counters[0].visit == 1   # the new episode's first shop visit


def test_env_method_indices_and_plain_methods_pass_through():
    layer = sr.SearchLayer(FakeVec([[("shop", 100)] * 2, [("shop", 100)] * 2]))
    layer.reset()
    one = layer.env_method("action_masks", indices=[1])
    assert len(one) == 1 and not one[0][0]


def test_taking_nextround_while_bound_fails_loudly():
    layer = sr.SearchLayer(FakeVec([[("shop", 100)] * 3]))
    layer.reset()
    with pytest.raises(AssertionError):
        layer.step(np.array([0]))


def test_pack_and_new_visit_semantics_match_the_counter():
    script = [("shop", 100), ("pack_opening", 94), ("shop", 94), ("blind_select", 94), ("selecting_hand", 94),
              ("round_eval", 94), ("shop", 100), ("blind_select", 100)]
    layer = sr.SearchLayer(FakeVec([script]))
    layer.reset()
    seen = []
    for _ in range(len(script) - 1):
        masks = np.stack(layer.env_method("action_masks"))
        seen.append((layer.counters[0].visit, layer.counters[0].k, bool(not masks[0][0])))
        layer.step(np.array([1]))                                   # Reroll
    # visit 1: bound at the shop, not in the pack, bound again after the pack with k carried; visit 2 starts at k 0
    assert seen[:3] == [(1, 0, True), (1, 1, False), (1, 1, True)]
    assert seen[6] == (2, 0, True)


# --------------------------------------------------------------------------- native vector, real states
MODEL = ROOT / "runs" / "shop02_s1" / "final.zip"


@pytest.mark.skipif(not MODEL.exists(), reason="runs/shop02_s1/final.zip not in this checkout")
def test_native_layer_binds_in_real_late_shops_and_never_lets_nextround_through():
    pytest.importorskip("balatro_native", reason="needs the native module")
    from native_vec_env import make_native_vec_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    _, flags = agent_row("shop02_s1")
    venv = make_native_vec_env(3, seed_prefix="AMLAYER", honest_menu=True, discard_menu=flags["discard_menu"],
                               actions=flags.get("actions", 640), shop_actions=flags["shop_actions"], threads=1)
    layer = sr.SearchLayer(venv)
    model = MaskablePPO.load(str(MODEL), device="cpu")
    obs = layer.reset()
    bound_states, ends = 0, []
    for _ in range(4000):
        masks = np.stack(layer.env_method("action_masks"))
        for i in range(layer.num_envs):
            if layer._bound[i]:                                    # noqa: SLF001
                bound_states += 1
                d0 = venv.snapshot_of(i)
                assert venv.phase_of(i) == "shop" and sr.eligible(d0) and layer.counters[i].k < sr.CAP
                assert not masks[i][[k for k, t in enumerate(layer._types[i]) if t == sr.NEXT_ROUND]].any()  # noqa: SLF001
                plain = venv.mask_of(i)
                assert (masks[i] == sr.am_mask(plain, layer._types[i], True)).all()  # noqa: SLF001
        acts, _ = model.predict(obs, action_masks=masks, deterministic=False)
        obs, _, dones, infos = layer.step(acts)
        ends += [inf for k, inf in enumerate(infos) if dones[k]]
        if bound_states >= 30 and ends:
            break
    assert bound_states >= 30, bound_states
    assert all("am/bound" in e for e in ends)
