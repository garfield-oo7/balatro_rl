"""shop18 facts build: arm LHK's mapping (rust_scripted_shop.lhk_route, network_discard), arm AOS (shadow LH labels
that never act), the absent-flag identity of every earlier arm, and shop18_facts' refusals and splits. Synthetic data,
except the shadow game test, which plays one non-panel deal with arms AO and AOS on shop13c_s1 (skipped where the
model is absent)."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rust_scripted_shop as rss  # noqa: E402
import shop18_facts as f  # noqa: E402

P, D, U = 0, 1, 11                                   # PlayHand, Discard, UseConsumable


def test_lhk_route_play_is_exact():
    called = []
    a, case = rss.lhk_route([P, P, D, D], a_net=1, a_lh=0, net_discard=lambda: called.append(1) or 3)
    assert (a, case) == (0, "play") and not called
    a, case = rss.lhk_route([P, P, D, D], a_net=2, a_lh=1, net_discard=lambda: called.append(1) or 3)
    assert (a, case) == (1, "play") and not called       # LH plays, the network discarded: LH's play


def test_lhk_route_discard_keeps_the_networks_discard():
    called = []
    a, case = rss.lhk_route([P, P, D, D], a_net=3, a_lh=2, net_discard=lambda: called.append(1) or 2)
    assert (a, case) == (3, "disc_net_kept") and not called


def test_lhk_route_discard_replaced_by_the_networks_best_discard():
    a, case = rss.lhk_route([P, P, D, D], a_net=0, a_lh=2, net_discard=lambda: 3)
    assert (a, case) == (3, "disc_net_greedy")


class _Dist:
    def __init__(self, probs):
        import torch as th
        self.distribution = SimpleNamespace(probs=th.tensor([probs]))


class _Pol:
    sell_rule = None

    def __init__(self, probs):
        self.probs = probs

    def set_training_mode(self, mode):
        assert mode is False

    def obs_to_tensor(self, obs):
        return obs, True

    def get_distribution(self, obs, action_masks=None):
        p = np.where(action_masks, self.probs, 0.0)
        return _Dist(list(p / p.sum()))


def _table(types, targets):
    return [SimpleNamespace(action_type=t, card_target=c) for t, c in zip(types, targets)]


def test_network_discard_greedy_over_legal_discards():
    table = _table([P, D, D, D, U], [(0,), (1,), (2,), (0, 3), ()])
    mask = np.array([True, True, False, True, True])
    model = SimpleNamespace(policy=_Pol(np.array([0.5, 0.1, 0.3, 0.2, 0.05])))
    j, shrank = rss.network_discard(model, {}, mask, table, None, a_net=0)
    assert (j, shrank) == (3, False)                 # slot 2 is masked; 3 beats 1; the play and the consumable never
    j, shrank = rss.network_discard(model, {}, mask, table, 1, a_net=0)
    assert (j, shrank) == (1, True)                  # forced card 1: only slot 1 holds it


def test_network_discard_ties_to_the_lowest_index_and_checks_the_played_choice():
    table = _table([P, D, D], [(0,), (1,), (2,)])
    model = SimpleNamespace(policy=_Pol(np.array([0.5, 0.25, 0.25])))
    assert rss.network_discard(model, {}, np.ones(3, bool), table, None, a_net=0) == (1, False)
    with pytest.raises(AssertionError, match="argmax"):
        rss.network_discard(model, {}, np.ones(3, bool), table, None, a_net=1)


def test_new_arms_and_absent_flags():
    assert rss.ARMS["LHK"] == dict(scripted=False, money=False, lh=2, ao=True, lh_kind=True)
    assert rss.ARMS["AOS"] == dict(scripted=False, money=False, lh=2, ao=True, lh_shadow=True)
    for arm, flags in rss.ARMS.items():
        if arm not in ("LHK", "AOS"):
            assert "lh_kind" not in flags and "lh_shadow" not in flags
    c = rss.ShopController("LH2AO")
    assert c.lh_kind is False and c.lh_shadow is False


def test_identity_blocks_only_with_the_flag(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path = "tests/test_shop18.py"                     # any file: identity hashes its bytes
    flags = {"actions": 640}
    base = {arm: rsp.identity(path, flags, arm) for arm in ("AO", "LH2AO", "LHK", "AOS")}
    assert "lh_kind" not in base["LH2AO"] and "lh_shadow" not in base["LH2AO"] and "lh" not in base["AO"]
    assert {k: v for k, v in base["LHK"].items() if k != "lh_kind"} == base["LH2AO"]
    assert {k: v for k, v in base["AOS"].items() if k != "lh_shadow"} == base["LH2AO"]
    assert base["LHK"]["lh_kind"] == rss.LHK_CONFIG and base["AOS"]["lh_shadow"] == rss.LHS_CONFIG


def test_shadow_counter_counts_and_never_returns_an_action():
    c = rss.ShopController("AOS")
    table = _table([P, D], [(0,), (1,)])
    assert rss._lhs_count(c, table, 0, 1, np.ones(2, bool)) is None   # noqa: SLF001
    rss._lhs_count(c, table, 0, None, np.ones(2, bool))               # noqa: SLF001
    rss._lhs_count(c, table, 0, 0, np.ones(2, bool))                  # noqa: SLF001
    assert c.lhs_counts == {"labels": 2, "aside": 1, "disagree": 1, "kind_flips": 1}


def test_facts_refuse_reserved_deals():
    for s in (100000, 100299, 900000, 910299, 920000, 920999, 921000, 921999):
        with pytest.raises(f.Refused):
            f.check_deals([s], "x")
    f.check_deals([930000, 931049, 311000, 900500], "x")


def test_split_hits_and_alternates():
    # three play labels and one discard label; slot types per row: [P, P, D, D]
    types = np.tile(np.array([P, P, D, D], dtype=np.int8), (4, 1))
    menu = np.array([[1.2, 1.2, 0, 0], [0.5, 0.9, 0, 0], [3.0, 3.0, 0, 0], [0.4, 0.3, 0, 0]], dtype=np.float32)
    data = {"n": 4, "label": np.array([0, 1, 0, 2]), "types": types, "kind": np.array(["forced", "searched", "forced", "searched"]),
            "ante": np.array([5, 6, 8, 9]), "blind_key": np.array(["bl_small", "bl_needle", "bl_wall", "bl_final_acorn"]),
            "hands_left": np.array([1, 2, 3, 4]), "discards_left": np.array([0, 1, 0, 2]),
            "need": np.array([100.0, 100.0, 100.0, 100.0]), "best": np.array([120.0, 90.0, 300.0, 40.0]),
            "obs": {"menu": menu, "menu_high": menu, "menu_discard": np.zeros((4, 4)), "menu_discard_ratio": np.zeros((4, 4))}}
    der = f.derived(data)
    g = np.array([1, 0, 1, 3])                        # alt equal, alt lower (LH 0.9 vs 0.5), both clipped, discard kind
    t = f.split_table(data, der, g, np.ones(4, bool))
    assert t["all"]["target"] == 0.25 and t["all"]["kind"] == 1.0
    assert t["boss"]["other boss"]["n"] == 1 and t["ante"]["8+"]["n"] == 2
    alt = t["play_alternates"]
    assert alt["forced"]["menu_equal"] == 1 and alt["forced"]["both_clipped_3"] == 1
    assert alt["searched"]["menu_lower"] == 1 and alt["searched"]["neither_clears"] == 1
    assert alt["forced"]["both_clear"] == 2 and alt["forced"]["clear_crosscheck_agree"] == 2


SHOP13C = ROOT / "runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip"


def _untimed(x):
    if isinstance(x, dict):
        return {k: _untimed(v) for k, v in x.items() if k != "seconds"}
    if isinstance(x, list):
        return [_untimed(v) for v in x]
    return x


@pytest.mark.skipif(not SHOP13C.exists(), reason="shop13c_s1 final not present")
def test_shadow_does_not_act():
    """One non-panel deal with AO and with AOS (and the sink): the same trace and row bar the added LH counters; the
    shadow labels exist and LH never acted."""
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    path, flags = agent_row("shop13c_s1+ov2")
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    out = {}
    for arm, sink in (("AO", None), ("AOS", [])):
        env = make_env(**flags)
        trace = []
        row = rss.play_seed(env, model, rss.ShopController(arm), 930950, trace=trace, lh_sink=sink)
        out[arm] = (trace, _untimed(row), sink)
    assert out["AO"][0] == out["AOS"][0]
    ao, aos = out["AO"][1], out["AOS"][1]
    assert {k: aos[k] for k in ao} == ao
    assert aos["lh_decisions"] == 0 and aos["lh_log"] == []
    sink = out["AOS"][2]
    assert len(sink) == aos["lhs_labels"] + aos["lhs_aside"]
    assert all(r["ante"] >= 5 for r in sink)
