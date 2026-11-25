"""Round 32 Phase 2 stage 2b loader tests (`scripts/round32_p2_load.py`; A7 v3 FROZEN items 5, 14 and 19).

Synthetic files only: a Phase 1 result built here (its digest recomputed), a roster file naming that digest, synthetic
sample rows, the frozen allocator's allocation, prepared rows, a D log, a binding, an exit marker and gzipped unit files
in the dispatcher's UNIT FILE format (`round32_p2_dispatch._unit_doc`). No Phase 1 capture, run folder or sample list is
opened. The one real-data check compares `round32_rules.conversion_table(world_outcomes())` with the frozen Phase 1
result's conversion digest (the build brief allows both) and is skipped when the Round 29 archive is absent.
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_load as L  # noqa: E402
import round32_phase1 as p1  # noqa: E402

D = 32
IMPL = {"round32_p2_dispatch.py": "a" * 64, "round32_p2_arms.py": "b" * 64}
FLAGS = {"refused_recorded": False, "refused_rr78": False, "refused_first_action": False, "face_down": False,
         "bones_save": False}
RUNTIME = {"engine": {"wheel": "jackdaw-synthetic"}, "python": "x", "executable": "/synthetic/python"}
LAUNCH = "c" * 24


def with_provenance(receipt: dict, timing_units: list, ledger_path: str) -> dict:
    """Stage 2a r3 D4 (call 6), setup only: `receipt` with the production receipt fields (`RECEIPT_BINDING_KEYS`):
    the timed full-cap manifest's digest, the runtime, and the completed launch charge on the D log's ledger path."""
    return dict(receipt, units_sha256=rc.sha(timing_units), runtime=copy.deepcopy(RUNTIME),
                charge={"ledger": ledger_path, "launch": LAUNCH})


def retimed(dlog: dict) -> None:
    """Stage 2a r3 D4, setup only: after a setup changes the D log's timed manifest digest, the receipt timed that
    manifest; its `units_sha256` and the D log's `receipt_sha256` follow, and so does the timing charge row's
    `manifest_sha256` (stage 2b r2 fix, setup only: the ledger row binds the manifest it timed, Sol r2 L8)."""
    dlog["receipt"]["units_sha256"] = dlog["timing_units_sha256"]
    dlog["receipt_sha256"] = rc.sha(dlog["receipt"])
    if isinstance(dlog.get("charge"), dict) and isinstance(dlog["charge"].get("row"), dict):
        dlog["charge"]["row"]["manifest_sha256"] = dlog["timing_units_sha256"]


def charge_of(receipt: dict, index: int = 0) -> dict:
    """Stage 2a r3 D4, setup only: the D log's embedded charge row ({"index", "row"}) of `receipt`'s timing launch,
    the row `round32_p2_dispatch._launch` writes for it, with the timed manifest's digest and the timing settings
    (stage 2b r2 fix ruling 1, Sol r2 L8: `round32_p2_dispatch.binding_failure`)."""
    return {"index": index, "row": {"mode": "timing", "host": receipt["host"], "wall_seconds": receipt["wall_seconds"],
                                    "status": "complete", "launch": receipt["charge"]["launch"],
                                    "out": "/synthetic/TIMING", "todo_sha256": rc.sha(receipt["units"]),
                                    "active_sha256": rc.sha(receipt["active_seconds"]),
                                    "manifest_sha256": receipt.get("units_sha256"),
                                    "settings": dispatch.charge_settings(receipt)}}


def charged(dlog: dict, seconds: float) -> None:
    """Stage 2a r3 fix ruling 3, setup only: the D log's recorded ledger snapshot charges `seconds` (at least its
    receipt's timing charge row), and the hard cap is that charge plus the recorded remaining cap, so the remaining cap
    stays the hard cap less the recorded charges."""
    dlog["ledger"]["charged_seconds"] = float(seconds)
    dlog["cap_seconds"] = float(seconds) + float(dlog["remaining_cap_seconds"])


def stamp_ledger(dlog: dict) -> bytes:
    """Stage 2b r2 fix ruling 1 (Sol r2 L9), setup only: the archived ledger prefix the D log's snapshot records, as
    JSON lines: the embedded charge row at its index (zero-second rows before it), then one run row for any recorded
    charge beyond it. The snapshot's rows, bytes and sha256 are restamped from those bytes; its path and charged
    seconds are kept. A D log a test has made malformed is left as it is (the prefix then proves nothing)."""
    led, ch = dlog.get("ledger"), dlog.get("charge")
    try:
        rows = []
        if isinstance(ch, dict) and isinstance(ch.get("row"), dict) and isinstance(ch.get("index"), int):
            rows = [{"mode": "run", "wall_seconds": 0.0, "status": "complete"}] * ch["index"] + [ch["row"]]
        rest = float(led["charged_seconds"]) - sum(float(r["wall_seconds"]) for r in rows)
        if rest > 0:
            rows.append({"mode": "run", "wall_seconds": rest, "status": "complete"})
        data = "".join(json.dumps(r) + "\n" for r in rows).encode()
        led.update(rows=len(rows), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    except (KeyError, TypeError, ValueError, AttributeError):
        data = b""
    return data


def _conv() -> dict:
    t = {}
    for i in range(24):
        name = f"A{i // 3 + 1}_{alloc.CELLS[i % 3]}"
        t[name] = {"clears": 100, "wins_after": 10, "conversion": 1.0 if name == "A8_Boss" else 0.05}
    return t


def _games(rule: str, base: int, n: int, anchor: int, won=()) -> list[dict]:
    return [{"copy": 1 + i % 3, "deal": base + i, "blocked": False, "exists": True, "first": [10 + i, 0, "a"],
             "possible_first": [[10 + i, 0, "a"]], "anchors": [anchor]} for i in range(n)]


class Case:
    """K1 and K11 late rows, anchors at A7-Small (18): losses end at A7-Big or A8-Small, some games win."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.sample, table = [], []
        for rule, base in (("K1", 500000), ("K11", 600000)):
            games = _games(rule, base, 24, 18)
            for i, g in enumerate(games):
                won = i % 6 == 0
                self.sample.append({"copy": str(g["copy"]), "deal": str(g["deal"]), "won": "1" if won else "0",
                                    "end_cell": "" if won else ("A7_Big" if i % 2 else "A8_Small"),
                                    "design_weight": str(1 + i % 2)})
            winners = [[g["copy"], g["deal"]] for i, g in enumerate(games) if i % 6 == 0]
            table.append({"rule": rule, "coverage_ledger": [], "windows": [
                {"window": "late", "roster": True, "status": "phase1_pass", "reason": "", "games": games,
                 "emax_all": {"lower": 1.0, "upper": 1.0}, "emax_horizon": {"lower": 1.0, "upper": 1.0},
                 "recurrence": {"certain": 0, "possible_upper_bound": 0},
                 "winners": {"certain": winners, "possible": []}},
                {"window": "mid", "roster": False, "status": "unresolved", "reason": "winner risk (outside the horizon)",
                 "games": [], "emax_all": {"lower": 2.0, "upper": 2.0}, "emax_horizon": {"lower": 0.5, "upper": 0.5},
                 "recurrence": {"certain": 0, "possible_upper_bound": 0}, "winners": {"certain": [], "possible": []}}]})
        self.conv = _conv()
        body = {"schema": p1.SCHEMA, "table": table, "inputs": {"conversion_sha256": p1.sha(self.conv)}}
        self.result = {**body, "digest": p1.sha(body)}
        self.roster = tmp / "roster.md"
        self.roster.write_text(f"Frozen against the result digest `{self.result['digest']}`.\n")
        self.frames = alloc.frames(self.result, self.sample)
        self.a = alloc.allocate(self.frames, 600, 600)
        self.rows = self._rows()
        self.refused = self.rows[3]["unit"]
        self.dlog = self._dlog()
        self.out = tmp / "out"
        self.prefix = tmp / "ledger_prefix.jsonl"
        self.write()

    def _rows(self) -> list[dict]:
        rows = []
        for i, w in enumerate(dispatch.work_units(self.a)):
            name = f"{w['rule']}-{w['hash'][:16]}"
            cells = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
            row = {"unit": name, "rule": w["rule"], "hash": w["hash"], "copy": w["copy"], "deal": w["deal"],
                   "firing": None, "units": w["units"], "first": [1, 0, "a"], "ok": True, "reason": None,
                   "detail": None,
                   "public": {"areas/shop_vouchers": [{"sort_id": 7, "center": "v_seed_money"},
                                                      {"sort_id": 8, "center": "v_grabber"}]},
                   "descriptor": {"token": f"u-{i:024x}", "rule": w["rule"], "cells": cells,
                                  "candidate": {"type": "RedeemVoucher", "entity_sid": 7 + i % 2, "target_sids": []}}}
            if i == 3:
                row.update(ok=False, reason="reconstruction gap", detail="join", public=None, descriptor=None)
            rows.append(row)
        return rows

    def _dlog(self) -> dict:
        ordered = dispatch._ordered(copy.deepcopy(self.rows))
        adoc = {"log": self.a.log, "weights": self.a.weights}
        # Setup only (stage 2b r1 fix ruling 0): a complete timing receipt (wall 300 s over the first 20 passing units)
        # whose `choose_D` result is this D log (D 32 at the full caps, forecast 300 x 48 / 20 = 720 s, remaining cap
        # 900 s of 1200 s), and a ledger record charging the timing launch's 300 s (stage 2a r3 fix ruling 3) at a path
        # that does not exist. `write` stamps the snapshot from its archived prefix (stage 2b r2 fix ruling 1).
        names = [u["unit"] for u in ordered if u["ok"]][:dispatch.TIMING_UNITS]
        wall = 300.0
        per = 2 * wall / len(names)
        receipt = {"complete": True, "D": dispatch.TIMING_D, "banks": list(dispatch.BANKS), "workers": 2, "host": "box",
                   "units": names, "active_seconds": dict.fromkeys(names, per), "sum_active_seconds": per * len(names),
                   "wall_seconds": wall, "implementation": copy.deepcopy(IMPL)}
        ledger = {"path": str((self.tmp / "no-such-host-ledger.jsonl").resolve()), "rows": None, "bytes": None,
                  "sha256": None, "charged_seconds": 300.0}
        receipt = with_provenance(receipt, ordered, ledger["path"])          # stage 2a r3 D4: production fields
        return {"D": D, "loss_cap": 600, "clear_cap": 600, "work_units": len(ordered),
                "forecast_seconds": wall * len(ordered) / len(names), "shortfall": False, "workers": 2, "host": "box",
                "remaining_cap_seconds": 900.0, "cap_seconds": 1200.0,
                "receipt": receipt, "receipt_sha256": rc.sha(receipt), "allocation": adoc,
                "allocation_sha256": rc.sha(adoc), "timing_units_sha256": rc.sha(ordered),
                "units_sha256": rc.sha(ordered), "order": [u["unit"] for u in ordered],
                "zero_strata": [s for s in self.a.log["strata"] if s["n"] == 0], "ledger": ledger,
                "implementation": IMPL, "charge": charge_of(receipt), "full_work_units": len(ordered),
                "shrink_search": []}                  # stage 2b r2 fix ruling 1 (L7): choose_D's search at the full caps

    def _pair(self, row: dict, b: str, i: int) -> dict:
        res = {c: {"outcome": "cleared" if (i + len(c)) % 3 else "not_cleared", "reason": None, "save": False}
               for c in row["descriptor"]["cells"]}
        arm = {"start_hash": "s", "trace": [], "results": res, "exit_cash": 4, "flags": dict(FLAGS),
               "hand_decisions": 1, "adapter_rr78": False}
        return {"token": row["descriptor"]["token"], "status": "ok", "reason": None, "cash_diff": 1,
                "control": copy.deepcopy(arm), "treatment": copy.deepcopy(arm)}

    def write(self) -> None:
        out = self.out
        (out / "units").mkdir(parents=True, exist_ok=True)
        ordered = dispatch._ordered(copy.deepcopy(self.rows))
        (self.tmp / "units.json").write_text(json.dumps(self.rows[::-1]))
        self.prefix.write_bytes(stamp_ledger(self.dlog))             # stage 2b r2 fix ruling 1 (L9): genuine snapshot
        (self.tmp / "dlog.json").write_text(json.dumps(self.dlog))
        # Stage 2b r2 fix ruling 1 (L8): the run binding's runtime is the receipt's.
        binding = {"implementation": IMPL, "runtime": copy.deepcopy((self.dlog.get("receipt") or {}).get("runtime")),
                   "units": rc.sha(ordered), "banks": ["A", "B"], "d_log": self.dlog,
                   "cap_seconds": self.dlog["cap_seconds"]}
        (out / "binding.json").write_text(json.dumps(binding))
        finished = []
        for row in ordered:
            if not row["ok"]:
                continue
            worker = {"token": row["descriptor"]["token"],
                      "pairs": {b: [self._pair(row, b, i) for i in range(D)] for b in ("A", "B")}}
            doc = dispatch._unit_doc(row, worker, D)
            data = gzip.compress(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode(), mtime=0)
            dispatch.unit_path(out, row["unit"]).write_bytes(data)
            finished.append(row["unit"])
        ex = {"mode": "run", "status": "complete", "finished": sorted(finished), "missing": [],
              "refused": {r["unit"]: r["reason"] for r in ordered if not r["ok"]}, "error": None}
        (out / "exit.json").write_text(json.dumps(ex))
        (out / "workers.jsonl").write_text("".join(json.dumps({"unit": u, "pid": 1, "host": "box", "mode": "run",
                                                               "active_seconds": 64.0, "status": "ok"}) + "\n"
                                                   for u in finished))

    def load(self, **kw):
        kw.setdefault("ledger_prefix", self.prefix)                  # stage 2b r2 fix ruling 1 (L9)
        return L.load(self.result, self.sample, self.out, self.tmp / "units.json", self.tmp / "dlog.json",
                      roster_md=self.roster, conversion=self.conv, roster_check=False, **kw)

    def edit_json(self, path: Path, fn) -> None:
        doc = json.loads(path.read_text())
        fn(doc)
        path.write_text(json.dumps(doc))

    def edit_unit(self, fn) -> None:
        name = sorted(json.loads((self.out / "exit.json").read_text())["finished"])[0]
        p = dispatch.unit_path(self.out, name)
        doc = json.loads(gzip.decompress(p.read_bytes()))
        fn(doc)
        p.write_bytes(gzip.compress(json.dumps(doc).encode(), mtime=0))


