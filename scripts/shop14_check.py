"""shop14 evaluation side (notes/decisions/rust_port/shop14_plan.md sections 3-5 and 8): pins, the twelve expected
identities, validity of the panel (controls against shop13's record, prefix identity, OH accounting), recording the new
cells from the validated bytes, and the readout (exposure gate, P with its verdict, descriptives). Plays nothing, trains
nothing, never calls git. `verify-pins` and `expected` need the engine; `record` needs it to write rows; validity,
readout and smoke-report read JSON only.

    shop14_check.py verify-pins  [--shop13-results S13.json]
    shop14_check.py expected     --out out/E14.json [--shop13-results S13.json]
    shop14_check.py validity     --results R.json --expected out/E14.json --json-out V.json [--shop13-results S13.json]
    shop14_check.py record       --validity V.json --results R.json --data-out data/jackdaw_0.2.3 [--entry E]
                                 [--shop13-results S13.json]
    shop14_check.py readout      --validity V.json --results R.json --out READOUT.json [--shop13-results S13.json]
    shop14_check.py smoke-report --results SMOKE/results.json [--pre PRE/results.json] [--json-out S.json]

**Cells.** Agents `shop13c_sK+ov2` (K = 1-3) on arms OHAO (primary), OH (descriptive), A and AO (reruns, controls):
twelve cells named as `rust_shop_panel.record` names rows. shop13's recorded A / AO cells come from shop13's panel
results.json (on the Mac ~/jru/shop13_run/out/panel/results.json), whose sha256 must equal SHOP13_RESULTS_SHA256 and
the `panel/results.json` line of rust_port/shop13/results/out/results.sha256.

**verify-pins.** The three shop13c finals against shop13's pins (rust_port/shop13/results/out/finals.sha256, its shop13c
lines); the shop13c training manifests (rust_port/shop13/results/training/shop13c_sK_manifest.json, and the one beside
each model) record engine.module_sha256 = shop10's module (a6471310...); `public_view.digest()` equal to shop10's frozen
v2 digest and to the v2 digest of every shop13c identity in shop13's results; shop13's results at their pin.

**expected.** The twelve identities `rust_shop_panel.identity()` gives now: A and AO equal shop13's recorded identity
of the same cell exactly; OH (OHAO) without its `oh` block equals the recorded A (AO) identity; the `oh` block is
`owner_habits_rule.config()`. Writes E14.json.

**validity (section 5 + 8).** One job per cell; per cell deals 100000-100299 once, masked_taken 0, no dead end, one
game_end row per deal, none truncated, identity equal to E14. A / AO: `shop11_check.accounting_failures` and every game
row and every blind-stream row equal to shop13's recorded cell (900 + 900 games). OH / OHAO: engine_steps == steps ==
agent_steps + rule_swaps + oh_steps; rule_swaps == ao_swaps and ao_firings == AO log rows (OHAO), rule_swaps == 0 (OH);
oh_steps == oh_log rows == xmult_buys + sells + planet_buys + planet_uses; oh_changed_firings <= oh_firings; every OH
step before the game's last step. Prefix identity: OHAO against AO and OH against A, both from this results file: with
no OH step in a game, every blind row and every game-row field the two rows share are equal; else the first
`blinds_done` blind rows (the completed blinds at OH's first changing step) are equal.

**readout.** Blinds beaten, deal-paired, copies-mean per deal, 1.96 x sd / sqrt(300) (`shop11_check.contrast`).
Exposure gate: every copy has >= 30 of 300 OHAO games with oh_changed_firings > 0, else INADEQUATE EXPOSURE. P = OHAO
minus shop13's recorded AO: HELPS (gate, three copies, lower > 0; subject to the loophole review), HURTS (upper < 0),
else NO MEASURED READING. Descriptive: OH - A (recorded), OHAO - OH, OH components, Antes 1-4 blinds, wins, 18+,
final-ante histogram, dollars at shop exits, shop action shares of the agent and of OH.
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
import shop09_check as sc  # noqa: E402  (names, canonical identities, ci, results loader)
import shop10_check as s10  # noqa: E402  (coverage, canonical file form, frozen digest and module sha, RUNS)
import shop11_check as s11  # noqa: E402  (accounting of A / AO, contrast, verdict, diagnostics)

COPIES = (1, 2, 3)
NEW_ARMS = ("OHAO", "OH")
CONTROL_ARMS = ("A", "AO")
ARMS = (*NEW_ARMS, *CONTROL_ARMS)
BASE = {"OHAO": "AO", "OH": "A"}
PANEL = range(100_000, 100_300)
EARLY_ANTE = 4
GATE_MIN = 30
RUNS = s10.RUNS
NOTES = ROOT / "notes" / "decisions" / "rust_port"
FINALS_PIN = NOTES / "shop13" / "results" / "out" / "finals.sha256"
RESULTS_PIN = NOTES / "shop13" / "results" / "out" / "results.sha256"
TRAINING = NOTES / "shop13" / "results" / "training"
SHOP13_RESULTS_SHA256 = "b3a281f4e3553a9651c72c0a7cac87173ef87f8a918e6e057f62e1a234baa6c9"
DEFAULT_SHOP13 = Path.home() / "jru" / "shop13_run" / "out" / "panel" / "results.json"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop14_check expected", "shop14_check validity", "shop14_check readout"
DEFAULT_ENTRY = "shop14 owner habits OH"
HELPS, HURTS, NMR, INADEQUATE = s11.HELPS, s11.HURTS, s11.NMR, s11.INADEQUATE
OH_COUNTS = ("xmult_buys", "sells", "planet_buys", "planet_uses")

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


# ------------------------------------------------------------------------------------------------ names
def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in ARMS]


def model_path(k: int) -> str:
    return f"{RUNS}/shop13c_s{k}/final.zip"


def strip_oh(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "oh"}


def by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    out = collections.defaultdict(list)
    for r in rows:
        out[int(r["seed"])].append(r)
    return out


# ------------------------------------------------------------------------------------------------ shop13 inputs
def load_shop13(path: Path) -> tuple[dict[tuple[str, str], dict], str]:
    """({(agent, arm): job} of the six shop13c A / AO jobs of shop13's results.json, its sha256); Refused when the file
    is missing, off its pin, or lacks a job (or holds one twice)."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"shop13 results {rel(path)}: not found")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pinned = [ln.split()[0] for ln in RESULTS_PIN.read_text().splitlines() if ln.strip().endswith("panel/results.json")]
    if sha != SHOP13_RESULTS_SHA256 or pinned != [SHOP13_RESULTS_SHA256]:
        raise Refused(f"shop13 results {rel(path)}: sha256 {sha[:16]} is not the pinned {SHOP13_RESULTS_SHA256[:16]}")
    jobs = json.loads(raw)["results"]
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    need = [(agent(k), arm) for k in COPIES for arm in CONTROL_ARMS]
    bad = [f"shop13 results: {n} jobs {x}" for x in need if (n := got[x]) != 1]
    if bad:
        raise Refused(bad)
    return {x: j for j in jobs if (x := (j.get("agent"), j.get("arm"))) in need}, sha


def recorded(shop13: dict, k: int, arm: str) -> dict:
    return shop13[(agent(k), arm)]


# ------------------------------------------------------------------------------------------------ verify-pins
def pins_failures(shop13_path: Path, seen: list[str]) -> list[str]:
    import public_view as pv
    bad = []
    lines = [ln.split() for ln in FINALS_PIN.read_text().splitlines() if ln.strip()]
    for k in COPIES:
        want = [x[0] for x in lines if x[-1].endswith(f"shop13c_s{k}/final.zip")]
        f = resolve(model_path(k))
        got = sha256_file(f) if f.exists() else None
        seen.append(f"{model_path(k)} sha256 {got} (pin {want})")
        if len(want) != 1 or got != want[0]:
            bad.append(f"{model_path(k)}: sha256 {str(got)[:16]} is not the single pinned {want}")
        for m in (TRAINING / f"shop13c_s{k}_manifest.json", f.parent / "manifest.json"):
            try:
                ms = ((json.loads(m.read_text()).get("engine") or {}).get("module_sha256"))
            except (OSError, ValueError) as e:
                ms = f"unreadable ({e!r})"
            seen.append(f"{rel(m)} engine.module_sha256 {ms}")
            if ms != s10.MODULE_SHA256:
                bad.append(f"{rel(m)}: module sha256 {str(ms)[:16]} is not shop10's {s10.MODULE_SHA256[:16]}")
    d = pv.digest()
    seen.append(f"public_view.digest() {d}")
    if d != s10.V2_DIGEST:
        bad.append(f"public_view.digest() {d[:16]} is not shop10's frozen {s10.V2_DIGEST[:16]}")
    try:
        shop13, sha = load_shop13(shop13_path)
        seen.append(f"{rel(Path(shop13_path))} sha256 {sha}")
    except (Refused, OSError, ValueError) as e:
        return bad + (e.reasons if isinstance(e, Refused) else [f"shop13 results unreadable: {e!r}"])
    for (a, arm), j in sorted(shop13.items()):
        rd = ((j.get("identity") or {}).get("obs") or {}).get("v2_digest")
        if rd != d:
            bad.append(f"{a} {arm}: recorded v2 digest {str(rd)[:16]} differs from public_view.digest() {d[:16]}")
    return bad


def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    bad = pins_failures(resolve(a.shop13_results), seen)
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def expected_failures(cells: dict, shop13: dict, oh_config: dict) -> list[str]:
    bad = []
    for k in COPIES:
        for arm in CONTROL_ARMS:
            n = cell(k, arm)
            bad += sc.identity_mismatch(n, cells[n], recorded(shop13, k, arm).get("identity"))
        for arm in NEW_ARMS:
            n, base = cell(k, arm), recorded(shop13, k, BASE[arm]).get("identity")
            if canonical(cells[n].get("oh")) != canonical(oh_config):
                bad.append(f"{n}: oh block is not owner_habits_rule.config()")
            if canonical(strip_oh(cells[n])) != canonical(base):
                bad.append(f"{n}: identity without oh differs from the recorded {BASE[arm]} cell's in "
                           f"{sc.differing_keys(strip_oh(cells[n]), base)}")
    return bad


def cmd_expected(a) -> int:
    import owner_habits_rule as ohr
    import rust_shop_panel as rsp
    try:
        shop13, sha = load_shop13(resolve(a.shop13_results))
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nexpected: nothing written")
        return 1
    cells = {}
    for k in COPIES:
        path, flags = rsp.agent_row(agent(k))
        if path != model_path(k):
            print(f"REFUSED {agent(k)}: registry model {path} is not {model_path(k)}\nexpected: nothing written")
            return 1
        for arm in ARMS:
            cells[cell(k, arm)] = rsp.identity(path, flags, arm)
    bad = expected_failures(cells, shop13, ohr.config())
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells, "shop13_results_sha256": sha}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in COPIES for arm in ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop13c_s1-3+ov2, arms OHAO OH A AO): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def basic_failures(name: str, job: dict, deals: range) -> list[str]:
    """Coverage, masked actions, dead ends, game_end rows, truncation (every arm)."""
    rows = job.get("rows", [])
    bad = s10.coverage(name, [int(r["seed"]) for r in rows], deals)
    ends = by_seed(job.get("game_end", []))
    for r in rows:
        s = int(r["seed"])
        if r["masked_taken"]:
            bad.append(f"{name} deal {s}: masked_taken {r['masked_taken']}")
        if r["dead_end"]:
            bad.append(f"{name} deal {s}: dead end")
        e = ends.get(s, [])
        if len(e) != 1:
            bad.append(f"{name} deal {s}: {len(e)} game_end rows")
        elif e[0]["outcome"] == "truncated":
            bad.append(f"{name} deal {s}: truncated by a step cap")
    return bad


