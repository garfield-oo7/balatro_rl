"""Cash held late, by whether Bull or Bootstraps (stronger with more cash) is owned. Ad hoc, after the results; run from the project home."""
import sys,collections,statistics as st
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import *  # noqa: E402,F403
M={'j_bull','j_bootstraps'}; X=collections.defaultdict(list); L=collections.defaultdict(list); W=collections.defaultdict(list)
for copy,g in games('archive/v3_low_rate_tail/eval/champion_offers_dev'):
    for b in g['blinds']:
        k=bool(M&{j['key'] for j in json.loads(b['entry_board'])})
        if b['ante']==8 and b['boss']: X[k].append(b['entry_dollars'])
        if b is g['blinds'][-1] and not g['row']['won']: L[k].append(b['entry_dollars'])
for n,d in(('entering Ante 8 boss',X),('entering the blind that ended the game',L)):
    for k,v in sorted(d.items()): print(n,'holds Bull/Bootstraps' if k else 'holds neither',len(v),'median',st.median(v),'>=25',f'{sum(x>=25 for x in v)/len(v):.0%}','>=50',f'{sum(x>=50 for x in v)/len(v):.0%}')
