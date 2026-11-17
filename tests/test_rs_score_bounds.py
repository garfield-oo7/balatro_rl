"""Stage 2 step 4 on jackdaw 0.2.3 (py-rust023): the bounds edits of `rust_score.Scorer.bounds` (plan:207-225;
stage0.md (i) and its Stage 2 obligations): the global N from the code-constant odds, per-joker odds, Misprint, the
Lucky / Glass stream edits sized to the worst-case roll count with their after-preview checks (fail closed), the
deterministic shortcut against 42404f6's dynamic class (Q6), the dollar_buffer gate, and provenance of the bounds."""
from __future__ import annotations

import copy

import pytest

import test_rs_score_support as T
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand

rs = T.rs
need_s2 = pytest.mark.skipif(not (T.S2 / "golden" / "honest").is_dir(), reason=f"Stage 2 data missing in {T.S2}")
need_s54 = pytest.mark.skipif(not (T.S54 / "fixtures54.jsonl.gz").exists(), reason=f"step 5/4 data missing in {T.S54}")


def fx(ids=None):
    for rec in T.fixture_records():
        if ids is None or rec["id"] in ids:
            yield rec


def _dict(normal, played_centers, jokers=()):
    hand = [{"sort_id": i + 1, "center": c, "base": {"id": 2 + i, "suit": "Spades", "nominal": 2 + i, "value": str(2 + i)},
             "seal": None, "ability": {}} for i, c in enumerate(played_centers)]
    return {"game": {"probabilities_normal": normal}, "areas": {"hand": hand, "jokers": list(jokers)},
            "rng": {"hashed_seed": 0.25, "streams": {}}}


# ------------------------------------------------------------------------------------------------- the low plan
@pytest.mark.parametrize("normal, cards, N, edits", [
    (1, ["m_lucky", "m_glass"], rs.TINY_N, set()),
    (2, ["m_glass"], rs.TINY_N, set()),
    (4, ["m_glass"], 4.0, set()),                                    # two Oops: Glass certain (4/4), nothing to miss
    (4, ["m_lucky"], rs.TINY_N, set()),                              # Lucky mult (5) and money (15) both impossible
    (4, ["m_glass", "m_lucky"], 4.0, {"lucky_mult", "lucky_money"}), # Glass certain: Lucky rolls must miss by stream
    (8, ["m_lucky"], 5.0, {"lucky_money"}),                          # Stage 0 (i): mult certain, money by stream
    (8, ["m_glass", "m_lucky"], 5.0, {"lucky_money"}),
    (16, ["m_glass", "m_lucky"], 15.0, set()),                       # every constant certain
    (8, ["c_base"], rs.TINY_N, set()),
])
def test_low_plan_global_n_from_the_constant_odds(normal, cards, N, edits):
    """42404f6's low roll is 1 - 2^-52, so an effect of odds o fires iff normal >= o. Per combo, N is the largest
    constant (Glass 4, Lucky mult 5, Lucky money 15) the played cards reach and the live odds make certain (else
    1e-300); every reached constant above the live odds that N would leave possible gets a stream edit."""
    plan = rs._LowPlan(_dict(normal, cards), _dict(normal, cards)["areas"]["hand"])  # noqa: SLF001
    assert plan.N == N and set(plan.edits) == edits
    for k, (thr, n) in plan.edits.items():
        assert thr == pytest.approx(N / rs.CONSTANT_ODDS[k]) and n >= 1


