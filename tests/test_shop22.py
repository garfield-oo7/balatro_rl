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
    for ante in (4, 6):                                                  # the record's chips at each ante of R's scope
        pre, real = boss_round(FIXTURE_DEALS[0], key, ante=ante)
        assert rao.boss_spec(key, pre).record == real["blind"], (ante, real["blind"])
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


NO_PEEK_BOSSES = ["bl_psychic", "bl_pillar", "bl_head", "bl_plant", "bl_manacle", "bl_hook"]


@pytest.fixture(scope="module")
def choice_state(scored_states):
    """A scored exit where RB chooses a swap under at least one no-peeking boss (796021's late exits under The
    Psychic, found by probing), so test 4 checks the choice itself, not only None == None."""
    st = next((s for s in scored_states if ev_rb(s, with_boss(s, "bl_psychic")).choice is not None), None)
    assert st is not None, "no scored exit where RB swaps under The Psychic"
    return st


def test_no_peek_fixture_has_a_choice(choice_state):
    """Not vacuous: on the no-peeking state at least one of the bosses gives RB a swap to choose."""
    st = choice_state
    assert any(ev_rb(st, with_boss(st, k)).choice is not None for k in NO_PEEK_BOSSES)


@pytest.mark.parametrize("key", NO_PEEK_BOSSES)
def test_rb_deterministic_and_public(choice_state, key):
    st = choice_state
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


def test_pillar_duplicate_history_choice(choice_state):
    """The same regression on a scored shop exit: samples, scores and RB's choice unchanged."""
    st = choice_state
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
    with pytest.raises(SystemExit, match="RB_BUILDER False is not the frozen RB"):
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


# ------------------------------------------------------------------------------------------------ test 7: the checker
import shop22_check as c22  # noqa: E402

R_ZERO = {f"rao_{k}": 0 for k in rao.Tracker.COLUMNS}
SID_R, SID_RB = (10, 20), (11, 21)


def _blinds(seed, n_beaten, tail=0, score=100.0):
    rows, hands = [], []
    for i in range(1, n_beaten + 2):
        rows.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "slot": ("Small", "Big", "Boss")[(i - 1) % 3],
                     "blind_index": i, "blind_key": "bl_small", "outcome": "beaten" if i <= n_beaten else "lost",
                     "chips": 100, "target": 50, "entry_board": "[]", "end_board": "[]", "tail": tail if i > 3 else 0})
        hands.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "hand_type": "Pair", "null": 0,
                      "chips": score if i > 3 else 100.0, "mult": 1.0})
    return rows, hands


def _events(seed, n, tag=""):
    return [{"seed": seed, "ante": 4, "phase": "shop", "action": "BuyCard", "key": f"j_{tag}{i}", "set": "Joker",
             "cost": 5, "dollars": 40, "rule": ""} for i in range(n)]


def _swap_events(seed, sids):
    return [{"seed": seed, "ante": 4, "phase": "shop", "action": a, "key": f"j_{sid}", "set": "Joker", "cost": 5,
             "dollars": 40, "rule": rao.RULE_LABEL} for a, sid in (("SellJoker", sids[0]), ("BuyCard", sids[1]))]


def _rao_row(seed, swap_sids=None):
    lg = {k: 0 for k in rao.LOG_COLUMNS}
    lg.update(seed=seed, ante=4, visit=3, step=30, outcome="no_pass", dollars=40, r="", lb="", a="", sell_sid="",
              buy_sid="", seconds=0.2)
    if swap_sids:
        lg.update(outcome="swap", current_attempt=1, pairs_legal=1, preflight_attempts=1, preflight_ok=1, passing=1,
                  r=0.2, lb=10.0, a=30, sell_key="j_half", buy_key="j_clever", sell_sid=swap_sids[0],
                  buy_sid=swap_sids[1], sale_hash="h1", buy_hash="h2")
    return lg


