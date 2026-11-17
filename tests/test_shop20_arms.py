"""shop20 facts arms (lookahead_hand_rule.LookaheadHandV2Var; rust_scripted_shop arms LH2AOd16 / d4 / a4 / a1 / pk /
pk3): the pinned LH2AO player and identity are unchanged, each variant carries its own config, the start ante routes,
the peek draw is deterministic, record() refuses the peek arms, and the draw check counts. One game on a 796xxx deal
checks that a4 plays Antes 1-3 exactly as AO (skipped where the model is absent)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lookahead_hand_rule as lhr  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

PINNED_V2 = {"version": 2, "from_ante": 5, "draws": 8, "depth": 2, "view": "honest"}


def test_lh2ao_player_and_config_unchanged():
    c = rss.ShopController("LH2AO")
    assert type(c.lh_player) is lhr.LookaheadHandV2
    assert (c.lh_player.look.draws, c.lh_player.look.depth) == (8, 2)
    assert (lhr.FROM_ANTE, lhr.DRAWS, lhr.DEPTH) == (5, 8, 2)
    assert rss.lh_config("LH2AO") == lhr.config_v2()
    assert {k: lhr.config_v2()[k] for k in PINNED_V2} == PINNED_V2
    assert "lh_var" not in rss.ARMS["LH2AO"] and "lh_var" not in rss.ARMS["LHK"] and "lh_var" not in rss.ARMS["AOS"]
    assert rss.lh_config("LH") == lhr.config()


@pytest.mark.parametrize("arm, var", [("LH2AOd16", (16, 2, 5, False, 8)), ("LH2AOd4", (4, 2, 5, False, 8)),
                                      ("LH2AOa4", (8, 2, 4, False, 8)), ("LH2AOa1", (8, 2, 1, False, 8)),
                                      ("LH2AOa4only", (8, 2, 4, False, 4)),
                                      ("LH2AOpk", (1, 2, 5, True, 8)), ("LH2AOpk3", (1, 3, 5, True, 8))])
def test_variant_arms(arm, var):
    assert rss.ARMS[arm]["lh_var"] == var and rss.ARMS[arm]["ao"] and rss.ARMS[arm]["lh"] == 2
    c = rss.ShopController(arm)
    p = c.lh_player
    assert isinstance(p, lhr.LookaheadHandV2Var)
    assert (p.look.draws, p.look.depth, p.from_ante, p.peek, p.to_ante) == var
    cfg = rss.lh_config(arm)
    assert (cfg["draws"], cfg["depth"], cfg["from_ante"]) == var[:3] and ("peek" in cfg) == var[3]
    assert cfg["to_ante"] == var[4] and cfg != lhr.config_v2()


def test_variant_routes_from_its_start_ante():
    d = lambda a: {"round_resets": {"ante": a}}  # noqa: E731
    p = lhr.LookaheadHandV2Var(8, 2, 4)
    assert p.routed("selecting_hand", d(4), 0) and p.routed("selecting_hand", d(8), 1)
    assert not p.routed("selecting_hand", d(3), 0) and not p.routed("selecting_hand", d(5), 11)
    assert not p.routed("shop", d(6), 0)
    assert lhr.LookaheadHandV2Var(8, 2, 1).routed("selecting_hand", d(1), 1)
    assert not lhr.LookaheadHandV2.routed("selecting_hand", d(4), 0)       # the pinned player still starts at 5
    only = lhr.LookaheadHandV2Var(8, 2, 4, to_ante=4)
    assert only.routed("selecting_hand", d(4), 0) and not only.routed("selecting_hand", d(5), 0)


def test_variant_log_adds_best_value():
    p = lhr.LookaheadHandV2Var(4, 2, 5)
    p.start(1)
    tab = [type("T", (), {"action_type": 0, "card_target": (0,)})(), type("T", (), {"action_type": 1, "card_target": (1,)})()]
    d = {"round_resets": {"ante": 5}, "blind": {"key": "bl_small", "chips": 100}, "game": {"chips": 0},
         "current_round": {"hands_left": 4, "discards_left": 3}, "areas": {"hand": [{}, {}]}}
    p.n_face_down, p.seeds_used = 0, 1
    p.last_options, p.last_best = [(("play", (0,)), 0.25), (("discard", (1,)), 0.5)], ((0,), 40)
    p.note(1, 10, 0, d, tab, 0, 1, 0.1)
    assert p.log[-1]["best_value"] == 0.5 and p.log[-1]["best_score"] == 40.0
    p.last_options, p.last_best = [], ((0,), 120)
    p.note(1, 11, 1, d, tab, 0, 0, 0.1)
    assert p.log[-1]["best_value"] == -1.0 and set(lhr.DECISION_COLUMNS) <= set(p.log[-1])


def test_peek_draw_and_view():
    assert lhr.peek_draw([1, 2, 3, 4], 2) == ([1, 2], [3, 4])
    with pytest.raises(ValueError):
        lhr.LookaheadHandV2Var(8, 2, 5, peek=True)
    p = lhr.LookaheadHandV2Var(1, 2, 5, peek=True)
    assert p.look.draw([5, 6, 7], 1) == ([5], [6, 7])
    assert lhr.PEEK_END == "back"
    card = lambda s: {"sort_id": s, "base": {"suit": "Hearts", "suit_nominal": 0.3, "times_played": 1}, "facing": "front"}  # noqa: E731
    d = {"areas": {"hand": [card(1)], "deck": [card(10), card(11), card(12)]}}
    v = lhr.peek_view(d)
    assert [c["sort_id"] for c in v["areas"]["deck"]] == [12, 11, 10]           # the next draw (list back) first
    assert [c["sort_id"] for c in d["areas"]["deck"]] == [10, 11, 12]           # the snapshot is unchanged


def test_draw_check_counts_back_and_front():
    p = lhr.LookaheadHandV2Var(4, 2, 5)
    p.start(1)
    snap = lambda hand, deck, h, dl: {"round_resets": {"ante": 5}, "blind": {"key": "bl_small"},  # noqa: E731
                                      "current_round": {"hands_left": h, "discards_left": dl},
                                      "areas": {"hand": [{"sort_id": s} for s in hand], "deck": [{"sort_id": s} for s in deck]}}
    p._check_draws(snap([1, 2, 3], [7, 8, 9], 4, 3))                           # noqa: SLF001
    p._check_draws(snap([1, 8, 9], [7], 4, 2))                                  # discarded 2, 3; drew 8, 9 (the back)
    assert (p.counts["draw_checked"], p.counts["draw_back"], p.counts["draw_front"]) == (1, 1, 0)
    p._check_draws(snap([1, 8, 9], [7], 4, 2))                                  # no action between: not checked
    assert p.counts["draw_checked"] == 1


def test_record_refuses_peek_arms():
    import rust_shop_panel as rsp
    with pytest.raises(SystemExit, match="peek"):
        rsp.record([{"arm": "LH2AOpk", "agent": "x"}], {}, "")


def test_identity_lh_blocks(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_shop20_arms.py", {"actions": 640}
    base = rsp.identity(path, flags, "LH2AO")
    assert base["lh"] == lhr.config_v2()
    for arm in ("LH2AOd16", "LH2AOa4", "LH2AOpk"):
        idt = rsp.identity(path, flags, arm)
        assert idt["lh"] == rss.lh_config(arm)
        assert {k: v for k, v in idt.items() if k != "lh"} == {k: v for k, v in base.items() if k != "lh"}


def test_a4_plays_antes_1_to_3_as_ao():
    """One 796xxx deal: arm LH2AOa4 and arm AO take the same steps until the first Ante 4 hand decision."""
    from rust_shop_panel import agent_row
    path, flags = agent_row("shop13c_s1+ov2")
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    for deal in range(796020, 796030):                    # the first deal whose AO game reaches Ante 4
        out = {}
        for arm in ("AO", "LH2AOa4"):
            env = make_env(**flags)
            trace = []
            row = rss.play_seed(env, model, rss.ShopController(arm), deal, trace=trace)
            out[arm] = (trace, row)
            if arm == "AO" and row["ante"] < 4:
                break
        if "LH2AOa4" in out:
            break
    else:
        pytest.skip("no deal in 796020-796029 reaches Ante 4")
    a4 = out["LH2AOa4"][1]
    assert a4["lh_log"] and all(r["ante"] >= 4 for r in a4["lh_log"]) and min(r["ante"] for r in a4["lh_log"]) == 4
    k = min(len(out["AO"][0]), len(out["LH2AOa4"][0]))
    first = next((i for i in range(k) if out["AO"][0][i] != out["LH2AOa4"][0][i]), k)
    assert first >= min(r["step"] for r in a4["lh_log"]) - 1          # nothing differs before LH's first decision
