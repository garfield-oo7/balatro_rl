"""shop16 evaluation side (notes/decisions/rust_port/shop16_plan.md sections 3-6 and 8; owner_questions.md Round 17; Sol
plan r1): pins, the six expected identities, validity of the panel (the AO rerun against shop13's record, prefix
identity against AO, OSAO against shop15's recorded FSAO up to the first owner-only rejection, accounting), recording
the OSAO cells, the readout (one primary at 95% with the exposure gate, descriptives, the Obelisk tracking line), the
Obelisk line on recorded data folders, the smoke report and the calibration report. Plays nothing, trains nothing,
never calls git. `verify-pins` and `expected` need the engine; `record` needs it to write rows; the rest read JSON or
CSV only. Built on `shop15_check` and `shop14_check` (their accounting, prefix, control and component checks).

    shop16_check.py verify-pins        [--shop13-results S13.json]
    shop16_check.py expected           --out out/E16.json [--shop13-results S13.json]
    shop16_check.py validity           --results R.json --expected out/E16.json --json-out V.json
                                       [--shop13-results S13.json] [--shop15-results S15.json]
    shop16_check.py record             --validity V.json --results R.json --data-out data/jackdaw_0.2.3 [--entry E]
    shop16_check.py readout            --validity V.json --results R.json --out READOUT.json [--per-seed CSV]
    shop16_check.py obelisk            --arms AO FSAO [--data data/jackdaw_0.2.3] [--compare FILE] [--out TXT]
    shop16_check.py smoke-report       --results SMOKE/results.json --shop14 S14/results.json --shop15 S15/results.json
                                       [--json-out S.json]
    shop16_check.py calibration-report --results CAL/results.json [--json-out C.json]

**Cells.** Agents `shop13c_sK+ov2` (K = 1-3) on the new arm OSAO (OH variant O with AO) and the control AO (rerun): six
cells. shop13's recorded AO comes from shop13's panel results.json (pinned, `shop14_check.load_shop13`); shop15's
recorded FSAO from shop15's panel results.json (pinned, `load_shop15`); shop14's recorded OHAO from per_seed.csv.

**expected.** AO equals shop13's recorded AO identity of the same copy exactly; OSAO without its `oh` block equals it
too, and its `oh` block is `owner_habits_rule.config("O")`. Writes E16.json.

**validity (sections 5 and 8).** Per cell deals 100000-100299 once, masked_taken 0, no dead end, one game_end row per
deal, none truncated, identity equal to E16. AO: `shop11_check.accounting_failures` and every game row and blind-stream
row equal to shop13's recorded AO. OSAO: `shop14_check.oh_accounting_failures` (engine steps = agent steps + AO swaps +
rule steps; rule steps = log rows = component sum; no rule step at or after the last step), prefix identity against
the AO cell of the same copy (`shop14_check.prefix_failures`), the owner log (`owner_log_failures`: each row's outcome
recomputed from its deck count, `oh_owner_rejects` = its rejection rows) and the FSAO control (`fsao_failures`): on a
game with no owner-only rejection every FSAO game-row field, every blind row and every oh_log row equal shop15's FSAO
game (only the O-only fields `oh_owner_rejects`, `oh_pending_nonempty` are extra); on a game with one, the completed
blind rows up to the first rejection's `blinds_done` and the oh_log rows before its step are equal.

**readout (section 4).** Blinds beaten, deal-paired, copies-mean per deal over the 300 deals. One primary P_OSAO =
OSAO minus shop13's recorded AO, k = 1, 95% (z 1.96), verdict HELPS (gate met, three copies, lower > 0; subject to the
loophole review) / HURTS (upper < 0) / NO MEASURED READING; INADEQUATE EXPOSURE when any copy has fewer than 30 games
with a rule step. k = 1 is a within-pass nominal exploratory interval on a reused panel, not campaign-wide coverage;
confirmation needs fresh deals. Descriptive (95%): OSAO - FSAO (shop15 recorded), OSAO - OHAO (shop14 recorded), Antes
1-4, wins and 18+, components, owner-only rejections by key, Baron deck tests (fit / not fit), pending-list snapshots,
Baseball Card holding, and the Obelisk tracking line for AO, FSAO and OSAO.

**Obelisk tracking line** (`obelisk_lines`; shop15/results/obelisk_tracking.txt, Sol shop15 eval r1 finding 5). Per
blind, Obelisk is held when `j_obelisk` is on the blind's entry board. Per game the hand-type counts run over the
non-null hand rows in order; a hand "is the most played" (resets Obelisk) when no other hand type's count before it is
at least its own count plus one; the lead is the top minus the second count before the hand. Pooled per arm over the
copies: games holding, Obelisk hands at Antes 1-8, the reset share, the reset share of the hands without Obelisk at the
antes with Obelisk hands ("same antes without"), lead >= 6 and >= 10 shares. Per copy: games, and hands / reset / lead
shares at Antes 1-5 and 6+. Board xMult: every `j_obelisk` on every blind's entry and end board, its ability x_mult
(n, mean, share >= 2). `obelisk` runs it on recorded data folders and compares with the shop15 file.

**smoke-report.** OH and OHAO equal shop14's smoke, PAO XAO FAO FSAO (and AO) equal shop15's smoke (rows, blind
stream, oh_log, identity); OSAO: basic checks, accounting, prefix against AO, owner log, the FSAO control against this
smoke's FSAO, counts, seconds per game.

**calibration-report.** Calibration deals (900000+), arms AO FSAO OSAO x three copies: per copy changed games; OSAO vs
FSAO per copy the deals whose rule-action trace differs and those whose blinds differ; the FSAO control; OSAO's (and
FSAO's) sd over deals of the copies-mean of (arm - AO) and the 95% forecast half-width 1.96 x sd / sqrt(300); owner
rejections by key; Baron deck tests; pending-list snapshots; the Obelisk line of the three arms. Records nothing.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop15_check as s15  # noqa: E402

COPIES = s14.COPIES
NEW_ARMS = ("OSAO",)
CONTROL_ARMS = ("AO",)
ARMS = (*NEW_ARMS, *CONTROL_ARMS)
VARIANT = {"OSAO": "O"}
SHOP14_SMOKE_ARMS = ("OH", "OHAO")
SHOP15_SMOKE_ARMS = ("PAO", "XAO", "FAO", "FSAO", "AO")
PANEL = s14.PANEL
PANEL_N = len(PANEL)
GATE_MIN = 30
K_PRIMARIES = 1
Z95 = 1.96
PER_SEED = s15.PER_SEED
NOTES = ROOT / "notes" / "decisions" / "rust_port"
SHOP15_RESULTS_PIN = NOTES / "shop15" / "results" / "out" / "results.sha256"
SHOP15_RESULTS_SHA256 = "74c7510ae194cc5b8c77c17bb03b3f5737a1e39558a1a0ada925aecf0d4cc16d"
DEFAULT_SHOP15 = Path.home() / "jru" / "shop15_run" / "out" / "panel" / "results.json"
OBELISK_FILE = NOTES / "shop15" / "results" / "obelisk_tracking.txt"
O_ONLY_ROW_FIELDS = ("oh_owner_rejects", "oh_pending_nonempty")
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop16_check expected", "shop16_check validity", "shop16_check readout"
DEFAULT_ENTRY = "shop16 owner-fit OSAO"
HELPS, HURTS, NMR, INADEQUATE = s11.HELPS, s11.HURTS, s11.NMR, s11.INADEQUATE
CAVEAT = ("k = 1 is a within-pass nominal exploratory interval on a reused panel (shop14's and shop15's panel results "
          "were seen), not campaign-wide coverage; confirmation needs fresh deals (fresh copies alone would show "
          "replication on this panel only).")
OBELISK = "j_obelisk"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
agent, model_path, strip_oh, by_seed = s14.agent, s14.model_path, s14.strip_oh, s14.by_seed
load_shop13, recorded = s14.load_shop13, s14.recorded
half, contrast, gate, changed_games = s15.half, s15.contrast, s15.gate, s15.changed_games


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in ARMS]


# ------------------------------------------------------------------------------------------------ shop15 FSAO input
def load_shop15(path: Path) -> tuple[dict[int, dict], str]:
    """({copy: FSAO job} of shop15's panel results.json, its sha256); Refused when the file is missing, off its pin
    (SHOP15_RESULTS_SHA256 and the line of shop15/results/out/results.sha256) or lacks a job (or holds one twice)."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"shop15 results {rel(path)}: not found")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pinned = [ln.split()[0] for ln in SHOP15_RESULTS_PIN.read_text().splitlines()
              if ln.strip().endswith("panel/results.json")]
    if sha != SHOP15_RESULTS_SHA256 or pinned != [SHOP15_RESULTS_SHA256]:
        raise Refused(f"shop15 results {rel(path)}: sha256 {sha[:16]} is not the pinned {SHOP15_RESULTS_SHA256[:16]}")
    jobs = json.loads(raw)["results"]
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = [f"shop15 results: {n} jobs {x}" for k in COPIES if (n := got[(x := (agent(k), "FSAO"))]) != 1]
    if bad:
        raise Refused(bad)
    return {k: next(j for j in jobs if (j.get("agent"), j.get("arm")) == (agent(k), "FSAO")) for k in COPIES}, sha


