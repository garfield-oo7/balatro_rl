"""shop08 swap rule units (notes/decisions/shop08_plan.md 3.2, section 4 T): the Python rule on synthetic tables (the
same cases as the Rust unit test `table::tests::swap_mask_rules`), the visit counter and undo semantics, the S2
no-swap stop variant on synthetic TensorBoard logs, the trainer's per-episode swap records, and the training layer
on a real `NativeVecEnv(shop_swaps=True)` (needs the native module; skipped without it)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import shop02_checks as sc  # noqa: E402
import shop_swap_rule as ssr  # noqa: E402

A = 8


def _flag_off(types, n=A):
    """RunWrapper's flag-off mask on a table with no forced card: prefix, idle cleared, restored if empty."""
    base = ssr.base_mask(len(types), n)
    m = base.copy()
    for i, t in enumerate(types[:n]):
        if 15 <= t <= 20:
            m[i] = False
    return m if m.any() else base


# ------------------------------------------------------------------ the rule (Rust twin: swap_mask_rules)
def test_rule_cases_match_the_rust_unit_test():
    t = [6, 15, 15, 16, 16]
    assert ssr.agent_mask(_flag_off(t), t, "shop", 0).tolist() == [True, True, True, False, False, False, False, False]
    assert ssr.agent_mask(_flag_off(t), t, "selecting_hand", 0).tolist() == [True] + [False] * 7
    long = [8] * 32 + [15]
    m = ssr.agent_mask(_flag_off(long, 640), long, "shop", 0)
    assert m[31] and not m[32] and ssr.over_index(long, "shop", 640) == 1
    edge = [8] * 31 + [15]
    assert ssr.agent_mask(_flag_off(edge, 640), edge, "shop", 0)[31]
    idle = [15, 16, 19]
    for phase in ("shop", "selecting_hand"):
        with pytest.raises(ssr.SwapMaskError, match="fallback"):
            ssr.agent_mask(_flag_off(idle, 4), idle, phase, 0)
    with pytest.raises(ssr.SwapMaskError):
        ssr.agent_mask(np.zeros(4, bool), [], "shop", 0)


def test_cap_closes_the_left_entries_only():
    t = [6, 15, 15, 16]
    m = ssr.agent_mask(_flag_off(t), t, "shop", ssr.CAP - 1)
    assert m[1] and m[2]
    m = ssr.agent_mask(_flag_off(t), t, "shop", ssr.CAP)
    assert m.tolist() == [True] + [False] * 7


def test_cap_exhausted_with_only_swaps_left_fails_closed():
    """A state where only Left entries are legal besides idle ones cannot arise in the shop (NextRound), but if the
    flag-off mask had only idle entries the rule raises before the cap; an empty mask after the cap raises too."""
    t = [15, 15]
    with pytest.raises(ssr.SwapMaskError):
        ssr.agent_mask(_flag_off(t, 4), t, "shop", ssr.CAP)
    m = np.array([False, True, True, False])          # a mask whose only legal entries are Left: empty after the cap
    with pytest.raises(ssr.SwapMaskError, match="no legal action"):
        ssr.check_invariant(ssr.cap_filter(m, [6, 15, 15], ssr.CAP), [6, 15, 15], "shop", ssr.CAP)


def test_invariant_refuses_every_forbidden_idle_entry():
    t = [6, 15, 16, 17, 18, 19, 20]
    for bad in range(1, 7):
        m = np.zeros(A, bool)
        m[0] = True
        m[bad] = True
        if bad == 1:
            ssr.check_invariant(m, t, "shop", 0)                         # the one allowed entry
            with pytest.raises(ssr.SwapMaskError):
                ssr.check_invariant(m, t, "shop", ssr.CAP)               # ... not past the cap
            with pytest.raises(ssr.SwapMaskError):
                ssr.check_invariant(m, t, "pack_opening", 0)             # ... not outside the shop
        else:
            with pytest.raises(ssr.SwapMaskError):
                ssr.check_invariant(m, t, "shop", 0)
    m = np.zeros(A, bool)
    m[0] = m[7] = True                                                   # past the table
    with pytest.raises(ssr.SwapMaskError, match="past the table"):
        ssr.check_invariant(m, t, "shop", 0)


