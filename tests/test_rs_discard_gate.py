"""Stage 2 step 8 on jackdaw 0.2.3 (py-rust023): the ported discard menu (scripts/discard_menu.py) against 42404f6.

A gate (test_rs_feat_support):
- 2.2 discard walks, native lockstep on Rust (the frozen discard_fixture.py random policy, seeds 11-40 and
  751301-751330, 640 and 500 tables): at every recorded hand-play state the hand, the memo, every observation key
  (the six honest keys plus menu_discard, menu_discard_ratio) and every intermediate of compute_discard_menu
  (`_state_seed` with its key parts, the generator seed, keep_sets with their `best`, every `rng.choice` draw, the drawn
  hand's cards (so the deck order), every combo's low total, best_low), bit-equal, entry for entry;
- 2.3 fixtures transferred into the run10 stack: the same keys and intermediates; every difference in a step 4 class.
NOPEEK: the two discard-menu arms of the 42404f6 trace (`stage2/build/nopeek_trace_42404f6.jsonl.gz`, notes_54.md open
issue 3), rerun through the ported run10 stack call for call: kind (Scorer build, pure_score, best_low), mode, seed
taken, game, step."""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

import test_rs_feat_support as F

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
rs = F.rs

need_dm = pytest.mark.skipif(not (F.S2 / "discard").is_dir(), reason=f"Stage 2 data missing in {F.S2} (notes_12.md)")
need_fx = pytest.mark.skipif(not (F.S2 / "fixtures" / "fixtures.jsonl.gz").exists(), reason=f"2.3 data missing in {F.S2}")


@need_dm
@pytest.mark.parametrize("actions", [640, 500])
def test_discard_walks_native_lockstep_every_key_and_intermediate(actions):
    """2.2: 396 hand-play states per table; every key and every intermediate bit-equal; 250 states with a non-zero
    menu (271 menu computations past the gates), 96 with the memo absent (menu all zero)."""
    g = F.discard_walk_gate(actions)
    assert not g.unexplained, g.unexplained[:5]
    assert g.states == 396
    for k in g.keys:
        assert g.equal[k] == 396, (k, g.equal[k])
    assert g.extra["nonzero_menu"] == 250 and g.extra["memo_absent"] == 96
    assert g.extra["entries|state_seed"] == 271 and g.extra["entries|choice"] == 5496
    assert g.extra["entries|combo_low"] == 27129 and not any(k.startswith("log_differs") for k in g.extra)


@need_fx
def test_discard_fixtures_every_key_and_intermediate_or_a_named_class():
    """2.3 (107 records, 47 with a non-zero discard menu): differences only in dollar_buffer (Bull / Bootstraps under
    The Tooth) and crimson_stencil, each reproduced (switched-off board) or matched by condition; the 8 oversized-hand
    tables differ by the table generator's subsample draw (compared on 42404f6's slots)."""
    g = F.discard_fixture_gate()
    assert not g.unexplained, g.unexplained[:5]
    assert g.states == 107 and g.extra["nonzero_menu"] == 47
    assert g.extra["table_class|subsample"] == 8 and g.extra["table_equal"] == 99
    assert g.equal["menu_discard"] == 107 and g.equal["menu_hidden"] == 107
    assert g.equal["global"] == g.equal["hand_card"] == 107
    assert set(c for _, c in g.classified) == {"crimson_stencil", "dollar_buffer"}
    assert g.classified["menu_discard_ratio", "dollar_buffer"] == 1 and g.classified["menu_discard_ratio", "crimson_stencil"] == 4
    assert g.equal["menu_log"] + g.classified["menu_log", "dollar_buffer"] + g.classified["menu_log", "crimson_stencil"] == 107


def test_classify_low_entry_control():
    """Control: classify_low_entry finds no class on a plain board (no Bull / Bootstraps, no Crimson Heart), so an
    invented total difference stays unexplained."""
    from jackdaw.core import GameBuilder
    g = GameBuilder(seed="757011").select_blind().build()
    hand = list(g.hand)
    true = int(rs.Scorer(g, hand=hand, view="discard").low((0,)).total)
    assert F.classify_low_entry(g, hand, (0,), true + 1) is None


# ------------------------------------------------------------------------------------------------ NOPEEK, dm arms
TRACE = ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "nopeek_trace_42404f6.jsonl.gz"
GAME_SEEDS = range(754001, 754011)          # the trace's own games (step 3's block)
POLICY_SEED = 754900
MAX_STEPS = 300
PLAYING = "selecting_hand"
KINDS = {"best_low": "best_low", "pure_score": "pure_score"}


def trace_arm(arm: str) -> list[tuple]:
    with gzip.open(TRACE, "rt") as f:
        ev = [json.loads(ln) for ln in f]
    return [(e["kind"], e["mode"], e["seed"], e["game"], e["t"]) for e in ev if e["ev"] == "call" and e["arm"] == arm]


