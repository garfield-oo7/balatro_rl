"""Stage 3 step 3 on jackdaw 0.2.3 (py-rust023): `rust_shop_state.passives` (scripted_shop._passives on a throwaway
Rust game: the candidate bought, or the held joker sold in place) and `size_of` (Valuation._size_of) against 42404f6.

Data (42404f6 side, recorded; no 42404f6 import here): JRU_S3DATA (default /tmp/jru)
- `stage3_fixtures/passives_*.jsonl.gz` (regen/fixtures_py.py passives): Stage 0 (iii)'s case list rebuilt on two
  step-2 shop states (seed 794001 visit 1, no joker held; seed 794009 visit 4, five held);
- `stage3_visits/*/s*.jsonl.gz` (step 2.1): every `_passives` call 42404f6 made, with its hand-size override, and
  every `Valuation._eval` board.
Output compared: (hand_size, probabilities normal), as 42404f6 returns (hand_size, probabilities["normal"])."""
from __future__ import annotations

import copy
import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402
import rust_score  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
from jackdaw.core import Game  # noqa: E402

DATA = Path(os.environ.get("JRU_S3DATA", "/tmp/jru"))
FIX = DATA / "stage3_fixtures"
VISITS = DATA / "stage3_visits"
EDITION_KINDS = ("foil", "holo", "polychrome", "negative")


def _files(d, pat):
    return sorted(d.glob(pat)) if d.is_dir() else []


need_cases = pytest.mark.skipif(len(_files(FIX, "passives_*.jsonl.gz")) < 2,
                                reason=f"passives fixtures missing in {FIX} (stage3/regen/fixtures_py.py)")
need_visits = pytest.mark.skipif(not _files(VISITS, "*/s*.jsonl.gz"), reason=f"step 2.1 data missing in {VISITS}")


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def apply_diff(base: dict, diff: dict) -> dict:
    d = dict(base)
    for k, v in diff.items():
        if k == "areas":
            d["areas"] = {**base["areas"], **v}
        else:
            d[k] = v
    return d


def edition_typed(c: dict) -> dict:
    """The converter's mapping E on a card exported outside a state (a bare edition dict gets its `type`)."""
    ed = c.get("edition")
    if ed and "type" not in ed:
        kinds = [k for k in EDITION_KINDS if ed.get(k)]
        assert len(kinds) == 1, ed
        c = {**c, "edition": {**ed, "type": kinds[0]}}
    return c


def cases():
    for p in _files(FIX, "passives_*.jsonl.gz"):
        it = lines(p)
        head = next(it)
        base = canon.from_json_compatible(head["base"])
        for case in it:
            yield p.name, base, case


def run_case(base, case, keep_flag=False, keep_eternal=False, fallback=True):
    d = apply_diff(base, canon.from_json_compatible(case["diff"]))
    if case["cand"] is not None:
        cand = edition_typed(canon.from_json_compatible(case["cand"]))
        if case.get("flag_added"):
            cand = {**cand, "added_to_deck": True}
        return rs3.passives(d, cand, add=True, fallback=fallback, _keep_flag=keep_flag)
    return rs3.passives(d, d["areas"]["jokers"][case["held_index"]], add=False, fallback=fallback,
                        _keep_eternal=keep_eternal)


def same(out, py) -> bool:
    return out[0] == py[0] and float(out[1]["normal"]) == float(py[1])


@pytest.fixture(scope="module")
def stage0_cases():
    if len(_files(FIX, "passives_*.jsonl.gz")) < 2:
        pytest.skip(f"passives fixtures missing in {FIX}")
    stats, bad, controls = Counter(), [], Counter()
    rs3.FALLBACKS.clear()
    for name, base, case in cases():
        out = run_case(base, case)
        ok = same(out, case["py"])
        stats[(case["kind"], ok)] += 1
        if not ok:
            bad.append((name, case["id"], case["kind"], case.get("key"), case.get("edition"), case.get("note"), case["py"], out))
        if case["kind"] == "add_flagged":                                # control 1: the flag kept on the throwaway
            controls["flag_kept_fails"] += not same(run_case(base, case, keep_flag=True, fallback=False), case["py"])
        if case.get("note") == "eternal":                                # control 2: the Eternal sticker kept
            try:
                controls["eternal_kept_fails"] += not same(run_case(base, case, keep_eternal=True, fallback=False), case["py"])
            except rs3.PassivesError:
                controls["eternal_kept_fails"] += 1
    return stats, bad, controls, Counter(rs3.FALLBACKS)      # the controls run with fallback=False


@need_cases
def test_stage0_case_list_on_two_step2_states(stage0_cases):
    """150 jokers x none / foil / holo / polychrome / negative, add and remove; debuffed candidates; a decayed Turtle
    Bean; Oops bought or sold with another Oops held; an Eternal held joker; a crowded board; added_to_deck-flagged
    candidates: every case equal to 42404f6 on both base states."""
    stats, bad, _, fallbacks = stage0_cases
    print("passives cases:", dict(stats))
    assert sum(stats.values()) == 1816 + 1821
    assert bad == [], bad[:20]
    assert fallbacks == Counter()                     # the fallback never fired (s0 (iii): it fired for none)


