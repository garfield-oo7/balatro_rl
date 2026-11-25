"""Round 32 Phase 2 loader: builds `round32_p2_estimate.estimate`'s inputs from the real files and checks them (A7 v3
FROZEN item 14's loader paragraphs, item 5's `vouchers`, item 19's first clarification). Build stage 2b deliverable 3.

    load(result, sample_rows, out_dir, units_path, dlog_path, *, roster_md=..., conversion=None,
         accepted_implementation=None, roster_check=True) -> {"shortfall": False, "out", "allocation", "phase1",
                                                            "vouchers"} | {"shortfall": True, "rules": {...}}
    python scripts/round32_p2_load.py --result RESULT.json.gz --sample SAMPLE.tsv --out OUT --units UNITS.json \
        --d-log DLOG.json --estimate ESTIMATE.json [--tsv TSV --md MD]

Every path is an argument; nothing defaults to a run folder. `load` raises ValueError on the first failed check:
1. The Phase 1 result's recomputed digest (`round32_phase1.verify_result`) and its equality with the roster's frozen
   digest (`phase2_roster.md`); the conversion table's sha256 against the result's `inputs.conversion_sha256`.
2. The allocation, reproduced with `round32_p2_alloc.allocate` from the frozen frames (`round32_p2_alloc.frames` of
   the result and the sample rows) at the D log's caps: its log (frame counts, quotas, strata, inclusion
   probabilities), weights, zero-allocation strata and work-unit count against the D log's embedded allocation; at the
   full caps the frozen roster table (`check_roster`) when `roster_check` is set.
3. The binding: the canonical prepared-row hash of the units file in dispatch order (`_ordered`, as `_run` hashes
   it), the banks, the D log and the launch cap, and the implementation identity the D log and its receipt record
   (equal to `accepted_implementation` when given). The estimator's own source tree is not the scoring identity, so
   `implementation()` and `verify_dlog` are not called.
4. The prepared rows against the reproduced work units, by name, rule, copy, deal, full hash and selected unit keys;
   for prepared rows also the descriptor's target cells.
5. The exit marker (a run-mode complete or capped marker; its refused map, finished and missing lists against the
   bound rows), the published unit files against the finished set, and each finished file
   (`round32_p2_dispatch.read_unit`) against its bound row, token and D (`unit_problems`).
A D log that records a timing shortfall gives every roster rule "incomplete coverage (timing shortfall)" without
calling `estimate` (item 14's last sentence).
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_phase1 as p1  # noqa: E402
import round32_rules as rules  # noqa: E402

ROSTER_MD = alloc.ROSTER_MD
BANKS = list(dispatch.BANKS)
SHORTFALL = "incomplete coverage (timing shortfall)"


def _fail(why: str):
    raise ValueError(f"round32_p2_load: {why}")


def _json(path) -> object:
    p = Path(path)
    data = p.read_bytes()
    return json.loads(gzip.decompress(data) if p.suffix == ".gz" else data)


def roster_digest(path=ROSTER_MD) -> str:
    m = re.search(r"result digest `([0-9a-f]{64})`", Path(path).read_text())
    if not m:
        _fail(f"{path} names no result digest")
    return m.group(1)


# ------------------------------------------------------------------------------------------------ checks
def check_result(result: dict, roster_md=ROSTER_MD, conversion: dict | None = None) -> dict:
    """Item 14's first check and the conversion table; returns the conversion table."""
    if not p1.verify_result(result):
        _fail("the Phase 1 result does not hash to its digest")
    if result["digest"] != roster_digest(roster_md):
        _fail(f"the Phase 1 result digest {result['digest'][:12]} is not the roster's")
    conv = conversion if conversion is not None else rules.conversion_table(rules.world_outcomes())
    want = (result.get("inputs") or {}).get("conversion_sha256")
    if p1.sha(conv) != want:
        _fail("the conversion table does not match the result's conversion_sha256")
    return conv


def check_allocation(frames: dict, dlog: dict, *, roster_check: bool = True):
    """Item 14: reproduce the allocation from the frozen frames and logged caps and verify it against the D log."""
    if roster_check and (diffs := alloc.check_roster(alloc.allocate(frames))):
        _fail("the full-cap allocation differs from the frozen roster: " + "; ".join(diffs[:4]))
    a = alloc.allocate(frames, int(dlog["loss_cap"]), int(dlog["clear_cap"]))
    adoc = dlog.get("allocation") or {}
    if rc.sha(adoc) != dlog.get("allocation_sha256"):
        _fail("the D log's embedded allocation does not hash to its allocation_sha256")
    if rc.canon(a.log) != rc.canon(adoc.get("log")):
        _fail("the reproduced allocation log (frame counts, quotas, strata, probabilities) differs from the D log's")
    if rc.canon(a.weights) != rc.canon(adoc.get("weights")):
        _fail("the reproduced inclusion weights or selected unit keys differ from the D log's")
    if rc.canon([s for s in a.log["strata"] if s["n"] == 0]) != rc.canon(dlog.get("zero_strata")):
        _fail("the zero-allocation strata differ from the D log's")
    if dlog.get("work_units") != len(dispatch.work_units(a)):
        _fail(f"the D log counts {dlog.get('work_units')} work units, the reproduced allocation "
              f"{len(dispatch.work_units(a))}")
    return a