def oh_accounting_failures(name: str, job: dict) -> list[str]:
    """Plan sections 5.4 and 8 (S8) on an oh-flag arm."""
    import rust_scripted_shop as rss
    ao = rss.ARMS[job["arm"]].get("ao")
    logs, fir = by_seed(job.get("oh_log", [])), by_seed(job.get("ao_log", []))
    bad = []
    for r in job.get("rows", []):
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        lg = logs.get(s, [])
        if not (r["engine_steps"] == r["steps"] == r["agent_steps"] + r["rule_swaps"] + r["oh_steps"]):
            fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} AO swaps {r['rule_swaps']} "
                 f"OH steps {r['oh_steps']}")
        if r["oh_steps"] != len(lg) or r["oh_steps"] != sum(int(r[f"oh_{c}"]) for c in OH_COUNTS):
            fail(f"oh_steps {r['oh_steps']}, oh_log rows {len(lg)}, component sum "
                 f"{sum(int(r[f'oh_{c}']) for c in OH_COUNTS)}")
        if int(r["oh_changed_firings"]) > int(r["oh_firings"]) or (int(r["oh_changed_firings"]) > 0) != bool(lg):
            fail(f"oh firings {r['oh_firings']} changed {r['oh_changed_firings']} with {len(lg)} log rows")
        if any(int(x["step"]) >= int(r["steps"]) for x in lg):
            fail("an OH step at or after the game's last step")
        if ao:
            if r["rule_swaps"] != r["ao_swaps"] or r["ao_firings"] != len(fir.get(s, [])):
                fail("AO counters disagree with the firing log")
        elif r["rule_swaps"] != 0:
            fail(f"rule_swaps {r['rule_swaps']} in an arm without AO")
    return bad


