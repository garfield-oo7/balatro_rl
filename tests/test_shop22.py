"""shop22 (shop22_plan.md section 8, tests 1-7): rule RB (replacement_rule's boss-aware variant of R), arms RBAO /
LH2RBAOa4, the production guard and the checker (shop22_check). Engine fixtures (tests 2 and 4's Pillar regression) use
synthetic boss rounds on deals 961020-961029 only; game tests play the shop13c_s1+ov2 final on non-panel deals
796020-796029 only (skipped where the model is absent); the checker tests use synthetic jobs. Never 961000-961019,
961100-961249 or 962000+."""
from __future__ import annotations

import copy
import itertools
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import joker_order_rule as jor  # noqa: E402
import lookahead_hand_rule as lhr  # noqa: E402
import public_view as pv  # noqa: E402
import replacement_rule as rao  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402

AGENT = "shop13c_s1+ov2"
GAME_DEALS = (796020, 796021, 796022, 796023, 796024)
FIXTURE_DEALS = ("961020", "961021", "961022")


# ------------------------------------------------------------------------------------------------ engine fixtures
def _setup_cards(d, wild_stone=True, played=True):
    """Wild and Stone cards and played_this_ante history on the deck (before the draw)."""
    for i, c in enumerate(d["areas"]["deck"]):
        if wild_stone and i % 7 == 1:
            c["center"] = "m_wild"
        elif wild_stone and i % 7 == 4:
            c["center"] = "m_stone"
        if played and i % 3 == 0:
            c["ability"]["played_this_ante"] = True


def _level2(d):
    for h in d["hands"].values():
        h["level"], h["chips"], h["mult"] = 2, h["chips"] * 2, h["mult"] * 2


def boss_round(seed: str, key: str, jokers=(), ante=5, level2=False):
    """(the pre-select dict RB builds from, the engine's first decision dict of B's round): Game.new, the jokers
    added by the engine, $50, the ante, B as the boss on deck (Small and Big skipped), cards set up, one SelectBlind."""
    from jackdaw.core import Game
    g = Game.new(seed=seed)
    for j in jokers:
        g.debug_add(j)
    d = g.to_dict()
    d["game"]["dollars"] = 50
    rr = d["round_resets"]
    rr["ante"] = rr["blind_ante"] = ante
    rr["blind_choices"]["Boss"] = key
    rr["blind_states"] = {"Small": "Skipped", "Big": "Skipped", "Boss": "Select"}
    d["game"]["blind_on_deck"] = "Boss"
    _setup_cards(d)
    if level2:
        _level2(d)
    pre = copy.deepcopy(d)
    g = Game.from_dict(d)
    g.step(next(a for a in g.legal_actions() if type(a).__name__ == "SelectBlind"))
    return pre, g.to_dict()


def _normalized(d, seed_str):
    """R's neutral round counters and a fresh NOPEEK RNG on a copy (the normalisation the plan names)."""
    d = copy.deepcopy(d)
    rr = d["round_resets"]
    d["current_round"].update(hands_left=rr["hands"], discards_left=rr["discards"], hands_played=0, discards_used=0)
    d["rng"] = rs.fresh_rng(seed_str)
    d["run"] = dict(d["run"], seed=seed_str)
    return d


def _subsets(n):
    return [c for k in range(1, 6) for c in itertools.combinations(range(n), k)]


def _totals(d, combos):
    from jackdaw.core import Game
    g = Game.from_dict(d)
    return [int(g.preview_play(c).total) for c in combos]


JOKER_SETS = ((), ("j_bull", "j_bootstraps", "j_raised_fist", "j_baron"), ("j_smeared", "j_pareidolia"))


def _rb_side(real, pre, spec, nopeek):
    """RB's board on the engine's real round: the same cards, order, jokers and RNG; R's neutral record, debuffs
    cleared and blind_on_deck Small as ShopBoard writes them; then RB's builder (`apply_boss`) and RB's hand size."""
    b = _normalized(real, nopeek)
    b["blind"] = rs.small_blind_dict(rs3.small_blind_chips(pre))
    b["game"]["blind_on_deck"] = "Small"
    b["areas"] = dict(b["areas"], hand=[dict(c, debuff=False) for c in b["areas"]["hand"]],
                      deck=[dict(c, debuff=False) for c in b["areas"]["deck"]])
    rao.apply_boss(b, spec, 0)
    b["game"]["hand_size"] = int(pre["game"]["hand_size"]) + spec.size_delta
    return b


