"""Round 32 Phase 2 stage 2a r3 fix: the tests the fix brief's coordinator rulings ask for beside the r3 probe tests
(`notes/decisions/rust_port/round32/p2_stage2a_r3_fix_brief.md`).

- Ruling 2: a pinned launch through `round32_p2_dispatch.main` runs (positive control), with launch roots covering
  every pinned file and capture part of a relocated capture store, on the campaign's own ledger; the same campaign
  with a byte-identical copy of its ledger, or with no campaign, never reaches `_launch`.
- Ruling 5: `prepare` refuses a kind (b) anchor outside RR78's scope (Antes 4-8) as a route gap.

Data: synthetic campaigns (`tests/test_round32_p2_writers.py` `_campaign`) and the Round 24 development capture case
of `tests/test_round32_p2_stage2a_r1.py`. The r1 firewall applies.

Run: `TMPDIR=jobs/round32_p2_stage2a_r3_fix/tmp ~/.cache/jdvenvs/py-rust023/bin/python -m pytest
tests/test_round32_p2_stage2a_r3_extra.py --basetemp jobs/round32_p2_stage2a_r3_fix/tmp/bt` (Linux, one core).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_p2_arms as arms  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_loaders as loaders  # noqa: E402
import test_round32_p2_stage2a as cases  # noqa: E402
import test_round32_p2_stage2a_r1 as r1  # noqa: E402  (its autouse firewall is imported with it)
import test_round32_p2_writers as writers  # noqa: E402

_firewall = r1._firewall                     # noqa: SLF001  the r1 firewall fixture applies here too


def _pinned(folder: Path):
    """A pinned campaign (one game) with its capture store relocated outside every standard root, its record file,
    and a one-unit dispatch input."""
    capture = folder / "relocated-capture"
    record, parts = writers._campaign(folder, writers._games(1), capture_root=capture)
    rec = folder / "campaign.json"
    rec.write_text(json.dumps(record))
    u, = r1._todo(["unit"])
    u.update(ok=True, hash="1", rule="K2")
    units = folder / "dispatch-input.json"
    units.write_text(json.dumps([u]))
    return record, parts, rec, units


def _timing(argv: list[str]):
    seen = []

    def launch(mode, todo, D, workers, limit, roots, *args, **kwargs):
        seen.append({"mode": mode, "roots": list(roots), "ledger": str(args[1])})
        return "interrupted", {}
    try:
        with patch.object(dispatch, "_launch", side_effect=launch):
            code = dispatch.main(argv)
    except SystemExit as e:
        code = e.code
    return code, seen


def _under(path, roots) -> bool:
    real = os.path.realpath(str(path))
    return any(real == r or real.startswith(r.rstrip(os.sep) + os.sep) for r in map(os.path.realpath, roots))


def test_ruling2_a_pinned_timing_launch_runs_on_the_pinned_ledger_with_covering_roots(tmp_path):
    """Ruling 2, positive control. A timing launch through `main` with `--campaign` naming the pinned record reaches
    `_launch` once, on the campaign's host ledger, both when `--ledger` names that ledger and when it is left out. The
    roots it passes cover every pinned file, every capture part of the relocated store, the ledger and every campaign
    output (the writers' W3 criterion), so a worker is denied each of them."""
    record, parts, rec, units = _pinned(tmp_path / "pinned")
    pins = loaders.Pins(record)
    base = ["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60", "--campaign", str(rec)]
    paths = [record[n]["path"] for n in loaders.PINNED] + [str(p) for g in parts.values() for p in g.values()]
    paths += [record["ledger"], *record["outputs"]]
    for name, extra in (("--ledger given", ["--ledger", str(pins.ledger)]), ("--ledger left out", [])):
        code, seen = _timing(base + extra + ["--out", str(tmp_path / f"OUT-{len(extra)}")])
        assert len(seen) == 1, f"{name}: a pinned launch did not reach _launch (code {code})"
        assert seen[0]["mode"] == "timing" and seen[0]["ledger"] == str(pins.ledger), f"{name}: {seen[0]}"
        uncovered = [p for p in paths if not _under(p, seen[0]["roots"])]
        assert not uncovered, f"{name}: launch roots do not cover {uncovered}"


def test_ruling2_no_campaign_a_ledger_copy_or_a_broken_pin_never_launches(tmp_path):
    """Ruling 2 and Sol r3 D4 (ruling 6 at the launch boundary). With the same pinned campaign: a byte-identical copy
    of its host ledger at another path, no `--campaign` at all, and a pinned file changed after pinning each stop
    before `_launch` and write nothing under OUT. Guard: the campaign's own ledger launches."""
    record, _, rec, units = _pinned(tmp_path / "pinned")
    pins = loaders.Pins(record)
    copied = pins.ledger.with_name("copy.jsonl")
    copied.write_bytes(pins.ledger.read_bytes())
    base = ["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60"]
    bad = []
    code, seen = _timing(base + ["--campaign", str(rec), "--ledger", str(pins.ledger), "--out",
                                 str(tmp_path / "OUT-guard")])
    if len(seen) != 1:
        bad.append(f"guard: the pinned ledger did not launch (code {code})")
    gate = Path(record["gate"]["path"])
    members = {"ledger copy": base + ["--campaign", str(rec), "--ledger", str(copied)],
               "no campaign": base + ["--ledger", str(pins.ledger)]}
    for i, (name, argv) in enumerate(members.items()):
        out = tmp_path / f"OUT-{i}"
        code, seen = _timing(argv + ["--out", str(out)])
        if seen or code == 0 or out.exists():
            bad.append(f"{name}: code {code}, launches {len(seen)}, OUT written {out.exists()}")
    gate.write_text(json.dumps({"verdict": "fail"}))
    out = tmp_path / "OUT-pin"
    code, seen = _timing(base + ["--campaign", str(rec), "--out", str(out)])
    if seen or code == 0 or out.exists():
        bad.append(f"changed pin: code {code}, launches {len(seen)}, OUT written {out.exists()}")
    assert not bad, bad


def test_ruling5_prepare_refuses_a_kind_b_anchor_outside_rr78_scope():
    """Ruling 5 (Sol r3 A5): "Refuse a kind (b) anchor outside RR78's scope in `prepare`, worker admission and arm
    entry." The capture case's kind (b) anchor (the firing's count 1 decision row) with RR78's scope read as Antes 4-8
    left (the scope predicate returns False, every other join input unchanged): `prepare` returns "reconstruction
    gap" with the route's scope refusal as its detail. Guard: the same anchor in scope is not refused for scope."""
    docs, _, firing, rule, _ = r1._capture_case()
    rows = [docs["records"]["decisions"][e["decision_row"]] for e in firing["evals"][1:]]
    assert rows and rows[0]["kind"] == "b", "test construction: the capture case has no kind (b) row"
    first = cases._first(rows[0])
    inside = dispatch.prepare(rule, docs, first, "pass")
    assert "outside RR78's scope" not in str(inside.get("detail")), f"guard: in scope refused for scope: {inside}"
    with patch.object(arms, "public_in_scope", lambda public: False):
        got = dispatch.prepare(rule, docs, first, "pass")
    assert got["reason"] == dispatch.GAP and "kind (b) outside RR78's scope" in str(got["detail"]), got