def control_failures(name: str, job: dict, rec: dict) -> list[str]:
    """Section 5.2: every game row and every blind-stream row equal to shop13's recorded cell."""
    bad = []
    mine, theirs = {int(r["seed"]): r for r in job.get("rows", [])}, {int(r["seed"]): r for r in rec.get("rows", [])}
    bm, bt = by_seed(job.get("blinds", [])), by_seed(rec.get("blinds", []))
    for s in PANEL:
        if canonical(mine.get(s)) != canonical(theirs.get(s)):
            keys = sc.differing_keys(mine.get(s), theirs.get(s))
            bad.append(f"{name} deal {s}: game row differs from shop13's recorded cell in {keys}")
        if canonical(bm.get(s, [])) != canonical(bt.get(s, [])):
            bad.append(f"{name} deal {s}: blind-stream rows differ from shop13's recorded cell")
    return bad


def prefix_failures(name: str, job: dict, ctrl: dict, deals) -> list[str]:
    """Sections 5.3 and 8 (S3): a game without an OH step equals its control in every blind row and in every game-row
    field both rows carry; a game with OH steps equals it in the first `blinds_done` blind rows of its first OH step."""
    bad = []
    logs = by_seed(job.get("oh_log", []))
    mine, theirs = by_seed(job.get("blinds", [])), by_seed(ctrl.get("blinds", []))
    rows, crows = {int(r["seed"]): r for r in job.get("rows", [])}, {int(r["seed"]): r for r in ctrl.get("rows", [])}
    for s in deals:
        x, y, lg = mine.get(s, []), theirs.get(s, []), logs.get(s, [])
        if not lg:
            if canonical(x) != canonical(y):
                bad.append(f"{name} deal {s}: no OH step but the blind rows differ from the control's")
            r, c = rows.get(s), crows.get(s)
            if r is None or c is None:
                bad.append(f"{name} deal {s}: game row missing ({'new' if r is None else 'control'})")
                continue
            diff = sorted(k for k in set(r) & set(c) if canonical(r[k]) != canonical(c[k]))
            if diff:
                bad.append(f"{name} deal {s}: no OH step but the game row differs from the control's in {diff}")
            continue
        n = int(min(lg, key=lambda e: int(e["step"]))["blinds_done"])
        if n < 0 or len(x) < n or len(y) < n:
            bad.append(f"{name} deal {s}: prefix of {n} blind rows not available ({len(x)} new, {len(y)} control)")
        elif canonical(x[:n]) != canonical(y[:n]):
            i = next(i for i in range(n) if canonical(x[i]) != canonical(y[i]))
            bad.append(f"{name} deal {s}: blind row {i + 1} of the {n} before OH's first step differs from the control's")
    return bad


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    s13path, epath = resolve(a.shop13_results), resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [PANEL.start, PANEL.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "shop13_results": {"path": rel(s13path), "sha256": None}, "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        shop13, sha = load_shop13(s13path)
        out["shop13_results"]["sha256"] = sha
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells()):
            raise Refused(f"{rel(epath)}: cells are not the twelve cells")
    except Refused as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, shop13, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def validity_doc(jobs: list[dict], shop13: dict, expected: dict, out: dict) -> tuple[dict, list[str]]:
    """Fills `out` (the validity JSON) from the jobs; (out, text lines)."""
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        for arm in ARMS:
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident = job.get("identity")
            try:
                b = basic_failures(n, job, PANEL)
                if arm in CONTROL_ARMS:
                    b += s11.accounting_failures(n, job, PANEL)
                    b += control_failures(n, job, recorded(shop13, k, arm))
                else:
                    b += oh_accounting_failures(n, job)
                    b += prefix_failures(n, job, cells[cell(k, BASE[arm])], PANEL)
            except (KeyError, TypeError, ValueError) as e:
                b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
            b += sc.identity_mismatch(n, ident, expected.get(n))
            rows = job.get("rows", [])
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                               "games": len(rows), "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident),
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}")
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity (deals {PANEL.start}..{PANEL.stop - 1}, {len(all_cells())} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def load_validity(path: Path, shop13_path: Path) -> dict:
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
    if sorted(V.get("cells", {})) != sorted(all_cells()):
        bad.append("validity JSON does not hold exactly the twelve cells")
    _, sha = load_shop13(shop13_path)
    if sha != (V.get("shop13_results") or {}).get("sha256"):
        bad.append("the shop13 results file is not the one validity read")
    if bad:
        raise Refused(bad)
    return V


def read_bound(paths: list[str], V: dict):
    return s11.read_bound(paths, V)


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    try:
        V = load_validity(resolve(a.validity), resolve(a.shop13_results))
        ps, raw, hashes = read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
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
    new = [r for r in results if r["arm"] in NEW_ARMS]       # the controls are shop13's recorded rows already
    out = rsp.record(new, th, a.entry, out=resolve(a.data_out))
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(new)} new cells (OHAO, OH) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def gate(changed_games: dict[int, int], minimum: int = GATE_MIN) -> bool:
    return sorted(changed_games) == list(COPIES) and all(n >= minimum for n in changed_games.values())


