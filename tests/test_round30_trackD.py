"""Round 30 Stage F Track D (facts_plan.md section 2): the F1 voucher-list methods, the F4 value rule and the F2
replica of get_new_boss. Engine fixtures use only the F1 validation block 932000-932299 (no-play lists, no agent)."""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
pytest.importorskip("jackdaw._core")

import round30_voucher_list as vl  # noqa: E402

SHOP19 = ROOT / "jobs" / "round30_trackD" / "shop19_full2" / "games"


def test_engine_and_replica_agree_on_validation_deals():
    for d in (932000, 932001, 932137, 932299):
        assert vl.engine(d) == vl.replica(d)


def test_replica_stream_state_equals_the_engine_snapshot():
    """The first `Voucher1` (and its resample) stream values the engine stores equal the replica's advance."""
    import jackdaw._core as jd
    s = json.loads(jd.Game.new("b_red", 1, "932000").snapshot())["rng"]
    assert s["hashed_seed"] == vl.pseudohash("932000")
    for key, v in s["streams"].items():
        if key.startswith("Voucher1"):
            assert v == vl.advance(vl.pseudohash(key + "932000"))


def test_pool_filter_requires_and_in_shop_exclusion():
    used, none = frozenset({"v_hone"}), frozenset()
    assert not vl.available("v_glow_up", "v_hone", none, none, none, False)       # requires not redeemed
    assert vl.available("v_glow_up", "v_hone", used, none, none, False)
    assert not vl.available("v_hone", None, used, none, none, False)              # already redeemed
    assert not vl.available("v_blank", None, none, frozenset({"v_blank"}), none, False)   # already in the shop
    assert not vl.available("v_blank", None, none, none, frozenset({"v_blank"}), False)   # used_jokers mark
    assert vl.available("v_blank", None, none, none, frozenset({"v_blank"}), True)        # ... unless Showman


def test_in_shop_exclusion_resamples():
    first = vl.draw("932000", 1)
    other = vl.draw("932000", 1, in_shop=frozenset({first}))
    assert first == "v_hieroglyph" and other != first


def test_no_play_list_never_offers_a_tier_two_voucher():
    tier2 = {k for k, r in vl.VOUCHERS if r}
    for d in range(932000, 932040):
        assert not tier2 & set(vl.replica(d))


@pytest.mark.skipif(not SHOP19.exists(), reason="shop19 probe records not copied to this worktree")
def test_known_probe_cell_repeat():
    """A cell where the list repeats a voucher at consecutive antes (an unbought voucher is drawn again), and the
    probe game reached the later ante: the record shows the same voucher at both antes' visit entries."""
    deal, ante, copy = PROBE_CELL
    L = vl.replica(deal)
    assert L[ante - 1] == L[ante]
    start = deal - (deal - 932000) % 25
    d = json.loads(gzip.open(SHOP19 / f"shop13c_s{copy}+ov2_AO_{start}.json.gz").read())
    seen = {}
    for s in d["probe"][str(deal)]:
        if s["ph"] == "shop" and s["v"] not in seen:
            seen[s["v"]] = (s["ante"], [o["k"] for o in s["off"] if o["ar"] == "shop_vouchers"])
    by_ante = {a: v for a, v in seen.values()}
    assert by_ante[ante] == by_ante[ante + 1] == [L[ante - 1]]


PROBE_CELL = (932008, 3, 1)   # Director's Cut at Antes 3 and 4 of 932008; copy 1 reached Ante 4


def test_f4_value_is_the_equal_weighted_mean_of_the_other_four():
    import round30_f4_headroom as f4
    rates = {b: {"loss": x} for b, x in zip(f4.SHOWDOWN, (0.8, 0.4, 0.7, 0.4, 0.95))}
    v = f4.values(rates)
    assert v["bl_final_vessel"] == pytest.approx(0.95 - (0.8 + 0.4 + 0.7 + 0.4) / 4)
    assert v["bl_final_acorn"] == pytest.approx(0.8 - (0.4 + 0.7 + 0.4 + 0.95) / 4)
    assert set(v) == set(f4.F3)


def test_f2_boss_replica_matches_the_engine_draw():
    """expected_boss on a snapshot equals the boss jackdaw draws next (the Ante 1 boss of a fresh game, replayed)."""
    import jackdaw._core as jd
    import round30_f2_probe as f2
    for d in (932000, 932001, 932002):
        g = jd.Game.new("b_red", 1, str(d))
        s = json.loads(g.snapshot())
        s0 = json.loads(json.dumps(s))
        s0["rng"]["streams"].pop("boss")
        boss = s["round_resets"]["blind_choices"]["Boss"]
        # the Ante 1 draw started from the fresh stream pseudohash('boss' + seed) and bosses_used all 0 but this one
        s0["rng"]["streams"]["boss"] = vl.pseudohash("boss" + str(d))
        s0["sets"]["bosses_used"] = {k: 0 for k in s["sets"]["bosses_used"]}
        assert f2.expected_boss(s0) == boss