@need_cases
def test_passives_controls_fail(stage0_cases):
    """Without clearing added_to_deck the flagged candidates fail (Rust's BuyCard skips a flagged card's passive);
    without stripping Eternal the in-place sale fails."""
    _, _, controls, _ = stage0_cases
    print("passives controls:", dict(controls))
    assert controls["flag_kept_fails"] > 0
    assert controls["eternal_kept_fails"] == 2


@need_cases
def test_sale_is_in_place_by_sort_id():
    """The remove route sells the held joker itself (its sort_id leaves the throwaway), not a second copy. Control: a
    copy appended and sold leaves the held sort_id in place."""
    n = 0
    for name, base, case in cases():
        if case["cand"] is not None or case["kind"] != "remove_crowded":
            continue
        d = apply_diff(base, canon.from_json_compatible(case["diff"]))
        j = d["areas"]["jokers"][case["held_index"]]
        sold = rs3.passives(d, j, add=False, _report=True)[2]
        assert sold["sold"] == j["sort_id"] and sold["left"] == [x["sort_id"] for x in d["areas"]["jokers"] if x is not j]
        ctrl = rs3.passives(d, j, add=False, _report=True, _sell_copy=True)[2]
        assert j["sort_id"] in ctrl["left"]
        n += 1
    assert n >= 15


@pytest.fixture(scope="module")
def recorded():
    """Every _passives call and every held-only board of the 2.1 decisions, rerun on Rust."""
    if not _files(VISITS, "*/s*.jsonl.gz"):
        pytest.skip(f"step 2.1 data missing in {VISITS}")
    stats, bad, size_bad = Counter(), [], []
    py_fallbacks = 0
    rs3.FALLBACKS.clear()
    for p in _files(VISITS, "*/s*.jsonl.gz"):
        for r in lines(p):
            if r["kind"] != "decision" or not (r.get("passives") or r.get("boards")):
                continue
            d = canon.from_json_compatible(r["snap"])
            sid = {py: i + 1 for i, py in enumerate(r["sids"])}
            held = {x["sort_id"] for x in d["areas"]["jokers"]}
            done = {}
            for call in r.get("passives") or []:
                py_fallbacks += call["fallback"]
                key = (call["sort_id"], call["add"], call["hand_size_in"])
                if key in done:
                    out = done[key]
                    stats["repeat"] += 1
                elif call["add"]:
                    out = rs3.passives(d, edition_typed(canon.from_json_compatible(call["card"])), add=True,
                                       hand_size=call["hand_size_in"])
                else:
                    j = d["areas"]["jokers"][rs3.find(d["areas"]["jokers"], sid[call["sort_id"]])]
                    out = rs3.passives(d, j, add=False, hand_size=call["hand_size_in"])
                done[key] = out
                stats["add" if call["add"] else "remove"] += 1
                if not same(out, call["out"][0:1] + [call["out"][1].get("normal")]):
                    bad.append((p.parent.name, p.name, r["step"], call["add"], call["card"]["center"], call["hand_size_in"],
                                call["out"], out))
            for b in r.get("boards") or []:
                js = [sid.get(s) for s in b["jokers"]]
                if None in js or not set(js) <= held:
                    continue
                stats["held_boards"] += 1
                got = rs3.size_of(d, js)
                if got != b["hand_size"]:
                    size_bad.append((p.parent.name, p.name, r["step"], b["jokers"], got, b["hand_size"]))
    return stats, bad, size_bad, py_fallbacks, Counter(rs3.FALLBACKS)


@need_visits
def test_every_recorded_21_passives_call(recorded):
    """Every `_passives` call 42404f6 made in the 2.1 shop visits (all arms), with its hand-size override (the
    `_size_of` chain and the `{**raw, "hand_size": ...}` calls), equal on Rust."""
    stats, bad, _, py_fallbacks, fallbacks = recorded
    print("recorded passives:", dict(stats))
    assert stats["add"] + stats["remove"] > 1000 and stats["remove"] > 100
    assert bad == [], bad[:20]
    assert py_fallbacks == 0 and fallbacks == Counter()


@need_visits
def test_size_of_on_every_held_subboard(recorded):
    """`size_of(jokers)` equals the hand size 42404f6's Valuation scored each board of held jokers at."""
    stats, _, size_bad, _, _ = recorded
    assert stats["held_boards"] > 1000
    assert size_bad == [], size_bad[:20]


@need_cases
def test_live_game_and_snapshot_unchanged():
    """The throwaway is built from a copy: the live game's state hash (rust_score.score_guard) and the caller's
    snapshot dict are unchanged after every route."""
    rust_score.set_guard(True)
    try:
        n = 0
        for name, base, case in cases():
            if case["id"] % 97:
                continue
            d = apply_diff(base, canon.from_json_compatible(case["diff"]))
            g = Game.from_dict(d)
            snap = rs3.ShopSnapshot(g)
            before = copy.deepcopy(snap.d)
            with rust_score.score_guard(g):
                if case["cand"] is not None:
                    rs3.passives(snap, edition_typed(canon.from_json_compatible(case["cand"])), add=True)
                else:
                    rs3.passives(snap, snap.raw["jokers"][case["held_index"]], add=False)
            assert snap.d == before
            n += 1
        assert n >= 30
    finally:
        rust_score.set_guard(False)