def verdict(lower: float, upper: float, gate_ok: bool, n_copies: int) -> str:
    return s11.verdict(lower, upper, gate_ok, n_copies)


CONTRASTS = (("P", "OHAO", "AO", "primary: OH with AO against shop13's recorded AO"),
             ("OH_A", "OH", "A", "descriptive: OH without AO against shop13's recorded A"),
             ("AO_OH", "OHAO", "OH", "descriptive: AO with OH"))


def compute(v: dict[str, list[np.ndarray]], changed_games: dict[int, int], deals: list[int]) -> dict:
    out = {label: {"x": x, "y": y, "what": what, **s11.contrast(v[x], v[y], deals)} for label, x, y, what in CONTRASTS}
    ok = gate(changed_games)
    out["gate"] = {"min": GATE_MIN, "changed_games": {str(k): n for k, n in sorted(changed_games.items())}, "met": ok}
    out["verdict"] = verdict(out["P"]["lower"], out["P"]["upper"], ok, len(v["OHAO"]))
    return out


def early_blinds(job: dict, deals) -> np.ndarray:
    """Per deal the blind-stream rows with ante <= 4 and outcome `beaten`."""
    b = by_seed(job.get("blinds", []))
    return np.array([sum(1 for r in b.get(s, []) if int(r["ante"]) <= EARLY_ANTE and r["outcome"] == "beaten")
                     for s in deals], dtype=float)


