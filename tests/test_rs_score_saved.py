"""Stage 2, `saved` (Mr. Bones) on jackdaw 0.2.3 (py-rust023); brief notes/decisions/rust_port/stage2/helper_brief_saved.md,
owner decision stage2.md decision 1 (compare `saved` too).

Fixtures: 42404f6 states from notes/decisions/rust_port/stage2/build/saved_py.py (seeds 770001-770022; data in
JRU_SAVEDDATA, default /tmp/jru/stage2_saved), transferred to Rust by the Stage 2 converter, plus step 4's
`e54_mr_bones_last_hand`. Each fixture is first checked on the 42404f6 side (it holds the `saved` values its id claims,
so an agreement on all-False cannot pass vacuously), then every COMPARED_FIELDS entry is compared per combo, legacy
score and honest low / high, `saved` included. 42404f6 rule: py:engine/scoring.py:1000-1020 (debuffed hand :575-591),
jokers.py:2591-2604; Rust: round.rs end_round_body, joker/batch_d.rs mr_bones; Lua card.lua:3047-3048."""
from __future__ import annotations

import functools
import os
from pathlib import Path

import pytest

import test_rs_score_support as T
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand

rs = T.rs
SAVED = Path(os.environ.get("JRU_SAVEDDATA", "/tmp/jru/stage2_saved")) / "saved.jsonl.gz"
pytestmark = pytest.mark.skipif(not SAVED.exists(), reason=f"saved fixtures missing ({SAVED}; saved_py.py)")
QUARTER = 2500                 # saved_py.BLIND / 4
FAIL_CLOSED = {"sv11_bones_acrobat"}


@functools.lru_cache(maxsize=None)
def recs() -> dict:
    return {r["id"]: r for r in T.lines(SAVED)}


def py_saved(rec, which):
    return [bool(c[which]["saved"]) for c in rec["honest"]["combos"]]


def chips_of(rec):
    return float(T.snap_of(rec)["game"]["chips"])


def totals(rec, which):
    return [int(c[which]["total"]) for c in rec["honest"]["combos"]]


# ------------------------------------------------------------------------------------------------- 42404f6 side
def test_fixtures_hold_their_claims_on_42404f6():
    """The 42404f6 answers in each fixture are what its id claims (cases 1-8 of the brief)."""
    R = recs()
    for r in R.values():                     # the legacy view's hands_left + 1: never the last hand
        assert not any(c["score"]["saved"] for c in r["legacy"]["combos"]), r["id"]
    for fid in ("sv01_last_ratio40", "sv05_psychic_above", "sv05_eye_above", "sv06_crimson_bones_control",
                "sv06_hand_control", "sv10_bones_gros_michel", "sv10_bones_gros_michel_certain",
                "sv10_bones_blue_seal", "sv10_bones_popcorn", "sv11_bones_acrobat"):
        assert all(py_saved(R[fid], "low")) and all(py_saved(R[fid], "high")), fid          # case 1
    for fid in ("sv02_last_ratio10", "sv04_not_last", "sv05_psychic_below", "sv05_eye_below",
                "sv06_crimson_bones_debuffed", "sv06_hand_debuffed"):
        assert not any(py_saved(R[fid], "low") + py_saved(R[fid], "high")), fid              # cases 2, 4, 5, 6
    for fid in ("sv05_psychic_above", "sv05_psychic_below", "sv03_psychic_exact", "sv03_psychic_below",
                "sv05_eye_above", "sv05_eye_below"):                                        # case 5: debuffed hands
        assert any(c["low"]["debuffed"] for c in R[fid]["honest"]["combos"]), fid
    # case 3: exactly a quarter, on a debuffed hand (total 0) and on a scored one; one chip less is not saved
    ex = R["sv03_psychic_exact"]
    assert chips_of(ex) == QUARTER and all(py_saved(ex, "low"))
    below = R["sv03_psychic_below"]
    assert chips_of(below) == QUARTER - 1
    for c in below["honest"]["combos"]:
        assert bool(c["low"]["saved"]) == (not c["low"]["debuffed"] and c["low"]["total"] >= 1)
    sc = R["sv03_scored_exact"]
    on = [c for c in sc["honest"]["combos"] if chips_of(sc) + c["low"]["total"] == QUARTER]
    assert on and all(c["low"]["saved"] for c in on)
    # case 6: Crimson Heart chose Mr. Bones (the only joker); the control has it live
    assert R["sv06_crimson_bones_debuffed"]["debuffed_jokers"] == ["j_mr_bones"]
    assert R["sv06_crimson_bones_control"]["debuffed_jokers"] == []
    assert R["sv06_hand_debuffed"]["debuffed_jokers"] == ["j_mr_bones"]
    # case 7: plays that clear are not saved, plays below are; both kinds present
    cl = R["sv07_clears"]
    blind = float(T.snap_of(cl)["blind"]["chips"])
    kinds = set()
    for c in cl["honest"]["combos"]:
        clears = chips_of(cl) + c["low"]["total"] >= blind
        kinds.add(clears)
        assert bool(c["low"]["saved"]) == (not clears), c["view_combo"]
    assert kinds == {True, False}
    # case 8: low below the quarter, high on or above it, for at least one combo (each board's own total)
    for fid in ("sv08_misprint_straddle", "sv08_lucky_straddle"):
        r = R[fid]
        split = [c for c in r["honest"]["combos"] if not c["low"]["saved"] and c["high"]["saved"]]
        assert split, fid
        for c in split:
            assert chips_of(r) + c["low"]["total"] < QUARTER <= chips_of(r) + c["high"]["total"]


