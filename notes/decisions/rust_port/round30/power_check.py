# Round 30 power check at the F4 value (handoff next step 2). Run from the repo root: python3 notes/decisions/rust_port/round30/power_check.py
# Inputs: round30/facts/f4_games.tsv, f4.json, data/round29_lhf_980000/pairs.csv. Monte Carlo, seed 1, 100 replicates of the 386 offered spent deals.
import csv, json, random, math, statistics as st
from collections import defaultdict
F='notes/decisions/rust_port/round30/facts/'
g=list(csv.DictReader(open(F+'f4_games.tsv'),delimiter='\t'))
pairs=list(csv.DictReader(open('data/round29_lhf_980000/pairs.csv')))
f4=json.load(open(F+'f4.json'))
lr=f4['loss_rates_a_in_sample']
print('loss rates a', lr)
win={k:1-(v['loss'] if isinstance(v,dict) else v) for k,v in lr.items()}
listed=['bl_final_vessel','bl_final_acorn','bl_final_heart']
# Round 29 flip rate in played, diverged pairs
pl=[p for p in pairs if p['source']!='control_fill']
flips=sum(p['world_won']!=p['control_won'] for p in pl)
print('R29 played pairs',len(pl),'win flips',flips, 'rate %.4f'%(flips/len(pl)))
offered=sorted({int(r['deal']) for r in g if r['dc_antes']})
buyers=[r for r in g if r['buy_ante']]
rer=[r for r in g if r['reroll']=='1']
pb=sum(int(r['won']) for r in buyers)/len(buyers)
print('games',len(g),'offered deals',len(offered),'buyers',len(buyers),'buyer win rate %.4f'%pb,'rerolls',len(rer))
nr=[r for r in buyers if r['reroll']!='1']; pnr=sum(int(r['won']) for r in nr)/len(nr); print('non-reroll buyers',len(nr),'win rate %.4f'%pnr)
Z=1.959964+0.841621
def q_other(b):
    others=[k for k in win if k!=b]; return sum(win[k] for k in others)/4
def sim(scen, R=4000, seed=1):
    rnd=random.Random(seed)
    bydeal=defaultdict(list)
    for r in g: bydeal[int(r['deal'])].append(r)
    sds=[];means=[]
    for _ in range(R//40):
        D=[]
        for d in offered:
            tot=0
            for r in bydeal[d]:
                w=int(r['won'])
                if r['reroll']=='1':
                    tot += (rnd.random()<q_other(r['boss'])) - w
                elif r['buy_ante'] and scen!='L':
                    if scen=='M':   # flip at Round 29 diverged rate, zero mean
                        if rnd.random()<frate: tot += rnd.choice((1,-1))
                    elif scen=='H': # independent redraw at the buyer win rate
                        tot += (rnd.random()<pnr) - w
            D.append(tot/3)
        means.append(st.mean(D)); sds.append(st.pstdev(D))
    return st.mean(means), st.mean(sds)
frate=flips/len(pl)
out={}
for s in 'LMH':
    m,sd=sim(s)
    out[s]=(m,sd)
    print(f'scenario {s}: mean per offered deal {m:+.5f}, sd {sd:.4f}')
# required offered deals at effect sizes (points of win rate over ALL deals -> per offered deal)
share=len(offered)/1000
print('offered share (spent block) %.3f; candidate block 1220/3000=0.407'%share)
gpd=3+len(buyers)/len(offered)
print('games per offered deal (control 3 + treatment on purchase-qualified) %.2f'%gpd)
for pts in (0.396,0.30,0.20):
    delta=pts/100/0.407   # per offered deal, candidate share
    for s,(m,sd) in out.items():
        n=(Z*sd/delta)**2
        print(f'  effect {pts:+.3f} pts  scen {s}: n_offered {n:6.0f}  games {n*gpd:7.0f}  Mac h @300/h {n*gpd/300:5.1f}  fits block(1220)? {n<=1220}')