@pytest.fixture
def case(tmp_path) -> Case:
    return Case(tmp_path)


# ------------------------------------------------------------------------------------------------ the valid case
def test_valid_files_load_and_score(case):
    got = case.load()
    assert got["shortfall"] is False
    out = got["out"]
    assert out["D"] == D and len(out["results"]) == len(case.rows) - 1
    assert out["exit"]["refused"] == {case.refused: "reconstruction gap"}
    assert [r["unit"] for r in out["units"]] == case.dlog["order"]
    assert out["timing"]["worker_count"] == 2 and len(out["timing"]["workers"]) == len(out["results"])
    est = L.score(got)
    assert sorted(est["rules"]) == ["K1", "K11"]
    for r in est["rules"].values():
        assert r["status"] in ("passes", "failed", "unresolved")
    json.dumps(est)


def test_phase1_inputs_weights_and_qualifying(case):
    got = case.load()["phase1"]
    winners = {f"{c}:{d}" for t in case.result["table"] for c, d in t["windows"][0]["winners"]["certain"]}
    assert set(got["weights"]) == winners
    dw = {(int(r["copy"]), int(r["deal"])): float(r["design_weight"]) for r in case.sample}
    for rule, base in (("K1", 500000), ("K11", 600000)):
        assert got["qualifying"][rule] == pytest.approx(sum(v for (c, d), v in dw.items() if base <= d < base + 24))
    assert got["digest"] == case.result["digest"]


