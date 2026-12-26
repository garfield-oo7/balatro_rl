"""Pairing check (a 5M copy against its 1M sibling through 1M steps), plateau statistics after 2M
steps (range, first-half and second-half means of the logged points at or after 2,000,000), and
mean ± sample sd across the seeds of each recipe from data/eval_summary.csv.

Usage (from the project folder):
    .balatro/bin/python scripts/curve_stats.py run03 run03_s1 run03_s2 run03_s3
"""
import csv
import statistics as st
import sys
from collections import defaultdict

METRICS = {"mean_blinds_beaten", "max_ante_reached", "entropy_loss", "explained_variance"}


def sibling(run):
    return run.replace("run03", "run02")


def _points(source):
    """Parse every number, even in unrequested series. The original checks value first."""
    reader = csv.reader(source)
    if next(reader, None) != ["run", "step", "metric", "value"]:
        source.seek(0)
        for row in csv.DictReader(source):
            value = float(row["value"])
            yield row["run"], row["metric"], int(row["step"]), value
        return

    for row in reader:
        if not row:
            continue
        if len(row) != 4:  # Match DictReader for missing and extra columns.
            row = (row[:4] + [None] * 4)[:4]
        run, step, metric, value = row
        value = float(value)
        yield run, metric, int(step), value


def load_curves(runs):
    wanted = set(runs) | {sibling(run) for run in runs}
    cur = defaultdict(lambda: defaultdict(dict))
    with open("data/training_curves.csv") as source:
        for run, metric, step, value in _points(source):
            if run in wanted and metric in METRICS:
                cur[run][metric][step] = value
    return cur


def print_run(run, cur):
    sib = sibling(run)
    mb = cur[run]["mean_blinds_beaten"]
    sm = cur[sib]["mean_blinds_beaten"]
    common = [s for s in sm if s <= 1_000_000 and s in mb]
    same = sum(1 for s in common if abs(mb[s] - sm[s]) < 1e-9)
    print(f"{run}: vs {sib} through 1M: {same}/{len(common)} logged points identical "
          f"({len([s for s in sm if s<=1_000_000])} sibling points)")
    pts = {"500k": 500_000, "1M": 1_000_000, "1.5M": 1_500_000, "2M": 2_000_000, "2.5M": 2_500_000, "3M": 3_000_000, "4M": 4_000_000, "5M": max(mb)}
    steps = sorted(mb)
    at = {}
    for k, v in pts.items():
        s = max((x for x in steps if x <= v), default=steps[0])
        at[k] = mb[s]
    print("  mean_blinds at", {k: round(v, 2) for k, v in at.items()})
    late = [(s, v) for s, v in sorted(mb.items()) if s >= 2_000_000]
    vals = [v for _, v in late]
    half = len(vals) // 2
    print(f"  after 2M: {len(vals)} updates, range {min(vals):.2f}-{max(vals):.2f}, "
          f"first-half mean {st.mean(vals[:half]):.2f}, second-half mean {st.mean(vals[half:]):.2f}, overall {st.mean(vals):.2f} sd {st.stdev(vals):.2f}")
    for lo, hi in [(2.5, 3.2), (2.0, 3.0), (1.5, 2.5), (1.0, 2.0)]:
        print(f"    in [{lo},{hi}]: {sum(lo <= v <= hi for v in vals)}/{len(vals)}")
    ma = cur[run]["max_ante_reached"]
    print(f"  max ante in training: {int(max(ma.values()))}; first step at ante 5: {min((s for s,v in ma.items() if v>=5), default=None)}")
    ent = cur[run]["entropy_loss"]
    ev = cur[run]["explained_variance"]
    print(f"  entropy at end {ent[max(ent)]:.2f}, mean after 2M {st.mean(v for s,v in ent.items() if s>=2e6):.2f}; explained_variance at end {ev[max(ev)]:.2f}, mean after 2M {st.mean(v for s,v in ev.items() if s>=2e6):.2f}")


def main(runs):
    cur = load_curves(runs)
    with open("data/eval_summary.csv") as source:
        summ = {r["agent"]: r for r in csv.DictReader(source) if r["mode"] == "greedy"}
    for run in runs:
        print_run(run, cur)
    for base in ("run02", "run03"):
        xs = [float(summ[a]["mean_blinds"]) for a in summ if a == base or a.startswith(base + "_s")]
        names = [a for a in summ if a == base or a.startswith(base + "_s")]
        if len(xs) > 1:
            print(f"{base} set {names}: {xs} mean {st.mean(xs):.2f} sd {st.stdev(xs):.2f} range {min(xs):.2f}-{max(xs):.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])