# ------------------------------------------------------------------------------------------------ verify-pins
def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    bad = s14.pins_failures(resolve(a.shop13_results), seen)
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def expected_failures(cells: dict, shop13: dict, oh_config) -> list[str]:
    bad = []
    for k in COPIES:
        base = recorded(shop13, k, "AO").get("identity")
        bad += sc.identity_mismatch(cell(k, "AO"), cells[cell(k, "AO")], base)
        for arm in NEW_ARMS:
            n = cell(k, arm)
            if canonical(cells[n].get("oh")) != canonical(oh_config(VARIANT[arm])):
                bad.append(f"{n}: oh block is not owner_habits_rule.config({VARIANT[arm]!r})")
            if canonical(strip_oh(cells[n])) != canonical(base):
                bad.append(f"{n}: identity without oh differs from the recorded AO cell's in "
                           f"{sc.differing_keys(strip_oh(cells[n]), base)}")
    return bad


def cmd_expected(a) -> int:
    import owner_habits_rule as ohr
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    try:
        shop13, sha = load_shop13(resolve(a.shop13_results))
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nexpected: nothing written")
        return 1
    bad = [f"ARMS[{arm}] is {rss.ARMS[arm]!r}" for arm in NEW_ARMS
           if rss.ARMS[arm] != dict(scripted=False, money=False, oh=VARIANT[arm], ao=True)]
    cells = {}
    for k in COPIES:
        path, flags = rsp.agent_row(agent(k))
        if path != model_path(k):
            bad.append(f"{agent(k)}: registry model {path} is not {model_path(k)}")
            continue
        for arm in ARMS:
            cells[cell(k, arm)] = rsp.identity(path, flags, arm)
    bad += [] if bad else expected_failures(cells, shop13, ohr.config)
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells, "shop13_results_sha256": sha}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells")
    return 0


# ------------------------------------------------------------------------------------------------ owner checks
def rejections(job: dict) -> dict[int, list[dict]]:
    """Per deal the owner-only rejections (owner log rows with owner_fit 0), in log order."""
    out: dict[int, list[dict]] = collections.defaultdict(list)
    for e in job.get("oh_owner_log", []):
        if int(e["owner_fit"]) == 0:
            out[int(e["seed"])].append(e)
    return out


