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
from jackdaw.env.game_interface import game_state

rs = T.rs
SAVED = Path(os.environ.get("JRU_SAVEDDATA", "/tmp/jru/stage2_saved")) / "saved.jsonl.gz"
pytestmark = pytest.mark.skipif(not SAVED.exists(), reason=f"saved fixtures missing ({SAVED}; saved_py.py)")
QUARTER = 2500                 # saved_py.BLIND / 4


NEW = ("sv12_bones_dusk", "sv12_bones_dusk_glass", "sv13_bones_turtle_bean", "sv13_bones_all_round_end",
       "sv14_bones_ice_cream", "sv14_bones_seltzer", "sv14_bones_sixth_sense", "sv14_bones_dna", "sv14_bones_8ball",
       "sv14_bones_before_ice_cream", "sv14_ice_cream_before_bones", "sv15_bones_popcorn_last",
       "sv15_bones_turtle_last")     # follow-up 1 (council r1): saved last hands with scoring-time and round-end effects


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
                "sv10_bones_blue_seal", "sv10_bones_popcorn", "sv11_bones_acrobat", *NEW):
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
    "sv10_bones_gros_michel_certain", "sv10_bones_blue_seal", "sv10_bones_popcorn", "sv11_bones_acrobat", *NEW])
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


def test_last_hand_readers_saved_exact():
    """Council r1 objection 1: Acrobat (x3 on the last hand) and Dusk (retriggers on the last hand) with a saved play.
    The effect clone stays on the last hand (round chips -1e300), so every COMPARED_FIELDS entry is equal to 42404f6
    under full=True, `saved` True, and the totals carry the last-hand effect (Acrobat's x3, Dusk's retrigger; Dusk
    with Glass breaks certain: cards_destroyed equal)."""
    rs.set_rng_mode("copy")
    for fid in ("sv11_bones_acrobat", "sv12_bones_dusk", "sv12_bones_dusk_glass"):
        rec = recs()[fid]
        d = T.snap_of(rec)
        sc = rs.Scorer(Game.from_dict(d), view="honest")
        for cb in rec["honest"]["combos"]:
            r = sc.score(cb["view_combo"], full=True)
            assert r.saved is True and not T.diff_fields(cb["low"], r, sc._d), (fid, cb["view_combo"])  # noqa: SLF001
    acro = recs()["sv11_bones_acrobat"]["honest"]["combos"][0]["low"]
    assert float(acro["mult"]) == 3.0                                    # High Card 1 mult x3: the last hand is seen
    assert any(c["low"]["cards_destroyed"] for c in recs()["sv12_bones_dusk_glass"]["honest"]["combos"])


def test_round_end_effects_absent_on_saved_plays():
    """Saved plays with round-end effects present (Blue seals held, Gros Michel at odds 1, Popcorn, Turtle Bean, and
    Popcorn / Turtle Bean due to self-destruct this round end): the plain clone ran the round end (Planets made,
    jokers gone), the effect clone (-1e300, game over) shows none of it, and the fields equal 42404f6 (test above).
    Not compared and not asserted absent: Popcorn's mult and Turtle Bean's h_size decay do run in the game-over joker
    loop (round.rs end_round_body), as on the clearing route; no ScoreResult field reads them."""
    rs.set_rng_mode("copy")
    for fid in ("sv10_bones_blue_seal", "sv10_bones_gros_michel_certain", "sv13_bones_all_round_end",
                "sv15_bones_popcorn_last", "sv15_bones_turtle_last"):
        rec = recs()[fid]
        sc = rs.Scorer(Game.from_dict(T.snap_of(rec)), view="honest")
        board, d = sc._base()  # noqa: SLF001
        for cb in rec["honest"]["combos"]:
            combo = tuple(cb["view_combo"])
            plain = board.clone()
            plain.step(PlayHand(card_indices=combo))
            assert str(plain.phase) == "round_eval"
            removed, _, creates = sc._effects(d, plain.to_dict(), combo)  # noqa: SLF001
            assert len(removed) >= 2 or creates, (fid, combo)            # the round end acted beyond Mr. Bones
            kept = board.clone()
            kept.debug_set(chips=-1e300)
            kept.step(PlayHand(card_indices=combo))
            assert str(kept.phase) == "game_over"
            assert sc._effects(d, kept.to_dict(), combo)[0::2] == ([], [])   # noqa: SLF001  nothing removed or made
            r = sc.score(combo, full=True)
            assert r.saved is True and r.jokers_removed == [0] and r.joker_creates == []
            assert not T.diff_fields(cb["low"], r, sc._d)  # noqa: SLF001


def test_saver_order_in_jokers_removed():
    """42404f6 lists the scoring removals first and the saving Mr. Bones last, whichever side Mr. Bones sits on."""
    assert recs()["sv14_bones_before_ice_cream"]["honest"]["combos"][0]["low"]["jokers_removed"] == [1, 0]
    assert recs()["sv14_ice_cream_before_bones"]["honest"]["combos"][0]["low"]["jokers_removed"] == [0, 1]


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
    is saved and Mr. Bones is gone. `won` on Rust is first the raw Game.won: on the ante-8 boss Rust sets it even on
    the loss (G260: Lua state_events.lua:111-114 sets G.GAME.won before its game-over test; 42404f6 does not), so that
    one row checks the game-over phase and Rust's own Lua-faithful raw flag. Then the reading the wrapper uses:
    0.2.3 has no `Game.game_state` method, but it has the free function `jackdaw.env.game_interface.game_state(game)`
    (v0.2.3 jackdaw/env/game_interface.py:98), which RunWrapper's StateCache reads (scripts/balatro_wrappers.py:75,
    132, 149, 291-293). Its `won` is False after the loss and `done` is True; on every row it equals 42404f6's won."""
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
    st = game_state(g)                                # the wrapper's reading (StateCache)
    assert st.won is real["won"] and st.done is (phase == "game_over")


