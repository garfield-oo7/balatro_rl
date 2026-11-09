"""Stage 2 step 1: the Stage 2 converter (tests/parity/convert.py) against Rust 0.2.3 (py-rust023).

Data (42404f6 side, notes/decisions/rust_port/stage2/build/gen_classes.py; JRU_S2DATA, default /tmp/jru/stage2_testdata):
the 43 Stage 0 walks (classes/, non-panel seeds 700101-700143) and two Stage 1 sidecars (classes_p1/: 710020 b218_a500,
the Coupon Tag tape; 710035 b218_a640, the G12-obs tape), each row re-exported with the final converter and its
history, plus per row the snapshot with one mapping off and with the history cleared (gen_classes.py docstring).

The class tests follow Stage 0's protocol (stage0/conv_classes/report.md, analyze.py --mapped): a transfer step is
Game.from_dict(conv(S_t)).step(a_t) against conv(S_{t+1}), cards matched by sort_id. A mapping's class "shows" at a step
where, with that one mapping off on both states, the transfer difference holds one of the mapping's paths
(convert.MAPPING_PATHS). The test asserts that it shows somewhere (the control fails without the mapping) and that,
with every mapping on, none of those paths differs at any of those steps."""
from __future__ import annotations

import collections
import glob
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import canon  # noqa: E402
from jackdaw.core import Game  # noqa: E402

DATA = os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata")
CLASS_FILES = sorted(glob.glob(f"{DATA}/classes/w*.jsonl.gz")) + sorted(glob.glob(f"{DATA}/classes_p1/w*.jsonl.gz"))
HINT = ("make it with notes/decisions/rust_port/stage2/build/gen_classes.py (py-42404f6; notes_12.md, Commands) and "
        "point JRU_S2DATA at it")
pytestmark = pytest.mark.skipif(len(CLASS_FILES) < 45, reason=f"class data missing in {DATA}: {HINT}")

# = convert.MAPPING_PATHS (convert.py imports 42404f6 and cannot load here), pinned to the source by
# test_mapping_paths_pinned_to_convert_py, except the two deliberate widenings in WIDENED.
PATHS = {
    "B": r"\$\.(blind\..*|areas\.\w+\[\*\]\.debuff)",     # B and Z (deck debuffs re-applied under a stale boss)
    "C": r"\$\.game\.chips",
    "D": r"\$\.(game\.blind_on_deck|round_resets\.blind_states\..*)",
    "H": r"\$\.current_round\.(hands_left|discards_left)",
    "T": r"\$\.(current_round\.(idol_card|mail_card|ancient_card|castle_card)(\..*)?|rng\.streams\.(idol|mail|anc|cas)\d+)",
    "A": (r"\$\.(round_resets\.(blind_ante|blind_choices|blind_tags|boss_rerolled|blind_states)(\..*)?|"
          r"sets\.bosses_used(\..*)?|rng\.streams\.(boss|Tag\d+))"),
    "L": r"\$\.sim\.last_blind_was_boss",
    "I": r"\$\.(sim\.pending_cashout|tags(\[\*\].*)?|game\.dollars)",
    "U": r"\$\.sets\.used_jokers(\[\*\])?",
    "R": r"\$\.rng\.streams\.(pack)?ssjr\d+",
    "P": r"\$\.areas\.(shop_vouchers|shop_booster|pack_cards)\[\*\]\.ability\.hands_played_at_create",
    "M": r"\$\.current_round\.most_played_poker_hand",
    "F": r"\$\.(areas\.(deck|hand|discard|play)\[\*\]|sim\.pending_deck_bottom\[\*\])\.added_to_deck",
    "SF": r"\$\.sim\.shop_free",
}
# The deliberate widenings: (convert.py's pattern, the pattern here, the paths it adds, the reason).
WIDENED = {
    "B": (r"\$\.blind\..*", r"\$\.(blind\..*|areas\.\w+\[\*\]\.debuff)", ["$.areas.deck[*].debuff"],
          "Z: deck debuffs re-applied under a stale boss"),
    "I": (r"\$\.(sim\.pending_cashout|tags(\[\*\].*)?)", r"\$\.(sim\.pending_cashout|tags(\[\*\].*)?|game\.dollars)",
          ["$.game.dollars"], "the Investment Tag's money, its visible effect"),
}
NOT_CLASS_TESTED = {"E": "G26 bare editions (test_rs_rulefix_g26 and the A gates)", "CHIPS": "the path of C"}
HISTORY = ("A", "M", "F", "SF")
# What stays in a full transfer difference: the classes Stage 0 marked ignore or rule-fix candidate
# (stage0/conv_classes/report.md table), each a known path; ORDER keys only with the action that names their class.
RESIDUAL = [
    ("A4 Orbital (G40)", r"\$\.(rng\.streams\.orbital|game\.orbital_choices(\..*)?)", None),
    ("J jokers_purchased (unread)", r"\$\.current_round\.jokers_purchased", None),
    ("S pack_size (write-only)", r"\$\.game\.pack_size", None),
    ("P on playing cards (unread)", r"\$\.areas\.(deck|hand|discard|play)\[\*\]\.ability\.hands_played_at_create", None),
    ("A6/K playing-card costs (no reader)", r"\$\.areas\.(deck|hand|discard|play|pack_cards)\[\*\]\.costs\.(cost|sell_cost)", None),
    ("BT blind.triggered (unread)", r"\$\.blind\.triggered", "Discard"),
    ("N suit tiebreak (G50)", r"\$\.areas\.\w+\[\*\]\.base\.(original_value|suit_nominal_original)", None),
    ("O To Do List hand (G182)", r"\$\.areas\.\w+\[\*\]\.ability\.to_do_poker_hand", None),
    ("X boss_rerolled (G41)", r"\$\.round_resets\.boss_rerolled", None),
    ("Q SortHand order (G39)", r"ORDER:hand", "SortHand"),
    ("W The Hook / pile order (G57)", r"ORDER:(discard|hand)", "PlayHand"),
    ("W pile order after a discard (G57)", r"ORDER:discard", "Discard"),
    ("G Standard pick position (G38)", r"ORDER:deck", "PickPackCard"),
    # The Hook's two discards in hand order (G57) reach the deck when the same play ends the round (710035 t=16).
    ("W The Hook's pile order returned to the deck (G57)", r"ORDER:deck", "PlayHand:bl_hook"),
]


