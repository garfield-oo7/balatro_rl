"""Stage 2 step 4 on jackdaw 0.2.3 (py-rust023): field parity of `rust_score.Scorer` against 42404f6, combo by combo,
on the 2.1 golden states (legacy score; honest low and high) and the 2.3 fixtures (fixtures_py.py plus this build's
export54_py.py). Every compared field (COMPARED_FIELDS, Q1 decided: `saved` included) is equal or the difference is in one named class with
its own reproduction (test_rs_score_support.classify); an unexplained difference fails. The per-field tables go into
notes_54.md (`python tests/test_rs_score_support.py` writes them)."""
from __future__ import annotations

import functools

import pytest

import test_rs_score_support as T

rs = T.rs
need_s2 = pytest.mark.skipif(not (T.S2 / "golden" / "honest").is_dir(), reason=f"Stage 2 data missing in {T.S2}")
need_s54 = pytest.mark.skipif(not (T.S54 / "fixtures54.jsonl.gz").exists(), reason=f"step 5/4 data missing in {T.S54}")


@functools.lru_cache(maxsize=None)
def golden():
    return T.golden_parity()


@functools.lru_cache(maxsize=None)
def fixtures():
    return T.fixture_parity()


def test_compared_field_list_is_one_constant():
    """Q1 (owner, stage2.md decision 1): the gate's field list is one constant with `saved` last; only breakdown is
    reported as not produced, and reading it on a Rust result fails rather than giving a value."""
    assert rs.COMPARED_FIELDS == ("total", "chips", "mult", "hand_type", "dollars", "debuffed", "scoring_cards",
                                  "jokers_removed", "cards_destroyed", "joker_creates", "saved")
    assert rs.NOT_PRODUCED == ("breakdown",)
    assert set(rs.EFFECT_FIELDS) <= set(rs.COMPARED_FIELDS)

    class S:
        hand_type, chips, mult, total, dollars, debuffed = "Pair", 10, 2, 20, 0, False
    r = rs.RsScore(S())
    for f in rs.NOT_PRODUCED:
        with pytest.raises(rs.NotProducedError):
            getattr(r, f)


@need_s2
def test_field_parity_on_every_21_golden_combo():
    """2.1: 2,338 hand-play states; per combo, the legacy score and the honest low / high, every compared field.
    Classified differences: dna_held_copy (3 combos per pass, seed 751043) and red_seal_held (7 legacy combos, copy
    mode, seed 751048); nothing unexplained, no route error."""
    p = golden()
    assert not p.unexplained, p.unexplained[:10]
    assert not p.route_errors, p.route_errors[:5]
    assert p.states == 2338 and p.combos["legacy"] == 5275 and p.combos["low"] == p.combos["high"] == 5286
    assert dict(p.classes) == {("legacy", "dna_held_copy"): 3, ("legacy", "red_seal_held"): 7,
                               ("low", "dna_held_copy"): 3, ("high", "dna_held_copy"): 3}
    for f in ("hand_type", "debuffed", "scoring_cards", "jokers_removed", "cards_destroyed", "joker_creates", "chips",
              "saved"):
        for pas in ("legacy", "low", "high"):
            assert p.fields[pas, f, False] == 0, (pas, f)
    assert {k: n for k, n in p.saved.items() if n} == {(pas, False, False): p.combos[pas] for pas in ("legacy", "low", "high")}


