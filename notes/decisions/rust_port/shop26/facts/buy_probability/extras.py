"""Context for buy_probability.md (records only, no engine).
(a) the network's greedy Blueprint buys in the shop13c panel (own shop, 900 games): ante, dollars, and whether a sale
    came first in that visit; (b) Brainstorm net buys in the Round 24 replays: preceded by a net sale in the visit?;
(c) per-decision multiplier: network decisions on the final roll (after the visit's last Reroll, NextRound included)
    at the 55 copy-joker exits.
Usage: python3 -I extras.py > extras.out"""
import csv, glob, gzip, json
from collections import Counter
ROOT = '/home/lostcase/.t3/worktrees/balatro_rl/joker-order-training-pl-959a930212052f25'
R24 = '/home/lostcase/personal_projects/balatro_rl/archive/round24'
P = ROOT + '/data/jackdaw_0.2.3/shop_baseline'
print('(a) greedy net shop BuyCard of j_blueprint, panel 100000, own shop (events.csv)')
for c in (1, 2, 3):
    f = f'{P}/shop13c_s{c}+ov2+ownshop/events.csv'
    ev = list(csv.DictReader(open(f)))
    for i, e in enumerate(ev):
        if e['action'] == 'BuyCard' and e['key'] == 'j_blueprint' and not e['rule']:
            j = i - 1; before = []
            while j >= 0 and ev[j]['seed'] == e['seed'] and ev[j]['action'] != 'NextRound':
                before.append(ev[j]['action'] + ':' + ev[j]['key']); j -= 1
            print(f'  s{c} seed {e["seed"]} ante {e["ante"]} dollars {e["dollars"]} cost {e["cost"]} | same visit before: {list(reversed(before))}')
print('(b) net BuyCard of j_brainstorm in the Round 24 replays (Antes 4-6): a net SellJoker earlier in that visit?')
mult = []
for c, rp in ((1, 'replay_952000'), (2, 'replay_c2'), (3, 'replay_c3')):
    games = {}
    for f in glob.glob(f'{R24}/{rp}/ckpt/*.jsonl.gz'):
        for line in gzip.open(f, 'rt'):
            r = json.loads(line); games[r['row']['seed']] = r
    for seed, g in games.items():
        segs, cur = [], []
        for e in g['events']:
            cur.append(e)
            if e['action'] == 'NextRound': segs.append(cur); cur = []
        for seg in segs:
            for i, e in enumerate(seg):
                if e['action'] == 'BuyCard' and e['key'] == 'j_brainstorm' and not e['rule'] and 4 <= int(e['ante']) <= 6:
                    sold = [x['key'] for x in seg[:i] if x['action'] == 'SellJoker' and not x['rule']]
                    print(f'  copy {c} seed {seed} ante {e["ante"]} dollars {e["dollars"]} net sales before in visit: {sold}')
        ex = json.load(gzip.open(f'{R24}/{rp}/exits/{seed}.json.gz'))['exits']
        for x in ex:
            s = x['snapshot']; d = int(s['game']['dollars'])
            if not any(o['center'] in ('j_blueprint', 'j_brainstorm') and int(o['costs']['cost']) <= d for o in s['areas']['shop_jokers']):
                continue
            seg = segs[x['visit'] - 1]
            last = max([i for i, e in enumerate(seg) if e['action'] == 'Reroll'], default=-1)
            net = [e for e in seg[last + 1:] if not e['rule']]
            mult.append(len(net))
print('(c) network decisions on the final roll at the copy-joker exits (NextRound included):', dict(sorted(Counter(mult).items())),
      f'mean {sum(mult)/len(mult):.2f} n {len(mult)}')