# ------------------------------------------------------------------------------------------------ test 2: builder vs engine
@pytest.mark.parametrize("key", sorted(rao.BOSS_TABLE))
def test_builder_matches_the_engine_active(key):
    """Active B: exact record, flags and hand size at the first decision; score-equivalent totals on every subset."""
    n_scored = 0
    for si, seed in enumerate(FIXTURE_DEALS):
        for jokers in JOKER_SETS:
            pre, real = boss_round(seed, key, jokers, level2=(key == "bl_arm" and si == 1))
            spec = rao.boss_spec(key, pre)
            assert spec.active and not spec.disabled and not real["blind"]["disabled"]
            assert spec.record == real["blind"], (seed, jokers, spec.record, real["blind"])     # every field
            for c in real["areas"]["hand"] + real["areas"]["deck"]:
                assert rao.boss_flag(lhr.scrub(dict(c, debuff=False)), spec) == bool(c["debuff"]), (seed, jokers, c)
            assert int(pre["game"]["hand_size"]) + spec.size_delta == int(real["game"]["hand_size"])
            if jokers == JOKER_SETS[2] and seed != FIXTURE_DEALS[0]:
                continue                                               # score checks: every set on the first deal
            nopeek = f"NOPEEK{si * 1000 + 17}"
            combos = _subsets(len(real["areas"]["hand"]))
            assert _totals(_rb_side(real, pre, spec, nopeek), combos) == _totals(_normalized(real, nopeek), combos), \
                (seed, jokers)
            n_scored += 1
    assert n_scored >= 3


@pytest.mark.parametrize("key", sorted(rao.BOSS_TABLE))
def test_builder_matches_the_engine_disabled(key):
    """Chicot: the engine's real disabled round has no debuffs and Manacle's size restored; RB's neutral board matches
    those flags and that size, its record is R's small_blind_dict contract, and its totals equal the real disabled
    round's under the same normalisation."""
    for si, seed in enumerate(FIXTURE_DEALS[:2]):
        pre, real = boss_round(seed, key, ("j_chicot", "j_bull", "j_raised_fist", "j_baron"))
        spec = rao.boss_spec(key, pre)
        assert spec.disabled and not spec.active and spec.record is None and spec.size_delta == 0
        assert real["blind"]["key"] == key and real["blind"]["disabled"] is True
        assert not any(c["debuff"] for c in real["areas"]["hand"] + real["areas"]["deck"])
        assert all(rao.boss_flag(c, spec) is False for c in real["areas"]["hand"])
        assert int(real["game"]["hand_size"]) == int(pre["game"]["hand_size"])
        nopeek = f"NOPEEK{si * 1000 + 3}"
        rb_side = _rb_side(real, pre, spec, nopeek)
        assert rb_side["blind"] == rs.small_blind_dict(rs3.small_blind_chips(pre))
        combos = _subsets(len(real["areas"]["hand"]))
        assert _totals(rb_side, combos) == _totals(_normalized(real, nopeek), combos), seed


def test_builder_semantics_examples():
    """The card predicates on hand-made cards: Wild is every suit, Stone none (a face only with Pareidolia), Smeared
    joins the colours, Pillar reads played_this_ante; an unknown boss raises (fail closed)."""
    base = {"base": {"suit": "Hearts", "id": 12}, "center": "c_base", "ability": {}}
    wild, stone = dict(base, center="m_wild"), dict(base, center="m_stone")
    for suit in ("Hearts", "Diamonds", "Spades", "Clubs"):
        assert rao.is_suit_boss(wild, suit, False) and not rao.is_suit_boss(stone, suit, True)
    assert rao.is_suit_boss(base, "Diamonds", True) and not rao.is_suit_boss(base, "Diamonds", False)
    assert not rao.is_suit_boss(base, "Spades", True)
    assert rao.is_face_boss(base, False) and not rao.is_face_boss(stone, False) and rao.is_face_boss(stone, True)
    pillar = rao.BossSpec("bl_pillar", True, False, {}, ("pillar",))
    assert rao.boss_flag(dict(base, ability={"played_this_ante": True}), pillar)
    assert not rao.boss_flag(base, pillar)
    with pytest.raises(ValueError):
        rao.boss_spec("bl_final_bell", {"areas": {"jokers": []}, "round_resets": {}})


