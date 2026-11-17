"""shop04 failure readouts (secondary 6 in part): per-ante pass rates (shop03's mapping: Ante A cleared when blinds >= 3A,
reached when >= 3(A-1); conditional, survivorship caveat), where games end, and money held at shop entry by ante, from
data/jackdaw_0.2.3/per_seed.csv and shop_baseline/<row>/visits.csv. Pooled over 3 copies x 300 panel deals.
Usage: python3 -I notes/decisions/rust_port/shop04/results/failure_readouts.py"""
import csv, collections
B = collections.defaultdict(dict)
for r in csv.DictReader(open('data/jackdaw_0.2.3/per_seed.csv')):
    if r['mode'] == 'greedy': B[r['agent']][int(r['seed'])] = int(float(r['blinds']))
arms = {'shop03 (own shop)': ['shop03_s%d' % k for k in (1, 2, 3)],
        'shop04c (own shop)': ['shop04c_s%d' % k for k in (1, 2, 3)],
        'shop04s + rules (AS)': ['shop04s_s%d+shopAS' % k for k in (1, 2, 3)]}
own = {'shop03 (own shop)': ['shop03_s%d+ownshop' % k for k in (1, 2, 3)],
       'shop04c (own shop)': ['shop04c_s%d+ownshop' % k for k in (1, 2, 3)],
       'shop04s + rules (AS)': ['shop04s_s%d+shopAS' % k for k in (1, 2, 3)]}
print("Per-ante pass rates, 900 games per arm (conditional on reaching the ante)")
print("%-22s" % "arm" + "".join("  A%d reach  pass" % a for a in range(1, 9)) + "  wins")
for name, ags in arms.items():
    g = [B[a][s] for a in ags for s in B[a]]
    line = "%-22s" % name
    for A in range(1, 9):
        reach = sum(b >= 3 * (A - 1) for b in g); clear = sum(b >= 3 * A for b in g)
        line += "  %8d %5.3f" % (reach, clear / reach if reach else float('nan'))
    print(line + "  %4d" % sum(b >= 24 for b in g))
print("\nWhere games end: share of 900 games ending in each ante (blinds // 3 + 1; 24 = win)")
for name, ags in arms.items():
    g = [B[a][s] for a in ags for s in B[a]]; c = collections.Counter(min(b // 3 + 1, 9) for b in g)
    print("%-22s" % name + " ".join("A%d %4.1f%%" % (A, 100 * c[A] / len(g)) for A in range(1, 9)) + " win %.1f%%" % (100 * c[9] / len(g)))
print("\nMoney at shop entry (mean dollars_in per visit) and rerolls per visit, by ante, pooled over copies")
for name, rows in own.items():
    m = collections.defaultdict(list); rr = collections.defaultdict(list)
    for row in rows:
        for v in csv.DictReader(open('data/jackdaw_0.2.3/shop_baseline/%s/visits.csv' % row)):
            m[int(v['ante'])].append(float(v['dollars_in'])); rr[int(v['ante'])].append(float(v['rerolls']))
    print("%-22s" % name + " ".join("A%d $%4.1f r%.2f" % (A, sum(m[A]) / len(m[A]), sum(rr[A]) / len(rr[A])) for A in range(1, 9) if m[A]))