def owner_log_failures(name: str, job: dict) -> list[str]:
    """Each owner-log row's outcome recomputed from its key and deck count; `oh_owner_rejects` = its rejection rows;
    `oh_pending_nonempty` <= firings."""
    import owner_habits_rule as ohr
    bad = []
    for e in job.get("oh_owner_log", []):
        want = (ohr.baron_fits(int(e["deck_cards"]), int(e["kings"])) if e["key"] == ohr.BARON
                else False if e["key"] in ohr.OWNER_NEVER else None)
        if want is None or int(e["owner_fit"]) != int(want):
            bad.append(f"{name} deal {e['seed']}: owner log row {e['key']} owner_fit {e['owner_fit']} (deck "
                       f"{e['deck_cards']}, Kings {e['kings']}) is not the rule's")
    rej = rejections(job)
    for r in job.get("rows", []):
        s = int(r["seed"])
        if int(r["oh_owner_rejects"]) != len(rej.get(s, [])):
            bad.append(f"{name} deal {s}: oh_owner_rejects {r['oh_owner_rejects']}, owner log rejections "
                       f"{len(rej.get(s, []))}")
        if int(r["oh_pending_nonempty"]) > int(r["oh_firings"]):
            bad.append(f"{name} deal {s}: oh_pending_nonempty above the firings")
    return bad


def fsao_failures(name: str, job: dict, fs: dict, deals) -> tuple[list[str], dict]:
    """Section 5.4 / Sol S5: OSAO `job` against FSAO `fs` (shop15's recorded cell of the same copy, or a calibration /
    smoke FSAO job). Returns (failures, counts)."""
    bad = []
    rej = rejections(job)
    mine, theirs = {int(r["seed"]): r for r in job.get("rows", [])}, {int(r["seed"]): r for r in fs.get("rows", [])}
    bm, bt = by_seed(job.get("blinds", [])), by_seed(fs.get("blinds", []))
    lm, lt = by_seed(job.get("oh_log", [])), by_seed(fs.get("oh_log", []))
    n_equal = n_prefix = 0
    for s in deals:
        r, f = mine.get(s), theirs.get(s)
        if r is None or f is None:
            bad.append(f"{name} deal {s}: game row missing ({'OSAO' if r is None else 'FSAO'})")
            continue
        if not rej.get(s):
            n_equal += 1
            diff = sorted(k for k in f if canonical(r.get(k)) != canonical(f[k]))
            extra = sorted(k for k in r if k not in f and k not in O_ONLY_ROW_FIELDS)
            if diff or extra:
                bad.append(f"{name} deal {s}: no owner-only rejection but the game row differs from FSAO's in "
                           f"{diff + extra}")
            if canonical(bm.get(s, [])) != canonical(bt.get(s, [])):
                bad.append(f"{name} deal {s}: no owner-only rejection but the blind rows differ from FSAO's")
            if canonical(lm.get(s, [])) != canonical(lt.get(s, [])):
                bad.append(f"{name} deal {s}: no owner-only rejection but the oh_log rows differ from FSAO's")
            continue
        n_prefix += 1
        first = min(rej[s], key=lambda e: int(e["step"]))
        n, step = int(first["blinds_done"]), int(first["step"])
        x, y = bm.get(s, []), bt.get(s, [])
        if n < 0 or len(x) < n or len(y) < n:
            bad.append(f"{name} deal {s}: prefix of {n} blind rows not available ({len(x)} OSAO, {len(y)} FSAO)")
        elif canonical(x[:n]) != canonical(y[:n]):
            bad.append(f"{name} deal {s}: a blind row of the {n} before the first owner-only rejection differs from FSAO's")
        px = [e for e in lm.get(s, []) if int(e["step"]) < step]
        py = [e for e in lt.get(s, []) if int(e["step"]) < step]
        if canonical(px) != canonical(py):
            bad.append(f"{name} deal {s}: the oh_log rows before the first owner-only rejection (step {step}) differ "
                       f"from FSAO's")
    return bad, {"games_no_rejection_equal_checked": n_equal, "games_prefix_checked": n_prefix}


def owner_counts(job: dict) -> dict:
    """Owner-only rejections by key, Baron deck tests (fit / not fit), games with a rejection, pending snapshots."""
    log = job.get("oh_owner_log", [])
    rows = job.get("rows", [])
    return {"owner_rejects_by_key": dict(sorted(collections.Counter(e["key"] for e in log
                                                                    if int(e["owner_fit"]) == 0).items())),
            "games_with_owner_reject": len(rejections(job)),
            "baron_tests": {"fit": sum(1 for e in log if e["key"] == "j_baron" and int(e["owner_fit"]) == 1),
                            "not_fit": sum(1 for e in log if e["key"] == "j_baron" and int(e["owner_fit"]) == 0)},
            "baron_deck_tests_deck_lt_52": sum(1 for e in log if e["key"] == "j_baron" and int(e["deck_cards"]) < 52),
            "baron_deck_tests_kings_ge_5": sum(1 for e in log if e["key"] == "j_baron" and int(e["kings"]) >= 5),
            "owner_tests_pending_nonempty": sum(1 for e in log if int(e["pending"]) > 0),
            "firings_pending_nonempty": sum(int(r.get("oh_pending_nonempty", 0)) for r in rows),
            "firings": sum(int(r.get("oh_firings", 0)) for r in rows)}


def components(job: dict) -> dict:
    c = s15.components(job)
    c["owner_rejects"] = sum(int(r.get("oh_owner_rejects", 0)) for r in job.get("rows", []))
    return c


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict], arms=ARMS) -> tuple[dict[str, dict], list[str]]:
    return s15.structure(jobs, arms)