def test_blind_on_deck_does_not_move_a_total():
    """ShopBoard writes blind_on_deck Small; on a real active boss round with Bull and Bootstraps the engine's Boss
    value gives the same totals (advisor check, reported)."""
    for key in ("bl_flint", "bl_ox", "bl_tooth", "bl_hook", "bl_arm", "bl_psychic"):
        pre, real = boss_round("961023", key, JOKER_SETS[1])
        a = _normalized(real, "NOPEEK5")
        b = copy.deepcopy(a)
        b["game"]["blind_on_deck"] = "Small"
        combos = _subsets(len(real["areas"]["hand"]))
        assert _totals(a, combos) == _totals(b, combos), key


# ------------------------------------------------------------------------------------------------ model fixtures
def _model():
    from rust_shop_panel import agent_row
    path, flags = agent_row(AGENT)
    if not (ROOT / path).exists():
        pytest.skip("model absent")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(ROOT / path), device="cpu"), flags


def stack(flags):
    """The panel's wrapper stack (rust_shop_panel.run_job): the recorder makes blinds_done real."""
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from obs_exposure import ExposureWrapper
    from rust_shop_panel import HandEventWrapper
    rec = BlindRecorder(CrashCaptureWrapper(ExposureWrapper(make_env(**flags)), source="test_shop22"))
    return HandEventWrapper(rec), rec


@pytest.fixture(scope="module")
def model_flags():
    return _model()


@pytest.fixture(scope="module")
def states(model_flags):
    """Every R-scope exit of AO games on 796021-796022: the snapshot and the live facts R reads."""
    model, flags = model_flags
    from evaluate import make_env
    caps, real = [], jor.fire

    def spy(env, rw, seed, step, visit, null=False):
        d = rs3.snapshot_of(rw.cache).d
        if rao.in_scope("shop", d):
            table, base = rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)
            sell = [i for i in range(len(d["areas"]["jokers"]))
                    if (e := rao._entry(table, rao.SELL_JOKER, i)) is not None and base[e]]   # noqa: SLF001
            g = rw.cache.game
            caps.append({"d": copy.deepcopy(d), "sellable": sell, "hidden": pv.gate_j(g),
                         "owns_stone": pv.owns_stone(g, list(g.hand)), "deal": seed, "visit": visit})
        return real(env, rw, seed, step, visit, null)
    jor.fire = spy
    try:
        for deal in (796021, 796022):
            rss.play_seed(make_env(**flags), model, rss.ShopController("AO"), deal)
    finally:
        jor.fire = real
    return caps


def with_boss(st, key, d=None):
    d = copy.deepcopy(st["d"] if d is None else d)
    d["round_resets"]["blind_choices"]["Boss"] = key
    return d


def ev_rb(st, d=None, **kw):
    kw = {"sellable": st["sellable"], "hidden": st["hidden"], "owns_stone": st["owns_stone"], "deal": st["deal"],
          "visit": st["visit"], **kw}
    return rao.evaluate_rb(st["d"] if d is None else d, **kw)


@pytest.fixture(scope="module")
def scored_states(states):
    """Captured exits whose RB firing reaches the pairs (at least one good pre-flight)."""
    out = [s for s in states if ev_rb(s).row["preflight_ok"] > 0]
    assert len(out) >= 2, "too few scored exits on 796021-796022"
    return out


def _board(st, keys, dollars=200):
    """The state with its jokers replaced by `keys` (added by the engine after selling every held joker)."""
    g = rs.game_from_dict(copy.deepcopy(st["d"]))
    while list(g.jokers):
        g.step(["SellCard", "jokers", 0])
    for k in keys:
        g.debug_add(k)
    d = rs.game_to_dict(g)
    d["game"]["dollars"] = dollars
    assert d["phase"] == "shop" and len(d["areas"]["jokers"]) == len(keys)
    return d


def _same_scores(f):
    """RB's scores equal the shadow R's on every board the firing scored."""
    assert np.array_equal(f.old, f.shadow_old)
    n = 0
    for p in f.pairs:
        if "new" in p.get("rb", {}) and "new" in p.get("sh", {}):
            assert np.array_equal(p["rb"]["new"], p["sh"]["new"]), (p["sell_key"], p["buy_key"])
            n += 1
    assert f.row["boss_changed"] == 0 and f.row["divergence"] == "" and f.row["raw_divergence"] == ""
    return n


