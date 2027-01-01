"""Copiers: free against paid, per copy, and what held copiers copy at boss blinds. Ad hoc, after the results; run from the project home."""
import sys,collections,json
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import *  # noqa: E402,F403
cen=json.load(open('.venvs/py-j130-fast/lib/python3.13/site-packages/jackdaw/engine/data/centers.json'))
COP={'j_blueprint','j_brainstorm'}
def target(bd,i,seen=()):
    if i in seen: return None
    k=bd[i]['key']
    if k=='j_blueprint': return target(bd,i+1,seen+(i,)) if i+1<len(bd) else None
    if k=='j_brainstorm': return target(bd,0,seen+(i,)) if i!=0 else None
    return i
T=collections.defaultdict(lambda:[0,0]); use=collections.Counter(); tgt=collections.Counter(); best=collections.Counter(); sell=collections.Counter(); inst=collections.defaultdict(lambda:[0,0])
def add(k,t): T[k][0]+=t; T[k][1]+=1
next_buy=collections.Counter()
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    for o in g['offers']:
        for c in o['cards']:
            if c['key'] in COP and c['affordable']:
                n=c['key'][2:]; ed='edition' if c['edition'] else 'plain'
                add((n,copy[-2:]),c['taken'])
                if o['phase']=='shop': add((n,'free' if c['cost']==0 else 'paid',ed),c['taken'])
                if o['phase']=='shop' and c['cost'] and o['jokers']<o['joker_slots'] and o['dollars']-c['cost']>=25: add((n,'rich+slot',copy[-2:]),c['taken'])
                if o['phase']!='shop': add((n,'pack',ed, 'alt jokers '+str(len(o['cards'])-1)),c['taken'])
    for e in g['events']:
        if e['key'] in COP: sell[e['key'][2:],e['action'],e['phase']]+=1
    for b in g['blinds']:
        bd=json.loads(b['end_board'] if b['outcome']!='beaten' else b['entry_board'])
        if not b['boss']: continue
        for i,j in enumerate(bd):
            if j['key'] not in COP: continue
            n=j['key'][2:]; t=target(bd,i)
            hasx=any(x['key'] in XMULT-COP for x in bd)
            kind='no target (wrong place)' if t is None else 'target cannot be copied' if not cen[bd[t]['key']].get('blueprint_compat') else 'copies multiplying' if bd[t]['key'] in XMULT else 'copies other'
            use[n,kind]+=1; best[n,'owns a multiplying joker' if hasx else 'none to copy',kind]+=1
            if t is not None: tgt[n,bd[t]['key']]+=1
for k,v in sorted(T.items()): print(k,f'{v[0]}/{v[1]} {v[0]/v[1]:.0%}')
print(sell); print(use); 
for k,v in sorted(best.items()): print(k,v)
print(tgt.most_common(14))
