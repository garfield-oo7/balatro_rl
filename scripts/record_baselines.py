"""Copy scripted-baseline results (data/baseline_<policy>.json) into the shared result CSVs.

Rows for agent "<policy> scripted" are replaced in data/eval_summary.csv and
data/eval_histogram.csv; everything else is kept. Then rebuild the page.

Usage:
    .balatro/bin/python scripts/record_baselines.py greedy greedy-discard lookahead
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY, HIST = ROOT / "data" / "eval_summary.csv", ROOT / "data" / "eval_histogram.csv"


def main(policies: list[str]) -> None:
    agents = {p: f"{p} scripted" for p in policies}
    summary = [r for r in csv.DictReader(open(SUMMARY)) if r["agent"] not in agents.values()]
    hist = [r for r in csv.DictReader(open(HIST)) if r["agent"] not in agents.values()]
    for p, agent in agents.items():
        s = json.loads((ROOT / "data" / f"baseline_{p}.json").read_text())["summary"]
        note = "scripted hand play, no shop"
        if p == "lookahead":
            note += f"; MC expectimax, {s['draws']} draws, depth {s['depth']}"
        summary.append({
            "agent": agent, "mode": "scripted", "n_seeds": s["n"], "mean_blinds": round(s["mean_blinds"], 2),
            "blinds_ci95": round(s["blinds_ci"], 2), "mean_ante": round(s["mean_ante"], 2), "ante_ci95": round(s["ante_ci"], 2),
            "max_blinds": s["max_blinds"], "max_ante": s["max_ante"], "win_rate": s["win_rate"],
            "mean_steps": round(s["mean_steps"]), "note": note,
        })
        for k, v in s["hist"].items():
            hist.append({"agent": agent, "blinds_beaten": k, "seeds": v})
    with open(SUMMARY, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    with open(HIST, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["agent", "blinds_beaten", "seeds"]); w.writeheader(); w.writerows(hist)
    print(f"recorded {', '.join(agents.values())}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["greedy", "greedy-discard", "lookahead"])