# ------------------------------------------------------------------------------------------------ test 3: no-effect bosses
def test_neutral_bosses_and_disabled_boss_score_as_r(scored_states):
    st = scored_states[0]
    n = 0
    for key in rao.NEUTRAL_BOSSES:
        f = ev_rb(st, with_boss(st, key))
        assert f.row["boss_active"] == 1 and f.row["tainted"] == 0
        n += _same_scores(f)
    for key in ("bl_water", "bl_needle", "bl_wall"):                    # Bull, Bootstraps, Raised Fist, Baron + one S
        d = with_boss(st, key, _board(st, ("j_bull", "j_bootstraps", "j_raised_fist", "j_baron", "j_joker")))
        f = ev_rb(st, d, sellable=list(range(5)))
        assert f.row["preflight_ok"] > 0
        n += _same_scores(f)
    for key in ("bl_flint", "bl_head", "bl_pillar", "bl_manacle", "bl_psychic", "bl_hook", "bl_tooth"):   # Chicot
        d = with_boss(st, key, _board(st, ("j_chicot", "j_bull", "j_raised_fist", "j_baron", "j_joker")))
        for c in d["areas"]["deck"][::3]:
            c["ability"]["played_this_ante"] = True
        f = ev_rb(st, d, sellable=list(range(5)))
        assert f.row["boss_disabled"] == 1 and f.row["boss_active"] == 0 and f.row["pillar_pool"] == 0
        n += _same_scores(f)
    assert n >= 10


def test_active_boss_changes_scores(scored_states):
    """Not vacuous: an active Flint (halved base) changes the firing's scores."""
    st = scored_states[0]
    f = ev_rb(st, with_boss(st, "bl_flint"))
    assert f.row["boss_active"] == 1 and f.row["boss_changed"] == 1 and f.old.mean() < f.shadow_old.mean()


# ------------------------------------------------------------------------------------------------ test 4: no peeking
def _rb_signature(st, d, owns_stone=None):
    f = ev_rb(st, d, owns_stone=st["owns_stone"] if owns_stone is None else owns_stone)
    est = f.rb_estimator
    size = est.board_size(d, est.current)
    hist = [[(pv.public_key(c), bool(c["ability"].get("played_this_ante"))) for c in est.hand(k, size)]
            for k in range(len(est.draws))]
    flags = [[rao.boss_flag(c, est.current) for c in est.hand(k, size)] for k in range(len(est.draws))]
    return {"hands": hist, "flags": flags, "size": size, "record": est.current.record, "old": f.old.tolist(),
            "outcome": f.outcome, "pairs": [(p["i"], p["slot"], p["status"], p.get("rb", {}).get("status"),
                                             p["rb"]["new"].tolist() if "new" in p.get("rb", {}) else None)
                                            for p in f.pairs],
            "choice": None if f.choice is None else (f.choice["i"], f.choice["slot"])}


@pytest.mark.parametrize("key", ["bl_pillar", "bl_head", "bl_plant", "bl_manacle", "bl_hook"])
def test_rb_deterministic_and_public(scored_states, key):
    st = scored_states[0]
    d0 = with_boss(st, key)
    for c in d0["areas"]["deck"][::4]:
        c["ability"]["played_this_ante"] = True
    base = _rb_signature(st, d0)
    assert base == _rb_signature(st, copy.deepcopy(d0))
    rng = np.random.default_rng(11)
    shuffled = copy.deepcopy(d0)
    deck = shuffled["areas"]["deck"]
    shuffled["areas"]["deck"] = [deck[i] for i in rng.permutation(len(deck))]
    assert base == _rb_signature(st, shuffled)
    private = copy.deepcopy(shuffled)
    for c in private["areas"]["deck"]:
        c["base"]["times_played"] = int(rng.integers(0, 9))
        c["base"]["suit_nominal_original"] = float(rng.random())
    assert base == _rb_signature(st, private)
    stoned = copy.deepcopy(d0)
    stoned["areas"]["deck"][5]["center"] = "m_stone"
    s_base = _rb_signature(st, stoned, owns_stone=True)
    hidden = copy.deepcopy(stoned)
    h = hidden["areas"]["deck"][5]
    other = next(c for c in hidden["areas"]["deck"] if c["base"]["id"] != h["base"]["id"]
                 and c["base"]["suit"] != h["base"]["suit"])
    h["base"], h["front"] = copy.deepcopy(other["base"]), other["front"]
    hidden["areas"]["deck"] = [hidden["areas"]["deck"][i] for i in rng.permutation(len(hidden["areas"]["deck"]))]
    assert s_base == _rb_signature(st, hidden, owns_stone=True)


