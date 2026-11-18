"""Round 25 facts O1-O3 (no engine calls). Usage: python offer_facts.py RUN_DIR SHOP21_DIR
O1: per offered joker, the share of feasible moves whose selection-bank clear rate (32 draws) beats the observed board
    ('none') by >= 0.10, by the observed board's p-bin (bank A). Rough: 32 draws; best-of-many inflates.
O2: boards at Antes 4-6 exits holding cash-scaled jokers (spare money not idle).
O3: Antes 7-8 losses by boss and shortfall (chips / target), R arm, from blinds.csv.gz."""
import csv, gzip, json, os, sys
from collections import Counter, defaultdict
import numpy as np
run, s21 = sys.argv[1], sys.argv[2]
COPIES = [(1, 'replay_952000', 'analysis_952000'), (2, 'replay_c2', 'analysis_c2'), (3, 'replay_c3', 'analysis_c3')]
RES = ('bl_water', 'bl_needle', 'bl_wall')
bins = [(0, .05), (.05, .25), (.25, .5), (.5, .75), (.75, .95), (.95, 1.01)]
per_offer = defaultdict(lambda: [0, 0]); per_exit = defaultdict(lambda: [0, 0, []])
cash = Counter(); nexit = 0
for c, rp, an in COPIES:
    for line in open(os.path.join(run, an, 'exits.jsonl')):
        r = json.loads(line)
        o = ((r.get('conf', {}).get('A', {}) or {}).get('observed'))
        if not o or 'rate_sel' not in r: continue
        p = float(np.mean([ch == '1' for ch in o['flags']]))
        b = next(i for i, (lo, hi) in enumerate(bins) if lo <= p < hi)
        base = r['rate_sel'].get('none')
        if base is None: continue
        # per offered joker (buy_sid): best feasible move that buys it
        best = defaultdict(lambda: -1.0)
        for m in r['moves']:
            if not m.get('feasible') or not m.get('reserve_ok'): continue
            k = f"{m['kind']}:{m['i']}:{m['buy_sid']}" if m['kind'] == 'sell_buy' else None
            v = r['rate_sel'].get(k) if k else None
            if v is None:
                v = next((r['rate_sel'][kk] for kk in r['rate_sel'] if kk.endswith(f":{m['buy_sid']}") and kk.startswith(m['kind'])), None)
            if v is not None: best[m['buy_sid']] = max(best[m['buy_sid']], v)
        for sid, v in best.items():
            per_offer[b][0] += 1; per_offer[b][1] += (v - base) >= 0.10
        per_exit[b][0] += 1; per_exit[b][1] += any((v - base) >= 0.10 for v in best.values()); per_exit[b][2].append(len(best))
print('O1. Per offered joker (best feasible $25-reserve move buying it) vs the observed board, selection bank (32 draws)')
print('    p-bin of observed board | exits | offers | offers with gain >= 0.10 | share | exits with any | mean offers/exit | 1-(1-s)^10')
for i, (lo, hi) in enumerate(bins):
    n, k = per_offer[i]; ne, ke, lens = per_exit[i]
    s = k / n if n else float('nan')
    print(f'    [{lo:.2f},{min(hi,1):.2f}) | {ne} | {n} | {k} | {s:.3f} | {ke} | {np.mean(lens) if lens else 0:.2f} | {1-(1-s)**10:.2f}')
# O2 cash-scaled jokers on board at exits
CASH = ('j_bull', 'j_bootstraps')
for c, rp, an in COPIES:
    for f in os.listdir(os.path.join(run, rp, 'exits')):
        d = json.load(gzip.open(os.path.join(run, rp, 'exits', f)))
        for e in d['exits']:
            nexit += 1
            keys = {j['center'] for j in e['snapshot']['areas']['jokers']}
            for k in CASH:
                if k in keys: cash[k] += 1
            if keys & set(CASH): cash['any'] += 1
print(f'\nO2. Antes 4-6 exits whose board holds a cash-scaled joker: {dict(cash)} of {nexit}')
# O3 Antes 7-8 losses, R arm
print('\nO3. Antes 7-8 lost blinds, R arm (3 copies): by slot/boss, chips/target median, hands played')
L = []
for d in sorted(os.listdir(s21)):
    if not d.endswith('+shopLH2RAOa4'): continue
    for b in csv.DictReader(gzip.open(os.path.join(s21, d, 'blinds.csv.gz'), 'rt')):
        if int(b['ante']) in (7, 8) and b['outcome'] != 'beaten':
            L.append(b)
by = defaultdict(list)
for b in L:
    by[(b['ante'], b['slot'] if b['slot'] != 'Boss' else b['blind_key'])].append(float(b['chips']) / float(b['target']))
for k in sorted(by, key=lambda k: (k[0], -len(by[k]))):
    xs = by[k]; print(f'   ante {k[0]} {k[1]}: {len(xs)} lost, chips/target median {np.median(xs):.2f}, within 25% {np.mean([x >= .75 for x in xs]):.2f}')