def validity_doc(jobs: list[dict], shop13: dict, shop15: dict, expected: dict, out: dict) -> tuple[dict, list[str]]:
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        for arm in ARMS:
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident = job.get("identity")
            extra = {}
            try:
                b = s14.basic_failures(n, job, PANEL)
                if arm in CONTROL_ARMS:
                    b += s11.accounting_failures(n, job, PANEL)
                    b += s14.control_failures(n, job, recorded(shop13, k, arm))
                else:
                    b += s14.oh_accounting_failures(n, job)
                    b += s14.prefix_failures(n, job, cells[cell(k, "AO")], PANEL)
                    b += owner_log_failures(n, job)
                    f, extra = fsao_failures(n, job, shop15[k], PANEL)
                    b += f
                    extra["owner"] = owner_counts(job)
            except (KeyError, TypeError, ValueError) as e:
                b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
            b += sc.identity_mismatch(n, ident, expected.get(n))
            rows = job.get("rows", [])
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                               "games": len(rows), "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident), **extra,
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}"
                         + (f"; FSAO control: {extra['games_no_rejection_equal_checked']} games equal throughout, "
                            f"{extra['games_prefix_checked']} up to the first owner-only rejection" if extra else ""))
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity (deals {PANEL.start}..{PANEL.stop - 1}, {len(all_cells())} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    s13path, s15path, epath = resolve(a.shop13_results), resolve(a.shop15_results), resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [PANEL.start, PANEL.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "shop13_results": {"path": rel(s13path), "sha256": None},
           "shop15_results": {"path": rel(s15path), "sha256": None}, "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        shop13, sha = load_shop13(s13path)
        out["shop13_results"]["sha256"] = sha
        shop15, sha15 = load_shop15(s15path)
        out["shop15_results"]["sha256"] = sha15
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells()):
            raise Refused(f"{rel(epath)}: cells are not the six cells")
    except Refused as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, shop13, shop15, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, shop13_path: Path, shop15_path: Path) -> dict:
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
        bad.append("validity JSON does not hold exactly the six cells")
    _, sha = load_shop13(shop13_path)
    if sha != (V.get("shop13_results") or {}).get("sha256"):
        bad.append("the shop13 results file is not the one validity read")
    _, sha15 = load_shop15(shop15_path)
    if sha15 != (V.get("shop15_results") or {}).get("sha256"):
        bad.append("the shop15 results file is not the one validity read")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    try:
        V = load_validity(resolve(a.validity), resolve(a.shop13_results), resolve(a.shop15_results))
        ps, raw, hashes = s11.read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), PANEL_N, PANEL.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    new = [r for r in results if r["arm"] in NEW_ARMS]       # the AO control is shop13's recorded rows already
    out = rsp.record(new, th, a.entry, out=resolve(a.data_out))
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(new)} new cells ({' '.join(NEW_ARMS)}) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ Obelisk line
def _int(x) -> int:
    if isinstance(x, bool):
        return int(x)
    return int(float(x))


def _board(x) -> list[dict]:
    if isinstance(x, list):
        return x
    return json.loads(x or "[]")


def _held(b: dict) -> bool:
    return any(j.get("key") == OBELISK for j in _board(b["entry_board"]))


def obelisk_stats(blinds: list[dict], hands: list[dict]) -> dict:
    """One copy's per-hand Obelisk readings (module docstring): hands as (ante, held, reset, lead), held games, and the
    board xMult readings. `blinds` / `hands`: the recorder's streams (JSON jobs or CSV rows), hands in play order."""
    held = {(_int(b["seed"]), _int(b["blind_no"])): _held(b) for b in blinds}
    games = {s for (s, _), h in held.items() if h}
    cnt: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
    out = []
    for h in hands:
        if _int(h["null"]):
            continue
        s, ht = _int(h["seed"]), str(h["hand_type"])
        c = cnt[s]
        counts = sorted(c.values(), reverse=True)
        top = counts[0] if counts else 0
        second = counts[1] if len(counts) > 1 else 0
        reset = not any(v >= c[ht] + 1 for k, v in c.items() if k != ht)
        out.append((_int(h["ante"]), held.get((s, _int(h["blind_no"])), False), reset, top - second))
        c[ht] += 1
    xm = [float((j.get("ability") or {}).get("x_mult", 1)) for b in blinds for side in ("entry_board", "end_board")
          for j in _board(b[side]) if j.get("key") == OBELISK]
    return {"hands": out, "games": len(games), "xmult": xm}


def _share(n: int, d: int) -> str:
    return f"{n / d:.2f}" if d else "n/a"


def obelisk_lines(arm: str, per_copy: dict[int, dict], label=None) -> tuple[list[str], list[str]]:
    """(the pooled line, the per-copy lines plus the xMult line) of one arm; `per_copy` {copy: obelisk_stats}."""
    label = label or (lambda k: cell(k, arm))
    allh = [h for k in sorted(per_copy) for h in per_copy[k]["hands"]]
    held = [h for h in allh if h[1]]
    antes = {a for a, *_ in held if 1 <= a <= 8}
    hn = [h for h in held if 1 <= h[0] <= 8]
    without = [h for h in allh if not h[1] and h[0] in antes]
    games = sum(per_copy[k]["games"] for k in per_copy)
    pooled = (f"shop{arm}: games holding Obelisk {games} ({len(per_copy)} copies); Obelisk hands {len(hn)}; most-played "
              f"{_share(sum(h[2] for h in hn), len(hn))} (same antes without {_share(sum(h[2] for h in without), len(without))}); "
              f"lead>=6 {_share(sum(h[3] >= 6 for h in held), len(hn))}, >=10 {_share(sum(h[3] >= 10 for h in held), len(hn))}")
    lines = []
    for k in sorted(per_copy):
        parts = [f"{label(k)}: games {per_copy[k]['games']}"]
        for name, sel in (("Antes 1-5", lambda a: a <= 5), ("Ante 6+", lambda a: a >= 6)):
            b = [h for h in per_copy[k]["hands"] if h[1] and sel(h[0])]
            parts.append(f"{name}: hands {len(b)} reset {_share(sum(h[2] for h in b), len(b))} lead>=6 "
                         f"{_share(sum(h[3] >= 6 for h in b), len(b))} >=10 {_share(sum(h[3] >= 10 for h in b), len(b))}")
        lines.append(" | ".join(parts))
    xm = [x for k in sorted(per_copy) for x in per_copy[k]["xmult"]]
    lines.append(f"shop{arm} Obelisk xMult on board (entry+end readings, pooled): n {len(xm)} "
                 f"mean {(sum(xm) / len(xm)) if xm else float('nan'):.2f} share>=x2 {_share(sum(x >= 2 for x in xm), len(xm))}")
    return [pooled], lines