def _duplicate_pair(d):
    """Sol r2's fixture: deck card 0 copied into position 1 (keeping position 1's sort id), opposite histories; and
    the same snapshot with only those two live deck positions exchanged."""
    cards = d["areas"]["deck"]
    a = copy.deepcopy(cards[0])
    b = copy.deepcopy(a)
    b["sort_id"] = cards[1]["sort_id"]
    a["ability"]["played_this_ante"] = True
    b["ability"]["played_this_ante"] = False
    cards[0], cards[1] = a, b
    e = copy.deepcopy(d)
    e["areas"]["deck"][0], e["areas"]["deck"][1] = e["areas"]["deck"][1], e["areas"]["deck"][0]
    return d, e


def _pillar_estimator_scores(d, monkeypatch=None):
    est = rao.BossEstimator(d, 961020, 1)
    size = est.board_size(d, est.current)
    hist = [[(pv.public_key(c), bool(c["ability"].get("played_this_ante"))) for c in est.hand(k, size)]
            for k in range(len(est.draws))]
    return est, hist, est.scores(d).tolist()


def test_pillar_duplicate_history_regression(monkeypatch):
    """Sol r2 MF1 on 961020: two equal-public-key cards with opposite played_this_ante, swapped in the live deck, give
    the same RB samples (with their histories) and scores under an active Pillar; without RB's re-sort they do not."""
    from jackdaw.core import Game
    d0 = Game.new(seed="961020").to_dict()
    d0["round_resets"]["blind_choices"]["Boss"] = "bl_pillar"
    d, e = _duplicate_pair(d0)
    ex, hx, sx = _pillar_estimator_scores(d)
    ey, hy, sy = _pillar_estimator_scores(e)
    assert ex.pillar and ey.pillar and all(np.array_equal(a, b) for a, b in zip(ex.draws, ey.draws))
    assert hx == hy and sx == sy
    monkeypatch.setattr(rao, "pillar_pool", lambda pool: pool)          # R's pool order: the private tie leaks
    _, hx2, sx2 = _pillar_estimator_scores(d)
    _, hy2, sy2 = _pillar_estimator_scores(e)
    assert hx2 != hy2 and sx2 != sy2


def test_pillar_duplicate_history_choice(scored_states):
    """The same regression on a scored shop exit: samples, scores and RB's choice unchanged."""
    st = scored_states[0]
    d, e = _duplicate_pair(with_boss(st, "bl_pillar"))
    assert _rb_signature(st, d) == _rb_signature(st, e)


# ------------------------------------------------------------------------------------------------ test 6: forced failures
def _boom(*a, **k):
    raise ValueError("forced")


def _only(base_d, fn, current: bool):
    """A scorer that fails (fn) on the current board (current=True) or on the first replacement board only."""
    seen = []

    def scorer(est, base):
        if (base is base_d) == current and (current or not seen):
            if not current:
                seen.append(1)
            return fn()
        return est.scores(base)
    return scorer


ATT = rao.ATTEMPTS


def _att(f):
    return tuple(int(f.row[k]) for k in ATT)