# ------------------------------------------------------------------ the counter
def test_visit_semantics_and_undo():
    c = ssr.SwapCounter()
    c.observe("shop", [6, 15, 15])
    assert (c.k, c.visit) == (0, 1)
    assert not c.took(15, (1, 2))
    assert c.took(15, (1, 2))                       # the same pair again: an immediate undo
    assert not c.took(15, (2, 3))
    c.took(8)                                       # a buy between
    assert not c.took(15, (2, 3))
    c.observe("pack_opening")
    c.observe("shop")                               # back from a pack: same visit
    assert (c.k, c.visit) == (4, 1)
    c.observe("selecting_hand")
    c.observe("shop")                               # a new visit
    assert (c.k, c.visit) == (0, 2)
    for _ in range(ssr.CAP):
        c.took(15, None)
    assert c.visits[-1].at_cap == 1
    with pytest.raises(ssr.SwapMaskError, match="past the cap"):
        c.took(15, None)
    assert c.readout() == {"swap/agent_swaps": 14, "swap/visits_with_swaps": 2, "swap/visits_at_cap": 1,
                           "swap/undos": 1, "swap/over_cap": 0}
    c.reset()
    assert c.readout()["swap/agent_swaps"] == 0 and c.visit == 0


def test_a_swap_outside_the_shop_is_refused():
    c = ssr.SwapCounter()
    c.observe("selecting_hand")
    with pytest.raises(ssr.SwapMaskError, match="outside the shop"):
        c.took(15, None)


# ------------------------------------------------------------------ S2 variant (plan section 4 T)
START = 3_003_392


def _tb(run_dir: Path, records):
    from torch.utils.tensorboard import SummaryWriter
    w = SummaryWriter(str(run_dir / "tb" / "ppo_1"))
    for tag, series in records.items():
        for step, v in series:
            w.add_scalar(tag, v, step)
    w.close()
    return str(run_dir)


def _curve(noswap=90.0, swaps=0.0, late_noswap=None, late_swaps=None):
    steps = range(START + 10_240, START + 1_000_001, 10_240)
    late = lambda s: s - START > 300_000  # noqa: E731
    ns = lambda s: late_noswap if (late_noswap is not None and late(s)) else noswap  # noqa: E731
    sw = lambda s: late_swaps if (late_swaps is not None and late(s)) else swaps  # noqa: E731
    return {"balatro/mean_rounds_beaten": [(s, 11.5) for s in steps],
            "run/agent_steps": [(s, ns(s) + sw(s)) for s in steps],
            "run/agent_steps_noswap": [(s, ns(s)) for s in steps],
            "run/agent_swaps": [(s, sw(s)) for s in steps],
            "balatro/episodes": [(s, (s - START) / 90) for s in steps],
            "balatro/truncations": [(s, 0.0) for s in steps]}


def test_s2_noswap_ignores_swap_steps_but_not_other_growth(tmp_path):
    run = _tb(tmp_path / "t", _curve(swaps=2.0, late_swaps=120.0))      # total steps x2.3, non-swap unchanged
    ok, info = sc.stop(run, START + 500_000, start=START)
    assert not ok and any(f.startswith("S2 agent steps per") for f in info["fired"])   # the old S2 fires
    ok, info = sc.stop(run, START + 500_000, start=START, s2_noswap="treatment")
    assert ok and info["s2"] == "noswap" and info["swaps"]["run/agent_swaps"] == 120.0
    assert info["swaps"]["swap_reward_cost"] == 2.4
    run2 = _tb(tmp_path / "u", _curve(late_noswap=140.0))                # non-swap steps x1.56
    ok, info = sc.stop(run2, START + 500_000, start=START, s2_noswap="treatment")
    assert not ok and any("without swaps" in f for f in info["fired"])