@need_s2
@need_s54
def test_field_parity_on_every_23_fixture_combo():
    """2.3 (fixtures_py.py, 107 records; export54_py.py, 24 records): every compared field per combo; the differences
    are the dollar_buffer rule fix (gate reproduced), The Ox x Matador, and Crimson Heart's Stencil / Swashbuckler
    count, each reproduced or matched as its class requires; nothing unexplained and no route error (Glass and Lucky
    at normal 1, 4, 8 and 16, retriggers, joker removal and card creation included)."""
    p = fixtures()
    assert not p.unexplained, p.unexplained[:10]
    assert not p.route_errors, p.route_errors[:5]
    assert p.states == 131
    by_class = {}
    for (rec, pas, cls), n in p.by_record.items():
        by_class.setdefault(cls, set()).add(rec.replace("+dm", ""))
    assert by_class["dollar_buffer"] == {"bd_bull_bootstraps_tooth_matador", "e54_bull_gold_seal", "g54_lucky_bull_normal8"}
    assert by_class["ox_matador"] == {"boss_matador_ox"}
    assert by_class["crimson_stencil"] == {"ch_stencil_swashbuckler", "ch_after_play_prepped", "ch_stencil_debuffed"}
    clean = {"e54_ice_cream_melts", "e54_seltzer_last_use", "e54_mr_bones_last_hand", "e54_sixth_sense",
             "e54_dna_first_hand", "e54_8ball_normal4_free", "e54_8ball_normal4_full", "e54_vagabond",
             "e54_gros_michel_clear", "e54_popcorn_clear", "g54_glass_normal1", "g54_glass_normal4",
             "g54_glass_lucky_normal4", "g54_glass_lucky_normal8", "g54_lucky_retrig_normal8", "bd_lucky_normal4",
             "bd_lucky_normal8", "bd_lucky_normal16", "bd_lucky_hack", "bd_lucky_blueprint_brainstorm"}
    assert not clean & {rec.replace("+dm", "") for (rec, _, _) in p.by_record}
    for f in ("hand_type", "debuffed", "scoring_cards", "jokers_removed", "cards_destroyed", "joker_creates", "saved"):
        for pas in ("legacy", "low", "high"):
            assert p.fields[pas, f, False] == 0, (pas, f)
    assert p.saved["low", True, True] == p.saved["high", True, True] == 3          # e54_mr_bones_last_hand
    assert p.saved["legacy", True, True] == 0 and p.saved["legacy", False, False] == p.combos["legacy"]


@need_s54
def test_effect_fields_are_exercised():
    """The stepped-clone fields are not vacuous: the 2.3 data has joker removals (Ice Cream, Seltzer, Mr. Bones),
    destroyed cards (Glass, Sixth Sense) and created cards (DNA, 8 Ball, Sixth Sense, Vagabond) on both sides, equal."""
    seen = {"jokers_removed": 0, "cards_destroyed": 0, "joker_creates": 0}
    rs.set_rng_mode("copy")
    for rec in T.lines(T.S54 / "fixtures54.jsonl.gz"):
        d = T.snap_of(rec)
        sc = rs.Scorer(T.Game.from_dict(d), view="honest")
        for cb in rec["honest"]["combos"]:
            lo, hi = sc.bounds(cb["view_combo"], cb["tooth_patch"], full=True)
            for py, r in ((cb["low"], lo), (cb["high"], hi)):
                for f in seen:
                    if py[f]:
                        assert T.field_eq(f, py, r, d), (rec["id"], f)
                        seen[f] += 1
    assert all(v >= 3 for v in seen.values()), seen


@need_s2
def test_mismatch_reasons_and_pure_score_on_every_21_legacy_combo():
    """mismatch_reasons(live, played) equals 42404f6's per combo (read from the live state before the play, as
    _pending_check calls it); pure_score(live, played, held) / score_total give 42404f6's legacy total and hand type
    (one board of played + held, as 42404f6's pure_score froze them)."""
    rs.set_rng_mode("copy")
    n = 0
    for rec in T.golden_records("legacy"):
        g = T.Game.from_dict(T.snap_of(rec))
        hand = list(g.hand)
        for cb in rec["answers"]["combos"]:
            played = [hand[i] for i in cb["combo"]]
            held = [c for i, c in enumerate(hand) if i not in cb["combo"]]
            assert rs.mismatch_reasons(g, played) == cb["mismatch_reasons"], (T.rid(rec), cb["combo"])
            if n % 4 == 0:     # pure_score builds a board per call (2.5 ms): every fourth combo
                tot, ht = rs.score_total(g, played, held)
                py = cb["score"]
                if (rec["seed"], cb["combo"]) != (751043, [0]):        # dna_held_copy (classified above)
                    assert (tot, ht) == (int(py["total"]), py["hand_type"]), (T.rid(rec), cb["combo"])
            n += 1
    assert n == 5275