def test_vouchers_join_the_public_anchor_and_refused_rows_are_unknown(case):
    """A7 item 5: the `center` of the `areas/shop_vouchers` entry whose sort_id equals the candidate's entity_sid;
    "unknown" for an absent or ambiguous join, including a refused unit with no public anchor."""
    v = case.load()["vouchers"]
    k11 = [r for r in case.rows if r["rule"] == "K11"]
    assert set(v) == {r["unit"] for r in k11}
    for r in k11:
        want = "unknown" if not r["ok"] else {7: "v_seed_money", 8: "v_grabber"}[r["descriptor"]["candidate"]
                                                                                  ["entity_sid"]]
        assert v[r["unit"]] == want


def test_voucher_join_ambiguous_or_absent_is_unknown():
    rows = [{"unit": "K11-a", "rule": "K11", "ok": True, "public": {"areas/shop_vouchers": [
        {"sort_id": 5, "center": "v_seed_money"}, {"sort_id": 5, "center": "v_hone"}]},
        "descriptor": {"candidate": {"entity_sid": 5}}},
        {"unit": "K11-b", "rule": "K11", "ok": True, "public": {"areas/shop_vouchers": []},
         "descriptor": {"candidate": {"entity_sid": 5}}}]
    assert L.voucher_map(rows) == {"K11-a": "unknown", "K11-b": "unknown"}