# ------------------------------------------------------------------------------------------------- Rust side
@pytest.mark.parametrize("fid", [
    "sv01_last_ratio40", "sv02_last_ratio10", "sv03_psychic_exact", "sv03_psychic_below", "sv03_scored_exact",
    "sv04_not_last", "sv05_psychic_above", "sv05_psychic_below", "sv05_eye_above", "sv05_eye_below",
    "sv06_crimson_bones_debuffed", "sv06_crimson_bones_control", "sv06_hand_debuffed", "sv06_hand_control",
    "sv07_clears", "sv08_misprint_straddle", "sv08_lucky_straddle", "sv10_bones_gros_michel",
    "sv10_bones_gros_michel_certain", "sv10_bones_blue_seal", "sv10_bones_popcorn"])
def test_every_compared_field_equal_on_rust(fid):
    """Cases 1-8 and the round-end probes: every COMPARED_FIELDS entry, `saved` included, equal per combo in the
    legacy score and the honest low and high; no class, no route error."""
    rs.set_rng_mode("copy")
    p = T.Parity()
    p.run(recs()[fid], recs()[fid]["legacy"], recs()[fid]["honest"])
    assert not p.unexplained, p.unexplained[:5]
    assert not p.route_errors and not p.classes
    assert p.combos["low"] == p.combos["high"] == len(recs()[fid]["honest"]["combos"]) > 0
    for (pas, a, b), n in p.saved.items():
        assert a == b, (pas, a, b, n)


def test_existing_e54_mr_bones_last_hand():
    """Case 9: step 4's fixture (round chips 40%, hands_left 1): saved on every honest bound, never in legacy."""
    rec = next(r for r in T.lines(T.S54 / "fixtures54.jsonl.gz") if r["id"] == "e54_mr_bones_last_hand")
    rs.set_rng_mode("copy")
    p = T.Parity()
    p.run(rec, rec["legacy"], rec["honest"])
    assert not p.unexplained and not p.route_errors
    n = len(rec["honest"]["combos"])
    assert dict(p.saved) == {("legacy", False, False): len(rec["legacy"]["combos"]), ("low", True, True): n,
                             ("high", True, True): n}


