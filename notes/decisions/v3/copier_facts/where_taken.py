"""Post hoc: where copiers were passed or taken, by price of taking (pack or shop), and multiplying jokers taken, before and now."""
import sys,pathlib,collections
from concurrent.futures import ProcessPoolExecutor
H=pathlib.Path('/Users/garfield007/personal_projects/balatro_rl'); sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'low_rate_tail'))
from readout import games,multiplies
C={'j_blueprint','j_brainstorm'}
def one(a):
    side,d,tag=a; c=collections.Counter()
    for n,g in games(d):
        for o in g['offers']:
            if o['ante']>5: continue
            for x in o['cards']:
                if x['set']!='Joker' or not x['affordable']: continue
                free=1<=o['jokers']<o['joker_slots']
                if x['key'] in C:
                    for k in ((x['key'],o['phase'],'free slot' if free else 'full' if o['jokers'] else 'no joker held'),('phase',o['phase'],free)): c[k,'seen']+=1; c[k,'taken']+=x['taken']
                elif multiplies(x['key'],x['edition']): c['other multiplying','seen']+=1; c['other multiplying','taken']+=x['taken']
        held=any(j in str(b['entry_board']) for b in g['blinds'] for j in C)
        c['games held','seen']+=1; c['games held','taken']+=held; c['won if held','seen']+=held; c['won if held','taken']+=held and g['row']['won']
    return side,c
if __name__=='__main__':
    jobs=[(s,d,t) for t in('s1-3','s7-9') for s,d in(('before',H/f'archive/v3_low_rate_tail/eval/v3_tail250_{t}_dev'),('now',H/f'archive/v3_copier_facts/eval/v3_cf250_{t}_dev'))]
    tot={'before':collections.Counter(),'now':collections.Counter()}
    with ProcessPoolExecutor(4) as e:
        for s,c in e.map(one,jobs): tot[s]+=c
    for k in sorted({k for s in tot.values() for k,_ in s},key=str): print(k,*(f"{s} {t[k,'taken']}/{t[k,'seen']} {100*t[k,'taken']/max(t[k,'seen'],1):.0f}%" for s,t in tot.items()),sep=' | ')
