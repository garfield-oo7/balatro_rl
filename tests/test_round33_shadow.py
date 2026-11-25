"""Round 33 Step 1 shadow (scripts/round33_shadow.py; round33/build_design.md "The shadow"): the qualifying filter, the
fully scored negative, the receipt round trip, the agent's joker-trade counts and the mask verdicts. No games; the
live checks (SHAO1C equals AO1C step for step, the chosen pair equals RAO1C's trade) run on real games in the build."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import replacement_rule as rao  # noqa: E402
import round33_shadow as r33  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import shop26_stage_b as s26  # noqa: E402


@pytest.mark.parametrize("ante, n, dollars, sales, buys, want", [
    (4, 5, 25, 0, 0, True), (6, 7, 90, 0, 0, True),
    (3, 5, 25, 0, 0, False), (7, 5, 25, 0, 0, False), (8, 5, 25, 0, 0, False),
    (5, 4, 25, 0, 0, False), (5, 5, 24, 0, 0, False), (5, 5, 25, 1, 0, False), (5, 5, 25, 0, 1, False)])
def test_qualifying_exit(ante, n, dollars, sales, buys, want):
    assert r33.qualifying(ante, n, dollars, sales, buys) is want


def _row(**kw):
    row = dict(outcome="no_pass", current_attempt=1, current_fail=0, eligible=3, preflight_fail=0, scorer_fail=0,
               degenerate=0, scored=3)
    row.update(kw)
    return row


def test_fully_scored_negative():
    assert r33.fully_scored_negative(_row())
    for bad in (dict(outcome="swap"), dict(outcome="no_offer"), dict(current_attempt=0), dict(current_fail=1),
                dict(eligible=0, scored=0), dict(preflight_fail=1, scored=2), dict(scorer_fail=1, scored=2),
                dict(degenerate=1, scored=2), dict(scored=2)):
        assert not r33.fully_scored_negative(_row(**bad)), bad


def test_receipt_round_trip_and_bytes():
    d = {"game": {"dollars": 31}, "areas": {"jokers": [{"sort_id": 7, "center": "j_joker"}]}, "round_resets": {"ante": 5}}
    obs = {"global": np.arange(4, dtype=np.float32), "cards": np.zeros((2, 3), dtype=np.float32)}
    rb = {"table_rng": {"state": {"state": 2 ** 100}}, "max_steps": 600, "step_count": 80, "agent_steps": 78}
    neg = r33.receipt("negative", d, rb, obs)
    assert set(neg) == {"kind", "d_gz_b64", "rebuild", "obs_sha256"} and neg["kind"] == "negative"
    assert r33.snapshot_of_receipt(neg) == d and neg["rebuild"] == rb and neg["obs_sha256"] == s26.obs_sha(obs)
    assert r33.receipt("negative", d, rb, obs) == neg                 # gzip with mtime 0: a replay gives the same bytes
    pos = r33.receipt("positive", d, rb, obs, np.array([1, 4]), np.array([2]))
    assert (pos["pre_mask_true"], pos["post_mask_true"]) == ([1, 4], [2]) and r33.snapshot_of_receipt(pos) == d


def test_agent_joker_trades_per_visit():
    g = r33.Game()
    raw = {"shop_cards": [SimpleNamespace(ability={"set": "Joker"}), SimpleNamespace(ability={"set": "Planet"})]}
    g.note_agent(3, SimpleNamespace(action_type=rss.SELL_JOKER, entity_target=0), raw)
    g.note_agent(3, SimpleNamespace(action_type=rss.BUY, entity_target=1), raw)      # a Planet: not a joker buy
    g.note_agent(4, SimpleNamespace(action_type=rss.BUY, entity_target=0), raw)
    g.note_agent(4, SimpleNamespace(action_type=rss.NEXT_ROUND, entity_target=None), raw)
    assert (g.sales, g.buys) == ({3: 1}, {4: 1})


def test_mask_verdicts():
    yes, no = np.array([True, True]), np.array([True, False])
    r33.check_sale(yes, 1, "t")
    r33.check_buy(yes, yes, 1, "t")
    with pytest.raises(AssertionError, match="pre-sale policy mask rejects"):
        r33.check_sale(no, 1, "t")                                    # a forced policy-mask rejection of the sale
    with pytest.raises(AssertionError, match="pre-sale policy mask rejects"):
        r33.check_sale(yes, None, "t")
    with pytest.raises(rao.HalfSwap):
        r33.check_buy(no, yes, 1, "t")                                # the copy's base mask refuses: b1's HalfSwap
    with pytest.raises(rao.HalfSwap):
        r33.check_buy(yes, yes, None, "t")                            # the buy is gone from the shelf
    with pytest.raises(AssertionError, match="post-sale policy mask rejects"):
        r33.check_buy(yes, no, 1, "t")                                # a forced policy-mask rejection of the buy


def test_only_the_shadow_arm_builds_the_shadow():
    assert rss.ShopController("SHAO1C").r33 is not None
    assert all(rss.ShopController(a).r33 is None for a in ("AO1C", "RAO1C", "RR78AO1C"))
    import rust_shop_panel as rsp
    assert "r33_log" in rsp.arm_streams("SHAO1C") and "r33_log" in rsp.STREAMS
    assert all("r33_log" not in rsp.arm_streams(a) for a in ("AO1C", "RAO1C", "RR78AO1C"))


def _firing(outcome: str, old, *, eligible=5, current_fail=0, statuses=()) -> rao.Firing:
    """A Firing in `replacement_rule.evaluate`'s shape: its row counts, per-pair statuses and `old` (the current-board
    scores, None when the board was not scored)."""
    row = {k: "" for k in rao.LOG_COLUMNS}
    row.update(ante=5, dollars=30, n_jokers=5, current_attempt=int(eligible > 0), current_fail=current_fail,
               pairs_legal=eligible, **{f"inel_{x}": 0 for x in rao.REASONS},
               **{k: sum(s == k for s in statuses) for k in ("preflight_fail", "scorer_fail", "degenerate")},
               passing=0)
    return rao.Firing(outcome=outcome, row=row, pairs=[{"status": s} for s in statuses], old=old)


@pytest.mark.parametrize("rec, want", [
    (_firing("no_pass", np.zeros(32), statuses=["preflight_fail"] * 5), 0.0),       # Sol r2 probe DEGENERATE_RULE
    (_firing("no_pass", np.zeros(32), statuses=["degenerate"] * 5), 0.0),
    (_firing("no_pass", np.full(32, 1e-9), statuses=["fail"] * 4 + ["scorer_fail"]), 1e-9),   # unrounded, never 0
    (_firing("no_pass", np.arange(32.0), statuses=["scorer_fail"] * 5), 15.5),
    (_firing("current_fail", None, current_fail=1), ""),
    (_firing("free_slot", None, eligible=0), "")])
def test_shadow_row_records_the_current_mean(monkeypatch, rec, want):
    """Interface v2 C (Sol r2 finding 9): every r33_log row carries `current_mean`, the finite mean of R's current-board
    scores (`rec.old`, exactly `evaluate`'s m_old), or "" when the current board was not scored."""
    monkeypatch.setattr(rao, "decide", lambda *a, **k: rec)
    monkeypatch.setattr(rss, "isolation_state", lambda rw: 0)
    ctrl = SimpleNamespace(r33=r33.Game(), visits=[{}] * 12)
    row = r33.shadow_exit(None, None, ctrl, 974001, 300, None, None, None, None, "shop", True, 40)
    assert set(row) == set(r33.COLUMNS) and "current_mean" in r33.COLUMNS
    assert row["current_mean"] == want and type(row["current_mean"]) is type(want)
