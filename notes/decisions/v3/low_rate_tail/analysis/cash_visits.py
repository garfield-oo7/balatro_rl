"""Cash in the champion replay: entry and exit per shop visit, drops below 25 dollars, willingness near the line. Ad hoc, after the results; run from the project home."""
import sys,collections,statistics as st
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import *  # noqa: E402,F403
C=collections.Counter; V=[]; G=[]; acts=C(); chk=C()
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    cur=[]; vis=[]
    for e in g['events']:
        cur.append(e)
        if e['action']=='NextRound': vis.append(cur); cur=[]
    chk['leftover events']+=bool(cur)
    nb=sum(b['outcome']=='beaten' for b in g['blinds']); chk['visits==beaten-ish']+= abs(len(vis)-nb)<=1; chk['games']+=1
    seed=any(k in ('v_seed_money','v_money_tree') for k in g['mech'][0]['vouchers']); chk['seed money games']+=seed
    row=[]
    for v in vis:
        a,b=v[0]['dollars'],v[-1]['dollars']; lo=min(e['dollars'] for e in v)
        buys=[(e['action'],e['key'],e['set'],e['cost'] or 0) for e in v if e['action'] in('BuyCard','OpenBooster','BuyAndUse','RedeemVoucher','Reroll')]
        row.append(dict(copy=copy[-2:],ante=v[0]['ante'],inn=a,out=b,lo=lo,buys=buys,won=g['row']['won'],seed=seed)); acts.update(x[0] for x in buys)
    V+=row; G.append((copy,g['row']['won'],row,g['blinds'][-1]['dollars_end'] if g['blinds'] else None))
print(chk,acts,len(V))
print('ante: visits, median in, median out, share entering >=25, of those leave <25, touched<25')
for a in range(1,9):
    v=[x for x in V if x['ante']==a]; h=[x for x in v if x['inn']>=25]
    print(a,len(v),st.median(x['inn'] for x in v),st.median(x['out'] for x in v),f"{len(h)/len(v):.0%}",f"{sum(x['out']<25 for x in h)}/{len(h)} {sum(x['out']<25 for x in h)/max(len(h),1):.1%}",f"{sum(x['lo']<25 for x in h)/max(len(h),1):.1%}", 'out>=50',f"{sum(x['out']>=50 for x in v)/len(v):.0%}")
h=[x for x in V if x['inn']>=25]; d=[x for x in h if x['out']<25]
print('all entering>=25',len(h),'left below',len(d),f'{len(d)/len(h):.1%}', 'by copy',{c:f"{sum(x['out']<25 for x in h if x['copy']==c)/sum(x['copy']==c for x in h):.1%}" for c in('s1','s2','s3')})
for lo,hi in((25,26),(27,29),(30,34),(35,39),(40,49),(50,74),(75,999)):
    k=[x for x in h if lo<=x['inn']<=hi]; s=[x['inn']-x['out'] for x in k]; print(f'enter {lo}-{hi}',len(k),f"left<25 {sum(x['out']<25 for x in k)/len(k):.1%}",'spent nothing',f"{sum(not x['buys'] for x in k)/len(k):.0%}",'median net spend',st.median(s))
dep=C('20-24' if x['out']>=20 else '15-19' if x['out']>=15 else '10-14' if x['out']>=10 else '5-9' if x['out']>=5 else '<5' for x in d); print('left at',dep)
# spending in dips
sp=C();cnt=C()
for x in d:
    for a,k,s,c in x['buys']:
        n='Reroll' if a=='Reroll' else 'pack '+k.split('_')[1] if a=='OpenBooster' else 'voucher' if a=='RedeemVoucher' else 'joker' if s=='Joker' else s; sp[n]+=c; cnt[n]+=1
print('spend in dips',sp.most_common(),cnt.most_common())
big=C(max(x['buys'],key=lambda b:b[3])[1] or 'reroll' for x in d if x['buys']); print('largest buy in a dip',big.most_common(15))
# per game
hit=dip=0; nd=C(); rec=[]; w=collections.defaultdict(lambda:[0,0])
for copy,won,row,_ in G:
    i=next((i for i,x in enumerate(row) if max(x['inn'],x['out'])>=25),None)
    if i is None: w['never hit'][0]+=won; w['never hit'][1]+=1; continue
    hit+=1; k=sum(x['out']<25 and x['inn']>=25 for x in row[i:]); nd[min(k,5)]+=1; dip+=k>0
    w['dipped' if k else 'never dipped'][0]+=won; w['dipped' if k else 'never dipped'][1]+=1
print('games',len(G),'hit 25',hit,'left below 25 at least once after',dip,'times per game',sorted(nd.items()),{k:tuple(v) for k,v in w.items()})
print('first ante at 25',sorted(C(next(x['ante'] for x in row if max(x['inn'],x['out'])>=25) for _,_,row,_ in G if any(max(x['inn'],x['out'])>=25 for x in row)).items()))
lost=[c for _,won,_,c in G if not won]; print('cash when game lost: median',st.median(lost),'share>=25',f'{sum(c>=25 for c in lost)/len(lost):.0%}','>=50',f'{sum(c>=50 for c in lost)/len(lost):.0%}', len(lost))
hist=C(x['out'] for x in V if x['ante']<=8); print('exit hist 15-40',[(k,hist[k]) for k in range(15,41)])
# willingness near the line, joker mix held fixed: plain shop jokers, slot free, antes 1-5
T=collections.defaultdict(lambda:collections.defaultdict(lambda:[0,0])); COP={'j_blueprint','j_brainstorm'}; cop=C()
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    for o in g['offers']:
        if o['phase']!='shop' or o['jokers']>=o['joker_slots']: continue
        for c in o['cards']:
            if c['set']!='Joker' or not c['cost'] or not c['affordable'] or c['edition']: continue
            left=o['dollars']-c['cost']
            if left<0: continue
            b=min(left//5*5,50); t=T[c['key']][b]; t[0]+=c['taken']; t[1]+=1
            if c['key'] in COP and c['taken']: cop[o['dollars'],c['cost']]+=1
for b in(0,5,10,15,20,25,30,35,40,45,50):
    num=den=n=0
    for k,t in T.items():
        tot=sum(v[1] for v in t.values())
        if t[b][1]: num+=tot*t[b][0]/t[b][1]; den+=tot; n+=t[b][1]
    print('cash left after buying',b,f'mix-adjusted share taken {num/den:.1%}',n)
print('paid copier buys (cash, cost)',sorted(cop.items()))
below=[(d-c) for (d,c),n in cop.items() if d>=25 for _ in range(n)]; print('copier buys from >=25:',len(below),'ending <25:',sum(x<25 for x in below),'from <25:',sum(n for (d,c),n in cop.items() if d<25))
