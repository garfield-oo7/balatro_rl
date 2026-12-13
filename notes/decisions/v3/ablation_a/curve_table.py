"""Learning-curve table from the night-2 evaluations (read-only).

    python3 curve_table.py OUT.md

Reads every jobs/v3a/run/eval/curves/<recipe>_<step>_dev200/summary.json (first 200 V3_DEV deals) and the two
1,000-deal evaluations of the 30M finals (v3.0: jobs/v3/run/eval/v3_0_30M_dev, Ablation A:
jobs/v3a/run/eval/v3_0_myopic_30M_dev). Writes a Markdown table: per recipe and checkpoint, wins, win rate and mean
blinds per copy and pooled.
"""
import json
import re
import sys
from pathlib import Path

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
ROWS = []


def row(recipe, step, n, summ):
    copies = summ["copies"]
    per = []
    wins = games = 0
    blinds = 0.0
    for name in sorted(copies):
        c = copies[name]
        per.append(f"{c['wins']}/{c['games']} ({100 * c['win_rate']:.1f}%), {c['mean_blinds']:.2f}")
        wins += c["wins"]
        games += c["games"]
        blinds += c["mean_blinds"] * c["games"]
    ROWS.append((recipe, step, n, wins, games, blinds / games, per))


for d in sorted((JOBS / "v3a/run/eval/curves").glob("*_dev200")):
    m = re.match(r"(v3_0(?:_myopic)?)_(\d+|final)_dev200", d.name)
    s = d / "summary.json"
    if m and s.is_file():
        row(m.group(1), m.group(2), 200, json.loads(s.read_text()))
for recipe, d in (("v3_0", JOBS / "v3/run/eval/v3_0_30M_dev"), ("v3_0_myopic", JOBS / "v3a/run/eval/v3_0_myopic_30M_dev")):
    s = d / "summary.json"
    if s.is_file():
        row(recipe, "final", 1000, json.loads(s.read_text()))

key = lambda r: (r[0], 10**12 if r[1] == "final" else int(r[1]), r[2])
lines = ["| Recipe | Checkpoint | Deals per copy | Pooled wins | Pooled win rate | Pooled mean blinds | s1 | s2 | s3 |",
         "|---|---|---:|---:|---:|---:|---|---|---|"]
for r in sorted(ROWS, key=key):
    recipe, step, n, wins, games, mb, per = r
    lines.append(f"| {recipe} | {step} | {n} | {wins}/{games} | {100 * wins / games:.1f}% | {mb:.2f} | " + " | ".join(per) + " |")
Path(sys.argv[1]).write_text("\n".join(lines) + "\n\nPer copy: wins/games (win rate), mean blinds beaten.\n")
print("\n".join(lines))
