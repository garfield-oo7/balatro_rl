"""shop11 evaluation side (notes/decisions/rust_port/shop11_plan.md sections 3-5, Sol plan r1 should-fixes): pins, the
six expected identities, validity of the LH2 / LH2AO cells against shop10's recorded A / AO cells, recording from the
validated bytes, and the readout (P with its exposure gate and verdict; L_A, O_LH, O_A, I descriptive). Plays nothing,
trains nothing, never calls git. `verify-pins` and `expected` need the engine (digest, model hashes); `record` needs it
to write rows; validity, readout and smoke-report read JSON only.

    shop11_check.py verify-pins  [--shop10-results out/shop10_results.json]
    shop11_check.py expected     --out out/E11.json [--shop10-results ...]
    shop11_check.py validity     --expected out/E11.json --results R_LH2AO.json R_LH2.json --json-out V.json
                                 [--shop10-results ...]
    shop11_check.py record       --validity V.json --results R_LH2AO.json R_LH2.json --data-out data/jackdaw_0.2.3
                                 [--entry "shop11 LH v2 + AO"] [--shop10-results ...]
    shop11_check.py readout      --validity V.json --results R_LH2AO.json R_LH2.json --out READOUT.json
                                 [--shop10-results ...]
    shop11_check.py smoke-report --results SMOKE/results.json      (accounting and counters of a smoke; records nothing)

**Cells.** The model of `shop10v_sK` (K = 1-3) on obs v2, arms LH2 and LH2AO: `shop10v_sK+ov2+shopLH2` and
`shop10v_sK+ov2+shopLH2AO` (`shop09_check.cell_name`, as `rust_shop_panel.record` names the rows). Their comparators are
shop10's recorded cells `shop10v_sK+ov2` (arm A) and `shop10v_sK+ov2+shopAO` (arm AO), read from shop10's validated
results.json, whose sha256 must equal the pin in rust_port/shop10/results/results.sha256.

**verify-pins (exit 0 / 1).** The three shop10v final.zip against rust_port/shop10/results/training/finals_shop10v.sha256;
the shop10 results.json against its pin (the pin file's path field names another checkout, so only its hash is read);
`public_view.digest()` equal to the v2 digest of every shop10v identity in that file and to shop10_check.V2_DIGEST.

**expected (exit 0 written, 1 refused, nothing written).** The six identities `rust_shop_panel.identity()` gives now,
each checked before the panel: with its `lh` block removed it equals the shop10 identity of the same copy on the base
arm (A for LH2, AO for LH2AO), and its `lh` block is LH v2's (`lookahead_hand_rule.config_v2`).

**validity (exit 0 PASS, 1 INVALID RUN).** Exactly one job per new cell over all --results files (the two invocations
write two files). Per cell, over the panel 100000-100299: deals once each, masked_taken 0, no dead end, one game_end row
per deal and none truncated; AO's step and firing accounting on the ao-flag arm (LH2AO: engine_steps == steps ==
agent_steps + rule_swaps, rule_swaps == ao_swaps, ao_firings == its firing-log rows, firings in Antes 3-8, no no-op with
swaps; shop07_check.py:193-200 by flag, not by arm name); LH2: agent_steps == steps; the identity equal to E11, and
without `lh` equal to the shop10 base cell's (so the model hash too). **The Ante 1-4 check**: for every panel deal, the
per-blind stream rows with ante <= 4 equal the base cell's on every field (none is run-specific: the recorder's steps
count env steps, which LH never adds and AO adds identically in both arms; no timing), a deal with no such rows on
either side failing; and when either game row ends at ante <= 4, every field of the base row is equal in the new row and
every lh_* counter of the new row is 0. Writes a JSON with the sha256 of each results file and of the shop10 file.

**record.** Only from a PASS validity of this tool, and only the results files it examined (sha256, each read once:
the hashed bytes are the recorded bytes) with the shop10 file still at its pin: `rust_shop_panel.record` of the six cells
into --data-out (rows `<agent>+shopLH2`, `<agent>+shopLH2AO`), then a re-hash (unchanged or exit 1).

**readout (exit 0 written, 1 refused).** Plan section 3 on blinds beaten, every difference deal-paired: per copy d with
its CI, better / worse / same, wins new / lost; D = the copies-mean per deal with its interval, 1.96 x sd (ddof 1) /
sqrt(300) as logs/shop01c_primary.py (the usual normal-approximation 95% interval). P = LH2AO - AO (primary): exposure
gate first (in every copy at least 30 of the 300 LH2AO games with lh_changed > 0; below: INADEQUATE EXPOSURE, no
verdict); HELPS when the gate holds, three copies and the lower end > 0; HURTS when the upper end < 0; NO MEASURED
READING otherwise. Descriptive: L_A = LH2 - A, O_LH = LH2AO - LH2, O_A = AO - A, I = per deal the copies-mean of
(LH2AO - AO - LH2 + A), its interval taken on that vector. Diagnostics per copy and cell (counts, no CIs). The intervals
are deal uncertainty, conditional on these three copies. Text to stdout, JSON to --out (a new file).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402  (read-only reuse: names, canonical identities, ci, results loader)
import shop10_check as s10  # noqa: E402  (read-only reuse: coverage, count, canonical file form, the frozen digest)

COPIES = (1, 2, 3)
NEW_ARMS = ("LH2AO", "LH2")                         # the primary arm first (plan section 4.5)
BASE = {"LH2": "A", "LH2AO": "AO"}                  # each new arm's recorded shop10 comparator
PANEL = range(100_000, 100_300)
EARLY_ANTE = 4                                      # LH acts from Ante 5: Antes 1-4 must equal the base cell
GATE_MIN = 30                                       # exposure: LH2AO games with lh_changed > 0, per copy
RUNS = s10.RUNS
NOTES = ROOT / "notes" / "decisions" / "rust_port"
FINALS_PIN = NOTES / "shop10" / "results" / "training" / "finals_shop10v.sha256"
RESULTS_PIN = NOTES / "shop10" / "results" / "results.sha256"
DEFAULT_SHOP10 = ROOT / "out" / "shop10_results.json"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop11_check expected", "shop11_check validity", "shop11_check readout"
DEFAULT_ENTRY = "shop11 LH v2 + AO"
HELPS, HURTS, NMR, INADEQUATE = "HELPS", "HURTS", "NO MEASURED READING", "INADEQUATE EXPOSURE"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


# ------------------------------------------------------------------------------------------------ names
def agent(k: int) -> str:
    return f"shop10v_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def new_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in NEW_ARMS]


def model_path(k: int) -> str:
    return f"{RUNS}/shop10v_s{k}/final.zip"


def strip_lh(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "lh"}


# ------------------------------------------------------------------------------------------------ shop10 inputs
def read_pin(path: Path) -> str:
    """The sha256 (first field) of a one-line sha256sum pin; its path field names another checkout and is not read."""
    return Path(path).read_text().split()[0]


def load_shop10(path: Path, pin: Path | None = None) -> tuple[dict[tuple[str, str], dict], str]:
    """({(agent, arm): job} of shop10's results.json, its sha256); Refused when the file is missing or differs from the
    pin, or lacks one of the six shop10v A / AO jobs (or holds one twice)."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"shop10 results {rel(path)}: not found")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pin = RESULTS_PIN if pin is None else pin
    want = read_pin(pin)
    if sha != want:
        raise Refused(f"shop10 results {rel(path)}: sha256 {sha[:16]} is not the pinned {want[:16]} ({rel(pin)})")
    jobs = json.loads(raw)["results"]
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    need = [(agent(k), arm) for k in COPIES for arm in ("A", "AO")]
    bad = [f"shop10 results: {n} jobs {x}" for x in need if (n := got[x]) != 1]
    if bad:
        raise Refused(bad)
    return {x: j for j in jobs if (x := (j.get("agent"), j.get("arm"))) in need}, sha


def base_job(shop10: dict, k: int, arm: str) -> dict:
    return shop10[(agent(k), BASE[arm])]


def identity_vs_base(name: str, ident, base_ident) -> list[str]:
    """Sol plan r1 finding 5: the new identity without `lh` equals the shop10 base cell's identity (engine, flags,
    recorder, guard, obs, AO config, model hash); it carries an `lh` block."""
    bad = []
    if not isinstance(ident, dict) or "lh" not in ident:
        bad.append(f"{name}: identity has no lh block")
    if canonical(strip_lh(ident)) != canonical(base_ident):
        bad.append(f"{name}: identity without lh differs from the shop10 base cell's in "
                   f"{sc.differing_keys(strip_lh(ident), base_ident)}")
    return bad


# ------------------------------------------------------------------------------------------------ verify-pins
def pins_failures(shop10_path: Path, seen: list[str] | None = None) -> list[str]:
    """Reasons the pins fail; `seen` collects one evidence line per input checked."""
    import public_view as pv
    bad, seen = [], [] if seen is None else seen
    for line in FINALS_PIN.read_text().splitlines():
        if not line.strip():
            continue
        want, p = line.split()[0], line.split()[-1]
        f = resolve(p)
        got = sha256_file(f) if f.exists() else None
        seen.append(f"{p} sha256 {got}")
        if got != want:
            bad.append(f"{p}: sha256 {str(got)[:16]} is not the pinned {want[:16]}")
    try:
        shop10, sha = load_shop10(shop10_path)
        seen.append(f"{rel(Path(shop10_path))} sha256 {sha} (pin {rel(RESULTS_PIN)})")
    except Refused as e:
        return bad + e.reasons
    d = pv.digest()
    seen.append(f"public_view.digest() {d}")
    if d != s10.V2_DIGEST:
        bad.append(f"public_view.digest() {d[:16]} is not shop10's frozen {s10.V2_DIGEST[:16]}")
    for (a, arm), j in sorted(shop10.items()):
        rd = ((j.get("identity") or {}).get("obs") or {}).get("v2_digest")
        if rd != d:
            bad.append(f"{a} {arm}: recorded v2 digest {str(rd)[:16]} differs from public_view.digest() {d[:16]}")
    return bad


def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    bad = pins_failures(resolve(a.shop10_results), seen)
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def expected_failures(cells: dict, shop10: dict) -> list[str]:
    import lookahead_hand_rule as lhr
    bad = []
    for k in COPIES:
        for arm in NEW_ARMS:
            n = cell(k, arm)
            bad += identity_vs_base(n, cells[n], base_job(shop10, k, arm).get("identity"))
            if canonical(cells[n].get("lh")) != canonical(lhr.config_v2()):
                bad.append(f"{n}: lh block is not LH v2's configuration")
    return bad


def cmd_expected(a) -> int:
    import rust_shop_panel as rsp
    try:
        shop10, sha = load_shop10(resolve(a.shop10_results))
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nexpected: nothing written")
        return 1
    cells = {}
    for k in COPIES:
        path, flags = rsp.agent_row(agent(k))
        if path != model_path(k):
            print(f"REFUSED {agent(k)}: registry model {path} is not {model_path(k)}\nexpected: nothing written")
            return 1
        for arm in NEW_ARMS:
            cells[cell(k, arm)] = rsp.identity(path, flags, arm)
    bad = expected_failures(cells, shop10)
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written (an identity drifted from shop10's)")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells, "shop10_results_sha256": sha}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); each equals its shop10 base identity "
          "but for the LH v2 block")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """{cell name: job} when the jobs are exactly one per new cell; else ({}, reasons)."""
    want = {(agent(k), arm) for k in COPIES for arm in NEW_ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop10v_s1-3+ov2, arms LH2 and LH2AO): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    out = collections.defaultdict(list)
    for r in rows:
        out[int(r["seed"])].append(r)
    return out


def accounting_failures(name: str, job: dict, deals: range) -> list[str]:
    """shop07_check.validity's checks keyed on the arm's flags (Sol plan r1 finding 1), the range a parameter."""
    import rust_scripted_shop as rss
    flags = rss.ARMS[job["arm"]]
    rows = job.get("rows", [])
    bad = s10.coverage(name, [int(r["seed"]) for r in rows], deals)
    ends, fir = by_seed(job.get("game_end", [])), by_seed(job.get("ao_log", []))
    for r in rows:
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if r["masked_taken"]:
            fail(f"masked_taken {r['masked_taken']}")
        if r["dead_end"]:
            fail("dead end")
        e = ends.get(s, [])
        if len(e) != 1:
            fail(f"{len(e)} game_end rows")
        elif e[0]["outcome"] == "truncated":
            fail("truncated by a step cap")
        if flags.get("ao"):
            if r["engine_steps"] != r["steps"] or r["steps"] != r["agent_steps"] + r["rule_swaps"]:
                fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} swaps {r['rule_swaps']}")
            if r["rule_swaps"] != r["ao_swaps"] or r["ao_firings"] != len(fir.get(s, [])):
                fail("AO counters disagree with the firing log")
            for f in fir.get(s, []):
                if not 3 <= int(f["ante"]) <= 8 or (f["reason"] and int(f["swaps"])):
                    fail(f"firing out of scope or a no-op with swaps: {f}")
        elif flags.get("lh") and r["agent_steps"] != r["steps"]:
            fail(f"LH agent steps {r['agent_steps']} != steps {r['steps']}")
    return bad