def test_low_and_high_joker_edits():
    """Per-joker odds: N where 42404f6's low roll fires (live >= odds), else 1e308; Misprint max = min (low), min =
    max (high); high N = 1e9."""
    jok = [{"center": "j_bloodstone", "ability": {"extra": {"odds": 2, "Xmult": 1.5}}},
           {"center": "j_space", "ability": {"extra": 4}},
           {"center": "j_misprint", "ability": {"extra": {"min": 0, "max": 23}}}]
    for normal, blood, space in ((1, 1e308, 1e308), (2, "N", 1e308), (4, "N", "N")):
        d = _dict(normal, ["c_base"], copy.deepcopy(jok))
        plan = rs._LowPlan(d, d["areas"]["hand"])  # noqa: SLF001
        rs._apply_low(d, plan)  # noqa: SLF001
        j = d["areas"]["jokers"]
        assert j[0]["ability"]["extra"]["odds"] == (plan.N if blood == "N" else blood)
        assert j[1]["ability"]["extra"] == (plan.N if space == "N" else space)
        assert j[2]["ability"]["extra"] == {"min": 0, "max": 0}
    d = _dict(1, ["c_base"], copy.deepcopy(jok))
    rs._apply_high(d)  # noqa: SLF001
    assert d["game"]["probabilities_normal"] == 1e9 and d["areas"]["jokers"][2]["ability"]["extra"] == {"min": 23, "max": 23}


def test_lucky_roll_bound_counts_retriggers():
    """1 per played Lucky card, + Red seal, + Hack on 2-5, + Sock and Buskin on faces (Pareidolia: all), + Dusk,
    + Seltzer, + Blueprint / Brainstorm copying the largest, + Hanging Chad once."""
    d = _dict(8, ["m_lucky", "m_lucky", "c_base"])
    hand = d["areas"]["hand"]
    hand[0]["seal"] = "Red"                                   # rank 2, Red seal
    hand[1]["base"]["id"] = 12                                # a Queen
    assert rs.lucky_roll_bound(d, hand) == 2 + 1
    d["areas"]["jokers"] = [{"center": "j_hack", "ability": {"extra": 1}},
                            {"center": "j_sock_and_buskin", "ability": {"extra": 1}},
                            {"center": "j_hanging_chad", "ability": {"extra": 1}}]
    assert rs.lucky_roll_bound(d, hand) == (1 + 1 + 1) + (1 + 1) + 1
    d["areas"]["jokers"].append({"center": "j_blueprint", "ability": {}})
    assert rs.lucky_roll_bound(d, hand) == (1 + 1 + 1 + 1) + (1 + 1 + 1) + 1


@pytest.fixture
def dict_route():
    """Pin Stage 2's dict route (to_dict + replace_state): the controls below edit its board snapshot or its luck edits.
    The score API route has its own controls (test_rs_score_api.py)."""
    prev = rs.set_route("dict")
    yield
    rs.set_route(prev)


# ------------------------------------------------------------------------------------------------- stream edits
LUCKY_MONEY_IDS = {"bd_lucky_normal8", "bd_lucky_normal8+dm", "g54_glass_lucky_normal8", "g54_lucky_retrig_normal8",
                   "g54_lucky_bull_normal8", "g54_glass_lucky_normal4"}


def _low_parity(recs, monkeypatch=None):
    rs.set_rng_mode("copy")
    bad = n = 0
    for rec in recs:
        d = T.snap_of(rec)
        sc = rs.Scorer(Game.from_dict(d), view="honest")
        for cb in rec["honest"]["combos"]:
            lo, _ = sc.bounds(cb["view_combo"], cb["tooth_patch"])
            n += 1
            bad += bool(T.diff_fields(cb["low"], lo, sc._d, ("total", "chips", "mult", "dollars")))  # noqa: SLF001
    return n, bad


@need_s54
def test_stream_edit_exact_and_its_control(monkeypatch, dict_route):
    """With the stream edits the low bound is exact on every Lucky combo at normal 4 and 8 (parity tests); with the
    edit replaced by the live stream the roll check fails closed, and with the check also off the low bound differs."""
    recs = list(fx(LUCKY_MONEY_IDS))
    assert len(recs) == len(LUCKY_MONEY_IDS)
    n, bad = _low_parity(recs)
    assert n >= 29 and bad == 0
    monkeypatch.setattr(rs, "stream_state_with_rolls_at_least", lambda key, h, thr, n_: 0.123456789)
    with pytest.raises(rs.BoundsRouteError, match="below its threshold"):
        _low_parity(recs)
    monkeypatch.setattr(rs.Scorer, "_check_rolls", lambda self, d, post, plan: None)
    _, bad = _low_parity(recs)
    assert bad > 0