def _rb_log(seed, rb_sids=None, sh_sids=None, tainted=False, sh_decision=None):
    e = {k: 0 for k in rao.RB_LOG_COLUMNS}
    e.update(seed=seed, ante=4, visit=3, step=30, blinds_done=3, events_before=6, dollars=40, boss="bl_flint",
             boss_active=1, boss_met="bl_flint", outcome="no_pass", shadow_outcome="no_pass", shadow_decision="no_pass",
             divergence="", raw_divergence="", r="", lb="", a="", sell_sid="", buy_sid="", sell_key="", buy_key="",
             shadow_sell_sid="", shadow_buy_sid="", shadow_sell_key="", shadow_buy_key="", seconds=0.4,
             rb_current_attempts=1, shadow_current_attempts=1, pairs_legal=1, preflight_attempts=1, preflight_ok=1,
             rb_scorer_attempts=1, shadow_scorer_attempts=1)
    if rb_sids:
        e.update(outcome="swap", passing=1, r=0.2, lb=10.0, a=30, sell_key="j_half", buy_key="j_clever",
                 sell_sid=rb_sids[0], buy_sid=rb_sids[1], sale_hash="h1", buy_hash="h2", boss_changed=1)
    if sh_sids:
        e.update(shadow_outcome="swap", shadow_decision="swap", shadow_passing=1, shadow_sell_sid=sh_sids[0],
                 shadow_buy_sid=sh_sids[1], shadow_sell_key="j_half", shadow_buy_key="j_x", boss_changed=1)
    if sh_decision:
        e["shadow_decision"] = sh_decision
    raw = rao.divergence_of({"sell_sid": rb_sids[0], "buy_sid": rb_sids[1]} if rb_sids else None,
                            {"sell_sid": sh_sids[0], "buy_sid": sh_sids[1]} if sh_sids else None)
    e["raw_divergence"] = raw
    if tainted:
        e.update(scorer_fail=1, tainted=1)
    e["divergence"] = "" if tainted else raw
    return e


def _rb_counts(lg: list[dict]) -> dict:
    t = rao.RBTracker()
    for e in lg:
        t.add(rao.Firing(outcome=e["outcome"], row=dict(e), steps=2 if e["outcome"] == "swap" else 0))
    return t.row_fields()


def _track(seed):
    tr = {k: "" for k in rao.TRACK_COLUMNS}
    tr.update(seed=seed, swap_no=1, first=1, visit=3, blinds_done=3, next_blind_no=4, end_blinds_done=5, r=0.2,
              bought_back=0, picked_back=0)
    return tr


def _pair_game(seed, kind, stage):
    """(control parts, RB parts) of one synthetic deal. kind: same, rb_only, r_only, other_pair, tainted_differs,
    early_prefix (rb_only whose events differ before events_before)."""
    base = {"seed": seed, "won": 0, "masked_taken": 0, "dead_end": 0, "rule_swaps": 1, "ao_swaps": 1, "ao_firings": 1,
            **({"lh_decisions": 0, "lh_replaced": 0, "lh_changed": 0, "lh_face_down": 0} if stage == "B" else {})}
    aol = [{"seed": seed, "ante": 4, "reason": "", "swaps": 1, "step": 30}]
    end = [{"seed": seed, "outcome": "lost"}]
    r_swap = kind in ("r_only", "other_pair")
    rb_swap = kind in ("rb_only", "other_pair", "early_prefix")
    cb, ch = _blinds(seed, 5)
    ev = _events(seed, 6)
    c_row = {**base, **R_ZERO, "blinds": 5, "steps": 50, "engine_steps": 50, "agent_steps": 49, "rao_firings": 1}
    c_log = _rao_row(seed, SID_R if r_swap else None)
    if r_swap:
        c_row.update(steps=52, engine_steps=52, rao_steps=2, rao_swaps=1, rao_out_swap=1, rao_current_attempts=1,
                     rao_pairs_legal=1, rao_preflight_attempts=1, rao_preflight_ok=1, rao_passing=1)
    else:
        c_row["rao_out_no_pass"] = 1
    c_ev = ev + (_swap_events(seed, SID_R) if r_swap else []) + _events(seed, 2, "c")
    ctrl = {"row": c_row, "blinds": cb, "hands": ch, "game_end": end, "ao_log": aol, "events": c_ev,
            "rao_log": [c_log], "rao_track": [_track(seed)] if r_swap else []}
    if kind == "same":
        lg = _rb_log(seed, SID_R if r_swap else None, SID_R if r_swap else None)
        nb, nh, n_ev = cb, ch, list(c_ev)
        steps = 50
    elif kind == "tainted_differs":
        lg = _rb_log(seed, tainted=True)
        nb, nh = _blinds(seed, 4, tail=1, score=150.0)
        n_ev, steps = list(c_ev), 50
    else:
        lg = _rb_log(seed, SID_RB if rb_swap else None, SID_R if r_swap else None)
        nb, nh = _blinds(seed, 4, tail=1, score=150.0)
        n_ev = ev + (_swap_events(seed, SID_RB) if rb_swap else []) + _events(seed, 3, "n")
        if kind == "early_prefix":
            n_ev[2] = dict(n_ev[2], key="j_other")
        steps = 50 + (2 if rb_swap else 0)
    n_row = {**base, "blinds": 4 if kind not in ("same",) else 5, "steps": steps, "engine_steps": steps,
             "agent_steps": 49, **_rb_counts([lg])}
    if kind == "same":
        n_row["blinds"] = c_row["blinds"]
        n_row.update(steps=c_row["steps"], engine_steps=c_row["engine_steps"])
    if kind == "tainted_differs":
        n_row["blinds"] = 4
    new = {"row": n_row, "blinds": nb, "hands": nh, "game_end": end, "ao_log": aol, "events": n_ev, "rb_log": [lg],
           "rb_track": [_track(seed)] if lg["outcome"] == "swap" else []}
    return ctrl, new