def early_failures(name: str, job: dict, base: dict, deals: range, max_ante: int = EARLY_ANTE) -> list[str]:
    """The Ante 1-4 check (plan section 4.3; Sol plan r1 finding 4) over every deal of `deals`: the blind-stream rows
    with ante <= max_ante equal the base cell's on every field, and none missing; a game whose row (either side) ends
    at ante <= max_ante has every base-row field equal and all its lh_* counters 0."""
    mine, theirs = by_seed(job.get("blinds", [])), by_seed(base.get("blinds", []))
    rows = {int(r["seed"]): r for r in job.get("rows", [])}
    brows = {int(r["seed"]): r for r in base.get("rows", [])}
    early = lambda rs: [r for r in rs if int(r["ante"]) <= max_ante]  # noqa: E731
    bad = []
    for s in deals:
        x, y = early(mine.get(s, [])), early(theirs.get(s, []))
        if not x or not y:
            bad.append(f"{name} deal {s}: no Ante 1-{max_ante} blind rows ({len(x)} new, {len(y)} base)")
        elif canonical(x) != canonical(y):
            i = next((i for i, (u, v) in enumerate(zip(x, y)) if canonical(u) != canonical(v)), min(len(x), len(y)))
            keys = sc.differing_keys(x[i], y[i]) if i < min(len(x), len(y)) else ["<row count>"]
            bad.append(f"{name} deal {s}: Ante 1-{max_ante} blind rows differ from the base cell's (rows {len(x)} vs "
                       f"{len(y)}; first at blind {i + 1}: {keys})")
        r, b = rows.get(s), brows.get(s)
        if r is None or b is None:
            bad.append(f"{name} deal {s}: game row missing ({'new' if r is None else 'base'})")
            continue
        if min(int(r["ante"]), int(b["ante"])) <= max_ante:
            diff = sorted(k for k in b if k not in r or canonical(r[k]) != canonical(b[k]))
            if diff:
                bad.append(f"{name} deal {s}: ended by Ante {max_ante} but the game row differs from the base in {diff}")
            lh = sorted(k for k, v in r.items() if k.startswith("lh_") and v)
            if lh:
                bad.append(f"{name} deal {s}: ended by Ante {max_ante} but LH counters are not 0: {lh}")
    return bad


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    s10path, epath = resolve(a.shop10_results), resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [PANEL.start, PANEL.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "shop10_results": {"path": rel(s10path), "sha256": None}, "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        shop10, s10sha = load_shop10(s10path)
        out["shop10_results"]["sha256"] = s10sha
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(new_cells()):
            raise Refused(f"{rel(epath)}: cells {sorted(expected)} are not the six new cells")
    except Refused as e:                               # fail closed: a non-PASS JSON replaces any earlier one
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        for arm in NEW_ARMS:
            n, job, base = cell(k, arm), cells[cell(k, arm)], base_job(shop10, k, arm)
            ident = job.get("identity")
            try:
                b = accounting_failures(n, job, PANEL)
            except (KeyError, TypeError, ValueError) as e:
                b = [f"{n}: malformed job, a field the accounting reads is missing or wrong ({e!r})"]
            b += sc.identity_mismatch(n, ident, expected[n]) + identity_vs_base(n, ident, base.get("identity"))
            try:
                eb = early_failures(n, job, base, PANEL)
            except (KeyError, TypeError, ValueError) as e:
                eb = [f"{n}: malformed blind stream or game rows ({e!r})"]
            b += eb
            rows = job.get("rows", [])
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "base_arm": BASE[arm], "valid": not b,
                               "failures": b, "games": len(rows), "early_mismatches": len(eb),
                               "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident),
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked_taken "
                         f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends "
                         f"{sum(int(r.get('dead_end', 0)) for r in rows)}, truncated "
                         f"{sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}; Ante 1-4 vs "
                         f"{sc.cell_name(agent(k), BASE[arm])}: {len(PANEL) - len({f.split(':')[0] for f in eb})} of "
                         f"{len(PANEL)} deals equal")
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    p.write_text(s10.text_json(out))
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity (deals {PANEL.start}..{PANEL.stop - 1}): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    print("\n".join(lines))
    return 0 if not bad else 1