def test_capped_marker_keeps_unfinished_units_missing(case):
    name = sorted(json.loads((case.out / "exit.json").read_text())["finished"])[0]
    dispatch.unit_path(case.out, name).unlink()

    def cap(ex):
        ex["status"] = "capped"
        ex["finished"].remove(name)
        ex["missing"] = [name]
    case.edit_json(case.out / "exit.json", cap)
    got = case.load()
    assert name not in got["out"]["results"] and got["out"]["exit"]["missing"] == [name]
    L.score(got)


def test_timing_shortfall_gives_every_roster_rule_the_shortfall_reason(case):
    """A7 item 14: "Handle a documented timing shortfall outside `estimate` as "incomplete coverage (timing
    shortfall)" for every roster rule." The D log is the documented no-fitting-allocation form (`write_dlog` after
    `choose_D` gives no D): a complete receipt whose wall time fits no D = 32 forecast, no D, caps, forecast or
    scoring units. Sol r1 L2 (stage 2b review round 1) requires that form, so a flag flipped on a scoring log is no
    longer a shortfall (`tests/test_round32_p2_stage2b_r1.py`)."""
    ordered = dispatch._ordered(copy.deepcopy(case.rows))
    names = [r["unit"] for r in ordered if r["ok"]][:dispatch.TIMING_UNITS]
    receipt = {"complete": True, "D": dispatch.TIMING_D, "banks": list(dispatch.BANKS), "workers": case.dlog["workers"],
               "host": case.dlog["host"], "units": names, "active_seconds": dict.fromkeys(names, 1.0),
               "sum_active_seconds": float(len(names)), "wall_seconds": 1e9, "implementation": IMPL}
    receipt = with_provenance(receipt, ordered, case.dlog["ledger"]["path"])    # stage 2a r3 D4: production fields
    case.dlog.update(D=None, loss_cap=None, clear_cap=None, work_units=0, forecast_seconds=None, shortfall=True,
                     receipt=receipt, receipt_sha256=rc.sha(receipt), units_sha256=None, order=[],
                     charge=charge_of(receipt))
    charged(case.dlog, receipt["wall_seconds"])                       # stage 2a r3 fix ruling 3: ledger totals
    # Stage 2b r2 fix ruling 1 (L7): choose_D's complete cap search for this receipt.
    case.dlog["shrink_search"] = dispatch.choose_D(receipt, case.dlog["remaining_cap_seconds"], case.dlog["workers"],
                                                   case.frames)["shrink_search"]
    case.write()
    got = case.load()
    assert got["shortfall"] is True
    assert got["rules"] == {r: {"status": "unresolved", "reason": "incomplete coverage (timing shortfall)"}
                            for r in ("K1", "K11")}
    assert L.score(got)["rules"] == got["rules"]


