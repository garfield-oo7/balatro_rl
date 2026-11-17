"""Stage 2 step 7 on jackdaw 0.2.3 (py-rust023): the honest pass (scripts/honest_view.py) against 42404f6.

A gate on the 2.1 honest records (test_rs_feat_support.honest_gate): the copied golden walk in honest mode (2,147
states) plus the four SWAP face-down states (751201-751204), transferred into the ported run07 stack. All six keys
(`hand_summary` 61, `menu`, `menu_high`, `menu_hidden`, `global`, `hand_card`) and, on hand play, need, visible,
the combo list, per combo low / high totals and every COMPARED_FIELDS field of both bounds, honest_mismatch_reasons.

- The Stage 2 keys differ only by dna_held_copy (751043, 3 states; low and high, 3 combos each).
- `hide_in_base_obs` (stage2.md decision 2): `global` and `hand_card` are equal on every hand-play state, the four
  SWAP states included, and on every face-down 2.3 fixture (test_rs_discard_gate). Follow-up 1 found one column,
  [232], that differs when a face-down card and a debuffed card share a hand (test_rs_honest_facedown); the port
  scatters that column back.
- `global` is equal on every record, the 860 installed out-of-round states included (council round 1, Sol objection
  2): the converter's B, C, D, H and A mappings put such a state in Rust's timing, and the obs_compat layer is seeded on
  install with the source 42404f6 state's last-round record (exporter.obs_record, the golden sidecar from
  stage2/build/golden_obsrec_py.py), as it would have written it natively; it then rebuilds those columns to 42404f6's
  values. The former `obs_compat_installed` class is removed.
"""
from __future__ import annotations

import pytest

import test_rs_feat_support as F

need_s2 = pytest.mark.skipif(not (F.S2 / "golden" / "honest").is_dir(), reason=f"Stage 2 data missing in {F.S2}")
need_sc = pytest.mark.skipif(not (F.S678 / "scorecheck_honest.jsonl.gz").exists(),
                             reason=f"score-check log missing in {F.S678} (stage2/build/scorecheck_py.py, notes_678.md)")


@need_s2
def test_honest_A_gate_on_every_21_record():
    g = F.honest_gate()
    assert not g.unexplained, g.unexplained[:5]
    assert g.states == 2151
    for k in ("hand_summary", "menu", "menu_high"):
        assert g.equal[k] == 2148 and g.classified[k, "dna_held_copy"] == 3, k
    assert g.equal["menu_hidden"] == g.equal["hand_card"] == 2151
    assert g.equal["global"] == 2151 and not any(k == "global" for k, _ in g.classified)
    assert set(g.classified) == {("hand_summary", "dna_held_copy"), ("menu", "dna_held_copy"),
                                 ("menu_high", "dna_held_copy")}
    assert not any("obs_compat_installed" in k for k in g.extra)
    x = g.extra
    assert x["need_equal"] == x["visible_equal"] == x["combo_list_equal"] == x["honest_mismatch_reasons_equal"] == 1171
    assert x["combos"] == 5286 and x["combo_low_high_type_equal"] == 5283
    assert x["combo_low_fields_equal"] == x["combo_high_fields_equal"] == 5283
    assert x["combo_low_class|dna_held_copy"] == x["combo_high_class|dna_held_copy"] == 3
    assert not any(k.endswith("|None") for k in x)


@need_s2
def test_swap_face_down_states_every_key_equal():
    """The four SWAP states (positions 0 and 3 face down): every key equal, so `hide_in_base_obs` as the identity
    gives 42404f6's `global` and `hand_card`, and the face-down board gives 42404f6's menus, counts and bounds."""
    env = F.stack("honest", prefix="SWAP")
    n = 0
    for rec in F.golden_all("honest"):
        if rec["step"] != -1:
            continue
        obs = F.transfer(env, rec)
        for k in F.HONEST_KEYS:
            assert F.same(rec, obs, k), (rec["seed"], k)
        assert obs["hand_summary"][60] == 2 / 8 and obs["menu_hidden"].any()
        n += 1
    assert n == 4


@need_s2
@need_sc
def test_honest_score_check_replay_equals_42404f6():
    out = F.scorecheck_replay("honest")
    c = out["counts"]
    assert not out["diffs"], out["diffs"][:5]
    assert c["plays"] == 645 and c["checked_py"] == c["checked_rs"] == c["last_equal"] == 10


def _installed_shop_record():
    """The first golden honest record in the shop after a round (the layer rebuilds REBUILT_COLS there)."""
    for rec in F.golden_all("honest"):
        if rec["phase"] == "shop" and F.obs_record_of(rec)["blind"] is not None:
            return rec
    raise AssertionError("no shop record")


@need_s2
@pytest.mark.parametrize("what", ["column 13", "column 18", "column 124", "record chips", "record hands_left",
                                  "record blind.chips", "no record"])
def test_mutation_controls_on_an_installed_state(what):
    """Council round 1 mutation controls: on an installed out-of-round state, one REBUILT_COLS value of 42404f6's
    `global`, one field of the obs_compat record, or the record withheld (the Stage 1 pass-through) must make the gate
    report `global` unexplained; the unmutated record is equal."""
    import copy
    import obs_compat
    rec = _installed_shop_record()
    env = F.stack("honest")
    g = F.Gate(F.HONEST_KEYS)
    F.honest_record(env, rec, g)
    assert not g.unexplained and g.equal["global"] == 1
    bad = copy.deepcopy(rec)
    bad["obs_record"] = copy.deepcopy(F.obs_record_of(rec))
    kind, name = what.split(" ", 1) if what != "no record" else ("none", "")
    if kind == "column":
        assert int(name) in obs_compat.REBUILT_COLS
        bad["obs"]["global"][int(name)] += 0.5
    elif kind == "record":
        r = bad["obs_record"]
        if name == "blind.chips":
            r["blind"]["chips"] = r["blind"]["chips"] * 2
        else:
            r[name] = r[name] + 1
    else:
        bad["obs_record"] = None
    g = F.Gate(F.HONEST_KEYS)
    F.honest_record(env, bad, g)
    assert [k for _, k, _ in g.unexplained] == ["global"], g.unexplained
