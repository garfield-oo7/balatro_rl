"""The 5M reading of hypothesis.md for one arm, with A2 and v3.1 beside it. Read-only.

Usage: gate_5m.py [RUN]   e.g. v3_1L; without RUN, only the two reference recipes.
  RUN's logs:  $J/run/logs/RUN_s{1,2,3}.*.log      RUN's curve games: $J/run/eval/RUN_5M_dev200/summary.json
  (J defaults to ~/personal_projects/balatro_rl/jobs/v31t)

Per copy: training mean ante reached (balatro/mean_ante_reached), approx_kl and clip_fraction, each the mean of the
logged updates in the 0.5M window ending at 5M, (4.5M, 5.0M] (logs parsed as kl_analysis/parse_logs.series does, so a
resumed launch replaces the rows it repeats). Pooled over the 600 curve games: the share beating the Ante 5 Boss
(summary.json pooled.ante_boss_beaten["5"]) and wins.
PASS needs ante >= 3.65 in at least 2 of 3 copies and an Ante 5 Boss share >= 0.30.

Note on the reference numbers: hypothesis.md prints A2 3.83 / 3.75 / 3.90 and v3.1 3.45 / 3.50 / 3.41. Those are the
means over (5.0M, 5.5M], printed here as "contract window" for the two references. The arms stop at 5M, so the bar is
read on (4.5M, 5.0M], where A2 reads 3.75 / 3.89 / 3.87 and v3.1 3.46 / 3.47 / 3.42: the 3.65 bar splits the copies the
same way in both windows.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
J = Path(os.environ.get("J", JOBS / "v31t"))
# the parser beside this file in the repository, or the job copy's when install_run.sh has copied this file to $J/
for d in (Path(__file__).resolve().parents[1] / "v31", J / "run/notes/decisions/v3/v31"):
    if (d / "kl_analysis/parse_logs.py").exists():
        sys.path.insert(0, str(d / "kl_analysis"))
        break
import parse_logs  # noqa: E402
REFS = {"A2": (JOBS / "v3a2/run/logs/v3_0_short_s{k}.*.log", JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200"),
        "v3.1": (JOBS / "v31/run/logs/v3_1_s{k}.*.log", JOBS / "v31/run/eval/curves/v3_1_5013504_dev200")}
WINDOW, CONTRACT = (4_500_000, 5_000_000), (5_000_000, 5_500_000)
METRICS = ("balatro/mean_ante_reached", "train/approx_kl", "train/clip_fraction")
ANTE_BAR, COPIES_BAR, BOSS5_BAR = 3.65, 2, 0.30


def window(rows: list[dict], lo: int, hi: int) -> dict | None:
    ts = np.array([r["time/total_timesteps"] for r in rows])
    sel = np.flatnonzero((ts > lo) & (ts <= hi))
    if len(sel) == 0 or ts.max() < hi - 8192:
        return None
    return {m: float(np.nanmean([rows[i].get(m, np.nan) for i in sel])) for m in METRICS} | {"updates": len(sel)}


def reading(name: str, logs: str, curve: Path, contract: bool = False) -> bool | None:
    parse_logs.RUNS[name] = str(logs)
    print(f"== {name}")
    antes = []
    for k in (1, 2, 3):
        rows = parse_logs.series(name, k)
        w = window(rows, *WINDOW)
        if w is None:
            print(f"  s{k}: no complete (4.5M, 5.0M] window in the logs ({len(rows)} updates logged)")
            antes.append(None)
            continue
        antes.append(w["balatro/mean_ante_reached"])
        line = (f"  s{k}: ante {w['balatro/mean_ante_reached']:.2f}  approx_kl {w['train/approx_kl']:.4f}  "
                f"clip_fraction {w['train/clip_fraction']:.3f}  ({w['updates']} updates in (4.5M, 5.0M])")
        if contract and (c := window(rows, *CONTRACT)):
            line += f"  | contract window (5.0M, 5.5M]: ante {c['balatro/mean_ante_reached']:.2f}"
        print(line)
    summary = curve / "summary.json"
    boss5 = None
    if summary.exists():
        s = json.loads(summary.read_text())
        pooled = s["pooled"]
        boss5 = pooled["ante_boss_beaten"]["5"]
        per = " / ".join(f"{c['ante_boss_beaten']['5']:.3f}" for c in s["copies"].values())
        print(f"  curve games {pooled['games']}: Ante 5 Boss beaten {boss5:.1%} pooled (copies {per}); "
              f"wins {pooled['wins']}  ({summary})")
        if pooled["games"] != 600:
            print(f"  WARNING: {pooled['games']} curve games, not 600")
    else:
        print(f"  no curve summary {summary}")
    if None in antes or boss5 is None:
        print(f"  {name}: INCOMPLETE")
        return None
    n_ok = sum(a >= ANTE_BAR for a in antes)
    ok = n_ok >= COPIES_BAR and boss5 >= BOSS5_BAR
    print(f"  {name}: {'PASS' if ok else 'FAIL'}  (ante >= {ANTE_BAR} in {n_ok} of 3 copies, bar {COPIES_BAR}; "
          f"Ante 5 Boss {boss5:.1%}, bar {BOSS5_BAR:.0%})")
    return ok


def main() -> None:
    run = sys.argv[1] if len(sys.argv) > 1 else None
    for name, (logs, curve) in REFS.items():
        reading(name, logs, curve, contract=True)
    if run:
        ok = reading(run, J / "run/logs" / f"{run}_s{{k}}.*.log", J / "run/eval" / f"{run}_5M_dev200")
        print(f"GATE 5M {run}: {'INCOMPLETE' if ok is None else 'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