def load_validity(path: Path, shop10_path: Path) -> dict:
    """A PASS validity JSON of this tool on the panel, whose shop10 file is still the pinned one; Refused otherwise."""
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    bad = []
    if V.get("seeds") != [PANEL.start, PANEL.stop]:
        bad.append(f"validity deals {V.get('seeds')} are not the panel")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(new_cells()):
        bad.append("validity JSON does not hold exactly the six new cells")
    _, s10sha = load_shop10(shop10_path)
    if s10sha != (V.get("shop10_results") or {}).get("sha256"):
        bad.append("the shop10 results file is not the one validity read (sha256 differ)")
    if bad:
        raise Refused(bad)
    return V


def read_bound(paths: list[str], V: dict) -> tuple[list[Path], dict[Path, bytes], list[str]]:
    """Each results file read once; Refused unless they are exactly the files validity hashed (multiplicity kept)."""
    ps = [resolve(x) for x in paths]
    if len({p.resolve() for p in ps}) != len(ps):
        raise Refused(f"a results file is named more than once: {[rel(p) for p in ps]}")
    raw = {p: p.read_bytes() for p in ps}
    hashes = [hashlib.sha256(raw[p]).hexdigest() for p in ps]
    if sorted(hashes) != sorted(f["sha256"] for f in V.get("results", [])):
        raise Refused("the --results files are not the ones validity examined (sha256 differ)")
    return ps, raw, hashes


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    try:
        V = load_validity(resolve(a.validity), resolve(a.shop10_results))
        ps, raw, hashes = read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp                      # after the guards: a refusal needs no engine
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), len(PANEL), PANEL.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    out = rsp.record(results, th, a.entry, out=resolve(a.data_out))
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(results)} cells into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def gate(changed_games: dict[int, int], minimum: int = GATE_MIN) -> bool:
    """The exposure gate: every copy present has at least `minimum` LH2AO games with lh_changed > 0, and all three are
    present."""
    return sorted(changed_games) == list(COPIES) and all(n >= minimum for n in changed_games.values())


