import csv, math, numpy as np, collections, sys
r = collections.defaultdict(dict)
for row in csv.DictReader(open('data/jackdaw_ca0c061/per_seed.csv')):
    if row['mode'] in ('greedy', 'n/a'): r[row['agent']][int(row['seed'])] = float(row['blinds'])
look = {}
for row in csv.DictReader(open('runs/step0_lookahead_shopC/per_seed.csv')):
    if row['player'] == 'lookahead' and row['arm'] == 'C': look[int(row['seed'])] = float(row['blinds'])
r['lookahead+shopC'] = look
seeds = sorted(r['gapw01_s1+shopC'])
def vec(a): return np.array([r[a][s] for s in seeds])
def ci(x): return x.mean(), 1.96 * x.std(ddof=1) / math.sqrt(len(x))
tag = sys.argv[1] if len(sys.argv) > 1 else '1M'
for base in ('gapw01_s{k}', 'run07_s{k}', 'run08_s{k}', 'run10_s{k}@2M', 'lookahead'):
    ds = []
    for k in (1, 2, 3):
        a = f'ft01_s{k}@{tag}+shopC'; b = 'lookahead+shopC' if base == 'lookahead' else base.format(k=k) + '+shopC'
        if a not in r or b not in r: print(' missing', a, b); continue
        d = vec(a) - vec(b); ds.append(d)
        m, h = ci(d); print(f'{a} - {b}: {m:+.2f} +/- {h:.2f} (better {int((d>0).sum())} / worse {int((d<0).sum())})')
    if len(ds) == 3:
        m, h = ci(np.mean(ds, 0)); print(f'  copies-mean vs {base}: {m:+.2f} +/- {h:.2f}  (CI {m-h:+.2f} to {m+h:+.2f})')
for k in (1, 2, 3):
    a = f'ft01_s{k}@{tag}+shopC'
    if a in r: x = vec(a); print(a, f'{x.mean():.2f}', 'wins', int((x >= 24).sum()), 'zero', int((x == 0).sum()), 'below6', int((x < 6).sum()))
for k in (1,2,3):
    x = vec(f'gapw01_s{k}+shopC'); print(f'gapw01_s{k}+shopC wins', int((x >= 24).sum()))
