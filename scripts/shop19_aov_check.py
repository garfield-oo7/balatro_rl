"""shop19 AM1 (notes/decisions/rust_port/shop19_plan.md section 10): validity, recording and readout of the voucher arm
AOV against AO on the fixed shop13c finals, block 970000-970999. Plays nothing, never calls git.

    shop19_aov_check.py aov-validity --results R.json --json-out V.json
    shop19_aov_check.py record       --validity V.json --results R.json [--data-out data/shop19_aov970000] [--entry E]
    shop19_aov_check.py aov-readout  --validity V.json --results R.json --out out/aov_readout.json

**Cells.** shop13c_sK+ov2, K = 1-3, arms AO and AOV: six jobs, each over the block's deals once each.

**aov-validity.** Exactly the six jobs; per cell: coverage, masked_taken 0, no dead end, one game_end row per deal, none
truncated (`shop14_check.basic_failures`); per row steps = engine_steps = agent_steps + rule_swaps (+ aov_redeems in
AOV); AOV: every redemption of a whitelisted key with dollars before - cost >= 25 and dollars after = before - cost,
aov_redeems = len(aov_log), the AOV events (rule "AOV") name the logged keys, no excluded key redeemed by the rule.
Identities: per copy AO and AOV share one model hash with the pinned prefix (164f0d2c / e0a25f7e / 68de30e4); AOV's
identity without `aov` equals AO's; `aov` equals voucher_rule.CONFIG; AO carries no `aov`. PASS or INVALID RUN.

**record.** Only from a PASS validity and the validated bytes: the six cells as `<agent>+shopAO` / `+shopAOV` rows into
data/shop19_aov970000/ (never the panel's folder); the AOV redemption and offer logs as aov_redemptions.csv and
aov_offers.csv beside the cell's streams (taken out of runs.csv).

**aov-readout (AM1 "Rule").** V = AOV - AO, deal-paired, copies-mean per deal over the 1,000 deals, 95% (z 1.96, k = 1).
Exposure gate: in every copy at least 50% of AOV games have a rule redemption. NOT EXPOSED when the gate is missed (no
verdict); HELPS when lower > 0 (validity clean by construction; subject to the loophole review); HURTS when upper < 0;
else NO MEASURED READING. Route per AM1 "Decides". Descriptive: per copy; Antes 1-4 and Ante 5+; wins; redemptions
per game, by key and by ante; dollars at shop entry AOV vs AO; the Obelisk tracking line (shop16_check's code).

`--test-block START N` (tests and the smoke only) reads another block, labels every output TEST BLOCK and refuses
`record`.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop15_check as s15  # noqa: E402
import shop16_check as s16  # noqa: E402
import voucher_rule as vr  # noqa: E402

COPIES = (1, 2, 3)
ARMS = ("AO", "AOV")
BLOCK = range(970_000, 971_000)
PINS = {1: "164f0d2c", 2: "e0a25f7e", 3: "68de30e4"}
Z95 = 1.96
GATE_SHARE = 0.5
MEANINGFUL = 0.10
PANEL_DATA = ROOT / "data" / "jackdaw_0.2.3"
DEFAULT_DATA = ROOT / "data" / "shop19_aov970000"
VALIDITY_TOOL, READOUT_TOOL = "shop19_aov_check aov-validity", "shop19_aov_check aov-readout"
DEFAULT_ENTRY = "shop19 AM1 voucher arm AOV vs AO, shop13c finals, 970000-970999"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "NOT EXPOSED"
ROUTE_HELPS = ("the agent's unspent money has a measured use: the next money pass trains the agent to redeem (no reward "
               "term: the rule in the training loop or a teacher); whitelist ablation (hands/discards vs shop vouchers) "
               "descriptive follow-up")
ROUTE_HURTS = "voucher rules set aside"
ROUTE_LOW = "vouchers set aside for the fixed agents (upper end below +0.10)"
ROUTE_OTHER = "recorded; no further voucher arm without a new reason"
ROUTE_PENDING = "HELPS pending the loophole review: no route until it is clean"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in ARMS]


def block_of(test_block: list[int] | None) -> range:
    return BLOCK if not test_block else range(int(test_block[0]), int(test_block[0]) + int(test_block[1]))


def by_seed(lst) -> dict[int, list]:
    out = collections.defaultdict(list)
    for e in lst or []:
        out[int(e["seed"])].append(e)
    return out


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in COPIES for arm in ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop13c_s1-3+ov2, arms AO AOV): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def accounting(name: str, job: dict) -> list[str]:
    bad = []
    aov = job["arm"] == "AOV"
    ev = by_seed(job.get("events", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        extra = int(r["aov_redeems"]) if aov else 0
        if r["engine_steps"] != r["steps"] or r["steps"] != r["agent_steps"] + r["rule_swaps"] + extra:
            fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} swaps {r['rule_swaps']} "
                 f"redeems {extra}")
        if not aov:
            if any(k.startswith("aov_") for k in r) or any(e.get("rule") == "AOV" for e in ev.get(s, [])):
                fail("an AO row carries AOV fields or events")
            continue
        log = r["aov_log"]
        if int(r["aov_redeems"]) != len(log):
            fail("aov_redeems != len(aov_log)")
        if [x["key"] for x in log] != [e["key"] for e in ev.get(s, []) if e.get("rule") == "AOV"]:
            fail("aov_log and the AOV events disagree")
        for x in log:
            if x["key"] not in vr.WHITELIST:
                fail(f"excluded key redeemed by the rule: {x['key']}")
            if int(x["dollars_before"]) - int(x["cost"]) < vr.THRESHOLD or \
                    int(x["dollars_after"]) != int(x["dollars_before"]) - int(x["cost"]):
                fail(f"redemption breaks the threshold or the dollars: {x}")
    return bad


def identity_failures(cells: dict) -> list[str]:
    bad = []
    for k in COPIES:
        io, iv = cells[cell(k, "AO")].get("identity") or {}, cells[cell(k, "AOV")].get("identity") or {}
        h = io.get("model_sha256") or ""
        if h != iv.get("model_sha256") or not h.startswith(PINS[k]):
            bad.append(f"copy {k}: model hashes {h[:8]} / {str(iv.get('model_sha256'))[:8]} are not one pinned {PINS[k]}")
        if "aov" in io or "ao" not in io:
            bad.append(f"copy {k}: the AO identity must carry ao and no aov")
        if iv.get("aov") != vr.CONFIG:
            bad.append(f"copy {k}: the AOV identity's aov block is not voucher_rule.CONFIG")
        if canonical({x: v for x, v in iv.items() if x != "aov"}) != canonical(io):
            bad.append(f"copy {k}: the AOV identity without aov differs from AO's in "
                       f"{sc.differing_keys({x: v for x, v in iv.items() if x != 'aov'}, io)}")
    return bad


def validity_doc(jobs: list[dict], deals: range, out: dict) -> tuple[dict, list[str]]:
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for n in all_cells() if cells else ():
        job = cells[n]
        try:
            b = s14.basic_failures(n, job, deals) + accounting(n, job)
        except (KeyError, TypeError, ValueError) as e:
            b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
        rows = job.get("rows", [])
        out["cells"][n] = {"agent": job["agent"], "arm": job["arm"], "valid": not b, "failures": b, "games": len(rows),
                           "model_sha256": (job.get("identity") or {}).get("model_sha256"),
                           "identity_sha256": sc.identity_sha256(job.get("identity")),
                           "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
        lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked "
                     f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends {sum(int(r.get('dead_end', 0)) for r in rows)}, "
                     f"truncated {sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}"
                     + (f", rule redemptions {sum(int(r.get('aov_redeems', 0)) for r in rows)}" if job["arm"] == "AOV" else ""))
        bad += b
    if cells:
        ib = identity_failures(cells)
        out["identity_failures"] = ib
        bad += ib
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"aov-validity (deals {deals.start}..{deals.stop - 1}, 6 cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    deals = block_of(a.test_block)
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    out = {"tool": VALIDITY_TOOL, "seeds": [deals.start, deals.stop], "test_block": bool(a.test_block), "results": [],
           "structure_failures": [], "cells": {}, "status": "INVALID RUN"}
    head = ["TEST BLOCK (not the frozen block)"] if a.test_block else []
    try:
        jobs, files = sc.load_results(a.results)
        out["results"] = files
    except (OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED unreadable results: {e!r}"]
        p.write_text(s10.text_json(out))
        print("\n".join(head + out["structure_failures"]) + "\naov-validity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, deals, out)
    p.write_text(s10.text_json(V))
    print("\n".join(head + lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, deals: range, test_block: bool) -> dict:
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    bad = []
    if V.get("tool") != VALIDITY_TOOL:
        bad.append(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    if V.get("seeds") != [deals.start, deals.stop] or bool(V.get("test_block")) != bool(test_block):
        bad.append(f"validity block {V.get('seeds')} (test {V.get('test_block')}) is not {deals.start}..{deals.stop - 1}")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(all_cells()):
        bad.append("validity JSON does not hold exactly the six cells")
    if bad:
        raise Refused(bad)
    return V


def bound_cells(a, deals: range, inputs: dict) -> dict[str, dict]:
    V = load_validity(resolve(a.validity), deals, bool(a.test_block))
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = s11.read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]])
    for n, j in cells.items():
        b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
        bad += s10.coverage(n, list(b), deals)
        if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
            bad.append(f"{n}: identity differs from the validated cell's")
        if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
            bad.append(f"{n}: per-deal blinds differ from the validated cell")
    if bad:
        raise Refused(bad)
    return cells


# ------------------------------------------------------------------------------------------------ record
def cmd_record(a) -> int:
    if a.test_block:
        print("REFUSED record never runs on a test block\nrecord: nothing recorded")
        return 1
    out_dir = resolve(a.data_out)
    inputs: dict[str, str] = {}
    try:
        if out_dir.resolve() == PANEL_DATA.resolve():
            raise Refused(f"--data-out {rel(out_dir)} is the panel's data folder; the AOV block is recorded apart")
        cells = bound_cells(a, BLOCK, inputs)
        ps = [resolve(x) for x in a.results]
        th = {json.dumps(json.loads(p.read_text())["thresholds"], sort_keys=True) for p in ps}
        if len(th) != 1:
            raise Refused("thresholds differ between results files")
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]))
              + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    from rust_shop_panel import _write_csv  # noqa: PLC2701
    results, logs = [], {}
    for n in all_cells():
        j = dict(cells[n])
        if j["arm"] == "AOV":
            logs[n] = ([x for r in j["rows"] for x in r["aov_log"]], [x for r in j["rows"] for x in r["aov_seen"]])
            j["rows"] = [{k: v for k, v in r.items() if k not in ("aov_log", "aov_seen")} for r in j["rows"]]
        results.append(j)
    out = rsp.record(results, json.loads(th.pop()), a.entry or DEFAULT_ENTRY, out=out_dir, export_a=False)
    for n, (log, seen) in logs.items():
        d = rsp.baseline_folder(out_dir, cells[n]["agent"], "AOV")
        _write_csv(d / "aov_redemptions.csv.gz", log, vr.LOG_COLUMNS)
        _write_csv(d / "aov_offers.csv.gz", seen, ("seed", "visit", "ante", "key", "sort_id", "cost", "whitelisted",
                                                 "affordable", "rule_redeemed", "agent_redeemed"))
    changed = [p for p, s in inputs.items() if sha256_file(resolve(p)) != s]
    if changed:
        print(f"ERROR the input files changed while recording: {changed}")
        return 1
    print(f"recorded 6 cells into {out}; inputs unchanged: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items()))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def verdict(lower: float, upper: float, gate_met: bool) -> str:
    if not gate_met:
        return NEX
    if lower > 0:
        return HELPS
    if upper < 0:
        return HURTS
    return NMR


def route(v: str, upper: float, loophole_clean: bool | None = None) -> str:
    if v == HELPS:
        return ROUTE_HELPS if loophole_clean else ROUTE_PENDING
    if v == HURTS:
        return ROUTE_HURTS
    if v == NMR and upper < MEANINGFUL:
        return ROUTE_LOW
    return ROUTE_OTHER


def vec(job: dict, deals: list[int]) -> np.ndarray:
    b = {int(r["seed"]): float(r["blinds"]) for r in job["rows"]}
    return np.array([b[s] for s in deals])


def entry_dollars(job: dict) -> dict:
    v = [x for r in job["rows"] for x in r.get("visits", [])]
    out = {}
    for lab, sel in (("all", lambda a: True), ("antes_1_4", lambda a: a <= 4), ("ante_5plus", lambda a: a >= 5)):
        d = [int(x["dollars_in"]) for x in v if sel(int(x["ante"]))]
        out[lab] = {"visits": len(d), "mean": float(np.mean(d)) if d else None, "median": float(np.median(d)) if d else None}
    return out


def compute(cells: dict, deals: list[int]) -> dict:
    xs = [vec(cells[cell(k, "AOV")], deals) for k in COPIES]
    ys = [vec(cells[cell(k, "AO")], deals) for k in COPIES]
    V = s15.contrast(xs, ys, deals, Z95)
    ex = [s14.early_blinds(cells[cell(k, "AOV")], deals) for k in COPIES]
    ey = [s14.early_blinds(cells[cell(k, "AO")], deals) for k in COPIES]
    V["antes_1_4"] = s15.contrast(ex, ey, deals, Z95)
    V["from_ante_5"] = s15.contrast([a - b for a, b in zip(xs, ex)], [a - b for a, b in zip(ys, ey)], deals, Z95)
    expo = {}
    for k in COPIES:
        rows = cells[cell(k, "AOV")]["rows"]
        n = sum(1 for r in rows if int(r["aov_redeems"]) > 0)
        expo[str(k)] = {"games": len(rows), "with_redemption": n, "share": n / len(rows)}
    gate = {"min_share": GATE_SHARE, "copies": expo, "met": all(e["share"] >= GATE_SHARE for e in expo.values())}
    V["gate"] = gate
    V["verdict"] = verdict(V["lower"], V["upper"], gate["met"])
    V["route_if_loophole_clean"] = route(V["verdict"], V["upper"], True)
    V["per_copy_spread_sd"] = float(np.std([p["d"] for p in V["copies"]], ddof=1))
    desc = {}
    for k in COPIES:
        rows = cells[cell(k, "AOV")]["rows"]
        log = [x for r in rows for x in r["aov_log"]]
        seen = [x for r in rows for x in r["aov_seen"]]
        desc[str(k)] = {
            "redemptions": len(log), "per_game_mean": len(log) / len(rows),
            "per_game_dist": dict(sorted(collections.Counter(int(r["aov_redeems"]) for r in rows).items())),
            "by_key": dict(sorted(collections.Counter(x["key"] for x in log).items())),
            "by_ante": dict(sorted(collections.Counter(int(x["ante"]) for x in log).items())),
            "offers_by_key": dict(sorted(collections.Counter(x["key"] for x in seen).items())),
            "agent_redeemed": sum(int(x["agent_redeemed"]) for x in seen),
            "missed": sum(int(r["aov_missed"]) for r in rows),
            "wins": {arm: sum(int(r["won"]) for r in cells[cell(k, arm)]["rows"]) for arm in ARMS},
            "entry_dollars": {arm: entry_dollars(cells[cell(k, arm)]) for arm in ARMS}}
    ob = {}
    for arm in ARMS:
        per_c = {k: s16.obelisk_stats(cells[cell(k, arm)].get("blinds", []), cells[cell(k, arm)].get("hands", []))
                 for k in COPIES}
        p, r = s16.obelisk_lines(arm, per_c, label=lambda k, arm=arm: cell(k, arm))
        ob[arm] = {"pooled": p, "per_copy": r}
    return {"z": Z95, "k": 1, "meaningful": MEANINGFUL, "n_deals": len(deals), "primary": V, "descriptive": desc,
            "obelisk": ob}


def _share(x):
    return f"{x['with_redemption']}/{x['games']} ({100 * x['share']:.0f}%)"


def text(R: dict) -> list[str]:
    V, n = R["primary"], R["n_deals"]
    lines = [f"Primary (AM1; k = 1, z = 1.96, 95%): V = AOV minus AO, deal-paired, blinds beaten; deal uncertainty over "
             f"{n} deals for these three fixed copies"]
    for p in V["copies"]:
        lines.append(f"   copy {p['copy']}: AOV {p['mean_x']:.3f} vs AO {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])}; better "
                     f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']}")
    lines.append(f"   V (copies-mean per deal, {n} deals): {fmt(V['D'], V['h'])} (unrounded lower {V['lower']!r}, upper "
                 f"{V['upper']!r})")
    lines.append(f"   Antes 1-4: {fmt(V['antes_1_4']['D'], V['antes_1_4']['h'])}; Ante 5+: "
                 f"{fmt(V['from_ante_5']['D'], V['from_ante_5']['h'])}")
    g = V["gate"]
    lines.append(f"   exposure gate (every copy >= {100 * g['min_share']:.0f}% of AOV games with a rule redemption): "
                 f"{'MET' if g['met'] else 'NOT MET'}; " + ", ".join(f"copy {k} {_share(e)}" for k, e in g["copies"].items()))
    lines.append(f"   across-copy sd of the per-copy d: {V['per_copy_spread_sd']:.3f}")
    lines.append(f"   VERDICT V: {V['verdict']}" + (" (subject to the loophole review)" if V["verdict"] == HELPS else ""))
    lines.append(f"   route (AM1 'Decides'; with a clean loophole review): {V['route_if_loophole_clean']}")
    lines.append("Descriptive (counts, no CIs):")
    for k, d in R["descriptive"].items():
        ed = d["entry_dollars"]
        lines.append(f"   copy {k}: redemptions {d['redemptions']} ({d['per_game_mean']:.2f} per game; {d['per_game_dist']}); "
                     f"wins AOV {d['wins']['AOV']} vs AO {d['wins']['AO']}; agent's own redemptions {d['agent_redeemed']}; "
                     f"missed {d['missed']}")
        lines.append(f"      by ante {d['by_ante']}; by key {d['by_key']}")
        lines.append("      dollars at shop entry (mean / median): " + "; ".join(
            f"{lab} AOV {fm(ed['AOV'][lab])} vs AO {fm(ed['AO'][lab])}" for lab in ("all", "antes_1_4", "ante_5plus")))
    lines.append("Obelisk tracking line (standing owner item; shop16_check's code):")
    for o in R["obelisk"].values():
        lines += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    return lines


def fm(x: dict) -> str:
    return "n/a" if x["mean"] is None else f"{x['mean']:.1f} / {x['median']:.0f} ({x['visits']} visits)"


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    deals = block_of(a.test_block)
    inputs: dict[str, str] = {}
    head = ["shop19 AM1 readout: voucher arm AOV vs AO on the shop13c finals (+ov2), greedy, deals "
            f"{deals.start}..{deals.stop - 1}"] + (["TEST BLOCK (not the frozen block): no reading is taken"]
                                                     if a.test_block else [])
    try:
        cells = bound_cells(a, deals, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join(head + [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    R = compute(cells, list(deals))
    R["valid"], R["test_block"] = True, bool(a.test_block)
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items())] + text(R)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("aov-validity", "record", "aov-readout"):
        s = sub.add_parser(name)
        s.add_argument("--results", nargs="+", required=True)
        s.add_argument("--test-block", nargs=2, type=int, default=None, metavar=("START", "N"),
                       help="tests and the smoke only: another block, labelled TEST BLOCK; record refuses it")
        if name == "aov-validity":
            s.add_argument("--json-out", required=True)
        else:
            s.add_argument("--validity", required=True)
        if name == "record":
            s.add_argument("--data-out", default=str(DEFAULT_DATA))
            s.add_argument("--entry", default="")
        if name == "aov-readout":
            s.add_argument("--out", required=True)
    a = p.parse_args(argv)
    return {"aov-validity": cmd_validity, "record": cmd_record, "aov-readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