def verdict(lower: float, upper: float, gate_ok: bool, n_copies: int) -> str:
    """P's verdict: no verdict below the gate; HELPS needs three copies and lower > 0 (0 is not above 0); HURTS upper
    < 0; NO MEASURED READING otherwise."""
    if not gate_ok:
        return INADEQUATE
    if n_copies == 3 and lower > 0:
        return HELPS
    if upper < 0:
        return HURTS
    return NMR


def contrast(x: list[np.ndarray], y: list[np.ndarray], deals: list[int]) -> dict:
    """Per copy d = x - y (paired by deal) and the copies-mean D per deal with its interval (shop01c_primary `ci`)."""
    per = []
    for k, (xa, ya) in zip(COPIES, zip(x, y)):
        d = xa - ya
        m, h = sc.ci(d)
        wx, wy = {s for s, v in zip(deals, xa) if v >= 24}, {s for s, v in zip(deals, ya) if v >= 24}
        per.append({"copy": k, "mean_x": float(xa.mean()), "mean_y": float(ya.mean()), "d": m, "h": h,
                    "better": int((d > 0).sum()), "worse": int((d < 0).sum()), "same": int((d == 0).sum()),
                    "wins_x": len(wx), "wins_y": len(wy), "wins_new": sorted(wx - wy), "wins_lost": sorted(wy - wx)})
    m, h = sc.copies_mean_ci([xa - ya for xa, ya in zip(x, y)])
    return {"copies": per, "D": m, "h": h, "lower": m - h, "upper": m + h}