def _jobs(stage, deals, div_per_copy, kinds=None, engine="linux", split_copy3=False):
    """Synthetic (file, job) list and the expected document; the first div_per_copy[k] deals of copy k diverge
    (rb_only, r_only, other_pair in turn) unless `kinds` maps deal -> kind."""
    ref, new = c22.arms(stage)
    jobs, expected = [], {"cells": {}}
    for k, n_div in zip(c22.COPIES, div_per_copy):
        parts = []
        for i, s in enumerate(deals):
            kind = (kinds or {}).get(s) or ((("rb_only", "r_only", "other_pair")[i % 3]) if i < n_div else "same")
            parts.append(_pair_game(s, kind, stage))
        for arm, side in ((ref, 0), (new, 1)):
            ident = {"model_sha256": c22.PINS[k], "arm": arm, "flags": {}, "engine": c22.PLATFORM_ENGINES[engine]}
            expected["cells"][c22.cell(k, arm)] = {**ident, "engine": c22.PLATFORM_ENGINES["mac"]}
            chunks = [parts[:len(parts) // 2], parts[len(parts) // 2:]] if (split_copy3 and k == 3) else [parts]
            for ci, ch in enumerate(chunks):
                j = {"agent": c22.agent(k), "arm": arm, "identity": ident, "seconds": 1.0 * len(ch),
                     "rows": [p[side]["row"] for p in ch], "lh_log": [], "af_changes": [], "af_sales": [],
                     "hand_events": []}
                for key in ("blinds", "hands", "game_end", "ao_log", "events",
                            *(("rao_log", "rao_track") if side == 0 else ("rb_log", "rb_track"))):
                    j[key] = [x for p in ch for x in p[side][key]]
                jobs.append((f"out{ci}/results.json", j))
    return jobs, expected


def _validity(stage, deals, jobs, expected):
    V, _ = c22.validity_doc(jobs, stage, deals, c22.COPIES, expected, {})
    return V


def _cells(jobs):
    merged, bad = c22.combine(jobs)
    assert not bad
    return {c22.sc.cell_name(j["agent"], j["arm"]): j for j in merged}


def test_checker_stage_a_valid_and_threshold_equality():
    deals = c22.STAGES["A"]["block"]
    jobs, exp = _jobs("A", deals, (8, 18, 19))                      # pooled 45 of 450, copy 1 at 8 of 150
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c22.PASS, {g: f[:3] for g, f in V["gate_failures"].items()}
    assert V["prefix"]["1"]["with_divergence"] == 8 and V["shadow"]["1"]["compared"] == 150
    R = c22.compute_a(_cells(jobs), deals, c22.COPIES, V["gates"], False)
    r1 = R["stop_rules"]["1_exposure"]
    assert (r1["pooled"], r1["need_pooled"], r1["need_copy"][1], r1["copies"][1]) == (45, 45, 8, 8) and not r1["fired"]
    assert R["status"] == c22.PASS and R["sizing"]["status"] == "SIZED" and R["sizing"]["N"] >= 400
    assert R["measures"]["divergence_by_type"] == {"rb_only": 16, "r_only": 15, "other_pair": 14}
    assert c22.text_a(R)
    for dv in ((7, 19, 19), (8, 18, 18)):                            # one below either threshold: rule 1 fires
        jobs2, exp2 = _jobs("A", deals, dv)
        V2 = _validity("A", deals, jobs2, exp2)
        R2 = c22.compute_a(_cells(jobs2), deals, c22.COPIES, V2["gates"], False)
        assert R2["status"] == c22.STOP and "1_exposure" in R2["fired"] and R2["sizing"] is None


def test_checker_platform_pins():
    deals = c22.STAGES["A"]["block"]
    for eng in ("linux", "mac"):
        jobs, exp = _jobs("A", deals, (15, 15, 15), engine=eng)
        assert _validity("A", deals, jobs, exp)["gates"]["pins"]
    jobs, exp = _jobs("A", deals, (15, 15, 15))
    other = {**c22.PLATFORM_ENGINES["linux"], "wheel": "jackdaw-0.2.3-cp312-abi3-win_amd64.whl"}
    jobs[0][1]["identity"] = {**jobs[0][1]["identity"], "engine": other}
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["pins"] and V["status"] == c22.INVALID
    jobs, exp = _jobs("A", deals, (15, 15, 15))
    jobs[0][1]["identity"] = {**jobs[0][1]["identity"], "flags": {"x": 1}}      # beyond the engine: refused
    assert not _validity("A", deals, jobs, exp)["gates"]["pins"]


def test_checker_multi_out_combine_duplicates_and_gaps():
    deals = c22.STAGES["A"]["block"]
    jobs, exp = _jobs("A", deals, (15, 15, 15), split_copy3=True)
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c22.PASS and len(V["cells"][c22.cell(3, "RBAO")]["parts"]) == 2
    dup = [(f, dict(j, rows=j["rows"] + j["rows"][:1])) if (f.startswith("out1") and j["arm"] == "RBAO") else (f, j)
           for f, j in jobs]
    jobs_d = [(f, j) for f, j in jobs if not (f.startswith("out1") and j["arm"] == "RBAO")]
    first_half = next(j for f, j in jobs if f.startswith("out0") and j["arm"] == "RBAO" and j["agent"].endswith("s3+ov2"))
    jobs_d.append(("out1/results.json", dict(next(j for f, j in dup if f.startswith("out1") and j["arm"] == "RBAO"),
                                             rows=next(j for f, j in dup if f.startswith("out1") and j["arm"] ==
                                                       "RBAO")["rows"] + first_half["rows"][:1])))
    merged, bad = c22.combine(jobs_d)
    assert any("duplicate (copy, deal, arm)" in b for b in bad)
    assert _validity("A", deals, jobs_d, exp)["status"] == c22.INVALID
    gap = [(f, dict(j, rows=j["rows"][1:])) if (f.startswith("out1") and j["arm"] == "RBAO") else (f, j)
           for f, j in jobs]
    Vg = _validity("A", deals, gap, exp)
    assert not Vg["gates"]["validity"] and any("missing" in x or "deals" in x for x in Vg["gate_failures"]["validity"])


def _one_deal_jobs(kind, stage="A"):
    deals = c22.STAGES[stage]["block"][:3] if stage == "A" else c22.STAGES["B"]["block"][:3]
    jobs, exp = _jobs(stage, deals, (0, 0, 0), kinds={deals[0]: kind})
    return deals, jobs, exp


@pytest.mark.parametrize("kind", ["rb_only", "r_only", "other_pair"])
def test_checker_valid_boundaries(kind):
    """Events differ only from events_before on, blind rows equal through blinds_done: pass."""
    deals, jobs, exp = _one_deal_jobs(kind)
    V, _ = c22.validity_doc(jobs, "A", deals, c22.COPIES, exp, {})
    assert V["status"] == c22.PASS, {g: f[:3] for g, f in V["gate_failures"].items()}
    assert V["prefix"]["1"]["with_divergence"] == 1


def test_checker_boundary_failures():
    # a different earlier shop prefix (before events_before): prefix fails
    deals, jobs, exp = _one_deal_jobs("early_prefix")
    V, _ = c22.validity_doc(jobs, "A", deals, c22.COPIES, exp, {})
    assert not V["gates"]["prefix"] and any("shop-action prefix" in x for x in V["gate_failures"]["prefix"])
    # the shadow disagrees with the control's R at the boundary (other_pair with a wrong shadow pair): shadow fails
    deals, jobs, exp = _one_deal_jobs("other_pair")
    for f, j in jobs:
        if j["arm"] == "RBAO":
            j["rb_log"][0] = dict(j["rb_log"][0], shadow_sell_sid=99)
    V, _ = c22.validity_doc(jobs, "A", deals, c22.COPIES, exp, {})
    assert not V["gates"]["shadow"] and any("first divergence" in x for x in V["gate_failures"]["shadow"])
    # an arm difference after a tainted firing (no divergence counted): prefix fails, the taint named
    deals, jobs, exp = _one_deal_jobs("tainted_differs")
    V, _ = c22.validity_doc(jobs, "A", deals, c22.COPIES, exp, {})
    assert V["gates"]["validity"], V["gate_failures"]["validity"][:3]
    assert not V["gates"]["prefix"] and any("tainted" in x for x in V["gate_failures"]["prefix"])
    # a blind row before the boundary differs: prefix fails
    deals, jobs, exp = _one_deal_jobs("rb_only")
    for f, j in jobs:
        if j["arm"] == "RBAO":
            j["blinds"][1] = dict(j["blinds"][1], chips=99)
    V, _ = c22.validity_doc(jobs, "A", deals, c22.COPIES, exp, {})
    assert not V["gates"]["prefix"]


def _break(kind, jobs):
    new = [j for f, j in jobs if j["arm"] in ("RBAO", "LH2RBAOa4")][0]
    if kind == "pins":
        new["identity"] = {**new["identity"], "model_sha256": "0" * 64}
    elif kind == "prefix":
        b = next(b for b in new["blinds"] if b["blind_no"] == 2 and b["seed"] == new["rows"][0]["seed"])
        new["blinds"][new["blinds"].index(b)] = {**b, "chips": 99}
    elif kind == "loophole":
        new["rows"][0] = {**new["rows"][0], "won": 1}


@pytest.mark.parametrize("kind", ["pins", "prefix", "loophole"])
def test_checker_failed_gates_give_no_route(kind):
    deals = c22.STAGES["A"]["block"]
    jobs, exp = _jobs("A", deals, (15, 15, 15))
    _break(kind, jobs)
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c22.INVALID and not V["gates"][kind] and isinstance(V["gates"][kind], bool)
    R = c22.compute_a(_cells(jobs), deals, c22.COPIES, V["gates"], False)
    assert R["status"] == c22.INVALID and R["stop_rules"] is None and R["sizing"] is None
    nb = c22.STAGES["B"]["block"][:400]
    jb, eb = _jobs("B", nb, (40, 40, 40))
    _break(kind, jb)
    VB = _validity("B", nb, jb, eb)
    RB = c22.compute_b(_cells(jb), nb, c22.COPIES, VB["gates"], False)
    assert VB["status"] == c22.INVALID and RB["verdict"] == c22.INVALID and RB["routes"] == []


def test_checker_stage_b_exposure_and_routes():
    deals = c22.STAGES["B"]["block"][:400]
    jobs, exp = _jobs("B", deals, (40, 40, 40))                     # every copy at ceil(0.10 x 400) = 40
    V = _validity("B", deals, jobs, exp)
    assert V["status"] == c22.PASS, {g: f[:3] for g, f in V["gate_failures"].items()}
    R = c22.compute_b(_cells(jobs), deals, c22.COPIES, V["gates"], False)
    assert R["primary"]["exposure"]["need"] == 40 and R["primary"]["exposure"]["met"]
    assert R["verdict"] in (c22.HURTS, c22.NMR) and R["routes"]
    assert c22.text_b(R)
    jobs2, exp2 = _jobs("B", deals, (40, 39, 40))
    V2 = _validity("B", deals, jobs2, exp2)
    R2 = c22.compute_b(_cells(jobs2), deals, c22.COPIES, V2["gates"], False)
    assert V2["status"] == c22.PASS and R2["verdict"] == c22.NEX and R2["routes"] == []
    assert c22.verdict_b(True, True, 0.01, 0.3) == (c22.HELPS, [c22.ROUTE_HELPS])
    assert c22.verdict_b(True, True, -0.1, 0.1) == (c22.NMR, [c22.ROUTE_BOUND])
    assert c22.verdict_b(True, True, -0.3, -0.1) == (c22.HURTS, [c22.ROUTE_BOUND])
    assert c22.verdict_b(True, True, -0.1, 0.2) == (c22.NMR, [c22.ROUTE_OTHER])
    assert c22.verdict_b(True, True, 0.0, 0.2)[0] == c22.NMR                  # lower = 0 is not above 0
    assert c22.verdict_b(False, True, 0.5, 0.9) == (c22.INVALID, [])


def test_checker_failure_share_and_undone_rules():
    lg = [{**{k: 0 for k in (*rao.ATTEMPTS, *rao.FAILURES)}, "rb_current_attempts": 1, "shadow_current_attempts": 1,
           "preflight_attempts": 32, "rb_scorer_attempts": 33, "shadow_scorer_attempts": 33, "scorer_fail": 1}]
    fr = c22.failure_share(lg)
    assert (fr["attempts"], fr["failures"], fr["rate"]) == (100, 1, 0.01)
    r = c22.stop_rules({1: 10}, {1: 10}, fr, c21_retention([]))
    assert r["2_failure"]["applicable"] and not r["2_failure"]["fired"]             # 1% is not above 1%
    fr2 = dict(fr, failures=2, rate=0.02)
    assert c22.stop_rules({1: 10}, {1: 10}, fr2, c21_retention([]))["2_failure"]["fired"]
    zero = c22.failure_share([])
    assert not c22.stop_rules({1: 10}, {1: 10}, zero, c21_retention([]))["2_failure"]["applicable"]
    t = lambda how, rem, end: {"blinds_done": 3, "end_blinds_done": 3 + end, "removed_by": how,  # noqa: E731
                               "removed_blinds_done": "" if not how else 3 + rem}
    ret29 = c21_retention([t("agent_shop", 1, 4)] * 29)
    r3 = c22.stop_rules({1: 10}, {1: 10}, fr, ret29)["3_undone"]
    assert not r3["applicable"] and not r3["fired"]                                  # 29 < 30: descriptive
    ret30 = c21_retention([t("agent_shop", 1, 4)] * 15 + [t("", None, 4)] * 15)
    assert c22.stop_rules({1: 10}, {1: 10}, fr, ret30)["3_undone"]["fired"]         # 50% of 30 fires
    ret31 = c21_retention([t("agent_shop", 1, 4)] * 15 + [t("", None, 4)] * 16)
    assert not c22.stop_rules({1: 10}, {1: 10}, fr, ret31)["3_undone"]["fired"]


def c21_retention(tracks):
    return c22.c21.retention(tracks)


def test_checker_sizing_and_rounding():
    s = c22.sizing(0.3)
    assert s["s_plan"] == 0.933 and (s["n_raw"], s["N"], s["status"]) == (304, 400, "SIZED")
    s = c22.sizing(1.69 / 1.0533)
    assert s["status"] == "SIZED" and s["N"] == 1000
    big = c22.sizing(1.70 / 1.0533)
    assert big["N"] is None and big["status"] == "OWNER_DECISION" and big["n_raw"] > 1000
    assert c22.ceil_pct(10, 450) == 45 and c22.ceil_pct(5, 150) == 8 and c22.ceil_pct(10, 400) == 40
    with pytest.raises(c22.Refused):
        c22.block_of("A", (961100, 10), (1,))                       # a test block inside Stage A's block
    with pytest.raises(c22.Refused):
        c22.block_of("A", (961010, 10), (1,))                       # the identity deals
    assert c22.block_of("A", (961000, 10), (1,)) == range(961000, 961010)   # the smoke


def _identity_pair():
    deals = c22.STAGES["A"]["block"][:3]
    jobs, _ = _jobs("A", deals, (1, 0, 0))
    a = {"results": [j for f, j in jobs if j["agent"].endswith("s1+ov2")]}
    for j in a["results"]:
        j["identity"] = {**j["identity"], "flags": {}}
        for r in j["rows"]:
            r["visits"] = [{"valuation_seconds": 0.1, "decision_seconds": 0.2, "dollars_in": 10}]
    b = copy.deepcopy(a)
    b["results"][0]["identity"] = {**b["results"][0]["identity"], "engine": c22.PLATFORM_ENGINES["mac"]}
    return a, b


def test_checker_identity_comparison():
    a, b = _identity_pair()
    for j in b["results"]:                                           # allowlisted timing keys only
        j["seconds"] = 99.0
        for r in j["rows"]:
            r["visits"][0].update(valuation_seconds=5.0, decision_seconds=7.0)
            r["rb_seconds"] = r["rao_seconds"] = 3.0
        for e in j.get("rb_log", []) + j.get("rao_log", []):
            e["seconds"] = 9.0
    R = c22.identity_compare(a, b)
    assert R["pass"], R["failures"][:5]
    assert R["coverage"]["games"] == 6 and R["coverage"]["rb_divergent"] == 1
    for breaker in ("blind", "hash", "stream", "dollars"):
        b2 = copy.deepcopy(b)
        j = next(j for j in b2["results"] if j["arm"] == "RBAO")
        if breaker == "blind":
            j["blinds"][0] = dict(j["blinds"][0], chips=1)
        elif breaker == "hash":
            j["rb_log"][0] = dict(j["rb_log"][0], sale_hash="other")
        elif breaker == "stream":
            del j["ao_log"]
        else:
            j["rows"][0]["visits"][0]["dollars_in"] = 11
        R2 = c22.identity_compare(a, b2)
        assert not R2["pass"], breaker
        if breaker == "stream":
            assert any("missing" in x for x in R2["failures"])
    b3 = copy.deepcopy(b)
    b3["results"][0]["identity"] = {**b3["results"][0]["identity"],
                                    "engine": {**c22.PLATFORM_ENGINES["linux"], "wheel_sha256": "0" * 64}}
    assert not c22.identity_compare(a, b3)["pass"]


def test_checker_reads_real_games(model_flags, monkeypatch):
    """run_job's real rows and streams for RAO and RBAO on 796021-796022 pass every gate (test block), including a
    real divergent game: RB's estimator is given The Psychic as B (rao.boss_of patched for the RBAO job only; R never
    reads B), which makes RB swap where R does not at 796021's visit 15 (an rb_only divergence through the executor)."""
    from dataclasses import asdict
    import json

    import rust_shop_panel as rsp
    th = asdict(rss.THRESHOLDS)
    deals = range(796021, 796023)
    jobs = [rsp.run_job((AGENT, "RAO", len(deals), deals.start, th))]
    monkeypatch.setattr(rao, "boss_of", lambda d: "bl_psychic")
    jobs.append(rsp.run_job((AGENT, "RBAO", len(deals), deals.start, th)))
    monkeypatch.undo()
    jobs = json.loads(json.dumps(jobs))
    expected = {"cells": {c22.cell(1, j["arm"]): j["identity"] for j in jobs}}
    V, lines = c22.validity_doc([("real/results.json", j) for j in jobs], "A", deals, (1,), expected, {})
    assert V["status"] == c22.PASS, {g: f[:3] for g, f in V["gate_failures"].items()}
    assert V["prefix"]["1"]["with_divergence"] >= 1 and V["shadow"]["1"]["compared"] >= 3
    rb_rows = jobs[1]["rows"]
    assert sum(r["rb_swaps"] for r in rb_rows) >= 1 and sum(r["rb_divergent"] for r in rb_rows) >= 1
    div = [e for e in jobs[1]["rb_log"] if e["divergence"]]
    assert div[0]["divergence"] == "rb_only" and div[0]["events_before"] > 0 and div[0]["blinds_done"] > 0
    assert len(c22.divergent_tracks(jobs[1])) >= 1                   # the rb_track join on (deal, visit)
    cells = _cells([("real/results.json", j) for j in jobs])
    R = c22.compute_a(cells, deals, (1,), V["gates"], True)
    assert R["status"] in (c22.PASS, c22.STOP) and c22.text_a(R)
    assert R["measures"]["copies"]["1"]["games_divergent"] >= 1
    s = rsp.summarize(jobs[1])
    assert s["rb_firings"] == len(jobs[1]["rb_log"]) and s["rb_games_divergent"] >= 1
    assert all(e["boss_met"] in rao.BOSS_TABLE or e["boss_met"] == "" for e in jobs[1]["rb_log"])
    assert any(e["boss_met"] for e in jobs[1]["rb_log"])
    assert all(e["events_before"] >= 0 for e in jobs[1]["rb_log"])