def _source_mapping_paths() -> dict:
    """convert.py's MAPPING_PATHS literal, read from the source (the module imports 42404f6's engine)."""
    src = (Path(__file__).resolve().parent / "parity" / "convert.py").read_text()
    m = re.search(r"^MAPPING_PATHS = (\{.*?^\})", src, re.S | re.M)
    assert m, "MAPPING_PATHS not found in tests/parity/convert.py"
    return eval(m.group(1), {})  # noqa: S307  (a literal dict of string literals)


def test_mapping_paths_pinned_to_convert_py():
    """Opus round 1, R3: this copy of the mapping path regexes cannot drift from convert.MAPPING_PATHS (the only other
    copy, test_rs_obs_compat's LAYER_PATHS, is gone). Every class is the source pattern, except B and I, widened on
    purpose (WIDENED): the source pattern is the stated one, the pattern here is the stated widening, it still matches
    what the source matches (sample paths) and adds only the stated paths. The source mappings not class-tested here
    are listed in NOT_CLASS_TESTED."""
    src = _source_mapping_paths()
    assert set(PATHS) | set(NOT_CLASS_TESTED) == set(src) and not set(PATHS) & set(NOT_CLASS_TESTED)
    samples = {"B": ["$.blind.chips", "$.blind.key"], "I": ["$.sim.pending_cashout", "$.tags", "$.tags[*].key"]}
    for k, pat in PATHS.items():
        if k not in WIDENED:
            assert pat == src[k], (k, pat, src[k])
            continue
        source, wide, added, _ = WIDENED[k]
        assert src[k] == source and pat == wide, k
        for x in samples[k]:
            assert re.fullmatch(source, x) and re.fullmatch(wide, x), (k, x)
        for x in added:
            assert re.fullmatch(wide, x) and not re.fullmatch(source, x), (k, x)


def tdiff(rs: dict, py: dict) -> dict[str, list]:
    """The transfer difference, cards matched by sort_id rank: `test_rs_support.matched_diff` with nothing skipped
    (one comparison definition; Opus round 1, C3b). Only the keys are read here."""
    return S.matched_diff(rs, py, skip=False)


def rust_step(src: dict, action) -> dict:
    g = Game.from_dict(canon.from_json_compatible(src))
    g.step(action)
    return canon.to_json_compatible(g.to_dict())


def residual_class(k: str, action, snap: dict) -> str | None:
    """The RESIDUAL class of key `k` at a transfer step from `snap` by `action` (an act "Name:boss" also needs the
    blind)."""
    for name, rx, act in RESIDUAL:
        want, _, boss = (act or "").partition(":")
        if re.fullmatch(rx, k) and (act is None or (want == action[0] and (not boss or snap["blind"]["key"] == boss))):
            return name
    return None


_rows_cache: dict = {}


def rows_of(path: str) -> list[dict]:
    if path not in _rows_cache:
        _rows_cache[path] = [r for r in S.lines(path) if "t" in r]
    return _rows_cache[path]


@pytest.fixture(scope="module")
def transfers():
    """Every transfer step of the class data: (file, row t, row t+1, full difference)."""
    out = []
    for f in CLASS_FILES:
        rows = rows_of(f)
        for r0, r1 in zip(rows, rows[1:]):
            out.append((f, r0, r1, tdiff(rust_step(r0["snap"], r0["action"]), r1["snap"])))
    return out


def test_every_converted_state_loads_and_round_trips():
    """from_dict(convert(gs)).to_dict() == convert(gs) on every class-data state (and its one-mapping-off and
    history-cleared variants): no field rewritten on import."""
    n = 0
    for f in CLASS_FILES:
        for r in rows_of(f):
            for snap in [r["snap"], *r["off"].values(), *([r["nohist"]] if "nohist" in r else [])]:
                conv = canon.from_json_compatible(snap)
                assert canon.diff(conv, Game.from_dict(conv).to_dict(), limit=5) == [], (f, r["t"])
                n += 1
    assert n > 3000, n