def check_rows(units: list, a) -> list:
    """Item 14: the prepared rows against the reproduced work units (name, rule, copy, deal, full hash, keys; for
    prepared rows the descriptor's target cells). Returns the rows in dispatch order."""
    rows = dispatch._ordered(list(units))                             # noqa: SLF001
    want = dispatch.work_units(a)
    if len(rows) != len(want):
        _fail(f"{len(rows)} prepared rows for {len(want)} work units")
    for r, w in zip(rows, want):
        name = f"{w['rule']}-{w['hash'][:16]}"
        if (r.get("unit"), r.get("rule"), r.get("copy"), r.get("deal"), r.get("hash")) != \
                (name, w["rule"], w["copy"], w["deal"], w["hash"]):
            _fail(f"row {r.get('unit')!r} does not match work unit {name}")
        if r.get("units") != w["units"]:
            _fail(f"row {name}: its selected unit keys differ from the reproduced allocation's")
        if not isinstance(r.get("ok"), bool):
            _fail(f"row {name}: no boolean ok")
        if r["ok"]:
            cells = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
            if not isinstance(r.get("descriptor"), dict) or r["descriptor"].get("cells") != cells:
                _fail(f"row {name}: descriptor target cells differ from its unit keys")
        elif r.get("public") is not None or r.get("descriptor") is not None:
            _fail(f"row {name}: a refused row carries worker input")
    return rows


def check_binding(binding: dict, rows: list, dlog: dict, accepted_implementation=None) -> None:
    """Item 14: the binding's canonical prepared-row hash, banks, D log and launch cap; the implementation identity."""
    problems = [why for bad, why in (
        (binding.get("units") != rc.sha(rows), "the prepared-row hash differs from the units file"),
        (binding.get("banks") != BANKS, f"banks {binding.get('banks')}"),
        (rc.canon(binding.get("d_log")) != rc.canon(dlog), "the bound D log differs from the D log file"),
        (binding.get("cap_seconds") != dlog.get("cap_seconds"), "the launch cap differs from the D log's"),
        (dlog.get("units_sha256") != rc.sha(rows) or dlog.get("order") != [r["unit"] for r in rows],
         "the D log's units digest or order differs from the units file"),
        (binding.get("implementation") != dlog.get("implementation") or
         (dlog.get("receipt") or {}).get("implementation") != dlog.get("implementation"),
         "the launch implementation differs from the D log's or its receipt's"),
        (accepted_implementation is not None and binding.get("implementation") != accepted_implementation,
         "the launch implementation is not the accepted one")) if bad]
    if problems:
        _fail("binding refused: " + "; ".join(problems))


def check_exit(ex: dict, rows: list, files: set) -> None:
    """Item 14: a run-mode complete or capped marker whose refused map, finished and missing lists account for the
    bound rows; the published unit files match the finished set."""
    if not isinstance(ex, dict) or ex.get("mode") != "run":
        _fail("no run-mode exit marker (markerless or timing-mode output)")
    if ex.get("status") == "interrupted":
        _fail("interrupted output: resume it to an allowed stop first")
    if ex.get("status") not in ("complete", "capped"):
        _fail(f"exit status {ex.get('status')!r} is not scored")
    fin, mis = ex.get("finished") or [], ex.get("missing") or []
    if len(set(fin)) != len(fin) or len(set(mis)) != len(mis) or set(fin) & set(mis):
        _fail("finished and missing must be disjoint, duplicate-free lists")
    if set(fin) | set(mis) != {r["unit"] for r in rows if r["ok"]}:
        _fail("finished and missing do not account for exactly the rows with ok=true")
    if ex["status"] == "complete" and mis:
        _fail("a complete marker with units missing")
    if ex.get("refused") != {r["unit"]: r["reason"] for r in rows if not r["ok"]}:
        _fail("the refused map differs from the bound rows with ok=false")
    if files != set(fin):
        _fail("the published unit files do not match the finished set")


# ------------------------------------------------------------------------------------------------ inputs
def voucher_map(rows: list) -> dict:
    """Item 5: {K11 work unit: the `center` of the public `areas/shop_vouchers` entry whose sort_id equals the
    candidate's entity_sid}; "unknown" for an absent or ambiguous join, including a refused row."""
    got = {}
    for r in rows:
        if r["rule"] != "K11":
            continue
        key = "unknown"
        pub, desc = r.get("public"), r.get("descriptor")
        sid = ((desc or {}).get("candidate") or {}).get("entity_sid") if isinstance(desc, dict) else None
        if r["ok"] and isinstance(pub, dict) and isinstance(sid, int):
            hits = [c for c in pub.get("areas/shop_vouchers") or [] if isinstance(c, dict) and c.get("sort_id") == sid]
            if len(hits) == 1 and isinstance(hits[0].get("center"), str):
                key = hits[0]["center"]
        got[r["unit"]] = key
    return got


