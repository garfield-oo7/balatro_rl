"""Training win rate, entropy and explained variance, last 10M steps before the fork and each 10M after. Ad hoc, after the results; run from the project home."""
import re,pathlib,glob,statistics as st
ROW=re.compile(r"\|\s+(win_rate|total_timesteps|entropy_loss|value_loss|explained_variance|approx_kl)\s+\|\s+(\S+)")
def rows(p):
    o=[];c={}
    for k,v in ROW.findall(pathlib.Path(p).read_text(errors='replace')):
        if k=='total_timesteps': o.append([int(float(v)),c.get('win_rate')]); 
        else: c[k]=float(v)
        if k=='value_loss': o and o[-1].extend([c.get('entropy_loss'),c.get('explained_variance'),c.get('approx_kl'),c['value_loss']])
    return o
def m(r,a,b,i): x=[q[i] for q in r if a<q[0]<=b and len(q)>i and q[i] is not None]; return st.mean(x) if x else float('nan')
par={1:'synergy_compact',2:'synergy_compact',3:'synergy_compact',7:'anneal_200m',8:'anneal_200m',9:'anneal_200m'}
for k,c in par.items():
    P=sorted(glob.glob(f'archive/v3_{c}/logs/**/v3_{c}_s{k}*.log',recursive=True)) or sorted(glob.glob(f'archive/v3_{c}/logs/**/*s{k}*.log',recursive=True))
    old=sum((rows(p) for p in P),[]); new=rows(f'archive/v3_low_rate_tail/logs/v3_tail250_s{k}.log')
    print(k,len(P),f"win 190-200M {m(old,190e6,201e6,1):.3f} | 200-210 {m(new,200e6,210e6,1):.3f} 210-220 {m(new,210e6,220e6,1):.3f} 220-230 {m(new,220e6,230e6,1):.3f} 230-240 {m(new,230e6,240e6,1):.3f} 240-250 {m(new,240e6,251e6,1):.3f} | entropy {m(old,190e6,201e6,2):.3f}->{m(new,240e6,251e6,2):.3f} EV {m(old,190e6,201e6,3):.3f}->{m(new,240e6,251e6,3):.3f}")
