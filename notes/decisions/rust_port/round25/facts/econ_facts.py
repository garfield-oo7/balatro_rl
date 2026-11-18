"""Round 25 facts E1-E4: money and shop actions in shop21's committed records (stdlib only).
Usage: python econ_facts.py DATA_DIR  (DATA_DIR = data/shop21_rao_952000/shop_baseline)"""
import csv, gzip, sys, os, statistics as st
from collections import Counter, defaultdict
root = sys.argv[1]
def q(xs, p):
    xs = sorted(xs); return xs[min(len(xs)-1, int(p*(len(xs)-1)+0.5))] if xs else float('nan')
for arm in ('LH2RAOa4', 'LH2AOa4'):
    dirs = [os.path.join(root, d) for d in sorted(os.listdir(root)) if d.endswith('+shop'+arm)]
    print(f'\n######## arm {arm}: {len(dirs)} copies')
    ev = Counter(); evante = defaultdict(Counter); spend = defaultdict(Counter)
    vis = defaultdict(lambda: defaultdict(list))
    endmoney = defaultdict(list); runs = []
    for d in dirs:
        for r in csv.DictReader(open(os.path.join(d, 'events.csv'))):
            a = int(r['ante']); k = (r['phase'], r['action'], r['set'])
            ev[k] += 1; evante[min(a, 8)][k] += 1
            try: spend[min(a, 8)][(r['action'], r['set'])] += int(r['cost'] or 0)
            except ValueError: pass
        for r in csv.DictReader(open(os.path.join(d, 'visits.csv'))):
            a = min(int(r['ante']), 8)
            for f in ('dollars_in', 'joker_buys', 'planet_buys', 'packs_opened', 'rerolls', 'reroll_spend', 'econ_buys', 'swaps', 'pack_picks'):
                vis[a][f].append(float(r[f]))
        for r in csv.DictReader(open(os.path.join(d, 'runs.csv'))):
            runs.append(r)
        bl = list(csv.DictReader(gzip.open(os.path.join(d, 'blinds.csv.gz'), 'rt')))
        last = {}
        for b in bl: last[b['seed']] = b
        for s, b in last.items():
            endmoney[(b['outcome'], min(int(b['ante']), 8))].append(int(b['dollars_end'] or 0))
    print('E1 visits by ante: n, dollars_in q25/med/q75, mean per visit: joker_buys planet_buys packs_opened rerolls reroll_spend econ_buys')
    for a in sorted(vis):
        v = vis[a]; n = len(v['dollars_in'])
        print(f"  ante {a}: n={n} $ {q(v['dollars_in'],.25):.0f}/{q(v['dollars_in'],.5):.0f}/{q(v['dollars_in'],.75):.0f} | "
              + ' '.join(f"{f}={sum(v[f])/n:.3f}" for f in ('joker_buys','planet_buys','packs_opened','rerolls','reroll_spend','econ_buys','pack_picks')))
    print('E2 event counts (phase, action, set): total')
    for k, c in ev.most_common(40): print('  ', k, c)
    print('E2b events per ante for top shop actions')
    keys = [k for k, _ in ev.most_common(12)]
    for a in sorted(evante): print('  ante', a, ' '.join(f"{k[1]}/{k[2]}={evante[a][k]}" for k in keys if evante[a][k]))
    print('E3 dollars at the final blind (last blinds row) by outcome, ante: n q25/med/q75')
    for k in sorted(endmoney):
        xs = endmoney[k]; print(f'  {k}: n={len(xs)} {q(xs,.25)}/{q(xs,.5)}/{q(xs,.75)}')
    print('E4 interest per run (sum) and shop visits: mean')
    inter = [sum(int(x) for x in r['interest'].split()) for r in runs]
    print(f'  interest mean {st.mean(inter):.1f}, median {q(inter,.5)}; visits mean {st.mean(int(r["shop_visits"]) for r in runs):.1f}')
