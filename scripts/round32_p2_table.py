"""Round 32 Phase 2 rule table (plan v4 section 8; A7 v3 items 5, 11, 13). Build stage 2b deliverable 2.

    table(estimate, tsv=None, md=None) -> (markdown, rows)

`rows` holds one dict per (rule, window) for the late, mid and early rows of every class group in the Phase 1 table
(A7 item 11). Roster rows carry the estimator's Phase 2 fields; every other row keeps its Phase 1 status and reason,
with its Phase 2 fields marked unavailable. The function writes the TSV and the markdown only when given their paths
(A7 item 13). The CLI writes them to `data/` and `round32/results/`:

    python scripts/round32_p2_table.py ESTIMATE.json [--tsv data/round32_phase2_rule_table.tsv] \
        [--md notes/decisions/rust_port/round32/results/phase2_rule_table.md]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV = ROOT / "data" / "round32_phase2_rule_table.tsv"
MD = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "results" / "phase2_rule_table.md"
NA = "unavailable"
CONVERSIONS = ("main", "undiscounted", "heavier")
COLUMNS = ("rule", "window", "status", "reason", "exposure_by_copy", "exposure_by_cell", "emax_validated", "emax_all",
           "effect_by_cell", "E_main", "E_main_interval", "E_main_bounds", "E_undiscounted", "E_undiscounted_interval",
           "E_undiscounted_bounds", "E_heavier", "E_heavier_interval", "E_heavier_bounds", "W_bound", "W_scored",
           "W_note", "winners_at_risk", "harm", "cash_diff", "refused_unknown_weight", "refused_recorded",
           "refused_rr78", "refused_first_action", "pilot_cost", "E_B_main", "direction", "net",
           "outside_reach_closes_gap", "direct_pilot_eligible")
NOTES = (
    "One-pilot rule (plan item 12): at most one direct spent-deal pilot follows Phase 2, and only for a rule whose "
    "row says it is eligible.",
    "Early harm stop: the pilot stops early on harm, as the plan's pilot rules say.",
    "Fresh-deal reservation: any pilot uses fresh deals 983000-985999, after rechecking the ledger and shop26 Stage "
    "C's reservations.",
)


def _j(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def _num(x):
    return NA if x is None else x


def _pair(lo, hi):
    return NA if lo is None or hi is None else _j([lo, hi])


def _phase2(r: dict) -> dict:
    E = r["E"]
    row = {"emax_validated": r["emax_validated"], "emax_all": _pair(r["emax_all"]["lower"], r["emax_all"]["upper"]),
           "effect_by_cell": _j({t: [c["change_A"]["lower"], c["change_A"]["estimate"], c["change_A"]["upper"]]
                                 for t, c in r["cells"].items()})}
    for c in CONVERSIONS:
        row[f"E_{c}"] = _num(E[c]["estimate"])
        row[f"E_{c}_interval"] = NA if E[c].get("interval") is None else _j(E[c]["interval"])
        row[f"E_{c}_bounds"] = _pair(E[c]["lower"], E[c]["upper"])
    led = r["W"]["ledger"]
    row.update({"W_bound": r["W"]["bound"], "W_scored": r["W"]["scored"], "W_note": r["W"]["note"],
                "winners_at_risk": _j({k: v for k, v in led.items() if k != "usable"}),
                "harm": _j([r["harm"]["lower"], r["harm"]["estimate"], r["harm"]["upper"]]),
                "cash_diff": _num(r["cash"]["headline"]["mean"]),
                "refused_unknown_weight": r["refused_unknown_weight"],
                "refused_recorded": r["refused_recorded"]["total"], "refused_rr78": r["refused_recorded"]["rr78"],
                "refused_first_action": r["refused_recorded"]["first_action"],
                "pilot_cost": NA if r["pilot_cost"]["subtotal"] is None else r["pilot_cost"]["subtotal"],
                "E_B_main": _num(r["E_B"]["main"]["estimate"]), "direction": r["direction"],
                "net": _pair(r["net"]["lower"], r["net"]["upper"]),
                "outside_reach_closes_gap": _num(r["outside_reach_closes_gap"]),
                "direct_pilot_eligible": r["direct_pilot_eligible"]})
    return row


def _exposure(p1: dict, r: dict | None) -> tuple:
    by_copy = _j(p1["per_copy"]) if p1.get("per_copy") is not None else NA
    if p1.get("cells") is not None:
        by_cell = _j(p1["cells"])
    elif r is not None:
        by_cell = _j({t: c["N"] for t, c in r["cells"].items()})
    else:
        by_cell = NA
    return by_copy, by_cell


def table(estimate: dict, tsv=None, md=None) -> tuple[str, list]:
    rules = estimate["rules"]
    rows = []
    for p1 in estimate["phase1"]["rows"]:
        r = rules.get(p1["rule"]) if p1.get("roster") is True else None
        by_copy, by_cell = _exposure(p1, r)
        row = {"rule": p1["rule"], "window": p1["window"]}
        if r is not None:
            row.update(status=r["status"], reason=r["reason"], exposure_by_copy=by_copy, exposure_by_cell=by_cell)
            row.update(_phase2(r))
        else:
            row.update(status=p1["status"], reason=p1["reason"], exposure_by_copy=by_copy, exposure_by_cell=by_cell)
            ea = p1.get("emax_all") or {}
            row.update({c: NA for c in COLUMNS if c not in row})
            row["emax_all"] = _pair(ea.get("lower"), ea.get("upper"))
        rows.append({c: row[c] for c in COLUMNS})
    text = _markdown(estimate, rows)
    if tsv is not None:
        lines = ["\t".join(COLUMNS)] + ["\t".join(_cell(x[c]) for c in COLUMNS) for x in rows]
        Path(tsv).write_text("\n".join(lines) + "\n")
    if md is not None:
        Path(md).write_text(text)
    return text, rows


def _cell(x) -> str:
    s = x if isinstance(x, str) else _j(x)
    return s.replace("\t", " ").replace("\n", " ")


def _f(x, nd=4) -> str:
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return str(x) if x is not None else NA
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def _markdown(est: dict, rows: list) -> str:
    rules = est["rules"]
    late = [x for x in rows if x["window"] == "late" and x["rule"] in rules]
    passing = sum(1 for x in late if x["status"] == "passes")
    out = ["# Round 32 Phase 2 rule table", "",
           f"Phase 1 result digest `{est['phase1']['digest']}`; D = {est['D']}; floor {est['floor']} win-rate points; "
           f"run exit {est['exit']['status']} ({est['exit']['finished']} finished, {est['exit']['missing']} missing, "
           f"{est['exit']['refused']} refused work units). Bootstrap {est['bootstrap']['draws']} draws, seed "
           f"{est['bootstrap']['seed']}; intervals and readouts enter no gate.", "",
           "| Rule | Window | Status | Reason | E main [bounds] | E interval | E_B main | W bound | W scored | W note | "
           "Harm | Refused and unknown weight | Refused (all / RR78 / first action) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        if x["rule"] in rules and x["window"] == rules[x["rule"]]["window"]:
            out.append(f"| {x['rule']} | {x['window']} | {x['status']} | {x['reason'] or '-'} | {_f(x['E_main'])} "
                       f"{x['E_main_bounds']} | {x['E_main_interval']} | {_f(x['E_B_main'])} | {_f(x['W_bound'])} | "
                       f"{_f(x['W_scored'])} | {x['W_note'] or '-'} | {x['harm']} | {_f(x['refused_unknown_weight'])} | "
                       f"{x['refused_recorded']} / {x['refused_rr78']} / {x['refused_first_action']} |")
        else:
            out.append(f"| {x['rule']} | {x['window']} | {x['status']} | {x['reason'] or '-'} | {NA} | {NA} | {NA} | "
                       f"{NA} | {NA} | - | {NA} | {NA} | {NA} |")
    out += ["", f"Rules tested: 26 (plus 13 early rows). Late rows passing: {passing}.", ""]
    out += [f"- {n}" for n in NOTES]
    out += ["", "## Per rule", ""]
    for rule, r in rules.items():
        cash = r["cash"]
        pc = r["pilot_cost"]
        ex = r["exposure"]
        out += [f"### {rule}", "",
                f"- Direction {r['direction']}; outside-reach plausibility {r['outside_reach_closes_gap']}; direct "
                f"pilot eligible {r['direct_pilot_eligible']}. Outside ceiling {_f(ex['outside_ceiling'])}; loss "
                f"exposure in unvalidated in-horizon cells {_f(ex['unvalidated_in_horizon'])}; beyond the horizon "
                f"{ex['beyond_horizon']}. {ex['note']}",
                f"- Net E - W - harm {r['net']}; intervals {r['intervals']}.",
                f"- Winner coverage readout (item 17): smallest charge {_f(r['winner_coverage']['charge'])}, largest "
                f"{_f(r['winner_coverage']['charge_upper'])}, could differ {r['winner_coverage']['could_differ']}. "
                f"Winner ledger {r['W']['ledger']}.",
                f"- Cash difference at the qualifying exit (bank A): loss frame {_f(cash['loss']['mean'])} over "
                f"{cash['loss']['pairs']} scored pairs; clear {_f(cash['clear']['mean'])}; winner "
                f"{_f(cash['winner']['mean'])}; target-unit weighted {_f(cash['target_unit_weighted']['mean'])}.",
                f"- Pilot cost: {pc['full_cost']}. Continuation-only subtotal "
                f"{_f(pc['subtotal'], 1) if pc['subtotal'] is not None else NA}"
                f"{' (' + pc['why'] + ')' if pc['why'] else ''}; formula {pc['formula']}; inputs "
                f"{pc.get('inputs', NA)}.",
                f"- Coverage masses by check (item 2): " + "; ".join(
                    f"{c} {'open' if v['open'] else 'closed'} {v['kinds']}" for c, v in r["coverage"].items()),
                f"- Refused and unknown weight by bank: {r['refused_unknown']}.", ""]
        out.append("| Cell | N | change A [lower, upper] | AUC rule | AUC pooled | validated | undefined (rule / "
                   "pooled) | face-down share (control / treatment) |")
        out.append("|---|---|---|---|---|---|---|---|")
        for t, c in r["cells"].items():
            fd = r["face_down"].get(t, {})
            out.append(f"| {t} | {_f(c['N'], 1)} | {_f(c['change_A']['estimate'])} [{_f(c['change_A']['lower'])}, "
                       f"{_f(c['change_A']['upper'])}] | {_f(c['auc_rule']['estimate'])} | "
                       f"{_f(c['auc_pooled']['estimate'])} | {c['validated']} | {c['auc_rule_undefined']} / "
                       f"{c['auc_pooled_undefined']} | {_f((fd.get('control') or {}).get('share'))} / "
                       f"{_f((fd.get('treatment') or {}).get('share'))} |")
        out.append("")
        out.append(f"Face-down share: {r['face_down']['label']}. Mr. Bones saves by cell: {r['saves']}.")
        out.append("")
    if "K11" in rules and "vouchers" in rules["K11"]:
        v = rules["K11"]["vouchers"]
        out += ["## K11 by voucher key (A7 item 5)", "",
                f"Cash keys {', '.join(v['cash_keys'])}: share of K11's in-horizon Phase 1 loss mass "
                f"{_f(v['cash_share'])}; unknown share {_f(v['unknown_share'])}. {v['mechanism']} {v['note']}.", "",
                "| Voucher key | Allocated units | Scored units | Allocated mass | Scored mass | E contribution | "
                "Cash difference |", "|---|---|---|---|---|---|---|"]
        for key, s in v["keys"].items():
            out.append(f"| {key} | {s['allocated_units']} | {s['scored_units']} | {_f(s['allocated_mass'])} | "
                       f"{_f(s['scored_mass'])} | {_f(s['E_contribution'])} | {_f(s['cash_diff'])} |")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("estimate")
    ap.add_argument("--tsv", default=str(TSV))
    ap.add_argument("--md", default=str(MD))
    a = ap.parse_args(argv)
    table(json.loads(Path(a.estimate).read_text()), tsv=a.tsv, md=a.md)
    print(json.dumps({"tsv": a.tsv, "md": a.md}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