def test_forced_failures_schedule_and_counters(scored_states):
    st = scored_states[0]
    d = with_boss(st, "bl_flint")
    ok = ev_rb(st, d)
    P = ok.row["preflight_attempts"]
    assert P >= 1 and _att(ok) == (1, 1, P, P, P) and ok.row["tainted"] == 0
    nan = lambda: np.full(32, np.nan)                                     # noqa: E731
    # RB current board: both current boards attempted, the firing stops (no pre-flight, no swap)
    for fn in (_boom, nan):
        f = ev_rb(st, d, rb_scorer=_only(d, fn, True))
        assert _att(f) == (1, 1, 0, 0, 0) and f.row["current_fail"] == 1 and f.row["shadow_current_fail"] == 0
        assert f.outcome == "current_fail" and f.row["shadow_outcome"] == "not_reached" and f.choice is None
        assert f.row["tainted"] == 1 and f.row["divergence"] == ""
    # shadow current board
    f = ev_rb(st, d, shadow_scorer=_only(d, _boom, True))
    assert _att(f) == (1, 1, 0, 0, 0) and f.row["shadow_current_fail"] == 1 and f.row["current_fail"] == 0
    assert f.outcome == "shadow_current_fail" and f.row["shadow_outcome"] == f.row["shadow_decision"] == "current_fail"
    assert f.choice is None and f.row["tainted"] == 1 and f.row["divergence"] == ""
    # the shared pre-flight (first pair only): counted once, neither scorer attempts that pair
    calls = []

    def pre(*a):
        calls.append(1)
        if len(calls) == 1:
            raise rao.PreflightFail("forced")
        return rao.preflight(*a)
    f = ev_rb(st, d, pre=pre)
    assert _att(f) == (1, 1, P, P - 1, P - 1) and f.row["preflight_fail"] == 1
    assert f.row["scorer_fail"] == f.row["shadow_scorer_fail"] == 0 and f.row["tainted"] == 1
    assert f.row["divergence"] == ""
    # RB replacement board (first pair): the shadow still scores that pair
    f = ev_rb(st, d, rb_scorer=_only(d, _boom, False))
    assert _att(f) == (1, 1, P, P, P) and f.row["scorer_fail"] == 1 and f.row["shadow_scorer_fail"] == 0
    p0 = next(p for p in f.pairs if p.get("rb", {}).get("status") == "scorer_fail")
    assert p0["sh"]["status"] in ("pass", "fail", "degenerate") and f.row["tainted"] == 1 and f.row["divergence"] == ""
    # shadow replacement board (first pair): RB still scores it; the shadow is recorded failed, never "none"
    f = ev_rb(st, d, shadow_scorer=_only(d, nan, False))
    assert _att(f) == (1, 1, P, P, P) and f.row["shadow_scorer_fail"] == 1 and f.row["scorer_fail"] == 0
    p0 = next(p for p in f.pairs if p.get("sh", {}).get("status") == "scorer_fail")
    assert p0["rb"]["status"] in ("pass", "fail", "degenerate")
    assert f.row["shadow_outcome"] == "scorer_fail" and f.row["tainted"] == 1 and f.row["divergence"] == ""
    # failure share inputs: every failure in its own counter, disjoint
    for g in (f,):
        assert sum(int(g.row[k]) for k in rao.FAILURES) == 1


# ------------------------------------------------------------------------------------------------ arms, identity, guard
def test_rb_arms_identity_and_streams(monkeypatch):
    import rust_shop_panel as rsp
    assert rss.ARMS["RBAO"] == {**rss.ARMS["AO"], "rb": True}
    assert rss.ARMS["LH2RBAOa4"] == {**rss.ARMS["LH2AOa4"], "rb": True}
    assert rss.lh_config("LH2RBAOa4") == rss.lh_config("LH2RAOa4")
    assert not any(v.get("rb") for k, v in rss.ARMS.items() if k not in ("RBAO", "LH2RBAOa4"))
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_shop22.py", {"actions": 640}
    for ref, new in (("RAO", "RBAO"), ("LH2RAOa4", "LH2RBAOa4")):
        a, b = rsp.identity(path, flags, ref), rsp.identity(path, flags, new)
        assert b["rb"] == rao.rb_config() and b["rb"]["r"] == a["rao"] == rao.config()
        assert {k: v for k, v in b.items() if k != "rb"} == {k: v for k, v in a.items() if k != "rao"}
    assert rsp.arm_streams("RBAO")[-2:] == rsp.RB_STREAMS and rsp.arm_streams("RBAO")[:-2] == rsp.arm_streams("AO")
    merged = rsp.merge_chunks([{"agent": "x", "arm": "RAO", "rows": [], "seconds": 0.0, "identity": {}}])
    assert not any(k in merged[0] for k in rsp.RB_STREAMS)
    assert rao.config()["digest"].startswith("1a1ade4a")                 # R's digest as recorded by shop21


def test_shop22_production_guard(monkeypatch):
    monkeypatch.delenv(rss.SHOP22_PRODUCTION_ENV, raising=False)
    for deal in (961100, 961249, 962000, 962999):
        with pytest.raises(rss.Shop22ReservedDeal):
            rss.check_shop22_deal(deal, "RAO")
        with pytest.raises(rss.Shop22ReservedDeal):
            rss.ShopController("AO").start(deal)
    for deal in (961099, 961250, 961999, 963000, 796020, 961020):
        rss.check_shop22_deal(deal, "RBAO")
    monkeypatch.setenv(rss.SHOP22_PRODUCTION_ENV, "A")
    rss.check_shop22_deal(961100, "RBAO")
    rss.check_shop22_deal(961249, "RAO")
    for deal, arm in ((961100, "LH2RBAOa4"), (962000, "RBAO"), (961100, "AO")):
        with pytest.raises(rss.Shop22ReservedDeal):
            rss.check_shop22_deal(deal, arm)
    monkeypatch.setenv(rss.SHOP22_PRODUCTION_ENV, "B")
    rss.check_shop22_deal(962999, "LH2RBAOa4")
    with pytest.raises(rss.Shop22ReservedDeal):
        rss.check_shop22_deal(961100, "RBAO")


