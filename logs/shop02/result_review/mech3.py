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
rec=collections.defaultdict(dict)
for r in csv.DictReader(open('data/jackdaw_42404f6/per_seed.csv')):
    rec[(r['agent'],r['mode'])][int(r['seed'])]=float(r['blinds'])
for k in (1,2,3):
    print(f'ft01_s{k}@1M+shopC == shop01b_s{k}+shopC rows:', rec[(f'ft01_s{k}@1M+shopC','greedy')]==rec[(f'shop01b_s{k}+shopC','greedy')])
print('\n== tight blinds/ante bound: non-won games need 3(a-1) <= blinds <= 3(a-1)+2')
for name,r in R.items():
    bad=[(x['seed'],x['blinds'],x['ante']) for x in r['rows'] if not x['won'] and not (3*(x['ante']-1)<=x['blinds']<=3*(x['ante']-1)+2)]
    won_bad=[(x['seed'],x['blinds'],x['ante']) for x in r['rows'] if x['won'] and x['blinds']!=24]
    print(f'{name:16s} bad {len(bad)} {bad[:3]} won_bad {won_bad}')
print('\n== events at negative dollars (debt via Credit Card), per game; and Credit Card buys')
for name,r in R.items():
    ev=r['events']; n=len(r['rows'])
    neg=sum(1 for e in ev if e['dollars']<0); cc=sum(1 for e in ev if e['action']=='BuyCard' and e['key']=='j_credit_card')
    ccs=sum(1 for e in ev if e['action']=='SellJoker' and e['key']=='j_credit_card')
    print(f'{name:16s} neg-dollar events/game {neg/n:.2f}  credit card buys {cc} sells {ccs}')
print('\n== buys by ante (Ice Cream+Popcorn, Planet) per game reaching that ante; sells per game reaching')
for name,r in R.items():
    rows=r['rows']; ev=r['events']
    reach=collections.Counter()
    for x in rows:
        for a in range(1,x['ante']+1): reach[a]+=1
    ic=collections.Counter(e['ante'] for e in ev if e['action']=='BuyCard' and e['key'] in ('j_ice_cream','j_popcorn'))
    pl=collections.Counter(e['ante'] for e in ev if e['action']=='BuyCard' and e['set']=='Planet')
    se=collections.Counter(e['ante'] for e in ev if e['action']=='SellJoker')
    rr=collections.Counter(e['ante'] for e in ev if e['action']=='Reroll')
    f=lambda c:[round(c[a]/reach[a],2) if reach[a] else None for a in range(1,9)]
    print(f'{name:16s} fading {f(ic)} planet {f(pl)}\n{"":16s} sells {f(se)} rerolls {f(rr)}')
print('\n== jokers at end for games reaching ante 7+ (what wins late)')
for name,r in R.items():
    c=collections.Counter(j for x in r['rows'] if x['ante']>=7 for j in x['jokers_at_end'].split())
    print(f'{name:16s} n={sum(1 for x in r["rows"] if x["ante"]>=7)}', c.most_common(8))
