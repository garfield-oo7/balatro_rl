import json, collections, statistics as st
import numpy as np
def load(path, arm):
    d=json.load(open(path))
    for r in d['results']:
        if r['arm']==arm: return r
R={}
for k in (1,2,3):
    R[f'shop02_s{k}']=load(f'runs/shop02_s{k}_panel/results.json','A')
    R[f'shop01b_s{k}']=load(f'runs/shop01b_s{k}_panel/results.json','A')
    R[f'shop01b_s{k}+C']=load(f'runs/shop01b_s{k}_panel/results.json','C')
def analyse(name, r):
    rows=r['rows']; ev=r['events']
    n=len(rows)
    byseed=collections.defaultdict(list)
    for e in ev: byseed[e['seed']].append(e)
    out={}
    out['blinds']=np.mean([x['blinds'] for x in rows])
    # consistency blinds vs ante
    bad=[(x['seed'],x['blinds'],x['ante'],x['won']) for x in rows if not (3*(x['ante']-1) <= x['blinds'] <= 3*(x['ante']-1)+3 or (x['won'] and x['blinds']==24))]
    out['blind_ante_inconsistent']=bad[:5]
    out['won']=sum(x['won'] for x in rows); out['blinds24']=sum(x['blinds']>=24 for x in rows)
    out['dead_end']=sum(x['dead_end'] for x in rows); out['masked']=sum(x['masked_taken'] for x in rows)
    out['score_mismatch_unexpl']=sum(x['score_mismatch_unexplained'] for x in rows)
    out['steps/game']=np.mean([x['steps'] for x in rows]); out['steps/blind']=sum(x['steps'] for x in rows)/max(1,sum(x['blinds'] for x in rows))
    out['max_steps']=max(x['steps'] for x in rows)
    acts=collections.Counter(e['action'] for e in ev)
    out['per_game']={a:round(c/n,2) for a,c in acts.items()}
    buys=collections.Counter(e['set'] for e in ev if e['action']=='BuyCard')
    out['buys_by_set']={a:round(c/n,2) for a,c in buys.items()}
    uses=collections.Counter(e['set']+':'+e['key'] for e in ev if e['action']=='UseConsumable')
    out['uses_top']=uses.most_common(8)
    sells=collections.Counter(e['key'] for e in ev if e['action']=='SellJoker')
    out['sells_top']=sells.most_common(10)
    jb=collections.Counter(e['key'] for e in ev if e['action']=='BuyCard' and e['set']=='Joker')
    out['joker_buys_top']=jb.most_common(10)
    pk=collections.Counter(e['set'] for e in ev if e['action']=='PickPackCard'); out['picks_by_set']=dict(pk)
    vouch=collections.Counter(e['key'] for e in ev if e['action']=='RedeemVoucher'); out['vouchers']=vouch.most_common(6); out['vouch_per_game']=round(sum(vouch.values())/n,3)
    end=collections.Counter(j for x in rows for j in x['jokers_at_end'].split()); out['end_jokers_top']=end.most_common(10)
    out['n_jokers_end']=np.mean([x['n_jokers_at_end'] for x in rows])
    # dollars
    dollars_by_ante=collections.defaultdict(list)
    for x in rows:
        for v in x['visits']: dollars_by_ante[v['ante']].append(v['dollars_in'])
    out['dollars_in_by_ante']={a:round(np.mean(v),1) for a,v in sorted(dollars_by_ante.items())}
    allint=[int(i) for x in rows for i in x['interest'].split()]
    out['interest/round']=round(np.mean(allint),2); out['interest_max']=max(allint); out['interest_gt5']=sum(i>5 for i in allint)
    alld=[int(i) for x in rows for i in x['dollars_at_shops'].split()]
    out['dollars_max']=max(alld); out['dollars_neg']=sum(i<0 for i in alld)
    out['reroll/visit']=sum(v['rerolls'] for x in rows for v in x['visits'])/sum(len(x['visits']) for x in rows)
    out['reroll_spend/game']=sum(v['reroll_spend'] for x in rows for v in x['visits'])/n
    # buy then sell same key same visit
    bs=0; sells_same_visit=0
    for s,es in byseed.items():
        visit_buys=set(); last_ante=None; 
        for e in es:
            if e['action']=='NextRound': visit_buys=set(); 
            if e['action']=='BuyCard' and e['set']=='Joker': visit_buys.add(e['key'])
            if e['action']=='SellJoker' and e['key'] in visit_buys: bs+=1
    out['sell_same_visit_bought']=bs
    # deaths by ante
    da=collections.Counter(x['ante'] for x in rows if not x['won']); out['deaths_by_ante']=[da.get(a,0) for a in range(1,9)]
    # conditional pass rate per ante: reached ante a and got past it
    reached=[sum(1 for x in rows if x['ante']>=a or x['won']) for a in range(1,9)]
    out['reached']=reached
    return out
for name,r in R.items():
    print('=====',name)
    for k,v in analyse(name,r).items(): print(f'  {k}: {v}')