def _read_csv(p: Path) -> list[dict]:
    with rf.open_text(p, newline="") as f:
        return list(csv.DictReader(f))


def cmd_obelisk(a) -> int:
    """The Obelisk line on recorded data folders (shop_baseline/shop13c_sK+ov2+shop<ARM>/{blinds,hands}.csv)."""
    base = resolve(a.data) / "shop_baseline"
    pooled, rest, inputs = [], [], []
    for arm in a.arms:
        per = {}
        for k in COPIES:
            d = base / f"{agent(k)}+shop{arm}"
            per[k] = obelisk_stats(_read_csv(d / "blinds.csv"), _read_csv(d / "hands.csv"))
            inputs += [f"{rel(d / f)} {rf.content_sha256(d / f)}" for f in ("blinds.csv", "hands.csv")]
        p, r = obelisk_lines(arm, per)
        pooled += p
        rest += r
    lines = pooled + rest
    out = [f"shop16_check obelisk on recorded data folders (arms {' '.join(a.arms)}); inputs (sha256):",
           *[f"   {x}" for x in inputs], *lines]
    rc = 0
    if a.compare:
        ref = [ln.rstrip("\n") for ln in resolve(a.compare).read_text().splitlines()]
        want = [ln for ln in ref if any(ln.startswith(p) for arm in a.arms
                                        for p in (f"shop{arm}:", f"shop{arm} Obelisk", *(f"{cell(k, arm)}:" for k in COPIES)))]
        missing = [ln for ln in want if ln not in lines]
        extra = [ln for ln in lines if ln not in ref]
        ok = not missing and not extra and len(want) == len(lines)
        out += [f"compare with {rel(resolve(a.compare))} (sha256 {sha256_file(resolve(a.compare))}): "
                f"{len(want)} reference lines for these arms, {len(lines)} produced"]
        out += [f"MISSING {ln}" for ln in missing] + [f"EXTRA {ln}" for ln in extra]
        out.append(f"Obelisk reproduction: {'PASS' if ok else 'FAIL'}")
        rc = 0 if ok else 1
    text = "\n".join(out) + "\n"
    print(text, end="")
    if a.out:
        resolve(a.out).write_text(text)
    return rc


# ------------------------------------------------------------------------------------------------ readout
def verdict(lower: float, upper: float, gate_ok: bool, n_copies: int) -> str:
    return s11.verdict(lower, upper, gate_ok, n_copies)


def compute(v: dict[str, list[np.ndarray]], changed: dict[str, dict[int, int]], deals: list[int]) -> dict:
    """The primary (OSAO minus recorded AO, k = 1, z 1.96) with gate and verdict, and the descriptive contrasts
    OSAO - FSAO and OSAO - OHAO (when `v` holds them)."""
    out: dict = {"z": Z95, "k": K_PRIMARIES, "caveat": CAVEAT, "primaries": {}, "descriptive": {}}
    for arm in NEW_ARMS:
        c = contrast(v[arm], v["AO"], deals, Z95)
        ok = gate(changed[arm])
        c["gate"] = {"min": GATE_MIN, "changed_games": {str(k): n for k, n in sorted(changed[arm].items())}, "met": ok}
        c["verdict"] = verdict(c["lower"], c["upper"], ok, len(v[arm]))
        out["primaries"][f"P_{arm}"] = {"x": arm, "y": "AO (shop13 recorded)", **c}
    for label, x, y, what in (("OSAO_FSAO", "OSAO", "FSAO", "owner-fit buy filter (shop15 FSAO recorded)"),
                              ("OSAO_OHAO", "OSAO", "OHAO", "arm minus shop14's recorded OHAO")):
        if y in v:
            out["descriptive"][label] = {"x": x, "y": y, "what": what, **contrast(v[x], v[y], deals)}
    return out


def readout(a, inputs: dict) -> dict:
    s13path, s15path = resolve(a.shop13_results), resolve(a.shop15_results)
    V = load_validity(resolve(a.validity), s13path, s15path)
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = s11.read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    shop13, sha = load_shop13(s13path)
    inputs[rel(s13path)] = sha
    shop15, sha15 = load_shop15(s15path)
    inputs[rel(s15path)] = sha15
    pspath = resolve(a.per_seed)
    inputs[rel(pspath)] = sha256_file(pspath)
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]])
    if bad:
        raise Refused(bad)
    deals = list(PANEL)
    v: dict[str, list[np.ndarray]] = {arm: [] for arm in (*ARMS, "FSAO")}
    jobs_of: dict[str, dict] = {}
    for k in COPIES:
        for arm in (*ARMS, "FSAO"):
            n = cell(k, arm)
            j = cells[n] if arm in NEW_ARMS else recorded(shop13, k, arm) if arm == "AO" else shop15[k]
            b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            bad += s10.coverage(n, list(b), PANEL)
            if arm in NEW_ARMS:
                if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                    bad.append(f"{n}: identity differs from the validated cell's")
                if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
                    bad.append(f"{n}: per-deal blinds differ from the validated cell")
            v[arm].append(np.array([b.get(s, np.nan) for s in deals]))
            jobs_of[n] = j
    ohao = s15.load_ohao(pspath, deals)
    if bad:
        raise Refused(bad)
    v["OHAO"] = [ohao[k] for k in COPIES]
    return assemble(v, jobs_of, deals)


