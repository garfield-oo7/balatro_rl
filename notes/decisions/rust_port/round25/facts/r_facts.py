"""Round 25 facts R1-R2 (no engine calls). Usage: python r_facts.py RUN_DIR
R1: how rule R ended at each captured exit (Antes 4-6). R2: for resource-boss and Ante 4-6 losses, the fixed-policy
clear rate of the observed board at the ante's earlier exits (did the board look hopeless already before the last shop?)."""
import gzip, json, os, sys
from collections import Counter, defaultdict
import numpy as np
run = sys.argv[1]
COPIES = [(1, 'replay_952000', 'analysis_952000'), (2, 'replay_c2', 'analysis_c2'), (3, 'replay_c3', 'analysis_c3')]
RES = ('bl_water', 'bl_needle', 'bl_wall')
blinds, scored, rout = {}, {}, Counter()
for c, rp, an in COPIES:
    p = os.path.join(run, rp, 'results.json')
    data = json.load(open(p)) if os.path.exists(p) else json.load(gzip.open(p + '.gz'))
    for x in data['results']:
        for b in x['blinds']: blinds[(c, int(b['seed']), int(b['blind_no']))] = b
    for line in open(os.path.join(run, an, 'exits.jsonl')):
        r = json.loads(line); scored[(c, r['deal'], r['blinds_done'] + 1)] = r; rout[r['r_outcome']] += 1
print('R1. rule R outcome at the 8,764 captured exits:', dict(rout.most_common()))
def p(k):
    o = ((scored.get(k) or {}).get('conf', {}).get('A', {}) or {}).get('observed')
    return None if not o else float(np.mean([ch == '1' for ch in o['flags']]))
print('\nR2. Boss fights in Antes 4-6: fixed-policy clear rate of the board at the exit before the ante\'s Small (pos 0),'
      ' before Big (pos 1) and before the Boss (pos 2); p is for the NEXT blind at each exit, so only pos 2 is scored on the boss')
for name, f in (('resource lost', lambda b: b['blind_key'] in RES and b['outcome'] != 'beaten'),
                ('resource beaten', lambda b: b['blind_key'] in RES and b['outcome'] == 'beaten'),
                ('other boss lost', lambda b: b['blind_key'] not in RES and b['outcome'] != 'beaten')):
    ps = []
    for k, b in blinds.items():
        if b['slot'] != 'Boss' or not 4 <= int(b['ante']) <= 6 or not f(b): continue
        ps.append(p(k))
    ps = [x for x in ps if x is not None]
    print(f'  {name}: n={len(ps)}; boss p<0.05 {np.mean([x < .05 for x in ps]):.2f}, <0.25 {np.mean([x < .25 for x in ps]):.2f}, >=0.75 {np.mean([x >= .75 for x in ps]):.2f}')
# Losses by where the game ended in this cohort (all three copies): ante, slot, p-bin of the last board
print('\nR3. Every Antes 4-6 loss (any blind), by the fixed-policy clear rate of the board at the exit before it')
L = [(b, p(k)) for k, b in blinds.items() if 4 <= int(b['ante']) <= 6 and b['outcome'] != 'beaten']
L = [(b, x) for b, x in L if x is not None]
for lo, hi in ((0, .05), (.05, .5), (.5, .95), (.95, 1.01)):
    sub = [b for b, x in L if lo <= x < hi]
    print(f'  p in [{lo},{min(hi,1)}): {len(sub)} of {len(L)} losses; by slot {dict(Counter(b["slot"] for b in sub))}')
