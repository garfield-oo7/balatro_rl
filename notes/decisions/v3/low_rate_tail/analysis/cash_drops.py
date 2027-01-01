"""Cash, from real cash changes: what the drops below 25 dollars were spent on, interest lost, chance of leaving by cash. Ad hoc, after the results; run from the project home."""
import sys,collections,statistics as st
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import *  # noqa: E402,F403
C=collections.Counter; sp=C(); big=C(); lost=C(); stop=collections.defaultdict(lambda:[0,0]); tot=C(); vou=C(); rows=[]; rnd=C(); games_d=C(); per=collections.defaultdict(C); first=C(); deep=C(); exits=C()
def name(e):
    a,k=e['action'],e['key']
    return 'reroll' if a=='Reroll' else 'pack '+k.split('_')[1] if a=='OpenBooster' else 'voucher' if a=='RedeemVoucher' else 'joker' if k.startswith('j_') else 'planet/tarot used on the spot' if a=='BuyAndUse' else a
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    vou.update(g['mech'][0]['vouchers'].keys()); ttm=False
    vis,cur=[],[]
    for e in g['events']:
        cur.append(e)
        if e['action']=='NextRound': vis.append(cur); cur=[]
    bl=g['blinds']; bi=[i for i,b in enumerate(bl) if b['outcome']=='beaten']
    for b in bl:
        if b['outcome']=='beaten': rnd[min(b['dollars_end']//5,5)]+=1
    hit=False; dips=0
    ok=len(vis)<=len(bi); tot['aligned games']+=ok
    for n,v in enumerate(vis):
        s=[e for e in v if e['phase']=='shop']; a,b=s[0]['dollars'],s[-1]['dollars']
        for e in s:
            if 10<=e['dollars']<=60 and e['ante']>=3: stop[e['dollars']][0]+=e['action']=='NextRound'; stop[e['dollars']][1]+=1
        if s[0]['ante']>=3: exits[b]+=1
        if a>=25: 
            tot['in>=25']+=1; hit=True
            if b<25:
                tot['dip']+=1; dips+=1; deep['20-24' if b>=20 else '10-19' if b>=10 else '<10']+=1
                spent=C()
                for x,y in zip(v,v[1:]):
                    if x['phase']=='shop' and x['dollars']>y['dollars']: spent[name(x)]+=x['dollars']-y['dollars']
                sp.update(spent); 
                if spent: big[spent.most_common(1)[0][0]]+=1
                # the single purchase that crossed the line last
                for x,y in zip(s[::-1][1:],s[::-1]):
                    if x['dollars']>=25>y['dollars']: per['crossing step'][name(x)]+=1; break
                if ok and bi[n]+1<len(bl):
                    nb=bl[bi[n]+1]; L=5-min(max(nb['dollars_end'],0)//5,5); lost[L]+=nb['outcome']=='beaten'
                if n+1<len(vis): rows.append([e for e in vis[n+1] if e['phase']=='shop'][0]['dollars']>=25)
        elif b>=25: hit=True
    games_d['hit' if hit else 'no']+=1; games_d['dipped']+=dips>0
print(tot,f"{tot['dip']/tot['in>=25']:.1%}",games_d); print('depth',deep)
s=sum(sp.values()); print('money spent in dips',[(k,f'{v/s:.0%}') for k,v in sp.most_common()]); print('biggest item in the dip',big.most_common()); print('step that crossed $25',per['crossing step'].most_common())
n=sum(lost.values()); print('interest lost in the next round',sorted(lost.items()),f'mean ${sum(k*v for k,v in lost.items())/n:.2f}',n)
print('next shop back at >=25',f'{sum(rows)/len(rows):.0%}'); n=sum(rnd.values()); print('interest earned per beaten blind',[(k,f'{v/n:.0%}') for k,v in sorted(rnd.items())])
print('P(leave shop now | cash), A3+:',' '.join(f"{d}:{stop[d][0]/stop[d][1]:.0%}" for d in range(12,46)))
print('n',[stop[d][1] for d in (20,24,25,30)]); print('exits',[(k,exits[k]) for k in range(18,34)]); print('vouchers',vou.most_common())
