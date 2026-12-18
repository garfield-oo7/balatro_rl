"""Diagnostic only: who plays which phase. mode: net (A2 everything), teach_shop (A2 hands+blind select, teacher shop/packs),
teach_hand (teacher hands, A2 shop/packs), teacher (all teacher)."""
import sys, json, time
sys.path.insert(0,'scripts')
import numpy as np, torch, bu_teacher as bt
from bu_teacher_run import make_env
from sb3_contrib import MaskablePPO
torch.set_num_threads(1)
model_path, mode, lo, hi = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
model = MaskablePPO.load(model_path, device="cpu")
env = make_env("TEACH"); res=[]; kinds={}; money=[]; prev=""
HAND = {"selecting_hand"}; SHOP = {"shop","pack_opening"}
for deal in range(lo, hi):
    obs,info = env.reset(seed=deal); t = bt.Teacher(scorer=bt.Scorer(make_env)); blinds=0
    while True:
        ph = env.native.phase; m = env.action_masks()
        use_net = (mode=="net") or (mode=="net_hand_only" and ph in HAND) or (mode=="teach_shop" and ph not in SHOP) or (mode=="teach_hand" and ph not in HAND)
        if use_net:
            a,_ = model.predict(obs, action_masks=m, deterministic=True); a=int(a)
            if ph=="selecting_hand":     # keep the scorer's reference hands fed
                t.scorer.observe(json.loads(env.native.snapshot()))
        else:
            snap=json.loads(env.native.snapshot()); p=bt.public_state(snap)
            a,_ = t.act(p, bt.legal_actions(env.table_tuples(), m), obs, snap)
        if ph in SHOP or ph=="blind_select":
            tt=env.table_tuples()[a]; kinds[(ph, tt[0])] = kinds.get((ph, tt[0]),0)+1
            if tt[0] in (8,22) and ph=="shop":
                sj=json.loads(env.native.snapshot())["areas"]["shop_jokers"][tt[1]]["center"]; kinds["key:"+sj[:2]]=kinds.get("key:"+sj[:2],0)+1
            if ph=="shop" and prev!="shop":
                d=json.loads(env.native.snapshot()); money.append((d["round_resets"]["ante"], d["game"]["dollars"]))
        prev=ph
        obs,r,term,trunc,info = env.step(a)
        if ph=="selecting_hand" and env.native.phase=="round_eval": blinds+=1
        if term or trunc: break
    won = json.loads(env.native.snapshot())["run"]["won"]
    res.append((deal, blinds, won))
b=np.array([r[1] for r in res]); w=np.array([r[2] for r in res])
from jackdaw.env import ActionType as AT
n=len(res); print({f"{k[0]}:{AT(k[1]).name}" if isinstance(k,tuple) else k: round(v/n,2) for k,v in sorted(kinds.items(), key=str)})
import collections; byante=collections.defaultdict(list); [byante[a].append(d) for a,d in money]; print("median $ at shop entry by ante", {a: int(np.median(v)) for a,v in sorted(byante.items())})
print(json.dumps({"mode":mode,"games":len(res),"blinds_mean":round(b.mean(),2),"wins":int(w.sum()),"win_rate":round(w.mean(),3)}))