def assemble(v: dict[str, list[np.ndarray]], jobs_of: dict[str, dict], deals: list[int]) -> dict:
    """Every readout statistic from the per-arm, per-copy blinds vectors `v` (FSAO, OHAO included) and the jobs by
    cell name (AO = shop13's recorded cells, FSAO = shop15's)."""
    changed = {arm: {k: changed_games(jobs_of[cell(k, arm)]) for k in COPIES} for arm in NEW_ARMS}
    R = compute(v, changed, deals)
    arms = (*ARMS, "FSAO")
    R["early"] = {arm: {"means": [float(s15.early_blinds(jobs_of[cell(k, arm)], deals).mean()) for k in COPIES]}
                  for arm in arms}
    for arm in NEW_ARMS:
        R["early"][f"{arm}_AO"] = contrast([s15.early_blinds(jobs_of[cell(k, arm)], deals) for k in COPIES],
                                           [s15.early_blinds(jobs_of[cell(k, "AO")], deals) for k in COPIES], deals)
    R["components"] = {cell(k, arm): components(jobs_of[cell(k, arm)]) for k in COPIES for arm in NEW_ARMS}
    R["owner"] = {cell(k, arm): owner_counts(jobs_of[cell(k, arm)]) for k in COPIES for arm in NEW_ARMS}
    R["baseball"] = {n: s15.baseball(j) for n, j in jobs_of.items()}
    R["shares"] = {n: s14.action_shares(j) for n, j in jobs_of.items()}
    R["diagnostics"] = {n: s11.diagnostics(j) for n, j in jobs_of.items()}
    ob = {}
    for arm in ("AO", "FSAO", *NEW_ARMS):
        per = {k: obelisk_stats(jobs_of[cell(k, arm)].get("blinds", []), jobs_of[cell(k, arm)].get("hands", []))
               for k in COPIES}
        p, r = obelisk_lines(arm, per)
        ob[arm] = {"pooled": p, "per_copy": r}
    R["obelisk"] = ob
    return R


def contrast_lines(label: str, c: dict, primary: bool) -> list[str]:
    lines = [f"{label} = {c['x']} minus {c['y']}{' (' + c['what'] + ')' if 'what' in c else ''}, deal-paired, blinds"]
    for p in c["copies"]:
        lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])} (95%); better "
                     f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']}")
    lines.append(f"   D (copies-mean per deal, {PANEL_N} deals): {fmt(c['D'], c['h95'])} (95%"
                 + (f", z {c['z']:.2f}, k = 1)" if primary else ", descriptive)"))
    return lines


def text(R: dict) -> list[str]:
    lines = [f"Primary (k = {R['k']}, z = {R['z']:.2f}, 95%)", f"   {R['caveat']}"]
    for label, c in R["primaries"].items():
        lines += contrast_lines(label, c, True)
        g = c["gate"]
        lines.append(f"   exposure gate: games with a rule step per copy {g['changed_games']} (minimum {g['min']}): "
                     f"{'MET' if g['met'] else INADEQUATE}")
        lines.append(f"   VERDICT {label}: {c['verdict']}" + (" (subject to the loophole review)" if c["verdict"] == HELPS
                                                              else ""))
    lines.append("Descriptive contrasts (95%):")
    for label, c in R["descriptive"].items():
        lines += contrast_lines(label, c, False)
    lines.append("Antes 1-4 blinds (descriptive): per arm copy means "
                 + "; ".join(f"{arm} {[round(x, 3) for x in e['means']]}" for arm, e in R["early"].items() if "means" in e))
    for arm in NEW_ARMS:
        e = R["early"][f"{arm}_AO"]
        lines.append(f"   {arm} - AO Antes 1-4: D {fmt(e['D'], e['h95'])}")
    lines.append("Components (descriptive):")
    for n, c in R["components"].items():
        lines.append(f"   {n}: {json.dumps(c, sort_keys=True)}")
    lines.append("Owner-fit filter (owner-only rejections by key, Baron deck tests, pending-list snapshots):")
    for n, c in R["owner"].items():
        lines.append(f"   {n}: {json.dumps(c, sort_keys=True)}")
    lines.append("Baseball Card holding (games, blinds held at entry):")
    for n, b in R["baseball"].items():
        lines.append(f"   {n}: games {b['games']}, blinds {b['blinds_held']}")
    lines.append("Obelisk tracking line (standing owner item; descriptive; holding inferred from the blind's entry board; "
                 "'same antes without' pools hands at the antes represented, not a causal or ante-standardised "
                 "comparison; AO = shop13 recorded, FSAO = shop15 recorded):")
    for arm, o in R["obelisk"].items():
        lines += [f"   {x}" for x in o["pooled"]]
    for arm, o in R["obelisk"].items():
        lines += [f"   {x}" for x in o["per_copy"]]
    lines.append("Diagnostics (counts, no CIs):")
    for n, d in R["diagnostics"].items():
        lines.append(f"   {n}: games {d['games']}, wins {d['wins']}, 18+ blinds {d['games_18plus']}, mean steps "
                     f"{d['mean_steps']:.0f}, final ante {d['final_ante']}; loophole {d['loophole']}")
        sh = R["shares"][n]
        lines.append(f"      shop actions agent {sh['agent']}; rule {sh['oh']}; dollars at exits {sh['dollars_at_exit_mean']}")
    lines.append(f"Intervals over the {PANEL_N} deals: deal uncertainty, conditional on these three copies. {CAVEAT}")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop16 readout: owner-fit xMult buy filter OSAO on the shop13c finals (obs v2), panel 100000-100299, greedy"]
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
def osao_summary(n: str, j: dict, ao: dict | None, fs: dict | None, deals) -> tuple[dict, list[str]]:
    s, b = s15.new_arm_summary(n, j, ao, deals)
    b += owner_log_failures(n, j)
    s["oh"] = components(j)
    s["owner"] = owner_counts(j)
    if fs is not None:
        f, cnt = fsao_failures(n, j, fs, deals)
        b += f
        s["fsao_control"] = {**cnt, "failures": len(f)}
    s["failures"] = len(b)
    return s, b


