"""Round 32 Phase 2 loader: builds `round32_p2_estimate.estimate`'s inputs from the real files and checks them (A7 v3
FROZEN item 14's loader paragraphs, item 5's `vouchers`, item 19's first clarification; Sol 2b r1 L1-L6 and the r1 fix
rulings; Sol 2b r2 L7-L12 and the r2 fix rulings). Build stage 2b deliverable 3.

    load(result, sample, out_dir, units_path, dlog_path, *, roster_md=..., conversion=None,
         accepted_implementation=None, roster_check=True, prepared_path=None, ledger_prefix=None)
        -> {"shortfall": False, "out", "allocation", "phase1", "vouchers"} | {"shortfall": True, "rules": {...}}
    python scripts/round32_p2_load.py --result RESULT.json.gz --sample SAMPLE.tsv --out OUT --units UNITS.json \
        --d-log DLOG.json --estimate ESTIMATE.json [--prepared PREPARED.json] [--ledger-prefix PREFIX.jsonl] \
        [--tsv TSV --md MD]

Every path is an argument; nothing defaults to a run folder. `load` raises ValueError on the first failed check:
1. The Phase 1 result's recomputed digest (`round32_phase1.verify_result`) and its equality with the roster's frozen
   digest (`phase2_roster.md`); the conversion table's sha256 against the result's `inputs.conversion_sha256`.
2. The sample (L6, ruling 1): a path or bytes is hashed against the result's `inputs.lists.sample` and then parsed;
   only that parse supplies the frames, winner weights and qualifying weights. A list of rows is the explicit
   synthetic input for tests: it loads unpinned, and under a pin it must hash, written as tab-separated text (header
   from the first row's keys, "\n" line ends), to the pin.
3. The D log: every key the frozen writer writes (`DLOG_KEYS`, "charge", "full_work_units", "shrink_search"; a
   missing key is refused, r2 ruling 6), a real launch identity (a non-empty map of file names to SHA-256 digests in
   the `hexdigest()` form, 64 lowercase hex digits; L3, Sol r2 L12, r2 ruling 5), equal to `accepted_implementation`
   when given, and a boolean shortfall flag (L2). `full_work_units` is the reproduced full-cap work-unit count.
   Every D log with a receipt (Sol r2 L8, L9): the embedded charge row binds the receipt's timed manifest and settings
   (`round32_p2_dispatch.binding_failure`), the receipt's charge ledger equals the snapshot's recorded `path` (compared
   as text, never opened or resolved), and the receipt records a runtime. The archived ledger prefix
   (`ledger_prefix`: bytes, or a path to a file holding them) is required: its length and SHA-256 are the snapshot's
   `bytes` and `sha256`, and its JSON lines (blank lines ignored) give the snapshot's `rows`, its `charged_seconds`
   (the sum of `wall_seconds`) and, at `charge.index`, the embedded charge row, which is the only row carrying the
   receipt's launch id (`round32_p2_dispatch.charge_failure`, as `verify_dlog`). Without a receipt the prefix is
   optional and checked the same way when given (r2 ruling 2).
4. A documented timing shortfall (L2, ruling 2) gives every roster rule "incomplete coverage (timing shortfall)"
   without reading OUT or calling `estimate` (item 14's last sentence). It needs the no-scoring D log form (no D,
   caps, forecast, units digest or order), the frozen full-cap allocation, the bound prepared manifest
   (`prepared_path` or `--prepared` when given, else the units file, since a shortfall writes no scoring units file;
   bound by `timing_units_sha256`) and its disposition: with no receipt, no `ok` row in the manifest ("no prepared
   unit"); with a receipt, `round32_p2_dlog.verify_receipt`, the receipt's units the first 20 passing manifest units,
   and `choose_D` rerun on the receipt, the remaining cap and the frozen frames finding no fit ("no fitting
   allocation") with exactly the D log's no-fit result, its complete cap search included (Sol r2 L7). The
   no-receipt form also has a null charge and an empty cap search (Sol r2 L10).
5. Otherwise: D in 256, 128, 64, 32; the receipt and the D log's arithmetic through the portable
   `round32_p2_dlog.verify_receipt` (it reads no file, host, source tree or live ledger; L3, ruling 3); `choose_D`
   rerun on the receipt, the remaining cap, the worker count and the frozen frames gives the D log's D, caps,
   work-unit count, forecast, disposition and complete cap search (Sol r2 L7: the largest fitting allocation); the allocation,
   reproduced with `round32_p2_alloc.allocate` from the frozen frames at the D log's caps, against the D log's embedded
   allocation (log, weights, zero-allocation strata, work-unit count), and at the full caps the frozen roster table
   (`check_roster`) when `roster_check` is set; the receipt's units, the first 20 passing units of the full-cap
   prepared manifest in frozen order (ruling 9: the units file at the full caps, `prepared_path` on a shrink).
6. The prepared rows against the reproduced work units, by name, rule, copy, deal, full hash and, when stored, the
   selected unit keys (L5: the keys are optional; the reproduced keys are attached afterwards); for prepared rows also
   the descriptor's target cells; a refused row's reason one of A6 item 12's normalized prepared refusals (Sol r2 L10).
7. The binding: the canonical prepared-row hash of the stored rows in dispatch order (`_ordered`, as `_run` hashes
   it), the banks, the D log and the launch cap, and the implementation identity (the D log's, its receipt's and the
   binding's agree), and the binding's runtime equal to the receipt's (Sol r2 L8). The estimator's own source tree is
   not the scoring identity, so `implementation()`, `runtime()` and `verify_dlog` are not called.
8. The exit marker (L1): a run-mode complete or capped marker whose `finished` and `missing` are present,
   duplicate-free lists of names, which with its refused map account for the bound rows; the published unit files
   against the finished set; each finished file (`round32_p2_dispatch.read_unit`) through the portable
   `round32_p2_dispatch.validate_unit` against its stored row and D (L4), any pair token against its document's
   token, every draw position a JSON integer, and every cell of both arms "unsupported" in an unsupported pair (the
   frozen stop form, A6 item 7; Sol r2 L11).
Both portable validators are looked up on their modules at call time.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_capture as rc  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_dlog as dlogmod  # noqa: E402
import round32_phase1 as p1  # noqa: E402
import round32_rules as rules  # noqa: E402

ROSTER_MD = alloc.ROSTER_MD
BANKS = list(dispatch.BANKS)
SHORTFALL = "incomplete coverage (timing shortfall)"
# A6 item 12: the normalized prepared refusals (stage 1 checker reasons and plan 6.2's replay gate).
REFUSALS = (dispatch.GAP, "unsupported", "private history", dispatch.LACKS_RR78)
DLOG_KEYS = tuple(dispatch.DLOG_KEYS) + tuple(dispatch.DLOG_BINDING_KEYS) + ("shrink_search",)
CHOICE_KEYS = ("D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "shrink_search")
DIGEST = re.compile(r"[0-9a-f]{64}")


def _fail(why: str):
    raise ValueError(f"round32_p2_load: {why}")


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _json(path) -> object:
    p = Path(path)
    try:
        data = p.read_bytes()
        return json.loads(gzip.decompress(data) if p.suffix == ".gz" else data)
    except (OSError, EOFError, ValueError) as e:
        _fail(f"{p} cannot be read as JSON: {e}")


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


def check_allocation(frames: dict, dlog: dict, *, roster_check: bool = True, caps: tuple | None = None):
    """Item 14: reproduce the allocation from the frozen frames and logged caps (`caps` overrides them: the full caps
    for a shortfall) and verify it against the D log."""
    if roster_check and (diffs := alloc.check_roster(alloc.allocate(frames))):
        _fail("the full-cap allocation differs from the frozen roster: " + "; ".join(diffs[:4]))
    loss, clear = caps if caps is not None else (dlog["loss_cap"], dlog["clear_cap"])
    if not all(isinstance(c, int) and not isinstance(c, bool) for c in (loss, clear)):
        _fail(f"the D log's caps {loss!r}, {clear!r} are not integers")
    a = alloc.allocate(frames, loss, clear)
    adoc = dlog.get("allocation") or {}
    if rc.sha(adoc) != dlog.get("allocation_sha256"):
        _fail("the D log's embedded allocation does not hash to its allocation_sha256")
    if rc.canon(a.log) != rc.canon(adoc.get("log")):
        _fail("the reproduced allocation log (frame counts, quotas, strata, probabilities) differs from the D log's")
    if rc.canon(a.weights) != rc.canon(adoc.get("weights")):
        _fail("the reproduced inclusion weights or selected unit keys differ from the D log's")
    if rc.canon([s for s in a.log["strata"] if s["n"] == 0]) != rc.canon(dlog.get("zero_strata")):
        _fail("the zero-allocation strata differ from the D log's")
    return a


def check_rows(units: list, a) -> list:
    """Item 14: the stored prepared rows against the reproduced work units (name, rule, copy, deal, full hash; the
    selected keys when the row stores them, A7 item 19 and L5; for prepared rows the descriptor's target cells).
    Returns the stored rows in dispatch order, unchanged."""
    if not isinstance(units, list) or not all(isinstance(r, dict) for r in units):
        _fail("the units file is not a list of rows")
    try:
        rows = dispatch._ordered(list(units))                         # noqa: SLF001
    except (KeyError, TypeError, ValueError) as e:
        _fail(f"the units file rows cannot be put in dispatch order: {e}")
    want = dispatch.work_units(a)
    if len(rows) != len(want):
        _fail(f"{len(rows)} prepared rows for {len(want)} work units")
    for r, w in zip(rows, want):
        name = f"{w['rule']}-{w['hash'][:16]}"
        if (r.get("unit"), r.get("rule"), r.get("copy"), r.get("deal"), r.get("hash")) != \
                (name, w["rule"], w["copy"], w["deal"], w["hash"]):
            _fail(f"row {r.get('unit')!r} does not match work unit {name}")
        if "units" in r and r["units"] != w["units"]:
            _fail(f"row {name}: its selected unit keys differ from the reproduced allocation's")
        if not isinstance(r.get("ok"), bool):
            _fail(f"row {name}: no boolean ok")
        if r["ok"]:
            cells = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
            if not isinstance(r.get("descriptor"), dict) or r["descriptor"].get("cells") != cells:
                _fail(f"row {name}: descriptor target cells differ from its unit keys")
        elif r.get("public") is not None or r.get("descriptor") is not None:
            _fail(f"row {name}: a refused row carries worker input")
        elif r.get("reason") not in REFUSALS:
            _fail(f"row {name}: refusal reason {r.get('reason')!r} is not one of A6 item 12's {list(REFUSALS)}")
    return rows


def attach_keys(rows: list, a) -> list:
    """L5: copies of the checked rows carrying the reproduced selected keys (the estimator's input)."""
    return [{**r, "units": list(w["units"])} for r, w in zip(rows, dispatch.work_units(a))]


def check_identity(impl, accepted=None) -> None:
    """L3 and Sol r2 L12: a real launch identity is a non-empty map of source file names to SHA-256 digests in the
    form `round32_p2_dispatch.implementation()` writes (64 lowercase hex digits); equal to `accepted` if given."""
    if not isinstance(impl, dict) or not impl or not all(isinstance(k, str) and k and isinstance(v, str) and
                                                         DIGEST.fullmatch(v) for k, v in impl.items()):
        _fail(f"no real launch implementation identity: {impl!r}")
    if accepted is not None and impl != accepted:
        _fail("the launch implementation is not the accepted one")


def check_binding(binding: dict, rows: list, dlog: dict, accepted_implementation=None) -> None:
    """Item 14: the binding's canonical prepared-row hash, banks, D log and launch cap; the implementation identity."""
    if not isinstance(binding, dict):
        _fail("the binding is not an object")
    problems = [why for bad, why in (
        (binding.get("units") != rc.sha(rows), "the prepared-row hash differs from the units file"),
        (binding.get("banks") != BANKS, f"banks {binding.get('banks')}"),
        (rc.canon(binding.get("d_log")) != rc.canon(dlog), "the bound D log differs from the D log file"),
        (binding.get("cap_seconds") != dlog.get("cap_seconds"), "the launch cap differs from the D log's"),
        (dlog.get("units_sha256") != rc.sha(rows) or dlog.get("order") != [r["unit"] for r in rows] or
         dlog.get("work_units") != len(rows), "the D log's units digest, order or count differs from the units file"),
        (binding.get("implementation") != dlog.get("implementation") or
         (dlog.get("receipt") or {}).get("implementation") != dlog.get("implementation"),
         "the launch implementation differs from the D log's or its receipt's"),
        (accepted_implementation is not None and binding.get("implementation") != accepted_implementation,
         "the launch implementation is not the accepted one"),
        ("runtime" not in binding or binding["runtime"] is None or
         binding["runtime"] != (dlog.get("receipt") or {}).get("runtime"),
         "the run binding's runtime is missing or differs from the timing receipt's (Sol r2 L8)")) if bad]
    if problems:
        _fail("binding refused: " + "; ".join(problems))


def _names(ex: dict, key: str) -> list:
    """L1: a present, duplicate-free list of unit names; ValueError otherwise."""
    v = ex.get(key)
    if not isinstance(v, list) or not all(isinstance(n, str) for n in v) or len(set(v)) != len(v):
        _fail(f"the exit marker's {key} is not a duplicate-free list of unit names: {v!r}")
    return v


def check_exit(ex: dict, rows: list, files: set) -> None:
    """Item 14 and L1: a run-mode complete or capped marker whose refused map and present, duplicate-free finished and
    missing lists account for the bound rows; the published unit files match the finished set."""
    if not isinstance(ex, dict) or ex.get("mode") != "run":
        _fail("no run-mode exit marker (markerless or timing-mode output)")
    if ex.get("status") == "interrupted":
        _fail("interrupted output: resume it to an allowed stop first")
    if ex.get("status") not in ("complete", "capped"):
        _fail(f"exit status {ex.get('status')!r} is not scored")
    fin, mis = _names(ex, "finished"), _names(ex, "missing")
    if set(fin) & set(mis):
        _fail("finished and missing must be disjoint")
    if set(fin) | set(mis) != {r["unit"] for r in rows if r["ok"]}:
        _fail("finished and missing do not account for exactly the rows with ok=true")
    if ex["status"] == "complete" and mis:
        _fail("a complete marker with units missing")
    if not isinstance(ex.get("refused"), dict) or ex["refused"] != {r["unit"]: r["reason"] for r in rows if not r["ok"]}:
        _fail("the refused map differs from the bound rows with ok=false")
    if files != set(fin):
        _fail("the published unit files do not match the finished set")


def check_receipt_units(receipt: dict, manifest: list) -> None:
    """Ruling 9 (A6 item 18): the receipt timed the first 20 passing units of the full-cap manifest in frozen order."""
    ok = [r["unit"] for r in dispatch._ordered(list(manifest)) if r["ok"]]          # noqa: SLF001
    if not isinstance(receipt, dict) or receipt.get("units") != ok[:dispatch.TIMING_UNITS]:
        _fail("the receipt's units are not the first 20 passing units of the full-cap prepared manifest")


def _ledger_bytes(prefix) -> bytes:
    if isinstance(prefix, (bytes, bytearray)):
        return bytes(prefix)
    if isinstance(prefix, (str, Path)):
        try:
            return Path(prefix).read_bytes()
        except OSError as e:
            _fail(f"the archived ledger prefix {prefix} cannot be read: {e}")
    _fail(f"the archived ledger prefix is neither bytes nor a path: {type(prefix).__name__}")


def check_ledger_prefix(dlog: dict, prefix) -> None:
    """Sol r2 L9 and call 36: the archived prefix of the host ledger proves the D log's ledger snapshot. Its length
    and SHA-256 are the snapshot's; its JSON lines give the recorded row count, the charged seconds and, when the D log
    embeds a charge, the charge row at its index. The snapshot's `path` stays metadata."""
    led = dlog.get("ledger")
    if not isinstance(led, dict):
        _fail("the D log records no ledger snapshot")
    data = _ledger_bytes(prefix)
    n = led.get("bytes")
    if not _int(n) or len(data) != n:
        _fail(f"the archived ledger prefix holds {len(data)} bytes, the snapshot records {n!r}")
    if hashlib.sha256(data).hexdigest() != led.get("sha256"):
        _fail("the archived ledger prefix does not hash to the snapshot's sha256")
    try:
        rows = [json.loads(x) for x in data.decode().splitlines() if x.strip()]
        total = sum(float(r["wall_seconds"]) for r in rows)
    except (UnicodeDecodeError, ValueError, KeyError, TypeError) as e:
        _fail(f"the archived ledger prefix is not a ledger of charged JSON rows: {e}")
    if not _int(led.get("rows")) or len(rows) != led["rows"]:
        _fail(f"the archived ledger prefix holds {len(rows)} rows, the snapshot records {led.get('rows')!r}")
    if not _num(led.get("charged_seconds")) or total != led["charged_seconds"]:
        _fail(f"the archived ledger prefix charges {total} s, the snapshot records {led.get('charged_seconds')!r}")
    ch = dlog.get("charge")
    if ch is None:
        return
    if not isinstance(ch, dict) or not _int(ch.get("index")) or not 0 <= ch["index"] < len(rows) or \
            rows[ch["index"]] != ch.get("row") or rc.canon(rows[ch["index"]]) != rc.canon(ch.get("row")):
        # Sol r3 L9: canonical JSON too, so a type change Python equality hides (true or 1.0 for 1) is refused. Python
        # equality stays because `rc.canon` writes Infinity and {"$f": "inf"} alike.
        _fail("the D log's charge row is not the archived ledger prefix's row at its index")
    # A9 fix brief item 6 (r2 fix report, decision 2): replay the frozen `verify_dlog`'s `charge_failure` over the
    # prefix rows, so exactly one row carries the receipt's launch id, and it is the row at the charge's index.
    why, at = dispatch.charge_failure(dlog.get("receipt"), rows)
    if why is not None or at != ch["index"]:
        _fail(f"the archived ledger prefix does not hold the receipt's timing charge once, at its index: "
              f"{why or f'row {at}'}")


def check_provenance(dlog: dict, prefix) -> None:
    """Sol r2 L8 and L9 for a D log that embeds a receipt (module docstring, step 3)."""
    receipt, ch, led = dlog["receipt"], dlog.get("charge"), dlog.get("ledger")
    row = ch.get("row") if isinstance(ch, dict) else None
    if why := dispatch.binding_failure(receipt, row):
        _fail(f"embedded timing charge refused: {why}")
    path = receipt["charge"].get("ledger") if isinstance(receipt.get("charge"), dict) else None
    if not isinstance(path, str) or not path or not isinstance(led, dict) or path != led.get("path"):
        _fail("the receipt's charge ledger is not the ledger the D log's snapshot recorded")
    if not isinstance(receipt.get("runtime"), dict) or not receipt["runtime"]:
        _fail("the timing receipt records no runtime")
    if prefix is None:
        _fail("a D log with a timing receipt needs its archived ledger prefix (ledger_prefix)")
    check_ledger_prefix(dlog, prefix)


def check_choice(dlog: dict, frames: dict) -> None:
    """Sol r2 L7: `choose_D` rerun on the verified receipt, the remaining cap, the worker count and the frozen frames
    gives the D log's D, caps, work-unit count, forecast, disposition and complete cap search."""
    try:
        want = dispatch.choose_D(dlog["receipt"], dlog["remaining_cap_seconds"], dlog["workers"], frames)
    except (TypeError, ValueError, ArithmeticError) as e:
        _fail(f"choose_D cannot be rerun on the D log's receipt and remaining cap: {e}")
    if diff := [k for k in CHOICE_KEYS if rc.canon(want[k]) != rc.canon(dlog.get(k))]:
        _fail(f"the D log's {diff} are not what choose_D gives for its receipt and remaining cap: not the largest "
              "fitting allocation")


def check_full_count(dlog: dict, full) -> None:
    """Sol r2 L7: `full_work_units` is the reproduced full-cap work-unit count."""
    n = len(dispatch.work_units(full))
    if not _int(dlog.get("full_work_units")) or dlog["full_work_units"] != n:
        _fail(f"full_work_units {dlog.get('full_work_units')!r} is not the reproduced full-cap count {n}")


def check_shortfall(dlog: dict, frames: dict, stored, *, roster_check: bool, prefix=None) -> None:
    """L2 and ruling 2: the documented no-scoring D log form, the frozen full-cap allocation, the bound prepared
    manifest and the disposition that establishes the shortfall (module docstring, step 4)."""
    form = {k: dlog.get(k) for k in ("D", "loss_cap", "clear_cap", "forecast_seconds", "units_sha256", "order")}
    if form != {"D": None, "loss_cap": None, "clear_cap": None, "forecast_seconds": None, "units_sha256": None,
                "order": []}:
        _fail(f"a shortfall D log must carry no D, caps, forecast, units digest or order: {form}")
    full = check_allocation(frames, dlog, roster_check=roster_check, caps=(alloc.CAP, alloc.CAP))
    manifest = check_rows(stored, full)
    check_full_count(dlog, full)
    if rc.sha(manifest) != dlog.get("timing_units_sha256"):
        _fail("the prepared manifest is not the one the D log bound (timing_units_sha256)")
    try:
        rem, cap, charged = (float(dlog["remaining_cap_seconds"]), float(dlog["cap_seconds"]),
                             float(dlog["ledger"]["charged_seconds"]))
    except (KeyError, TypeError, ValueError):
        _fail("the shortfall D log's cap or ledger charge is malformed")
    if rem != cap - charged:
        _fail("the remaining cap is not the hard cap less the recorded ledger charges")
    receipt = dlog["receipt"]
    if receipt is None:                                    # "no prepared unit"
        if any(r["ok"] for r in manifest):
            _fail("a shortfall without a timing receipt while prepared units pass")
        if dlog.get("work_units") != len(manifest) or dlog.get("receipt_sha256") != rc.sha(None):
            _fail("a no-prepared-unit shortfall must count the full-cap work units and bind no receipt")
        if dlog["charge"] is not None or dlog["shrink_search"] != []:          # Sol r2 L10, r2 ruling 6
            _fail("a no-prepared-unit shortfall must carry a null charge and an empty cap search")
        if prefix is not None:                                                 # r2 ruling 2
            check_ledger_prefix(dlog, prefix)
        return
    if dlog.get("work_units") != 0:                       # "no fitting allocation"
        _fail("a no-fitting-allocation shortfall must count no scoring work units")
    dlogmod.verify_receipt(receipt, dlog)
    check_provenance(dlog, prefix)
    check_receipt_units(receipt, manifest)
    if not dispatch.choose_D(receipt, rem, dlog["workers"], frames)["shortfall"]:
        _fail("the receipt fits an allocation within the remaining cap: not a timing shortfall")
    check_choice(dlog, frames)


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


def phase1_inputs(result: dict, frames: dict, rows: list, conv: dict) -> dict:
    """`estimate`'s `phase1`: the frames, conversion, table, the census weight of every winner in a roster rule's
    winner ledger, and each roster rule's summed design weight of certainly qualifying games (pilot cost)."""
    dw = {(int(r["copy"]), int(r["deal"])): float(r["design_weight"]) for r in rows}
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


def _tsv(rows: list) -> bytes:
    """The synthetic rows as tab-separated text: header from the first row's keys, "\\n" line ends."""
    if not rows:
        return b""
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()


def sample_rows(result: dict, sample) -> list[dict]:
    """L6 and ruling 1: the Phase 1 sample rows, bound to the result's `inputs.lists.sample` before parsing (module
    docstring, step 2)."""
    pin = ((result.get("inputs") or {}).get("lists") or {}).get("sample")
    if isinstance(sample, (str, Path)):
        data = Path(sample).read_bytes()
    elif isinstance(sample, (bytes, bytearray)):
        data = bytes(sample)
    elif isinstance(sample, list) and all(isinstance(r, dict) for r in sample):
        if pin is None:                                    # the explicit synthetic input
            return [dict(r) for r in sample]
        data = _tsv(sample)
    else:
        _fail("the sample is neither a path, bytes nor a list of synthetic rows")
    if pin is None:
        _fail("the Phase 1 result pins no sample (inputs.lists.sample): a sample file cannot be bound to it")
    if hashlib.sha256(data).hexdigest() != pin:
        _fail("the sample bytes do not hash to the result's inputs.lists.sample")
    return list(csv.DictReader(io.StringIO(data.decode(), newline=""), delimiter="\t"))


def _workers(out: Path) -> list:
    p = out / "workers.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _read_unit(out: Path, name: str):
    try:
        return dispatch.read_unit(dispatch.unit_path(out, name))
    except (OSError, EOFError, ValueError) as e:
        _fail(f"unit file {name} cannot be read: {e}")


def load(result: dict, sample, out_dir, units_path, dlog_path, *, roster_md=ROSTER_MD,
         conversion: dict | None = None, accepted_implementation=None, roster_check: bool = True,
         prepared_path=None, ledger_prefix=None) -> dict:
    out = Path(out_dir)
    conv = check_result(result, roster_md, conversion)
    rows_p1 = sample_rows(result, sample)
    frames = alloc.frames(result, rows_p1)
    dlog = _json(dlog_path)
    if not isinstance(dlog, dict) or (missing := [k for k in DLOG_KEYS if k not in dlog]):
        _fail(f"the D log lacks {missing if isinstance(dlog, dict) else list(DLOG_KEYS)}")
    check_identity(dlog["implementation"], accepted_implementation)
    if not isinstance(dlog["shortfall"], bool):
        _fail(f"the shortfall flag {dlog['shortfall']!r} is not a boolean")
    roster = sorted(frames, key=alloc.rule_order)
    if dlog["shortfall"]:
        # A shortfall writes no scoring units file: the manifest is `prepared_path`, else the units file given.
        stored = _json(prepared_path if prepared_path is not None else units_path)
        check_shortfall(dlog, frames, stored, roster_check=roster_check, prefix=ledger_prefix)
        return {"shortfall": True, "rules": {r: {"status": "unresolved", "reason": SHORTFALL} for r in roster}}
    if isinstance(dlog["D"], bool) or dlog["D"] not in dispatch.D_CHOICES:
        _fail(f"D {dlog['D']!r} is not one of {dispatch.D_CHOICES}")
    D = int(dlog["D"])
    stored = _json(units_path)
    dlogmod.verify_receipt(dlog["receipt"], dlog)
    check_provenance(dlog, ledger_prefix)
    check_choice(dlog, frames)
    a = check_allocation(frames, dlog, roster_check=roster_check)
    rows = check_rows(stored, a)
    if (dlog["loss_cap"], dlog["clear_cap"]) == (alloc.CAP, alloc.CAP):
        manifest, full = rows, a
    elif prepared_path is None:
        _fail("a shrunk run needs its full-cap prepared manifest (prepared_path) to bind the receipt's units")
    else:
        full = alloc.allocate(frames)
        manifest = check_rows(_json(prepared_path), full)
    check_full_count(dlog, full)
    if rc.sha(manifest) != dlog["timing_units_sha256"]:
        _fail("the full-cap prepared manifest is not the one the D log bound (timing_units_sha256)")
    check_receipt_units(dlog["receipt"], manifest)
    check_binding(_json(out / "binding.json"), rows, dlog, accepted_implementation)
    ex = _json(out / "exit.json")
    files = {p.name[:-len(".json.gz")] for p in (out / "units").glob("*.json.gz") if not p.name.startswith(".")} \
        if (out / "units").is_dir() else set()
    check_exit(ex, rows, files)
    by = {r["unit"]: r for r in rows}
    results = {}
    for name in sorted(ex["finished"]):
        doc = _read_unit(out, name)
        dispatch.validate_unit(doc, {"unit": by[name], "D": D})
        for b in BANKS:
            for i, p in enumerate(doc["pairs"][b]):
                if "token" in p and p["token"] != doc["token"]:
                    _fail(f"unit file {name} {b}{i}: the pair token differs from its document's")
                if not _int(p["draw"]):                                       # Sol r2 L11: True == 1 == 1.0
                    _fail(f"unit file {name} {b}{i}: draw position {p['draw']!r} is not an integer")
                if p["status"] == "unsupported" and any(c["outcome"] != "unsupported"
                                                        for arm in ("control", "treatment")
                                                        for c in p[arm]["results"].values()):
                    _fail(f"unit file {name} {b}{i}: an unsupported pair with a cell that is not unsupported "
                          "(A6 item 7: every cell of both arms)")
        results[name] = doc
    timing = {"workers": _workers(out), "host": dlog["host"], "worker_count": dlog["workers"]}
    scored = attach_keys(rows, a)
    return {"shortfall": False,
            "out": {"D": D, "units": scored, "results": results, "exit": ex, "timing": timing},
            "allocation": a, "phase1": phase1_inputs(result, frames, rows_p1, conv),
            "vouchers": voucher_map(rows)}


def score(loaded: dict) -> dict:
    import round32_p2_estimate as est
    if loaded["shortfall"]:
        return {"shortfall": True, "rules": loaded["rules"]}
    return est.estimate(loaded["out"], loaded["allocation"], loaded["phase1"], loaded["vouchers"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("--result", "--sample", "--out", "--units", "--d-log", "--estimate"):
        ap.add_argument(k, required=True)
    ap.add_argument("--prepared", help="the full-cap prepared manifest; needed on a shrink")
    ap.add_argument("--ledger-prefix", help="the archived host-ledger prefix the D log's snapshot records; needed "
                                            "whenever the D log embeds a timing receipt")
    ap.add_argument("--tsv")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    est = score(load(_json(a.result), Path(a.sample), a.out, a.units, a.d_log, prepared_path=a.prepared,
                    ledger_prefix=a.ledger_prefix))
    Path(a.estimate).write_text(json.dumps(est, sort_keys=True, indent=1) + "\n")
    if not est.get("shortfall") and (a.tsv or a.md):
        import round32_p2_table as tb
        tb.table(est, tsv=a.tsv, md=a.md)
    print(json.dumps({"estimate": a.estimate, "shortfall": bool(est.get("shortfall"))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