def oh_components(job: dict) -> dict:
    rows, logs = job.get("rows", []), by_seed(job.get("oh_log", []))
    kinds = collections.Counter(e["kind"] for e in job.get("oh_log", []))
    first = [min(lg, key=lambda e: int(e["step"])) for lg in logs.values() if lg]
    return {"games_changed": sum(1 for r in rows if int(r["oh_changed_firings"]) > 0),
            "games_xmult_buy": sum(1 for lg in logs.values() if any(e["kind"] == "buy_xmult" for e in lg)),
            "games_sell_then_buy": sum(1 for lg in logs.values() if any(e["kind"] == "sell" for e in lg)),
            "games_planet_buy": sum(1 for lg in logs.values() if any(e["kind"] == "buy_planet" for e in lg)),
            "steps_by_kind": dict(sorted(kinds.items())),
            "keys_bought": dict(collections.Counter(e["key"] for e in job.get("oh_log", [])
                                                    if e["kind"] == "buy_xmult").most_common()),
            "keys_sold": dict(collections.Counter(e["key"] for e in job.get("oh_log", [])
                                                  if e["kind"] == "sell").most_common()),
            "sell_how": dict(collections.Counter(e["how"] for e in job.get("oh_log", []) if e["kind"] == "sell")),
            "first_change_ante": {str(a): n for a, n in sorted(collections.Counter(int(e["ante"]) for e in first).items())},
            "skips": {s: sum(int(r[f"oh_skip_{s}"]) for r in rows) for s in ("bootstraps", "slots", "money", "guard")},
            "firings": sum(int(r["oh_firings"]) for r in rows)}


