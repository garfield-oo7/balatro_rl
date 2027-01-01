"""Copiers per copy at 200M and 250M: the baselines of copier_facts/design.md. Ad hoc, after the results; run from the project home."""
import sys,collections,json,statistics as st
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
for d in ('champion_offers_dev','v3_tail250_s1-3_dev','v3_tail250_s7-9_dev'):
    A=collections.defaultdict(lambda:collections.Counter())
    for copy,g in games('archive/v3_low_rate_tail/eval/'+d):
        t=A[copy]
        for o in g['offers']:
            for c in o['cards']:
                if c['key'] in COP and c['affordable'] and o['ante']<=5 and o['jokers']>=1 and o['jokers']<o['joker_slots']: t['n']+=1; t['t']+=c['taken']
        for b in g['blinds']:
            if not b['boss']: continue
            bd=json.loads(b['entry_board'])
            for i,j in enumerate(bd):
                if j['key'] in COP:
                    x=target(bd,i); t['held']+=1; t['idle']+= x is None or not cen[bd[x]['key']].get('blueprint_compat')
    for k,t in sorted(A.items()): print(k,f"free slot+own>=1: {t['t']}/{t['n']} {t['t']/t['n']:.0%} | idle at boss {t['idle']}/{t['held']} {t['idle']/max(t['held'],1):.0%}")