@need_s54
def test_worst_case_bound_fails_closed_when_too_small(monkeypatch, dict_route):
    """The after-preview advance check: Lucky cards with Red seals and Hack at normal 8 roll lucky_money more than
    once per card; a bound of 1 must raise, never pass silently."""
    rec = next(fx({"g54_lucky_retrig_normal8"}))
    monkeypatch.setattr(rs, "lucky_roll_bound", lambda d, played: 1)
    sc = rs.Scorer(Game.from_dict(T.snap_of(rec)), view="honest")
    with pytest.raises(rs.BoundsRouteError, match="advanced more than"):
        for cb in rec["honest"]["combos"]:
            sc.bounds(cb["view_combo"])


@need_s54
def test_zero_roll_check_fires(monkeypatch, dict_route):
    """No roll of an 'impossible but positive' stream may be exactly 0.0 (N / 1e308 > 0 fires on 0.0); the check
    raises when one is (the copied PRNG is patched to return 0.0)."""
    rec = next(fx({"bd_random_jokers"}))
    sc = rs.Scorer(Game.from_dict(T.snap_of(rec)), view="honest")
    import rust_rng as rr
    monkeypatch.setattr(rr, "rolls", lambda start, h, n: iter([0.0] * n))
    with pytest.raises(rs.BoundsRouteError, match="exactly 0.0"):
        for cb in rec["honest"]["combos"]:
            sc.bounds(cb["view_combo"])


def test_stream_search_fails_closed(monkeypatch):
    monkeypatch.setattr(rs, "STREAM_SEARCH_BUDGET", 3)
    rs._stream_cache.clear()  # noqa: SLF001
    with pytest.raises(rs.BoundsRouteError, match="no lucky_mult stream state"):
        rs.stream_state_with_rolls_at_least("lucky_mult", 0.4321, 0.8, 30)


# ------------------------------------------------------------------------------------------------- deterministic
@need_s2
@need_s54
def test_deterministic_shortcut_and_static_vs_dynamic_class():
    """Q6. For every board the key audit classes deterministic (no chance joker, no Lucky or Glass card in the view's
    hand): 42404f6's dynamic class agrees (`high is low`, its low pass rolled nothing) on every combo, and the shared
    result equals both per-hand edited boards, every field. The reverse (dynamic deterministic, static not: a chance
    card held but not played) is counted, not an error."""
    rs.set_rng_mode("copy")
    static = agree = dyn_only = 0
    recs = [*T.golden_records("honest"), *(r for r in T.fixture_records() if r["honest"])]
    for rec in recs:
        a = rec.get("answers") or rec["honest"]
        if not a["combos"]:
            continue
        d = T.snap_of(rec)
        sc = rs.Scorer(Game.from_dict(d), view="honest")
        for cb in a["combos"]:
            if sc.deterministic:
                static += 1
                assert cb["high_is_low"], (T.rid(rec), cb["view_combo"])
                shared, _ = sc.bounds(cb["view_combo"], cb["tooth_patch"], full=True)
                lo, hi = sc.bounds_per_hand(cb["view_combo"], full=True)
                for r in (lo, hi):
                    assert shared.fields() == r.fields(), (T.rid(rec), cb["view_combo"])
                agree += 1
            elif cb["high_is_low"]:
                dyn_only += 1
    assert static > 1500 and agree == static, (static, agree)
    print(f"static deterministic {static}, dynamic-only deterministic {dyn_only}")