def compare_old(arm: str, new: dict, old: dict, who: str) -> dict:
    return {"rows": s15.rows_equal(new, old), "blinds": s15.stream_equal(new, old, "blinds"),
            "oh_log": s15.stream_equal(new, old, "oh_log"),
            "identity": canonical(new["identity"]) == canonical(old["identity"])}


def smoke_summary(data: dict, shop14: dict, shop15: dict) -> tuple[dict, list[str], list[str]]:
    deals = range(data["seed_offset"], data["seed_offset"] + data["n"])
    jobs = {j["arm"]: j for j in data["results"]}
    S, lines, bad = {}, [], []
    for who, ref, arms in (("shop14", shop14, SHOP14_SMOKE_ARMS), ("shop15", shop15, SHOP15_SMOKE_ARMS)):
        old = {j["arm"]: j for j in ref["results"]}
        if (ref.get("seed_offset"), ref.get("n")) != (data["seed_offset"], data["n"]):
            bad.append(f"{who} smoke deals {ref.get('seed_offset')} n {ref.get('n')} differ from this smoke's")
        for arm in arms:
            if arm not in jobs or arm not in old:
                bad.append(f"refactor check: arm {arm} missing ({'new' if arm not in jobs else who} smoke)")
                continue
            r = compare_old(arm, jobs[arm], old[arm], who)
            S[f"{arm}_vs_{who}"] = r
            ok = all(r.values())
            lines.append(f"{'PASS' if ok else 'FAIL'} refactor check arm {arm} vs {who}'s smoke: "
                         + ", ".join(f"{k} {'EQUAL' if v else 'DIFFER'}" for k, v in r.items()))
            if not ok:
                bad.append(f"refactor check: arm {arm} differs from {who}'s smoke in {[k for k, v in r.items() if not v]}")
    for arm in NEW_ARMS:
        if arm not in jobs:
            bad.append(f"arm {arm} missing")
            continue
        j = jobs[arm]
        n = sc.cell_name(j["agent"], arm)
        s, b = osao_summary(n, j, jobs.get("AO"), jobs.get("FSAO"), deals)
        S[arm] = s
        bad += b
        lines.append(f"{'PASS' if not b else 'FAIL'} {n}: runs, provenance (identity oh block = config('O')), basic, "
                     f"accounting, prefix vs AO, owner log, FSAO control ({len(b)} failures)")
        lines.append(f"   {n}: {json.dumps(s, sort_keys=True)}")
        import owner_habits_rule as ohr
        okid = canonical(j["identity"].get("oh")) == canonical(ohr.config("O")) and \
            ("AO" not in jobs or canonical(strip_oh(j["identity"])) == canonical(jobs["AO"]["identity"]))
        lines.append(f"{'PASS' if okid else 'FAIL'} {n} identity: oh block = owner_habits_rule.config('O'), rest = AO's")
        if not okid:
            bad.append(f"{n}: identity is not AO's plus config('O')")
    S["seconds_per_game"] = {arm: j["seconds"] / max(1, len(j["rows"])) for arm, j in jobs.items()}
    lines += [f"FAIL {x}" for x in bad[:40]] + [f"smoke checks: {'PASS' if not bad else 'FAIL'}"]
    return S, lines, bad