def test_run_job_refuses_builder_off(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.setattr(rao, "RB_BUILDER", False)
    with pytest.raises(SystemExit):
        rsp.run_job((AGENT, "RBAO", 1, 796020, {}))


# ------------------------------------------------------------------------------------------------ tests 1 and 5: games
def _play(model, flags, arm, deal):
    env, rec = stack(flags)
    tr, ev = [], []
    row = rss.play_seed(env, model, rss.ShopController(arm), deal, ev, trace=tr)
    return {"trace": tr, "events": ev, "row": row, "streams": rec.streams()}


@pytest.fixture(scope="module")
def rao_games(model_flags):
    model, flags = model_flags
    return {deal: _play(model, flags, "RAO", deal) for deal in GAME_DEALS[:3]}


def _rule_free(row):
    return {k: v for k, v in row.items() if not (k.startswith("rao_") or k.startswith("rb_"))}


def test_null_control_builder_off_is_rao(model_flags, rao_games, monkeypatch):
    """Test 1: RB with its builder switched off plays games identical to RAO on 3 deals."""
    model, flags = model_flags
    monkeypatch.setattr(rao, "RB_BUILDER", False)
    scored = 0
    for deal, a in rao_games.items():
        b = _play(model, flags, "RBAO", deal)
        assert a["trace"] == b["trace"] and a["events"] == b["events"] and a["streams"] == b["streams"]
        assert _rule_free(a["row"]) == _rule_free(b["row"])
        rl, bl = a["row"]["rao_log"], b["row"]["rb_log"]
        assert len(rl) == len(bl) and b["row"]["rb_divergent"] == b["row"]["rb_boss_changed"] == 0
        for x, y in zip(rl, bl):
            assert (x["visit"], x["outcome"], x["sell_sid"], x["buy_sid"]) == \
                (y["visit"], y["outcome"], y["sell_sid"], y["buy_sid"])
            assert y["shadow_decision"] == y["outcome"]
        scored += sum(int(e["rb_current_attempts"]) for e in bl)
    assert scored >= 1


def test_shadow_equals_rao_through_the_first_divergence(model_flags, rao_games):
    """Test 5: on 3 deals, RB's shadow decision at every firing up to and including the first divergence equals what
    RAO's R executed at the same visit (pair by sort ids). Prints RB's seconds per scored firing."""
    model, flags = model_flags
    compared, secs, divergent_games = 0, [], 0
    for deal, a in rao_games.items():
        b = _play(model, flags, "RBAO", deal)
        rl = {int(e["visit"]): e for e in a["row"]["rao_log"]}
        for e in b["row"]["rb_log"]:
            x = rl.get(int(e["visit"]))
            assert x is not None, (deal, e["visit"])
            if e["shadow_decision"]:
                assert e["shadow_decision"] == x["outcome"], (deal, e["visit"])
                if x["outcome"] == "swap":
                    assert (e["shadow_sell_sid"], e["shadow_buy_sid"]) == (x["sell_sid"], x["buy_sid"])
                compared += 1
            if int(e["rb_current_attempts"]):
                secs.append(float(e["seconds"]))
            if e["divergence"]:
                divergent_games += 1
                break
        assert b["row"]["steps"] == b["row"]["engine_steps"] == \
            b["row"]["agent_steps"] + b["row"]["rule_swaps"] + b["row"]["rb_steps"]
        assert b["row"]["rb_steps"] == 2 * b["row"]["rb_swaps"] == 2 * len(b["row"]["rb_track"])
    assert compared >= 3 and secs
    print(f"\nshop22 RB: {compared} shadow comparisons on {list(rao_games)}, {divergent_games} games diverged; "
          f"RB seconds per scored firing mean {np.mean(secs):.3f}, max {max(secs):.3f} ({len(secs)} firings)")
