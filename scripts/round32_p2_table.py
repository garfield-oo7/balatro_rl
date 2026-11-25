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


def _show(x) -> str:
    """Any readout as owner-facing text: None reads "unavailable", floats to 6 significant figures, dicts as
    "key value" pairs and lists in brackets (Sol 2b r1 T1)."""
    if x is None:
        return NA
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.6g}"
    if isinstance(x, dict):
        return "{" + ", ".join(f"{k} {_show(v)}" for k, v in x.items()) + "}"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(_show(v) for v in x) + "]"
    return str(x)


def _range(b: dict) -> str:
    return NA if b.get("lower") is None or b.get("upper") is None else f"[{_show(b['lower'])}, {_show(b['upper'])}]"


def _e_lines(r: dict) -> list[str]:
    """All three E readouts with their scored-only point, bounds and bootstrap interval, then E_B and the net."""
    out = []
    for c, label in (("main", "Main"), ("undiscounted", "Undiscounted"), ("heavier", "Heavier")):
        e = r["E"][c]
        out.append(f"- E, {label} conversion: Scored-only point {_show(e['estimate'])}; bounds {_range(e)}; "
                   f"bootstrap interval {_show(e.get('interval'))}.")
    eb, net = r["E_B"]["main"], r["net"]
    out.append(f"- E_B, Main conversion: Scored-only point {_show(eb['estimate'])}; bounds {_range(eb)}; bootstrap "
               f"interval {_show(eb.get('interval'))}.")
    out.append(f"- Net E - W - harm: Scored-only point {_show(net.get('estimate'))}; bounds {_range(net)}; bootstrap "
               f"interval {_show(r['intervals'].get('net'))}. E - W bootstrap interval "
               f"{_show(r['intervals'].get('E_minus_W'))}; W bootstrap interval {_show(r['intervals'].get('W'))}.")
    return out


def _unknown_lines(r: dict) -> list[str]:
    """A7 item 9: counted refusal flags kept apart from weighted unknown evidence (target-unit mass)."""
    rec, rb = r["refused_recorded"], r["refused_recorded_bank"]
    out = [f"- Counted refusal flags (treatment pairs; all / RR78 / first action): {rec['total']} / {rec['rr78']} / "
           f"{rec['first_action']}; bank A {_show(rb['A'])}; bank B {_show(rb['B'])}.",
           f"- Refusal-flag target-unit mass by bank and frame: {_show(r['refused_recorded_mass'])}."]
    for b in ("A", "B"):
        u = r["refused_unknown"][b]
        out.append(f"- Loss unknown target-unit mass, bank {b}: {_show(u['mass'])} within validated reach (share "
                   f"{_show(u['share'])}); unvalidated cells: unscored {_show(u['unvalidated_unscored_mass'])} of "
                   f"{_show(u['unvalidated_total_mass'])}.")
        cu = r["refused_unknown_clear"][b]
        out.append(f"- Clear unknown mass, bank {b}: {_show(cu['clear'])}. Winner unknown mass, bank {b}: "
                   f"{_show(cu['winner'])}.")
    return out


