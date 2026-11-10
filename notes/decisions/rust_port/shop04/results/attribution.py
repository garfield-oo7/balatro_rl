"""Four-cell attribution for shop04 (frozen pre-registration, secondary 2), with logs/shop01c_primary.py's copies-mean rule:
per panel deal, the mean over the three copies of the paired difference; mean and 1.96 sd/sqrt(300) over the 300 deals.
Usage: python3 -I notes/decisions/rust_port/shop04/results/attribution.py > .../attribution.txt"""
import csv, collections, math
r = collections.defaultdict(dict)
for row in csv.DictReader(open('data/jackdaw_0.2.3/per_seed.csv')):
    if row['mode'] == 'greedy':
        r[row['agent']][int(row['seed'])] = float(row['blinds'])
seeds = list(range(100000, 100300))
def ci(x):
    m = sum(x) / len(x); sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)); return m, 1.96 * sd / math.sqrt(len(x))
def contrast(name, a, b):
    print(name); per = []
    for k in (1, 2, 3):
        assert sorted(r[a.format(k)]) == seeds and sorted(r[b.format(k)]) == seeds
        d = [r[a.format(k)][s] - r[b.format(k)][s] for s in seeds]; per.append(d); m, h = ci(d)
        print(f"  seed {k}: d {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f}); games differing {sum(v != 0 for v in d)}")
    m, h = ci([sum(p[i] for p in per) / 3 for i in range(300)])
    print(f"  copies-mean {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f})")
print("Four-cell attribution. S_on shop04s_sK+shopAS, S_off shop04s_sK, C_on shop04c_sK+shopAS, C_off shop04c_sK.\n")
contrast("C_on - C_off (the rules' test-time effect on the control agent)", "shop04c_s{}+shopAS", "shop04c_s{}")
contrast("S_on - C_on (the training bundle at fixed rules)", "shop04s_s{}+shopAS", "shop04c_s{}+shopAS")
contrast("S_off - C_off (the training bundle, rules off)", "shop04s_s{}", "shop04c_s{}")
contrast("S_on - S_off (the rules' test-time effect on the nudged agent)", "shop04s_s{}+shopAS", "shop04s_s{}")
print("interaction (S_on - S_off) - (C_on - C_off): 0 on every deal (both terms are 0 on every deal)")