@pytest.mark.parametrize("fid,won", [("sv06_crimson_bones_debuffed", False), ("sv06_crimson_bones_control", True)])
def test_g260_run_wrapper_ends_the_lost_ante8_boss_as_a_loss(fid, won):
    """G260 through Stage 1's RunWrapper: the state installed, the real play taken from the action table. The lost
    ante-8 boss (raw Game.won True) terminates as a loss: reward r_loss, `run/won` False, the cache's won False and
    done True. Control: the saved round with Mr. Bones live wins (r_win, `run/won` True)."""
    import balatro_wrappers as bw
    import test_rs_support as S
    rec = recs()[fid]
    rw = bw.RunWrapper(bw.make_base_env())
    rw.reset(seed=759040)
    S.install_game(rw, Game.from_dict(T.snap_of(rec)))
    want = sorted(rec["real"]["combo"])
    idx = [i for i, a in enumerate(rw.env._action_table)  # noqa: SLF001
           if int(a.action_type) == 0 and a.card_target is not None and sorted(a.card_target) == want]
    assert len(idx) == 1
    _, reward, terminated, truncated, info = rw.step(idx[0])
    try:
        assert terminated and not truncated
        assert info["run/won"] is won and rw.cache.won is won
        assert reward == pytest.approx((rw.r_win if won else rw.r_loss) + rw.r_step + (rw.r_blind if won else 0.0)
                                       + (rw.r_ante if won else 0.0))
        if not won:
            assert rw.cache.game.won is True and rw.cache.done is True          # the raw flag set, the reading a loss
    finally:
        bw.make_base_env()


@pytest.mark.parametrize("fid,rs_phase,rs_saved", [("sv16_empty_bones", "round_eval", True),
                                                   ("sv16_empty_no_bones", "game_over", False)])
def test_empty_hand_and_deck_rule_fix_candidate(fid, rs_phase, rs_saved):
    """Follow-up 1, issue 9a: the play empties the hand, the deck is empty, 2 hands are left after it, the blind is not
    beaten, round chips 40%. Rust follows Lua (game.lua:3056-3058, 3063-3064, update_selecting_hand: hand and deck
    empty -> end_round; Rust flow.rs update_selecting_hand) and ends the round: Mr. Bones saves (round_eval, Mr. Bones
    gone), without him the run is over. 42404f6 decides only on beaten / hands_left (game.py:784-797; score_hand's
    save needs hands_left == 0, scoring.py:1000-1005), so it stays in selecting_hand with an empty hand and says not
    saved. A rule-fix candidate (not patched): pinned here on both engines, preview and real step."""
    rs.set_rng_mode("copy")
    rec = recs()[fid]
    wh, real = rec["whole_hand"], rec["real"]
    assert wh["view_combo"] == [0, 1, 2, 3, 4] and real["combo"] == wh["view_combo"]
    # 42404f6: not saved, the round goes on with nothing to play
    assert wh["low"]["saved"] is False and wh["high"]["saved"] is False and wh["low"]["jokers_removed"] == []
    assert real["phase"] == "selecting_hand" and real["hand_after"] == 0 and real["deck_after"] == 0
    assert real["hands_left_after"] == 2 and real["chips_after"] < 10000 and real["saved"] is False
    # Rust: the preview and the real step end the round
    d = T.snap_of(rec)
    sc = rs.Scorer(Game.from_dict(d), view="honest")
    lo, hi = sc.bounds(wh["view_combo"], full=True)
    for r, py in ((lo, wh["low"]), (hi, wh["high"])):
        assert r.saved is rs_saved
        assert T.diff_fields(py, r, sc._d) == (["jokers_removed", "saved"] if rs_saved else [])  # noqa: SLF001
    g = Game.from_dict(d)
    g.step(PlayHand(card_indices=tuple(wh["view_combo"])))
    assert str(g.phase) == rs_phase and g.won is False and int(g.last_score.total) == real["total"]
    assert ("j_mr_bones" in [j.key for j in g.jokers]) is False


@pytest.mark.parametrize("fid", ["sv16_empty_bones", "sv16_empty_no_bones"])
def test_empty_hand_and_deck_switched_off_control(fid):
    """G36's switched-off control (Stage 2 council round 2, Sol): move one discarded card back into the hand so the play
    no longer exhausts hand and deck, keep the empty deck and the same five-card combo. Neither board has a held-card
    scoring effect (Mr. Bones only, or no joker), so the combo's score is unchanged. Rust then equals 42404f6's original
    fixture on all 11 fields with `saved` False, and the real step stays in hand play with one card left. This isolates
    the exhaustion trigger as the only cause of the G36 difference."""
    import copy
    rs.set_rng_mode("copy")
    rec = recs()[fid]
    d = copy.deepcopy(T.snap_of(rec))
    d["areas"]["hand"].append(d["areas"]["discard"].pop())
    g = Game.from_dict(d)
    sc = rs.Scorer(g, view="honest")
    cb = rec["whole_hand"]
    lo, hi = sc.bounds(cb["view_combo"], full=True)
    for name, got in (("low", lo), ("high", hi)):
        assert not T.diff_fields(cb[name], got, sc._d), (name, T.diff_fields(cb[name], got, sc._d))
        assert got.saved is False
    g.step(PlayHand(card_indices=tuple(cb["view_combo"])))
    assert str(g.phase) == "selecting_hand" and len(g.hand) == 1
