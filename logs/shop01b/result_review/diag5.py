import sys, numpy as np, torch
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
torch.set_num_threads(2)
from sb3_contrib import MaskablePPO
import shop_view as sv
from train_bc import load_shop_games, stack, full_slot_sells, shop_logits
model = MaskablePPO.load("/home/lostcase/personal_projects/balatro_rl/runs/shop01b_s1/final.zip", device="cpu")
policy = model.policy; policy.eval()
games = load_shop_games(["/tmp/g0b_review/held"], policy)
seeds = np.concatenate([np.full(len(g["label"]), s) for s, g in games])
data = stack([g for s, g in games]); n = len(data["label"])
sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
sellrow = data["shop_actions"][:, :, sell_col] > 0
with torch.no_grad():
    lg = torch.cat([shop_logits(policy, data, slice(i, i + 4096)) for i in range(0, n, 4096)])
pred = lg.argmax(1).numpy(); pred_sell = sellrow[np.arange(n), pred]
fs = full_slot_sells(data); pos = fs & (data["rule"] == "swap_sell")
ante = data["ante"].astype(int); rnd = np.where(seeds < 3000, 0, np.where(seeds < 4500, 1, 2))
print("swap_sell rate among full-slot states, by round x ante (n_fs, pos, rate%, argmax recall)")
for r in (0,1,2):
    for a in (2,3,4,5):
        m = fs & (rnd==r) & (ante==a); p = pos & m
        print(f"  r{r} A{a}: {m.sum():5d} {p.sum():4d} {100*p.sum()/max(1,m.sum()):5.1f}% recall {pred_sell[p].mean() if p.sum() else float('nan'):.2f}")
# full-slot share of shop decisions per round, ante>=4
shop = data["phase"] == "shop"
for r in (0,1,2):
    m = shop & (rnd==r)
    print(f"r{r}: shop decisions {m.sum()}, full-slot share {fs[m].mean():.3f}, ante>=4 share {(ante[m]>=4).mean():.3f}")