def phase1_inputs(result: dict, frames: dict, sample_rows: list, conv: dict) -> dict:
    """`estimate`'s `phase1`: the frames, conversion, table, the census weight of every winner in a roster rule's
    winner ledger, and each roster rule's summed design weight of certainly qualifying games (pilot cost)."""
    dw = {(int(r["copy"]), int(r["deal"])): float(r["design_weight"]) for r in sample_rows}
    weights, qual = {}, {}
    for t in result["table"]:
        for w in t["windows"]:
            if w.get("roster") is not True:
                continue
            for c, d in list(w["winners"]["certain"]) + list(w["winners"]["possible"]):
                if (int(c), int(d)) not in dw:
                    _fail(f"{t['rule']}: winner {c}:{d} has no sample row")
                weights[f"{int(c)}:{int(d)}"] = dw[(int(c), int(d))]
            seen = {(int(g["copy"]), int(g["deal"])) for g in w.get("games") or []
                    if g.get("exists") is True and g.get("anchors") and g.get("first") is not None
                    and not g.get("blocked")}
            qual[t["rule"]] = sum(dw[k] for k in sorted(seen) if k in dw)
    return {"digest": result["digest"], "frames": frames, "conversion": conv, "table": result["table"],
            "weights": weights, "qualifying": qual}


def _workers(out: Path) -> list:
    p = out / "workers.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def load(result: dict, sample_rows: list, out_dir, units_path, dlog_path, *, roster_md=ROSTER_MD,
         conversion: dict | None = None, accepted_implementation=None, roster_check: bool = True) -> dict:
    out = Path(out_dir)
    conv = check_result(result, roster_md, conversion)
    frames = alloc.frames(result, sample_rows)
    dlog = _json(dlog_path)
    if not isinstance(dlog, dict) or (missing := [k for k in dispatch.DLOG_KEYS if k not in dlog]):
        _fail(f"the D log lacks {missing if isinstance(dlog, dict) else dispatch.DLOG_KEYS}")
    roster = sorted(frames, key=alloc.rule_order)
    if dlog["shortfall"] is not False:
        return {"shortfall": True, "rules": {r: {"status": "unresolved", "reason": SHORTFALL} for r in roster}}
    if dlog["D"] not in dispatch.D_CHOICES:
        _fail(f"D {dlog['D']} is not one of {dispatch.D_CHOICES}")
    D = int(dlog["D"])
    a = check_allocation(frames, dlog, roster_check=roster_check)
    rows = check_rows(_json(units_path), a)
    check_binding(_json(out / "binding.json"), rows, dlog, accepted_implementation)
    ex = _json(out / "exit.json")
    files = {p.name[:-len(".json.gz")] for p in (out / "units").glob("*.json.gz") if not p.name.startswith(".")} \
        if (out / "units").is_dir() else set()
    check_exit(ex, rows, files)
    by = {r["unit"]: r for r in rows}
    results = {}
    for name in sorted(ex["finished"]):
        doc = dispatch.read_unit(dispatch.unit_path(out, name))
        if why := dispatch.unit_problems(doc, by[name], D):
            _fail(f"unit file {name}: {'; '.join(why[:3])}")
        results[name] = doc
    timing = {"workers": _workers(out), "host": dlog["host"], "worker_count": dlog["workers"]}
    return {"shortfall": False,
            "out": {"D": D, "units": rows, "results": results, "exit": ex, "timing": timing},
            "allocation": a, "phase1": phase1_inputs(result, frames, sample_rows, conv),
            "vouchers": voucher_map(rows)}


def score(loaded: dict) -> dict:
    import round32_p2_estimate as est
    if loaded["shortfall"]:
        return {"shortfall": True, "rules": loaded["rules"]}
    return est.estimate(loaded["out"], loaded["allocation"], loaded["phase1"], loaded["vouchers"])


def main(argv=None) -> int:
    import csv
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("--result", "--sample", "--out", "--units", "--d-log", "--estimate"):
        ap.add_argument(k, required=True)
    ap.add_argument("--tsv")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    with open(a.sample, newline="") as f:
        sample = list(csv.DictReader(f, delimiter="\t"))
    est = score(load(_json(a.result), sample, a.out, a.units, a.d_log))
    Path(a.estimate).write_text(json.dumps(est, sort_keys=True, indent=1) + "\n")
    if not est.get("shortfall") and (a.tsv or a.md):
        import round32_p2_table as tb
        tb.table(est, tsv=a.tsv, md=a.md)
    print(json.dumps({"estimate": a.estimate, "shortfall": bool(est.get("shortfall"))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