def action_shares(job: dict) -> dict:
    """Shop-phase action counts and shares, the agent's (rule != "OH") and OH's apart; dollars at NextRound exits."""
    ev = [e for e in job.get("events", []) if e.get("phase") == "shop"]
    out = {}
    for who, sel in (("agent", [e for e in ev if e.get("rule") != "OH"]), ("oh", [e for e in ev if e.get("rule") == "OH"])):
        c = collections.Counter(e["action"] for e in sel)
        n = max(1, sum(c.values()))
        out[who] = {a: {"n": m, "share": round(m / n, 4)} for a, m in sorted(c.items())}
    exits = [int(e["dollars"]) for e in ev if e["action"] == "NextRound"]
    out["dollars_at_exit_mean"] = float(np.mean(exits)) if exits else None
    return out


def readout(a, inputs: dict) -> dict:
    s13path = resolve(a.shop13_results)
    V = load_validity(resolve(a.validity), s13path)
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    shop13, sha = load_shop13(s13path)
    inputs[rel(s13path)] = sha
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]])
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v: dict[str, list[np.ndarray]] = {arm: [] for arm in ARMS}
    jobs_of: dict[str, dict] = {}
    for k in COPIES:
        for arm in ARMS:
            n = cell(k, arm)
            j = cells[n] if arm in NEW_ARMS else recorded(shop13, k, arm)
            b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            bad += s10.coverage(n, list(b), PANEL)
            if arm in NEW_ARMS:
                if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                    bad.append(f"{n}: identity differs from the validated cell's")
                if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
                    bad.append(f"{n}: per-deal blinds differ from the validated cell")
            v[arm].append(np.array([b.get(s, np.nan) for s in deals]))
            jobs_of[n] = j
    if bad:
        raise Refused(bad)
    changed = {k: sum(1 for r in cells[cell(k, "OHAO")]["rows"] if int(r["oh_changed_firings"]) > 0) for k in COPIES}
    R = compute(v, changed, deals)
    R["early"] = {arm: {"means": [float(early_blinds(jobs_of[cell(k, arm)], deals).mean()) for k in COPIES]}
                  for arm in ARMS}
    R["early"]["P_early"] = s11.contrast([early_blinds(jobs_of[cell(k, "OHAO")], deals) for k in COPIES],
                                         [early_blinds(jobs_of[cell(k, "AO")], deals) for k in COPIES], deals)
    R["components"] = {cell(k, arm): oh_components(cells[cell(k, arm)]) for k in COPIES for arm in NEW_ARMS}
    R["shares"] = {n: action_shares(j) for n, j in jobs_of.items()}
    R["diagnostics"] = {n: s11.diagnostics(j) for n, j in jobs_of.items()}
    return R


