"""Blueprint and Brainstorm in the champion replay: when they are taken, and the price of jokers taken. Ad hoc, after the results; run from the project home."""
import sys,collections,json,statistics as st
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import *  # noqa: E402,F403
COP={'j_blueprint','j_brainstorm'}
T=collections.defaultdict(lambda:[0,0]); held=collections.Counter(); H=collections.defaultdict(list); why=collections.Counter(); inst=collections.Counter()
price=collections.defaultdict(lambda:[0,0]); nxt=collections.Counter(); sold=collections.Counter(); W=collections.defaultdict(lambda:[0,0])
def add(k,t): T[k][0]+=t; T[k][1]+=1
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    won=g['row']['won']
    B=[b for b in g['blinds'] if b['outcome']=='beaten']
    sawC=tookC=False
    for o in g['offers']:
        for c in o['cards']:
            if c['set']!='Joker' or not c['affordable']: continue
            pr=c['cost'] if o['phase']=='shop' else 'pack'
            if o['ante']<=5 and o['phase']=='shop':
                b='0' if c['cost']==0 else '1-6' if c['cost']<=6 else '7-9' if c['cost']<=9 else '10+'
                grp='copier' if c['key'] in COP else 'mult' if multiplies(c['key'],c['edition']) else 'other'
                price[grp,b][0]+=c['taken']; price[grp,b][1]+=1
            if c['key'] not in COP: continue
            n=c['key'][2:]; t=c['taken']
            if o['ante']<=5: sawC=True; tookC|=t
            add((n,'ALL antes'),t); 
            if o['ante']>5: add((n,'A6-8'),t); continue
            free=o['jokers']<o['joker_slots']
            add((n,'free' if free else 'full'),t); add((n,'pack' if o['phase']!='shop' else 'shop, free of charge' if c['cost']==0 else 'shop, paid'),t)
            add((n,f"ante {o['ante']}"),t); add((n,f"jokers owned {o['jokers']}"),t); add((n,'edition '+(c['edition'] or 'none')),t)
            add((n,'paid, free slot') if o['phase']=='shop' and c['cost'] and free else (n,'rest'),t)
            if o['phase']=='shop' and c['cost'] and free:
                left=o['dollars']-c['cost']; add((n,'paid+free slot, cash left '+('<0' if left<0 else '0-9' if left<10 else '10-24' if left<25 else '25+')),t)
            # board at this shop
            m=[b for b in B if b['n_jokers_end']==o['jokers'] and (b['ante']==o['ante'] or (b['boss'] and b['ante']==o['ante']-1))]
            if m and o['jokers']:
                bd=json.loads(m[0]['end_board']); x=sum(multiplies(j['key'],j['edition']) for j in bd)
                add((n,f'owned multiplying {min(x,2)}'),t); inst['matched']+=1
            else: inst['unmatched']+=1
    if sawC: W[tookC][0]+=won; W[tookC][1]+=1
for k,v in sorted(T.items(),key=str): print(k,f'{v[0]}/{v[1]} {v[0]/v[1]:.0%}')
print(inst); print('price',{k:f'{v[0]}/{v[1]} {v[0]/v[1]:.0%}' for k,v in sorted(price.items())}); print('saw copier A1-5, by took:',dict(W))