def run_dm_arm(mode: str, base: int, diag: bool, monkeypatch) -> list[tuple]:
    """The trace's dm arm on Rust: evaluate.make_env(discard_menu=True), the same policy stream; per hand-play step
    (when `diag`) diagnose_hand_play's two pure_score calls before the step; the wrapper's own score_bounds Scorer and
    best_low calls after it. Each take_seed is one call, its kind from the caller."""
    from evaluate import make_env
    calls: list[tuple] = []
    ctx = {"game": None, "t": None}
    real_take = rs.take_seed

    def logging_take():
        v = real_take()
        f, kind = sys._getframe(1), "scorer"  # noqa: SLF001
        while f is not None:
            if f.f_code.co_name in KINDS:
                kind = KINDS[f.f_code.co_name]
                break
            f = f.f_back
        calls.append((kind, rs.rng_mode(), None if v is None else int(v[len("NOPEEK"):]), ctx["game"], ctx["t"]))
        return v
    monkeypatch.setattr(rs, "take_seed", logging_take)
    rs.set_rng_mode(mode, base)
    try:
        env = make_env(max_steps=MAX_STEPS, seed_prefix="S2B3", discard_menu=True)
        rng = np.random.default_rng(POLICY_SEED)
        for g in GAME_SEEDS:
            ctx.update(game=g, t=0)
            env.reset(seed=g)
            done, t = False, 0
            while not done:
                t += 1
                ctx["t"] = t
                mask = env.action_masks()
                if diag and env.cache.phase == PLAYING:
                    game = env.cache.game
                    hand = list(game.hand)
                    for combo in ((0,), (0, 1)):
                        rs.pure_score(game, [hand[i] for i in combo], [c for i, c in enumerate(hand) if i not in combo])
                _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(mask))))
                done = term or trunc
    finally:
        rs.set_rng_mode("copy")
    return calls


@pytest.mark.parametrize("arm, mode, base, diag", [("indep_dm_base", "independent", 754001, True),
                                                   ("copy_dm", "copy", 0, False)])
def test_nopeek_discard_menu_arms_equal_42404f6_call_for_call(arm, mode, base, diag, monkeypatch):
    """Scorer builds (score_bounds), best_low calls and pure_score calls in 42404f6's order, with the same seeds:
    indep_dm_base 912 calls (78 + 678 + 156), NOPEEK754001 upward one per call; copy_dm 756 calls, none takes a seed."""
    want = trace_arm(arm)
    got = run_dm_arm(mode, base, diag, monkeypatch)
    first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), None)
    assert first is None and len(got) == len(want), (len(got), len(want), first,
                                                      None if first is None else (got[first], want[first]))
    if mode == "independent":
        assert len(want) == 912 and [c[2] for c in got] == list(range(754001, 754001 + 912))
    else:
        assert len(want) == 756 and all(c[2] is None for c in got)


def test_nopeek_control_an_extra_scorer_per_best_low_diverges(monkeypatch):
    """Control: a best_low that builds a second Scorer (a convenience board) no longer matches the trace."""
    import discard_menu as dm
    real = dm.best_low

    def double(live, hand):
        rs.Scorer(live, hand=list(hand), view="discard")
        return real(live, hand)
    monkeypatch.setattr(dm, "best_low", double)
    want = trace_arm("indep_dm_base")
    got = run_dm_arm("independent", 754001, True, monkeypatch)
    assert got != want and len(got) > len(want)


# ------------------------------------------------------------------------------------------------ the swap board
def test_discard_swap_board_contract():
    """best_low's board (rust_score VIEWS["discard"] with hand=kept + drawn): deck + hand multiset and deck length are
    the live ones, the counters are the live ones (the preview lowers hands_left itself), The Hook is disabled,
    Cerulean Bell's forced flag is cleared, and under The Tooth the money is pre-charge (money + len(combo) before
    the preview, so the engine's charge brings it back to the live value; plan:240-246)."""
    from jackdaw.core import GameBuilder
    for boss in ("bl_hook", "bl_final_bell", "bl_tooth"):
        g = GameBuilder(seed=f"SWAPB{boss}").boss(boss).select_blind().build()
        live = g.to_dict()
        hand, deck = list(g.hand), list(g.deck)
        assert [c.sort_id for c in deck] == [c["sort_id"] for c in live["areas"]["deck"]]   # decision 3: draws index this
        board_hand = hand[:3] + deck[:5]                   # keep three, draw five
        sc = rs.Scorer(g, hand=board_hand, view="discard")
        d = sc._d  # noqa: SLF001
        ids = lambda cs: sorted(c["sort_id"] for c in cs)  # noqa: E731
        assert [c.sort_id for c in sc.hand] == [c.sort_id for c in board_hand]
        assert ids(d["areas"]["hand"] + d["areas"]["deck"]) == ids(live["areas"]["hand"] + live["areas"]["deck"])
        assert len(d["areas"]["deck"]) == len(live["areas"]["deck"])
        assert d["current_round"]["hands_left"] == live["current_round"]["hands_left"]
        assert d["current_round"]["discards_left"] == live["current_round"]["discards_left"]
        if boss == "bl_hook":
            assert d["blind"]["disabled"] is True
        if boss == "bl_final_bell":
            assert any(c["ability"].get("forced_selection") for c in live["areas"]["hand"])     # not vacuous
            assert all(c["ability"]["forced_selection"] is None for c in d["areas"]["hand"])
        if boss == "bl_tooth":
            assert sc.tooth and sc.view.tooth_precharge
            t = sc._trial(sc._base()[0], (0, 1))  # noqa: SLF001
            assert int(t.dollars) == int(live["game"]["dollars"]) + 2
