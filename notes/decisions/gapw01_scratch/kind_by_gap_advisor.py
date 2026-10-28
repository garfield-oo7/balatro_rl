import sys, json, numpy as np, torch as th
sys.path.insert(0,'scripts'); th.set_num_threads(1)
from train_bc import load_games, stack
from agreement_readout import predict
from slot_head import N_SLOTS, slot_layout
from sb3_contrib import MaskablePPO
run=sys.argv[1]
log=json.load(open(f'{run}/bc_log.json')); held=set(log['heldout_seeds'])
games=load_games(['runs/teacher01_data'])
data=stack([g for s,g in games if s in held])
hand=data['phase']=='selecting_hand'; data={k:v[hand] for k,v in data.items()}
model=MaskablePPO.load(f'{run}/final.zip',device='cpu'); pol=model.policy; pol.eval()
keys=sorted(model.observation_space.spaces)
pred=predict(pol,data,keys)
kind,_,_=slot_layout({k:th.as_tensor(data['obs_'+k]) for k in ('global','entity_counts')}); kind=kind.numpy()
def kind_of(a): return np.where(a<N_SLOTS,kind[np.arange(len(a)),np.minimum(a,N_SLOTS-1)],0)
lab=data['label']; tk,sk=kind_of(lab),kind_of(pred)
vp,vd=data['v_play'],data['v_discard']; searched=~np.isnan(vp)&~np.isnan(vd); nt=searched&(vp!=vd)
gap=np.abs(np.nan_to_num(vd-vp)); wrong=(tk!=sk)
print(run,'held-out hand decisions',len(lab),'searched',searched.sum(),'non-tie',nt.sum())
print('kind error on ties %.3f (n %d), on non-ties %.3f (n %d), on unsearched %.3f (n %d)'%(wrong[searched&~nt].mean(),(searched&~nt).sum(),wrong[nt].mean(),nt.sum(),wrong[~searched].mean(),(~searched).sum()))
tot=gap[nt].sum(); lost=(gap*wrong)[nt].sum(); print('share of gap lost %.3f (lost %.2f of %.2f)'%(lost/tot,lost,tot))
for lo,hi in [(0,0.05),(0.05,0.1),(0.1,0.2),(0.2,0.4),(0.4,1.01)]:
    m=nt&(gap>=lo)&(gap<hi)
    dm=m&(vd>vp); pm=m&(vp>vd)
    print(' gap [%.2f,%.2f): n %d kind err %.2f | teacher discards: n %d student plays %.2f | teacher plays: n %d student discards %.2f | gap lost here %.2f of total'%(lo,hi,m.sum(),wrong[m].mean(),dm.sum(),wrong[dm].mean() if dm.sum() else float('nan'),pm.sum(),wrong[pm].mean() if pm.sum() else float('nan'),(gap*wrong)[m].sum()/tot))
# direction totals
dm=nt&(vd>vp); pm=nt&(vp>vd)
print('non-tie teacher discards n %d: student plays %.3f, gap lost %.2f of total; teacher plays n %d: student discards %.3f, gap lost %.2f of total'%(dm.sum(),wrong[dm].mean(),(gap*wrong)[dm].sum()/tot,pm.sum(),wrong[pm].mean(),(gap*wrong)[pm].sum()/tot))
# if the kind were right on every non-tie with gap>=0.2 only
m=nt&(gap>=0.2); print('gap>=0.2: n %d, kind err %.2f, share of lost gap sitting there %.2f'%(m.sum(),wrong[m].mean(),(gap*wrong)[m].sum()/lost))
# does the student at least pick the teacher's slot when kind is right and teacher discards?
r=nt&(vd>vp)&~wrong; print('teacher discards & student discards: n %d exact slot agreement %.2f'%(r.sum(),(pred==lab)[r].mean()))
r=nt&(vp>vd)&~wrong; print('teacher plays & student plays (non-tie): n %d exact %.2f'%(r.sum(),(pred==lab)[r].mean()))
