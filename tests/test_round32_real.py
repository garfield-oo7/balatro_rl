"""Round 32 rules on real Phase 1 captures (fix brief F): the card set derived from the pinned center table, K13's first
anchors at the games the Sol result review checked by hand, the baseline Joker-purchase exclusion, and no blank set in
any loaded brief or by-set readout key.

Reads the production copy read-only, each file checked against `phase1_mac.SHA256SUMS` first. Skips where the copy is
absent (it lives on the Linux box; the Mac has the run but not the sums file)."""
from __future__ import annotations

import functools
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_rules as R  # noqa: E402

RUNS = Path.home() / "personal_projects" / "balatro_rl" / "runs" / "round32_phase1"
OUT = RUNS / "phase1_mac"
SUMS = RUNS / "phase1_mac.SHA256SUMS"
pytestmark = pytest.mark.skipif(not SUMS.exists(), reason=f"no Phase 1 production copy at {SUMS}")

# The Sol review's hand-checked K13 anchors (advisor/round32_phase1_sol.md): copy, deal, window, (step, order, kind).
K13_ANCHORS = [(1, 980003, "early", [24, 0, "a"]), (1, 980607, "mid", [70, 0, "a"]),
               (1, 980552, "late", [133, 0, "a"]), (3, 980430, "late", [134, 0, "a"])]
GAMES = [(1, 980003), (1, 980607), (1, 980552), (3, 980430), (1, 980013)]   # the five games the review read


@functools.cache
def _sums() -> dict[str, str]:
    return {name: h for h, name in (ln.split(None, 1) for ln in SUMS.read_text().splitlines() if ln.strip())}


def _verified(p: Path) -> Path:
    rel = str(p.relative_to(RUNS))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == _sums()[rel], f"{rel} is not the copied production file"
    return p


@functools.cache
def _accepted() -> dict[tuple[int, int], dict]:
    rows = [json.loads(ln) for ln in _verified(OUT / "ledger.jsonl").read_text().splitlines() if ln.strip()]
    return {(r["copy"], r["deal"]): r for r in rows if r.get("status") == "pass"}


@functools.cache
def _labels() -> dict[tuple[int, int], dict]:
    import rust_scripted_shop as rss
    return {(int(r["copy"]), int(r["deal"])): dict(r) for r in rss.round32_list("sample")}


def game(copy_: int, deal: int) -> dict:
    """One accepted game as the Phase 1 driver builds it: its accepted line, records and public parts through
    `load_game`, its sample.tsv label and its coverage verdicts."""
    acc = _accepted()[(copy_, deal)]
    line = json.loads(_verified(OUT / "ckpt" / Path(acc["file"]).name).read_text())
    for part in ("records", "public"):
        _verified(OUT / "capture" / line["round32"]["parts"][part]["file"])
    label = _labels()[(copy_, deal)]
    g = R.load_game(line, OUT / "capture", label)
    cov = json.loads(_verified(OUT / acc["coverage"]["file"]).read_text())
    g["label"], g["coverage"] = label, {f: not v for f, v in cov["fields"].items()}
    return g


def briefs(rec: dict):
    """Every card brief in a records part, with where it sits."""
    for r in rec["decisions"]:
        for area in ("board", "consumables", "shelf"):
            yield from ((f"decisions.{area}", c) for c in r.get(area) or [])
        for area in ("contents", "dealt_hand"):
            yield from ((f"decisions.pack.{area}", c) for c in (r.get("pack") or {}).get(area) or [])
    for s in rec.get("shelves") or []:
        yield from (("shelves.offers", c) for c in s.get("offers") or [])
    yield from (("offers", c) for c in rec.get("offers") or [])


@pytest.mark.parametrize("copy_,deal,window,key", K13_ANCHORS)
def test_k13_first_anchor_is_the_reviewed_one(copy_, deal, window, key):
    g = game(copy_, deal)
    u = R.unit("K13", window, g, g["label"], (copy_, deal))
    assert u["exists"] and u["first"] == key


def test_baseline_joker_purchase_is_recognised():
    buys = []
    for k in GAMES:
        for r in game(*k)["records"]["decisions"]:
            res = r.get("resolved") or {}
            o = next((o for o in r["shelf"] if o["sort_id"] == res.get("entity_sid")), None)
            if res.get("type") == R.rc.BUY and o is not None and o["key"].startswith("j_"):
                buys.append(R._buys_joker(r))  # noqa: SLF001
    assert buys and all(b is True for b in buys)


@pytest.mark.parametrize("copy_,deal", GAMES)
def test_no_blank_set_on_a_real_game(copy_, deal):
    g = game(copy_, deal)
    blank = [(where, c.get("key")) for where, c in briefs(g["records"]) if not c.get("set")]
    assert not blank, blank[:5]
    obs, _ = R.game_readout(g)
    by_set = [m for _, m, _ in obs if m.split(":")[0] in ("offer", "pack", "reroll_shelf")]
    assert by_set and not [m for m in by_set if "" in m.split(":")]


@pytest.mark.parametrize("copy_,deal", GAMES)
def test_set_is_the_center_table_s(copy_, deal):
    sets = R.center_sets()
    for _, c in briefs(game(copy_, deal)["records"]):
        assert c["set"] == sets.get(c["key"], R.UNKNOWN_SET)