def cmd_smoke_report(a) -> int:
    data = json.loads(resolve(a.results).read_text())
    S, lines, bad = smoke_summary(data, json.loads(resolve(a.shop14).read_text()),
                                  json.loads(resolve(a.shop15).read_text()))
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(S), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ calibration-report
def calibration(data: dict) -> tuple[dict, list[str], list[str]]:
    deals = list(range(data["seed_offset"], data["seed_offset"] + data["n"]))
    rng = range(deals[0], deals[-1] + 1)
    cells, bad = structure(data["results"], (*ARMS, "FSAO"))
    if bad:
        return {}, [f"FAIL {b}" for b in bad], bad
    C: dict = {"deals": [deals[0], deals[-1]], "n": len(deals), "z": Z95, "panel_n": PANEL_N, "arms": {}}
    lines = [f"calibration deals {deals[0]}..{deals[-1]} ({len(deals)} per copy); forecast half-width = "
             f"{Z95} x sd / sqrt({PANEL_N}), sd over deals of the copies-mean of (arm - AO)"]
    for k in COPIES:
        n = cell(k, "AO")
        bad += s14.basic_failures(n, cells[n], rng) + s11.accounting_failures(n, cells[n], rng)
    ao = [np.array([float({int(r["seed"]): r["blinds"] for r in cells[cell(k, "AO")]["rows"]}[s]) for s in deals])
          for k in COPIES]
    for arm in ("FSAO", *NEW_ARMS):
        per, xs = {}, []
        for k in COPIES:
            n, j = cell(k, arm), cells[cell(k, arm)]
            if arm in NEW_ARMS:
                s, b = osao_summary(n, j, cells[cell(k, "AO")], cells[cell(k, "FSAO")], rng)
            else:
                s, b = s15.new_arm_summary(n, j, cells[cell(k, "AO")], rng)
            bad += b
            x = np.array([float({int(r["seed"]): r["blinds"] for r in j["rows"]}[s_]) for s_ in deals])
            xs.append(x)
            per[str(k)] = {"changed_games": changed_games(j), "mean_d": float((x - ao[k - 1]).mean()),
                           "seconds_per_game": j["seconds"] / max(1, len(j["rows"]))}
            if arm in NEW_ARMS:
                per[str(k)].update(owner=s["owner"], fsao_control=s["fsao_control"])
        D = np.mean(np.asarray([x - y for x, y in zip(xs, ao)]), 0)
        m, sd, _ = half(D, Z95)
        hw = Z95 * sd / math.sqrt(PANEL_N)                 # the forecast is for the 300-deal panel
        C["arms"][arm] = {"copies": per, "D_mean": m, "sd": sd, "forecast_half_width_95": hw}
        lines.append(f"{arm}: changed games per copy {[per[str(k)]['changed_games'] for k in COPIES]} of {len(deals)}; "
                     f"paired sd vs AO {sd:.3f}; 95% forecast half-width {hw:.3f}; calibration D {m:+.3f} (not a result); "
                     f"s/game {[round(per[str(k)]['seconds_per_game'], 2) for k in COPIES]}")
    of = {}
    for k in COPIES:
        o, f = cells[cell(k, "OSAO")], cells[cell(k, "FSAO")]
        to, tf = s15.trace(o), s15.trace(f)
        bo = {int(r["seed"]): r["blinds"] for r in o["rows"]}
        bf = {int(r["seed"]): r["blinds"] for r in f["rows"]}
        of[str(k)] = {"trace_differs": sum(1 for s in deals if to.get(s, []) != tf.get(s, [])),
                      "blinds_differ": sum(1 for s in deals if bo[s] != bf[s]),
                      "games_with_owner_reject": len(rejections(o))}
    C["o_vs_fs"] = of
    lines.append(f"OS vs FS (OSAO vs FSAO, same copy and deal): rule-action trace differs "
                 f"{[of[str(k)]['trace_differs'] for k in COPIES]}; blinds differ {[of[str(k)]['blinds_differ'] for k in COPIES]}; "
                 f"games with an owner-only rejection {[of[str(k)]['games_with_owner_reject'] for k in COPIES]} "
                 f"(per copy, of {len(deals)})")
    tot = collections.Counter()
    bt = collections.Counter()
    pend = [0, 0]
    for k in COPIES:
        ow = C["arms"]["OSAO"]["copies"][str(k)]["owner"]
        tot.update(ow["owner_rejects_by_key"])
        bt.update(ow["baron_tests"])
        pend[0] += ow["firings_pending_nonempty"]
        pend[1] += ow["firings"]
        lines.append(f"   copy {k} owner: {json.dumps(ow, sort_keys=True)}; FSAO control "
                     f"{json.dumps(C['arms']['OSAO']['copies'][str(k)]['fsao_control'], sort_keys=True)}")
    lines.append(f"owner-only rejections by key (3 copies): {dict(sorted(tot.items()))}; Baron deck tests fit "
                 f"{bt['fit']} / not fit {bt['not_fit']}; firings with a non-empty pending_deck_bottom {pend[0]} of {pend[1]}")
    lines.append("Obelisk tracking line on the calibration deals (descriptive; exercises the readout's job-stream path):")
    C["obelisk"] = {}
    for arm in ("AO", "FSAO", *NEW_ARMS):
        per = {k: obelisk_stats(cells[cell(k, arm)].get("blinds", []), cells[cell(k, arm)].get("hands", []))
               for k in COPIES}
        p, r = obelisk_lines(arm, per)
        C["obelisk"][arm] = {"pooled": p, "per_copy": r}
        lines += [f"   {x}" for x in p + r]
    lines += [f"FAIL {b}" for b in bad[:40]] + [f"calibration checks: {'PASS' if not bad else 'FAIL'}"]
    C["failures"] = bad
    return C, lines, bad


def cmd_calibration_report(a) -> int:
    data = json.loads(resolve(a.results).read_text())
    if data["seed_offset"] < 900_000:
        print("REFUSED calibration deals must be 900000+ (never the panel)")
        return 1
    C, lines, bad = calibration(data)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(C), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def pins(s, s15_too=True):
        s.add_argument("--shop13-results", default=str(s14.DEFAULT_SHOP13), help="shop13's panel results.json (pinned)")
        if s15_too:
            s.add_argument("--shop15-results", default=str(DEFAULT_SHOP15), help="shop15's panel results.json (pinned)")

    s = sub.add_parser("verify-pins")
    pins(s, False)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    pins(s, False)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--json-out", required=True)
    pins(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=DEFAULT_ENTRY)
    pins(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--per-seed", default=str(PER_SEED), help="per_seed.csv holding shop14's OHAO rows")
    pins(s)
    s = sub.add_parser("obelisk")
    s.add_argument("--arms", nargs="+", required=True)
    s.add_argument("--data", default=str(ROOT / "data" / "jackdaw_0.2.3"))
    s.add_argument("--compare", default=None, help="a tracking file to reproduce (e.g. shop15's obelisk_tracking.txt)")
    s.add_argument("--out", default=None)
    s = sub.add_parser("smoke-report")
    s.add_argument("--results", required=True)
    s.add_argument("--shop14", required=True, help="shop14's smoke results.json (arms A AO OH OHAO, same deals)")
    s.add_argument("--shop15", required=True, help="shop15's smoke results.json (arms incl. PAO XAO FAO FSAO, same deals)")
    s.add_argument("--json-out", default=None)
    s = sub.add_parser("calibration-report")
    s.add_argument("--results", required=True)
    s.add_argument("--json-out", default=None)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout, "obelisk": cmd_obelisk, "smoke-report": cmd_smoke_report,
            "calibration-report": cmd_calibration_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