def interaction(v: dict[str, list[np.ndarray]]) -> dict:
    """I: per deal the copies-mean of (LH2AO - AO - LH2 + A), its interval on that per-deal vector."""
    terms = [v["LH2AO"][i] - v["AO"][i] - v["LH2"][i] + v["A"][i] for i in range(len(COPIES))]
    per = [{"copy": k, "d": sc.ci(t)[0], "h": sc.ci(t)[1], "better": int((t > 0).sum()), "worse": int((t < 0).sum()),
            "same": int((t == 0).sum())} for k, t in zip(COPIES, terms)]
    m, h = sc.copies_mean_ci(terms)
    return {"copies": per, "D": m, "h": h, "lower": m - h, "upper": m + h}


CONTRASTS = (("P", "LH2AO", "AO", "primary: LH v2 with AO against AO"),
             ("L_A", "LH2", "A", "descriptive: the LH effect without AO"),
             ("O_LH", "LH2AO", "LH2", "descriptive: the AO effect with LH"),
             ("O_A", "AO", "A", "descriptive: the AO effect without LH (shop10's, restated)"))


def compute(v: dict[str, list[np.ndarray]], changed_games: dict[int, int], deals: list[int]) -> dict:
    """Every statistic of the readout from per-arm, per-copy blinds vectors (paired by `deals`)."""
    out = {label: {"x": x, "y": y, "what": what, **contrast(v[x], v[y], deals)} for label, x, y, what in CONTRASTS}
    out["I"] = {"what": "descriptive: interaction LH2AO - AO - LH2 + A", **interaction(v)}
    ok = gate(changed_games)
    out["gate"] = {"min": GATE_MIN, "changed_games": {str(k): n for k, n in sorted(changed_games.items())}, "met": ok}
    out["verdict"] = verdict(out["P"]["lower"], out["P"]["upper"], ok, len(v["LH2AO"]))
    return out


