import json, collections, csv
import numpy as np
def load(path, arm):
    for r in json.load(open(path))['results']:
        if r['arm']==arm: return r
R={}
for k in (1,2,3):
    R[f'shop02_s{k}']=load(f'runs/shop02_s{k}_panel/results.json','A')
    R[f'shop01b_s{k}']=load(f'runs/shop01b_s{k}_panel/results.json','A')
    R[f'shop01b_s{k}+C']=load(f'runs/shop01b_s{k}_panel/results.json','C')
# 0. arm A rows == per_seed.csv
rec=collections.defaultdict(dict)
for r in csv.DictReader(open('data/jackdaw_42404f6/per_seed.csv')):
    if r['mode']=='greedy': rec[r['agent']][int(r['seed'])]=int(float(r['blinds']))
for k in (1,2,3):
    a=f'shop02_s{k}'; got={x['seed']:x['blinds'] for x in R[a]['rows']}
    print(a,'arm A == per_seed.csv:', got==rec[a])
# 1. sell gains: dollars delta to next event in same seed/same phase run
print('\n== sell gains (dollars_next - dollars_now, where next event follows in the same shop visit)')
for name,r in R.items():
    ev=r['events']; gains=[]; ratios=[]
    for i,e in enumerate(ev[:-1]):
        n=ev[i+1]
        if e['action']=='SellJoker' and n['seed']==e['seed'] and n['ante']==e['ante'] and n['phase']=='shop' and n['action']!='NextRound':
            g=n['dollars']-e['dollars']; gains.append(g)
            if e['cost']: ratios.append(g/e['cost'])
    c=collections.Counter(gains)
    print(f'{name:16s} n {len(gains):4d} gain dist {sorted(c.items())[:12]} ratio mean {np.mean(ratios) if ratios else 0:.2f} max {max(ratios) if ratios else 0:.2f}')
# 2. interest > 5 games
print('\n== interest>5')
for name,r in R.items():
    for x in r['rows']:
        ints=[int(i) for i in x['interest'].split()]
        if any(i>5 for i in ints): print(name, x['seed'], ints, x['jokers_at_end'])
# 3. buy-then-sell same visit: which keys, and jokers count at the time
print('\n== buy then sell same visit (shop02_s1,s2,s3): keys sold')
for k in (1,2,3):
    ev=R[f'shop02_s{k}']['events']; c=collections.Counter(); same=0
    vb={}
    for e in ev:
        key=(e['seed'],e['ante'])
        if e['action']=='NextRound': vb[key]=set()
        if e['action']=='BuyCard' and e['set']=='Joker': vb.setdefault(key,set()).add(e['key'])
        if e['action']=='SellJoker' and e['key'] in vb.get(key,set()): c[e['key']]+=1
    print(k, sum(c.values()), c.most_common(8))
# 4. per-ante conditional pass rate
print('\n== conditional pass rate per ante: of games reaching ante a, share that beat it')
for name,r in R.items():
    rows=r['rows']; out=[]
    for a in range(1,9):
        reached=[x for x in rows if x['ante']>=a or x['won']]
        passed=[x for x in reached if x['ante']>a or x['won']]
        out.append(f'{len(passed)}/{len(reached)}={len(passed)/max(1,len(reached)):.2f}')
    print(f'{name:16s}', ' '.join(out))
# 5. seeds 100079, 100279, 100230, 100276 and 100281
print('\n== always-won-by-C seeds')
for s in (100079,100279,100230,100276,100281,100236,100060,100078,100261):
    line=[]
    for name,r in R.items():
        x=next(y for y in r['rows'] if y['seed']==s)
        line.append(f"{name}:{x['blinds']}/A{x['ante']}")
    print(s, ' '.join(line))
# 6. hoarding: dollars at shop entry >= 30 by ante band (money above interest cap is idle)
print('\n== share of visits entering with >=30 dollars, ante bands 1-2/3-4/5-6/7-8; and mean $ at visit')
for name,r in R.items():
    bands={}
    for x in r['rows']:
        for v in x['visits']:
            b=(v['ante']+1)//2; bands.setdefault(b,[]).append(v['dollars_in'])
    print(f'{name:16s}', {b:(round(np.mean([d>=30 for d in v]),2), round(np.mean(v),1), len(v)) for b,v in sorted(bands.items())})
# 7. ante at which Ice Cream / Popcorn bought; Planet buys by ante
print('\n== buys by ante (Ice Cream, Popcorn, Planet) per game reaching that ante')
for name,r in R.items():
    rows=r['rows']; ev=r['events']
    reach=collections.Counter()
    for x in rows:
        for a in range(1,x['ante']+1): reach[a]+=1
    ic=collections.Counter(e['ante'] for e in ev if e['action']=='BuyCard' and e['key'] in ('j_ice_cream','j_popcorn'))
    pl=collections.Counter(e['ante'] for e in ev if e['action']=='BuyCard' and e['set']=='Planet')
    print(f'{name:16s} fading', [round(ic[a]/reach[a],2) for a in range(1,9)], 'planet', [round(pl[a]/reach[a],2) for a in range(1,9)])
# 8. sells by ante per game reaching
print('\n== sells per game reaching ante')
for name,r in R.items():
    rows=r['rows']; ev=r['events']
    reach=collections.Counter()
    for x in rows:
        for a in range(1,x['ante']+1): reach[a]+=1
    se=collections.Counter(e['ante'] for e in ev if e['action']=='SellJoker')
    print(f'{name:16s}', [round(se[a]/reach[a],2) for a in range(1,9)])