# ------------------------------------------------------------------------------------------------- dollar_buffer
@need_s54
def test_dollar_buffer_gate_switched_effect_control():
    """The pre-named rule fix (plan:117-125). LABEL: switched-effect control, total only. On every combo of a Bull /
    Bootstraps fixture whose total differs from 42404f6's, the same board with every in-hand dollar source switched
    off (Gold seals, Lucky money, Matador, Business, Parking...) gives 42404f6's total, bit-equal (dollars differ by
    construction). Rust's own bounds stay its edited boards' results (no overwrite)."""
    rs.set_rng_mode("copy")
    gated = equal = 0
    for rec in T.fixture_records():
        d = T.snap_of(rec)
        if not any(j["center"] in rs.DOLLAR_JOKERS and not j.get("debuff") for j in d["areas"]["jokers"]):
            continue
        g = Game.from_dict(d)
        for view, combos in (("legacy", rec["legacy"]["combos"]), ("honest", rec["honest"]["combos"])):
            sc = rs.Scorer(g, view=view)
            for cb in combos:
                if view == "legacy":
                    passes = [("base", cb["combo"], cb["score"], sc.score(cb["combo"]))]
                else:
                    lo, hi = sc.bounds(cb["view_combo"])
                    passes = [("low", cb["view_combo"], cb["low"], lo), ("high", cb["view_combo"], cb["high"], hi)]
                for which, combo, py, r in passes:
                    if float(py["total"]) == float(r.total):
                        equal += 1
                        continue
                    assert float(sc.switched_off(combo, which).total) == float(py["total"]), (rec["id"], which, combo)
                    gated += 1
    assert gated >= 40 and equal > 0, (gated, equal)


@need_s2
@need_s54
def test_rust_bounds_contain_rusts_own_play():
    """Rust's bounds hold Rust's real play from the live state (the C criterion on transferred states): every honest
    combo with no `honest_mismatch_reasons` (no live Hook, no face-down card) that the live game accepts, 2.1 and 2.3."""
    rs.set_rng_mode("copy")
    n = refused = 0
    recs = [*T.golden_records("honest"), *(r for r in T.fixture_records() if r["honest"])]
    for rec in recs:
        a = rec.get("answers") or rec["honest"]
        if a["honest_mismatch_reasons"] or not a["combos"]:
            continue
        g = Game.from_dict(T.snap_of(rec))
        sc = rs.Scorer(g, view="honest")
        for cb in a["combos"]:
            lo, hi = sc.bounds(cb["view_combo"])
            act = PlayHand(card_indices=tuple(cb["combo"]))
            if g.check(act) is not None:          # Cerulean Bell: the live game refuses a combo without its card
                refused += 1
                continue
            t = g.clone()
            t.step(act)
            assert float(lo.total) <= float(t.last_score.total) <= float(hi.total), (T.rid(rec), cb["combo"])
            n += 1
    assert n > 5000 and refused < 50, (n, refused)
    print(f"real plays inside the bounds {n}, refused by the live game (Cerulean Bell) {refused}")


# ------------------------------------------------------------------------------------------------- provenance
@need_s54
def test_bounds_do_not_read_the_live_rolls():
    """42404f6's bound passes never read the game's RNG (_BoundRandom). Mutating every live stream value (copy mode)
    changes no bound, on the chance fixtures; a plain copy-mode score() does change (control)."""
    rs.set_rng_mode("copy")
    ids = {"bd_random_jokers", "bd_lucky_normal8", "g54_glass_lucky_normal4", "g54_lucky_retrig_normal8",
           "bd_lucky_normal1", "e54_8ball_normal4_free", "bd_8ball_free_slots"}
    changed_control = 0
    for rec in fx(ids):
        d = T.snap_of(rec)
        m = copy.deepcopy(d)
        m["rng"]["streams"] = {k: round((v + 0.37) % 1.0, 13) for k, v in m["rng"]["streams"].items()}
        for k in ("misprint", "bloodstone", "space", "lucky_mult", "lucky_money", "glass", "8ball", "business", "parking"):
            m["rng"]["streams"].setdefault(k, 0.4242424242424)
        a, b = rs.Scorer(Game.from_dict(d), view="honest"), rs.Scorer(Game.from_dict(m), view="honest")
        la, lb = rs.Scorer(Game.from_dict(d), view="legacy"), rs.Scorer(Game.from_dict(m), view="legacy")
        for cb in rec["honest"]["combos"]:
            c = cb["view_combo"]
            assert [x.fields() for x in a.bounds(c, full=True)] == [x.fields() for x in b.bounds(c, full=True)], (rec["id"], c)
        for cb in rec["legacy"]["combos"]:
            changed_control += la.score(cb["combo"]).fields() != lb.score(cb["combo"]).fields()
    assert changed_control > 0