def _markdown(est: dict, rows: list) -> str:
    rules = est["rules"]
    late = [x for x in rows if x["window"] == "late" and x["rule"] in rules]
    passing = sum(1 for x in late if x["status"] == "passes")
    out = ["# Round 32 Phase 2 rule table", "",
           f"Phase 1 result digest `{est['phase1']['digest']}`; D = {est['D']}; floor {est['floor']} win-rate points; "
           f"run exit {est['exit']['status']} ({est['exit']['finished']} finished, {est['exit']['missing']} missing, "
           f"{est['exit']['refused']} refused work units). Bootstrap {est['bootstrap']['draws']} draws, seed "
           f"{est['bootstrap']['seed']}; intervals and readouts enter no gate.", "",
           "| Rule | Window | Status | Reason | Phase 1 all-later E_max | Phase 1 exposure (by copy; by cell) | "
           "E main [bounds] | E interval | E_B main | W bound | W scored | W note | "
           "Harm | Refused and unknown weight | Refused (all / RR78 / first action) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        p1 = f"{x['emax_all']} | {x['exposure_by_copy']}; {x['exposure_by_cell']}"
        if x["rule"] in rules and x["window"] == rules[x["rule"]]["window"]:
            out.append(f"| {x['rule']} | {x['window']} | {x['status']} | {x['reason'] or '-'} | {p1} | {_f(x['E_main'])} "
                       f"{x['E_main_bounds']} | {x['E_main_interval']} | {_f(x['E_B_main'])} | {_f(x['W_bound'])} | "
                       f"{_f(x['W_scored'])} | {x['W_note'] or '-'} | {x['harm']} | {_f(x['refused_unknown_weight'])} | "
                       f"{x['refused_recorded']} / {x['refused_rr78']} / {x['refused_first_action']} |")
        else:
            out.append(f"| {x['rule']} | {x['window']} | {x['status']} | {x['reason'] or '-'} | {p1} | {NA} | {NA} | {NA} | "
                       f"{NA} | {NA} | - | {NA} | {NA} | {NA} |")
    out += ["", f"Rules tested: 26 (plus 13 early rows). Late rows passing: {passing}.", ""]
    out += [f"- {n}" for n in NOTES]
    out += ["", "## Per rule", ""]
    by_rule = {x["rule"]: x for x in rows if x["rule"] in rules and x["window"] == rules[x["rule"]]["window"]}
    for rule, r in rules.items():
        cash = r["cash"]
        pc = r["pilot_cost"]
        ex = r["exposure"]
        x = by_rule.get(rule, {})
        sub = NA if pc["subtotal"] is None else f"{pc['subtotal']:.1f}"
        out += [f"### {rule}", "",
                f"- Phase 1 exposure by copy {x.get('exposure_by_copy', NA)}; by cell {x.get('exposure_by_cell', NA)}. "
                f"E_max on validated cells {_show(r['emax_validated'])}; all-later E_max {_range(r['emax_all'])}; "
                f"in-horizon E_max {_range(ex['emax_horizon'] or {})}.",
                f"- Direction {r['direction']}; outside-reach plausibility {_show(r['outside_reach_closes_gap'])}; "
                f"direct pilot eligible {_show(r['direct_pilot_eligible'])}. Outside ceiling "
                f"{_show(ex['outside_ceiling'])}; loss exposure in unvalidated in-horizon cells "
                f"{_show(ex['unvalidated_in_horizon'])}; beyond the horizon {_range(ex['beyond_horizon'])}. "
                f"{ex['note'] or ''}".rstrip(),
                *_e_lines(r),
                f"- W bound {_show(r['W']['bound'])}; W scored {_show(r['W']['scored'])}. Harm: Scored-only point "
                f"{_show(r['harm']['estimate'])}; bounds {_range(r['harm'])}; bootstrap interval "
                f"{_show(r['harm'].get('interval'))}.",
                f"- Winner coverage readout (item 17): smallest charge {_show(r['winner_coverage']['charge'])}, "
                f"largest {_show(r['winner_coverage']['charge_upper'])}, could differ "
                f"{_show(r['winner_coverage']['could_differ'])}. Winner ledger {_show(r['W']['ledger'])}.",
                f"- Cash difference at the qualifying exit (bank A): loss frame {_show(cash['loss']['mean'])} over "
                f"{cash['loss']['pairs']} scored pairs; clear {_show(cash['clear']['mean'])}; winner "
                f"{_show(cash['winner']['mean'])}; target-unit weighted {_show(cash['target_unit_weighted']['mean'])}.",
                f"- Pilot cost: {pc['full_cost']}. Continuation-only subtotal in worker-seconds: {sub}"
                f"{' (' + pc['why'] + ')' if pc['why'] else ''}; formula {pc['formula']}; inputs "
                f"{_show(pc.get('inputs'))}.",
                f"- Coverage masses by check (item 2): " + "; ".join(
                    f"{c} {'open' if v['open'] else 'closed'} {_show(v['kinds'])}" for c, v in r["coverage"].items()),
                *_unknown_lines(r), ""]
        out.append("| Cell | N | change A [lower, upper] | AUC rule [bounds] | AUC rule bootstrap interval | AUC pooled "
                   "[bounds] | AUC pooled bootstrap interval | Pooled observed support (clear / loss) | Rule observed "
                   "support (clear / loss) | validated | undefined (rule / pooled) | face-down share (control / "
                   "treatment) |")
        out.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for t, c in r["cells"].items():
            fd = r["face_down"].get(t, {})
            s = c["support"]
            out.append(f"| {t} | {_f(c['N'], 1)} | {_f(c['change_A']['estimate'])} [{_f(c['change_A']['lower'])}, "
                       f"{_f(c['change_A']['upper'])}] | {_f(c['auc_rule']['estimate'])} {_range(c['auc_rule'])} | "
                       f"{_show(c['auc_rule'].get('interval'))} | "
                       f"{_f(c['auc_pooled']['estimate'])} {_range(c['auc_pooled'])} | "
                       f"{_show(c['auc_pooled'].get('interval'))} | "
                       f"{s['pooled_observed']['clear']} / {s['pooled_observed']['loss']} | "
                       f"{s['rule_observed']['clear']} / {s['rule_observed']['loss']} | {_show(c['validated'])} | "
                       f"{c['auc_rule_undefined']} / {c['auc_pooled_undefined']} | "
                       f"{_f((fd.get('control') or {}).get('share'))} / {_f((fd.get('treatment') or {}).get('share'))} |")
        out.append("")
        out.append(f"Face-down share: {r['face_down']['label']}. Mr. Bones saves by cell: {_show(r['saves'])}.")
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