# ------------------------------------------------------------------------------------------------ rejections
def _tamper_result(c: Case):
    c.result["table"][0]["windows"][0]["emax_all"]["upper"] = 9.0


def _other_digest(c: Case):
    c.roster.write_text("Frozen against the result digest `" + "0" * 64 + "`.\n")


def _conversion(c: Case):
    c.conv["A7_Big"]["conversion"] = 0.07


def _first_finished(c: Case) -> str:
    return sorted(json.loads((c.out / "exit.json").read_text())["finished"])[0]


MUTATIONS = {
    "result digest does not recompute": _tamper_result,
    "result digest is not the roster's": _other_digest,
    "conversion table differs": _conversion,
    "D log caps differ from the allocation": lambda c: c.edit_json(c.tmp / "dlog.json",
                                                                    lambda d: d.update(loss_cap=599)),
    "D log weights altered": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: (
        d["allocation"]["weights"].update({k: 9.0 for k in list(d["allocation"]["weights"])[:1]}),
        d.update(allocation_sha256=rc.sha(d["allocation"])))),
    "D log allocation digest": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: d.update(allocation_sha256="0")),
    "D log zero strata": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: d.update(zero_strata=[{"n": 0}])),
    "D log work-unit count": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: d.update(work_units=1)),
    "D not a D choice": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: d.update(D=31)),
    "D log lacks a key": lambda c: c.edit_json(c.tmp / "dlog.json", lambda d: d.pop("zero_strata")),
    "row hash differs": lambda c: c.edit_json(c.tmp / "units.json", lambda rows: rows[0].update(hash="f" * 64)),
    "row keys differ": lambda c: c.edit_json(c.tmp / "units.json", lambda rows: rows[0]["units"].pop()),
    "row dropped": lambda c: c.edit_json(c.tmp / "units.json", lambda rows: rows.pop()),
    "descriptor cells differ": lambda c: c.edit_json(c.tmp / "units.json", lambda rows: next(
        r for r in rows if r["ok"])["descriptor"].update(cells=["A1-Small"])),
    "binding prepared-row hash": lambda c: c.edit_json(c.out / "binding.json", lambda b: b.update(units="0")),
    "binding banks": lambda c: c.edit_json(c.out / "binding.json", lambda b: b.update(banks=["A"])),
    "binding D log": lambda c: c.edit_json(c.out / "binding.json", lambda b: b["d_log"].update(workers=9)),
    "binding cap": lambda c: c.edit_json(c.out / "binding.json", lambda b: b.update(cap_seconds=1.0)),
    "binding implementation": lambda c: c.edit_json(c.out / "binding.json",
                                                    lambda b: b.update(implementation={"x.py": "0"})),
    "exit interrupted": lambda c: c.edit_json(c.out / "exit.json", lambda e: e.update(status="interrupted")),
    "exit timing mode": lambda c: c.edit_json(c.out / "exit.json", lambda e: e.update(mode="timing")),
    "exit failed": lambda c: c.edit_json(c.out / "exit.json", lambda e: e.update(status="failed")),
    "markerless": lambda c: (c.out / "exit.json").write_text("null"),
    "refused map differs": lambda c: c.edit_json(c.out / "exit.json", lambda e: e.update(refused={})),
    "complete with missing": lambda c: c.edit_json(c.out / "exit.json", lambda e: e.update(
        missing=[e["finished"].pop()])),
    "finished file absent": lambda c: dispatch.unit_path(c.out, _first_finished(c)).unlink(),
    "extra unit file": lambda c: dispatch.unit_path(c.out, "K1-0000000000000000").write_bytes(
        gzip.compress(b"{}")),
    "unit file token": lambda c: c.edit_unit(lambda d: d.update(token="u-other")),
    "unit file short bank": lambda c: c.edit_unit(lambda d: d["pairs"]["A"].pop()),
    "unit file names another cell": lambda c: c.edit_unit(lambda d: d["pairs"]["B"][5]["control"]["results"].update(
        {"A1-Small": {"outcome": "cleared", "reason": None, "save": False}})),
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_invalid_inputs_are_rejected(case, name):
    MUTATIONS[name](case)
    with pytest.raises(ValueError):
        case.load()


def test_accepted_implementation_must_match(case):
    case.load(accepted_implementation=IMPL)
    with pytest.raises(ValueError):
        case.load(accepted_implementation={"other.py": "0"})


def test_receipt_implementation_must_match_the_d_log(case):
    def edit(d):
        d["receipt"]["implementation"] = {"x.py": "0"}
    case.edit_json(case.tmp / "dlog.json", edit)
    dl = json.loads((case.tmp / "dlog.json").read_text())
    case.edit_json(case.out / "binding.json", lambda b: b.update(d_log=dl))
    with pytest.raises(ValueError):
        case.load()


# ------------------------------------------------------------------------------------------------ real frozen inputs
def test_real_conversion_table_matches_the_frozen_result_and_roster():
    """The build brief allows reading `results/phase1_*_v2.*` and calling `conversion_table(world_outcomes())`."""
    path = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "results" / "phase1_result_v2.json.gz"
    result = json.loads(gzip.decompress(path.read_bytes()))
    try:
        import round32_rules as rules
        conv = rules.conversion_table(rules.world_outcomes())
    except (OSError, FileNotFoundError) as e:
        pytest.skip(f"the Round 29 world is not available here: {e}")
    assert L.check_result(result, L.ROSTER_MD, conv) == conv