def diagnostics(job: dict) -> dict:
    """Counts per cell (no CIs); a counter the arm does not carry is "n/a", one absent from a row "missing"."""
    import rust_scripted_shop as rss
    flags = rss.ARMS[job["arm"]]
    rows = job.get("rows", [])
    blinds = [int(r["blinds"]) for r in rows]
    acts = collections.Counter(e.get("action") for e in job.get("events", []))
    hand = collections.Counter(e.get("action") for e in job.get("hand_events", []))
    lh_keys = ("decisions", "replaced", "changed", "stepped_aside", "face_down")
    ao_keys = sorted({k for r in rows for k in r if k.startswith("ao_")})
    return {"games": len(rows), "wins": sum(1 for b in blinds if b >= 24),
            "games_18plus": sum(1 for b in blinds if b >= 18),
            "mean_blinds": float(np.mean(blinds)) if blinds else None,
            "final_ante": {str(a): n for a, n in sorted(collections.Counter(int(r["ante"]) for r in rows).items())},
            "mean_steps": float(np.mean([int(r["steps"]) for r in rows])) if rows else None,
            "lh": ({k: s10.count(rows, f"lh_{k}") for k in lh_keys} if flags.get("lh") else "n/a"),
            "lh_games_changed": (sum(1 for r in rows if int(r["lh_changed"]) > 0) if flags.get("lh") else "n/a"),
            "ao": ({k: s10.count(rows, k) for k in ao_keys} if flags.get("ao") else "n/a"),
            "ao_games_changed": (sum(1 for r in rows if int(r.get("ao_changing_firings") or 0) > 0)
                                 if flags.get("ao") else "n/a"),
            "shop_actions": {str(x): n for x, n in sorted((str(x), n) for x, n in acts.items())},
            "shop_use_consumable": acts.get("UseConsumable", 0),
            "hand_phase_actions": {str(x): n for x, n in sorted((str(x), n) for x, n in hand.items())},
            "loophole": {"masked_taken": s10.count(rows, "masked_taken"), "dead_ends": s10.count(rows, "dead_end"),
                         "truncated": sum(1 for g in job.get("game_end", []) if g.get("outcome") == "truncated"),
                         "sort_swap_shop_actions": sum(n for x, n in acts.items() if x and ("Sort" in x or "Swap" in x))}}


