"""Copy-joker offers at R's captured shop exits (round24 replays of shop21 R arm LH2RAOa4, deals 952000-952449, Antes 4-6).
python3 -I exit_offers.py"""
import gzip, json, glob, os
from collections import Counter
R24 = '/home/lostcase/personal_projects/balatro_rl/archive/round24'
CP = {'j_blueprint': 'BP', 'j_brainstorm': 'BS'}
tot = Counter()
for c, rp in ((1, 'replay_952000'), (2, 'replay_c2'), (3, 'replay_c3')):
    games = {}
    for f in glob.glob(f'{R24}/{rp}/ckpt/*.jsonl.gz'):
        for line in gzip.open(f, 'rt'):
            r = json.loads(line); games[r['row']['seed']] = r
    s = Counter(); s['games'] = len(games)
    for seed, g in games.items():
        # split events into shop visits at NextRound; visit k (1-based) = k-th segment
        segs, cur = [], []
        for e in g['events']:
            cur.append(e)
            if e['action'] == 'NextRound': segs.append(cur); cur = []
        assert len(segs) == int(g['row']['shop_visits']), seed
        rao = {(x['step']): x for x in g['rao_log']}
        ex = json.load(gzip.open(f'{R24}/{rp}/exits/{seed}.json.gz'))['exits']
        assert len(ex) == len(g['rao_log']), seed
        for x in ex:
            s['exits'] += 1
            snap = x['snapshot']; dollars = int(snap['game']['dollars']); ante = snap['round_resets']['ante']
            seg = segs[x['visit'] - 1]; assert all(int(e['ante']) == ante for e in seg), (seed, x['visit'])
            nj = len(snap['areas']['jokers']); rl = rao[x['step']]
            last_rr = max([i for i, e in enumerate(seg) if e['action'] == 'Reroll'], default=-1)
            for i, e in enumerate(seg):                       # the network's buys in this visit
                if e['action'] == 'BuyCard' and e['key'] in CP and not e['rule']:
                    s[f'{CP[e["key"]]} net buy a{ante}'] += 1
                    s[f'{CP[e["key"]]} net buy final-roll a{ante}'] += i > last_rr
            for j in snap['areas']['shop_jokers']:
                k = j['center']
                if k not in CP: continue
                lab = CP[k]; cost = j['costs']['cost']; aff = cost <= dollars
                s[f'{lab} left a{ante}'] += 1; s[f'{lab} left aff a{ante}'] += aff
                s[f'{lab} left aff full a{ante}'] += aff and nj >= int(rl['slots'])
                s[f'{lab} left aff R-bought a{ante}'] += aff and rl['outcome'] == 'swap' and rl['buy_key'] == k
    print(f'copy {c}:', dict(sorted(s.items()))); tot.update(s)
print('pooled:', dict(sorted(tot.items())))
