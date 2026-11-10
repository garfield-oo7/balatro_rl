"""Four-cell attribution for shop05 step 2 (frozen pre-registration, "Attribution"), with logs/shop01c_primary.py's
copies-mean rule: per panel deal, the mean over the three copies of the paired difference; mean and 1.96 sd/sqrt(300)
over the 300 deals.

Cells (rows of data/jackdaw_0.2.3/per_seed.csv, greedy): M_on `shop05m_sK+shopAM`, M_off `shop05m_sK`,
C_on `shop05c_sK+shopAM`, C_off `shop05c_sK`. Contrasts: C_on - C_off, M_on - C_on, M_off - C_off, M_on - M_off, and the
per-deal interaction (M_on - M_off) - (C_on - C_off), computed (shop04's script printed a hard-coded zero).
Validation: every cell must exist for every copy with exactly deals 100000-100299, one row each (duplicates refused).

Usage: python3 -I notes/decisions/rust_port/shop05/results/attribution.py [--data per_seed.csv]
         [--m shop05m --c shop05c --rule +shopAM]          (defaults: shop05's cells)
Proof on shop04's rows (--m shop04s --c shop04c --rule +shopAS) reproduces shop04/results/attribution.txt and gives a
computed interaction of 0 on every deal.
"""
import argparse
import collections
import csv
import math

p = argparse.ArgumentParser()
p.add_argument("--data", default="data/jackdaw_0.2.3/per_seed.csv")
p.add_argument("--m", default="shop05m")
p.add_argument("--c", default="shop05c")
p.add_argument("--rule", default="+shopAM")
a = p.parse_args()

r = collections.defaultdict(dict)
dup = collections.Counter()
for row in csv.DictReader(open(a.data)):
    if row["mode"] == "greedy":
        if int(row["seed"]) in r[row["agent"]]:
            dup[row["agent"]] += 1
        r[row["agent"]][int(row["seed"])] = float(row["blinds"])
SEEDS = list(range(100000, 100300))
CELLS = {"M_on": f"{a.m}_s{{}}{a.rule}", "M_off": f"{a.m}_s{{}}", "C_on": f"{a.c}_s{{}}{a.rule}", "C_off": f"{a.c}_s{{}}"}
for cell, pat in CELLS.items():
    for k in (1, 2, 3):
        name = pat.format(k)
        assert name in r, f"{cell}: no rows for {name}"
        assert not dup[name], f"{cell}: {name} has {dup[name]} duplicate deal rows"
        assert sorted(r[name]) == SEEDS, f"{cell}: {name} is not exactly deals 100000-100299"


def ci(x):
    m = sum(x) / len(x)
    sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
    return m, 1.96 * sd / math.sqrt(len(x))


def diff(cell_a, cell_b, k):
    x, y = r[CELLS[cell_a].format(k)], r[CELLS[cell_b].format(k)]
    return [x[s] - y[s] for s in SEEDS]


def report(name, per):
    print(name)
    for k, d in zip((1, 2, 3), per):
        m, h = ci(d)
        print(f"  seed {k}: d {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f}); games differing {sum(v != 0 for v in d)}")
    m, h = ci([sum(p[i] for p in per) / 3 for i in range(300)])
    print(f"  copies-mean {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f})")


print("Four-cell attribution. " + ", ".join(f"{c} {p.format('K')}" for c, p in CELLS.items()) + ".\n")
report("C_on - C_off (the rule's test-time effect on the control agent)", [diff("C_on", "C_off", k) for k in (1, 2, 3)])
report("M_on - C_on (training with the rule, at fixed test rule)", [diff("M_on", "C_on", k) for k in (1, 2, 3)])
report("M_off - C_off (training with the rule, rule off at test)", [diff("M_off", "C_off", k) for k in (1, 2, 3)])
report("M_on - M_off (the rule's test-time effect on the trained agent)", [diff("M_on", "M_off", k) for k in (1, 2, 3)])
inter = [[x - y for x, y in zip(diff("M_on", "M_off", k), diff("C_on", "C_off", k))] for k in (1, 2, 3)]
report("interaction (M_on - M_off) - (C_on - C_off), per deal", inter)