def text(R: dict) -> list[str]:
    lines = []
    for label in ("P", "L_A", "O_LH", "O_A", "I"):
        c = R[label]
        head = (f"{label} = {c['x']} minus {c['y']}" if "x" in c else f"{label} = LH2AO - AO - LH2 + A") + f" ({c['what']})"
        lines.append(head + ", deal-paired, blinds beaten")
        for p in c["copies"]:
            if "mean_x" in p:
                lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                             f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']} "
                             f"(new {p['wins_new']}, lost {p['wins_lost']})")
            else:
                lines.append(f"   copy {p['copy']}: {fmt(p['d'], p['h'])}; better {p['better']} / worse {p['worse']} / "
                             f"same {p['same']}")
        lines.append(f"   D (copies-mean per deal, {len(PANEL)} deals): {fmt(c['D'], c['h'])}")
    g = R["gate"]
    lines.append(f"Exposure gate (P): LH2AO games with lh_changed > 0 per copy {g['changed_games']} (minimum {g['min']}): "
                 f"{'MET' if g['met'] else INADEQUATE}")
    for k in COPIES:
        lh = R["diagnostics"][cell(k, "LH2AO")]["lh"]
        lines.append(f"   copy {k} LH2AO: lh_decisions {lh['decisions']}, lh_stepped_aside {lh['stepped_aside']}, "
                     f"lh_changed {lh['changed']}")
    lines.append(f"VERDICT (P, LH2AO vs AO): {R['verdict']}" + (" (subject to the loophole review)" if R["verdict"] == HELPS
                                                                 else ""))
    lines.append("The intervals are 1.96 x sd / sqrt(300) over deals (normal approximation, logs/shop01c_primary.py): deal "
                 "uncertainty, conditional on these three copies; L_A, O_LH, O_A and I are descriptive (no rule).")
    lines.append("Diagnostics (counts, no CIs):")
    for n, d in R["diagnostics"].items():
        lines.append(f"   {n}: games {d['games']}, wins {d['wins']}, 18+ blinds {d['games_18plus']}, mean steps "
                     f"{d['mean_steps']:.0f}, final ante {d['final_ante']}")
        lines.append(f"      LH {d['lh']}, games LH changed {d['lh_games_changed']}; AO {d['ao']}, games AO changed "
                     f"{d['ao_games_changed']}")
        lines.append(f"      shop actions {d['shop_actions']}; shop UseConsumable {d['shop_use_consumable']}; hand-phase "
                     f"{d['hand_phase_actions']}; loophole {d['loophole']}")
    return lines