def test_saved_round_end_effects_kept_off_the_fields():
    """A save is a round end on Rust: on the plain play's clone held Blue seals make Planets and a certain Gros Michel
    goes extinct (42404f6's score_hand runs neither). The probes exercise that, and the effect fields come from the
    clone kept in the round instead (equal to 42404f6 above)."""
    rs.set_rng_mode("copy")
    for fid, seen in (("sv10_bones_blue_seal", "creates"), ("sv10_bones_gros_michel_certain", "removed")):
        rec = recs()[fid]
        sc = rs.Scorer(Game.from_dict(T.snap_of(rec)), view="honest")
        board, d = sc._base()  # noqa: SLF001
        combo = tuple(rec["honest"]["combos"][0]["view_combo"])
        t = board.clone()
        t.step(PlayHand(card_indices=combo))
        post = t.to_dict()
        assert str(t.phase) == "round_eval"
        removed, _, creates = sc._effects(d, post, combo)  # noqa: SLF001
        if seen == "creates":
            assert creates and all(c == ("consumable", "Planet") for c in creates)
        else:
            assert len(removed) == 2                                       # Mr. Bones and Gros Michel
        r = sc.score(combo, full=True)
        assert r.saved is True and r.joker_creates == [] and r.jokers_removed == [0]


def test_acrobat_saved_play_fails_closed():
    """Acrobat reads the last hand, so the clone kept in the round by one more hand scores differently: full=True
    refuses (BoundsRouteError), never approximates; the plain score and `saved`-free fields still match 42404f6."""
    rs.set_rng_mode("copy")
    rec = recs()["sv11_bones_acrobat"]
    sc = rs.Scorer(Game.from_dict(T.snap_of(rec)), view="honest")
    for cb in rec["honest"]["combos"]:
        with pytest.raises(rs.BoundsRouteError, match="one more hand"):
            sc.score(cb["view_combo"], full=True)
        assert float(sc.score(cb["view_combo"]).total) == float(cb["low"]["total"])
        assert sc.score(cb["view_combo"]).saved is None


def test_saved_needs_full():
    """`saved` is a stepped-clone field: None without full=True, and None never compares equal to 42404f6's bool."""
    rec = recs()["sv01_last_ratio40"]
    d = T.snap_of(rec)
    sc = rs.Scorer(Game.from_dict(d), view="honest")
    cb = rec["honest"]["combos"][0]
    r = sc.score(cb["view_combo"])
    assert r.saved is None and not T.field_eq("saved", cb["low"], r, d)
    assert sc.score(cb["view_combo"], full=True).saved is True


@pytest.mark.parametrize("fid,phase,won,bones_left", [
    ("sv06_crimson_bones_debuffed", "game_over", None, True),
    ("sv06_crimson_bones_control", "round_eval", True, False),
    ("sv06_hand_debuffed", "game_over", False, True),
    ("sv06_hand_control", "round_eval", False, False)])
def test_real_play_debuffed_bones_loses_the_run(fid, phase, won, bones_left):
    """The owner's case: Mr. Bones debuffed on the last hand, 50% of the blind scored, the blind not beaten: the real
    play (not the preview) ends the run on both engines, Mr. Bones stays; with Mr. Bones live (the control) the round
    is saved and Mr. Bones is gone. `won` on Rust is Game.won (0.2.3 has no game_state()); on the ante-8 boss Rust
    sets it even on the loss (G260: Lua state_events.lua:111-114 sets G.GAME.won before its game-over test;
    42404f6 does not), so that one row checks the game-over phase and Rust's own Lua-faithful won."""
    rec = recs()[fid]
    real = rec["real"]
    assert real["phase"] == phase and real["saved"] == (not bones_left)
    assert ("j_mr_bones" in real["jokers_after"]) == bones_left
    g = Game.from_dict(T.snap_of(rec))
    g.step(PlayHand(card_indices=tuple(real["combo"])))
    assert str(g.phase) == phase
    assert int(g.last_score.total) == real["total"]
    assert ("j_mr_bones" in [j.key for j in g.jokers]) == bones_left
    if won is None:                                   # G260: the lost ante-8 boss
        assert real["won"] is False and g.won is True
    else:
        assert real["won"] is won and g.won is won