def test_state_hash_stable_across_a_no_op_edit():
    """state_hash is stable across to_dict -> from_dict and a same-phase replace_state of the unchanged dict; a real
    edit (one dollar) changes it (control)."""
    n = 0
    for f in CLASS_FILES[:10]:
        for r in rows_of(f):
            g = Game.from_dict(canon.from_json_compatible(r["snap"]))
            h, d = g.state_hash(), g.to_dict()
            assert Game.from_dict(d).state_hash() == h
            g2 = g.clone()
            g2.replace_state(d)
            assert g2.state_hash() == h
            d["game"]["dollars"] = d["game"]["dollars"] + 1
            assert Game.from_dict(d).state_hash() != h
            n += 1
    assert n > 100


@pytest.mark.parametrize("m", sorted(PATHS))
def test_mapping_class(m, transfers):
    """Class `m`: with the mapping off (both states) its paths differ on at least one transfer step; with every mapping
    on they differ on none of those steps."""
    showed, still = 0, []
    for f, r0, r1, full in transfers:
        if m not in r0["off"] and m not in r1["off"]:
            continue
        ctrl = tdiff(rust_step(r0["off"].get(m, r0["snap"]), r0["action"]), r1["off"].get(m, r1["snap"]))
        hit = {k for k in ctrl if re.fullmatch(PATHS[m], k)}
        if hit:
            showed += 1
            if hit & set(full):
                still.append((os.path.basename(f), r0["t"], sorted(hit & set(full))))
    assert showed >= 1, f"class {m} never shows with its mapping off"
    assert still == [], still


@pytest.mark.parametrize("m", HISTORY)
def test_history_negative_control(m, transfers):
    """A, M, F and shop_free come from the exporter's history: with the history cleared (both states) their class
    differences return; with it they are gone."""
    showed, still = 0, []
    for f, r0, r1, full in transfers:
        if "nohist" not in r0 and "nohist" not in r1:
            continue
        ctrl = tdiff(rust_step(r0.get("nohist", r0["snap"]), r0["action"]), r1.get("nohist", r1["snap"]))
        hit = {k for k in ctrl if re.fullmatch(PATHS[m], k)}
        if hit:
            showed += 1
            still += [(os.path.basename(f), r0["t"])] if hit & set(full) else []
    assert showed >= 1 and still == [], (showed, still)


def test_shop_free_from_tape_memory():
    """G42 (Stage 1 SF_coupon, p1_710020_b218_a500 t=17): the Coupon Tag fires at cash out. Rust's own step sets
    sim.shop_free; the converted next state carries it from the history and keeps it to the next cash out (Rust clears
    it only there, shop.rs:54). Control: the history-cleared state has false."""
    rows = rows_of(f"{DATA}/classes_p1/w710020_b218_a500.jsonl.gz")
    r17, r18 = rows[17], rows[18]
    assert r17["action"] == ["CashOut"] and r18["phase"] == "shop"
    rs = rust_step(r17["snap"], r17["action"])
    assert rs["sim"]["shop_free"] is True and r18["snap"]["sim"]["shop_free"] is True
    assert r18["nohist"]["sim"]["shop_free"] is False
    assert "$.sim.shop_free" not in tdiff(rs, r18["snap"])
    after = [r for r in rows[19:] if r["phase"] == "blind_select"][0]          # left the shop, before the next cash out
    assert after["snap"]["sim"]["shop_free"] is True


def test_full_transfer_residual_is_named(transfers):
    """With every mapping on, every remaining transfer difference is a named class of Stage 0's table (ignore or
    rule-fix candidate); K and A6 (playing-card costs) are kept as 42404f6 writes them and show only there."""
    unnamed, counts = [], collections.Counter()
    for f, r0, r1, full in transfers:
        for k in full:
            name = residual_class(k, r0["action"], r0["snap"])
            if name is None:
                unnamed.append((os.path.basename(f), r0["t"], r0["action"][0], k, full[k][:2]))
            counts[name] += 1
    assert unnamed == [], unnamed[:10]
    assert counts["A6/K playing-card costs (no reader)"] >= 1


def test_sort_ids_ranks_and_chips():
    """SORT: every state's ids are 1..n with next_sort_id n + 1 (below 2^24 whatever the 42404f6 process did);
    CHIPS: game.chips is a float in the converted record."""
    for f in CLASS_FILES:
        for r in rows_of(f):
            s = r["snap"]
            ids = sorted(c["sort_id"] for a in s["areas"].values() for c in a) + \
                [c["sort_id"] for c in s["sim"]["pending_deck_bottom"]]
            assert sorted(ids) == list(range(1, len(ids) + 1)) and s["sim"]["next_sort_id"] == len(ids) + 1
            assert isinstance(s["game"]["chips"], float)