def readout(a, inputs: dict) -> dict:
    s10path = resolve(a.shop10_results)
    V = load_validity(resolve(a.validity), s10path)
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    shop10, s10sha = load_shop10(s10path)
    inputs[rel(s10path)] = s10sha
    jobs = [j for p in ps for j in json.loads(raw[p])["results"]]
    cells, bad = structure(jobs)
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v: dict[str, list[np.ndarray]] = {arm: [] for arm in ("A", "AO", *NEW_ARMS)}
    jobs_of: dict[str, dict] = {}
    for k in COPIES:
        for arm in ("A", "AO", *NEW_ARMS):
            n = cell(k, arm)
            j = cells[n] if arm in NEW_ARMS else shop10[(agent(k), arm)]
            b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            bad += s10.coverage(n, [int(r["seed"]) for r in j["rows"]], PANEL)
            if arm in NEW_ARMS:
                if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                    bad.append(f"{n}: identity differs from the validated cell's")
                if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
                    bad.append(f"{n}: per-deal blinds differ from the validated cell")
            v[arm].append(np.array([b.get(s, np.nan) for s in deals]))
            jobs_of[n] = j
    if bad:
        raise Refused(bad)
    changed = {k: sum(1 for r in cells[cell(k, "LH2AO")]["rows"] if int(r["lh_changed"]) > 0) for k in COPIES}
    R = compute(v, changed, deals)
    R["diagnostics"] = {n: diagnostics(j) for n, j in jobs_of.items()}
    return R


def to_json(x):
    if isinstance(x, dict):
        return {str(k): to_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [to_json(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    return x


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop11 readout: LH v2 and AO 2x2 on the shop10v finals (obs v2), panel 100000-100299, greedy"]
    try:
        R = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(lines + ["NO READOUT: refused before computing any contrast"]))
        return 1
    lines += [f"validity PASS ({rel(resolve(a.validity))}); results and the shop10 file bound by sha256"] + text(R)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ smoke-report
def cmd_smoke_report(a) -> int:
    """A smoke's accounting (the validity checks that need no base cell) and its counters; records nothing."""
    data = json.loads(resolve(a.results).read_text())
    deals = range(data["seed_offset"], data["seed_offset"] + data["n"])
    bad = []
    for j in data["results"]:
        n = sc.cell_name(j["agent"], j["arm"])
        bad += accounting_failures(n, j, deals)
        rows, ident = j["rows"], j.get("identity") or {}
        both = [int(r["seed"]) for r in rows if int(r.get("lh_decisions", 0)) > 0 and int(r.get("ao_firings", 0)) > 0]
        d = diagnostics(j)
        print(f"{n}: games {len(rows)}, seconds/game {j['seconds'] / max(1, len(rows)):.1f}; LH {d['lh']}; "
              f"AO {d['ao']}; games with LH decisions and AO firings {len(both)} {both}")
        print(f"   provenance: model {j.get('model')} sha256 {str(ident.get('model_sha256'))[:16]}, obs {ident.get('obs')}, "
              f"lh block {'present' if 'lh' in ident else 'ABSENT'}, ao block {'present' if 'ao' in ident else 'absent'}")
    cells = {j["arm"]: j for j in data["results"]}
    for new, base in (("LH2", "A"), ("LH2AO", "AO")):                 # the Ante 1-4 check on real games (smoke only)
        if new in cells and base in cells:
            e = early_failures(sc.cell_name(cells[new]["agent"], new), cells[new], cells[base], deals)
            print(f"Ante 1-{EARLY_ANTE} check {new} vs {base}: {'PASS' if not e else 'FAIL'} on {len(deals)} deals")
            bad += e
    print("\n".join([f"FAIL {b}" for b in bad[:40]] + [f"smoke accounting: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def s10_arg(s):
        s.add_argument("--shop10-results", default=str(DEFAULT_SHOP10), help="shop10's validated results.json (pinned)")

    s = sub.add_parser("verify-pins")
    s10_arg(s)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s10_arg(s)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--json-out", required=True)
    s10_arg(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=DEFAULT_ENTRY)
    s10_arg(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out", required=True, help="the readout JSON to write (a new file)")
    s10_arg(s)
    s = sub.add_parser("smoke-report")
    s.add_argument("--results", required=True)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout, "smoke-report": cmd_smoke_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