def text(R: dict) -> list[str]:
    lines = []
    for label, *_ in CONTRASTS:
        c = R[label]
        lines.append(f"{label} = {c['x']} minus {c['y']} ({c['what']}), deal-paired, blinds beaten")
        for p in c["copies"]:
            lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                         f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']} "
                         f"(new {p['wins_new']}, lost {p['wins_lost']})")
        lines.append(f"   D (copies-mean per deal, {len(PANEL)} deals): {fmt(c['D'], c['h'])}")
    g = R["gate"]
    lines.append(f"Exposure gate (P): OHAO games with an OH change per copy {g['changed_games']} (minimum {g['min']}): "
                 f"{'MET' if g['met'] else INADEQUATE}")
    lines.append(f"VERDICT (P, OHAO vs AO): {R['verdict']}" + (" (subject to the loophole review)" if R["verdict"] == HELPS
                                                               else ""))
    pe = R["early"]["P_early"]
    lines.append(f"Antes 1-4 blinds (descriptive): OHAO - AO D {fmt(pe['D'], pe['h'])}; per arm copy means "
                 + "; ".join(f"{arm} {[round(x, 3) for x in R['early'][arm]['means']]}" for arm in ARMS))
    lines.append("OH components (descriptive):")
    for n, c in R["components"].items():
        lines.append(f"   {n}: {json.dumps(c, sort_keys=True)}")
    lines.append("Diagnostics (counts, no CIs):")
    for n, d in R["diagnostics"].items():
        lines.append(f"   {n}: games {d['games']}, wins {d['wins']}, 18+ blinds {d['games_18plus']}, mean steps "
                     f"{d['mean_steps']:.0f}, final ante {d['final_ante']}; loophole {d['loophole']}")
        sh = R["shares"][n]
        lines.append(f"      shop actions agent {sh['agent']}; OH {sh['oh']}; dollars at exits {sh['dollars_at_exit_mean']}")
    lines.append("The intervals are 1.96 x sd / sqrt(300) over deals: deal uncertainty, conditional on these three copies.")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop14 readout: OH (owner habits) on the shop13c finals (obs v2), panel 100000-100299, greedy"]
    try:
        R = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(lines + ["NO READOUT"]))
        return 1
    lines += text(R)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ smoke-report