def test_s2_noswap_control_must_have_no_swaps(tmp_path):
    ok, _ = sc.stop(_tb(tmp_path / "c", _curve()), START + 250_000, start=START, s2_noswap="control")
    assert ok
    with pytest.raises(SystemExit, match="logged agent swaps"):
        sc.stop(_tb(tmp_path / "d", _curve(swaps=0.5)), START + 250_000, start=START, s2_noswap="control")
    rec = _curve()
    del rec["run/agent_swaps"]
    with pytest.raises(SystemExit, match="no run/agent_swaps"):
        sc.stop(_tb(tmp_path / "e", rec), START + 250_000, start=START, s2_noswap="treatment")
    with pytest.raises(SystemExit, match="control or treatment"):
        sc.stop(_tb(tmp_path / "f", _curve()), START + 250_000, start=START, s2_noswap="both")


def test_old_stop_command_unchanged(tmp_path):
    run = _tb(tmp_path / "o", _curve())
    ok, info = sc.stop(run, START + 250_000, start=START)
    assert ok and "s2" not in info and "swaps" not in info


# ------------------------------------------------------------------ trainer records
def test_callback_records_swaps_from_action_counts():
    import train_ppo_baseline as tp
    cb = tp.stats_callback()
    cb.locals = {"infos": [{"run/blinds_beaten": 3, "run/ante": 2, "run/won": False, "run/agent_steps": 40,
                            "run/action_counts": {"PlayHand": 30, "SwapJokersLeft": 7, "NextRound": 3}},
                           {"run/blinds_beaten": 1, "run/ante": 1, "run/won": False, "run/agent_steps": 12,
                            "run/action_counts": {"PlayHand": 12}}]}
    cb._on_step()
    assert list(cb.shop["run/agent_swaps"]) == [7, 0]
    assert list(cb.shop["run/agent_steps_noswap"]) == [33, 12]
    assert list(cb.shop["run/agent_steps"]) == [40, 12]


# ------------------------------------------------------------------ the training layer on the native vector
def test_swap_layer_on_native_vector():
    pytest.importorskip("balatro_native", reason="needs the native module")
    from native_vec_env import NativeVecEnv
    vec = NativeVecEnv(["SWAPLAYERx0", "SWAPLAYERx1"], honest_menu=True, discard_menu=True, actions=640, max_steps=600,
                       threads=1, shop_actions=True, shop_swaps=True)
    layer = ssr.SwapLayer(vec)
    obs = layer.reset()
    assert obs["shop_actions"].shape == (2, 32, 63)
    rng = np.random.default_rng(0)
    swaps, ends, readouts = 0, 0, []
    for _ in range(3000):
        masks = layer.env_method("action_masks")
        acts = []
        for i, m in enumerate(masks):
            legal = np.flatnonzero(m)
            types = layer._types[i]  # noqa: SLF001
            sw = [a for a in legal if a < len(types) and types[a] == ssr.SWAP_LEFT]
            acts.append(int(rng.choice(sw)) if sw and rng.random() < 0.8 else int(rng.choice(legal)))
            swaps += int(bool(sw) and types[acts[-1]] == ssr.SWAP_LEFT)
        for i in range(2):
            assert layer.counters[i].k <= ssr.CAP
        _, _, dones, infos = layer.step(np.array(acts))
        for i, d in enumerate(dones):
            if d:
                ends += 1
                readouts.append({k: infos[i][k] for k in ssr.READOUT_KEYS})
    assert ends > 0 and all(set(r) == set(ssr.READOUT_KEYS) for r in readouts)
    # random play rarely reaches a shop with two jokers; the layer's swap path is covered by the parity tests
    assert sum(r["swap/agent_swaps"] for r in readouts) <= swaps