def smoke_summary(data: dict, pre: dict | None = None) -> tuple[dict, list[str], list[str]]:
    """(summary, text lines, failures) of a smoke results document; `pre` the same arms A / AO on the pre-build commit."""
    deals = range(data["seed_offset"], data["seed_offset"] + data["n"])
    jobs = {j["arm"]: j for j in data["results"]}
    S, lines, bad = {}, [], []
    for arm, j in jobs.items():
        n = sc.cell_name(j["agent"], arm)
        b = basic_failures(n, j, deals)
        b += oh_accounting_failures(n, j) if arm in NEW_ARMS else s11.accounting_failures(n, j, deals)
        bad += b
        s = {"games": len(j["rows"]), "seconds_per_game": j["seconds"] / max(1, len(j["rows"])),
             "mean_blinds": float(np.mean([r["blinds"] for r in j["rows"]])), "failures": len(b)}
        if arm in NEW_ARMS:
            s["oh"] = oh_components(j)
            s["bau_legal"] = dict(collections.Counter(e["bau_legal"] for e in j.get("oh_log", [])
                                                      if e["kind"] == "buy_planet"))
        S[arm] = s
        lines.append(f"{n}: {json.dumps(s, sort_keys=True)}")
    for new, base in BASE.items():
        if new in jobs and base in jobs:
            p = prefix_failures(sc.cell_name(jobs[new]["agent"], new), jobs[new], jobs[base], deals)
            bad += p
            rows = {int(r["seed"]): r for r in jobs[base]["rows"]}
            div = [int(r["seed"]) for r in jobs[new]["rows"]
                   if canonical(r["blinds"]) != canonical(rows[int(r["seed"])]["blinds"])]
            S[f"{new}_vs_{base}"] = {"prefix_failures": len(p), "games_blinds_differ": len(div), "deals": div}
            lines.append(f"prefix {new} vs {base}: {'PASS' if not p else 'FAIL'}; games whose blinds differ {len(div)} "
                         f"of {len(jobs[new]['rows'])}")
    if pre is not None:
        pj = {j["arm"]: j for j in pre["results"]}
        for arm in CONTROL_ARMS:
            if arm in jobs and arm in pj:
                same_rows = canonical(sorted(jobs[arm]["rows"], key=lambda r: r["seed"])) == \
                    canonical(sorted(pj[arm]["rows"], key=lambda r: r["seed"]))
                same_blinds = canonical(jobs[arm]["blinds"]) == canonical(pj[arm]["blinds"])
                same_id = canonical(jobs[arm]["identity"]) == canonical(pj[arm]["identity"])
                S[f"{arm}_vs_pre"] = {"rows_equal": same_rows, "blinds_equal": same_blinds, "identity_equal": same_id}
                lines.append(f"arm {arm} vs the pre-build commit: rows {'EQUAL' if same_rows else 'DIFFER'}, blind stream "
                             f"{'EQUAL' if same_blinds else 'DIFFER'}, identity {'EQUAL' if same_id else 'DIFFER'}")
                if not (same_rows and same_blinds and same_id):
                    bad.append(f"arm {arm} differs from the pre-build commit")
    lines += [f"FAIL {b}" for b in bad[:40]] + [f"smoke checks: {'PASS' if not bad else 'FAIL'}"]
    return S, lines, bad


def cmd_smoke_report(a) -> int:
    data = json.loads(resolve(a.results).read_text())
    pre = json.loads(resolve(a.pre).read_text()) if a.pre else None
    S, lines, bad = smoke_summary(data, pre)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(S), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def s13(s):
        s.add_argument("--shop13-results", default=str(DEFAULT_SHOP13), help="shop13's panel results.json (pinned)")

    s = sub.add_parser("verify-pins")
    s13(s)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s13(s)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--json-out", required=True)
    s13(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=DEFAULT_ENTRY)
    s13(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out", required=True)
    s13(s)
    s = sub.add_parser("smoke-report")
    s.add_argument("--results", required=True)
    s.add_argument("--pre", default=None, help="the same smoke's arms A / AO played at the pre-build commit")
    s.add_argument("--json-out", default=None)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout, "smoke-report": cmd_smoke_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
