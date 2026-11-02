"""Held-out full-slot states (shop01b_s1): argmax-sell recall and false-sell rate by ante and by dollars bin."""
import sys, collections
import numpy as np, torch
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
torch.set_num_threads(2)
from sb3_contrib import MaskablePPO
import shop_view as sv
from train_bc import load_shop_games, stack, full_slot_sells, roc_auc, shop_logits

model = MaskablePPO.load("/home/lostcase/personal_projects/balatro_rl/runs/shop01b_s1/final.zip", device="cpu")
policy = model.policy; policy.eval()
games = load_shop_games(["/tmp/g0b_review/held"], policy)
seeds = np.concatenate([np.full(len(g["label"]), s) for s, g in games])
data = stack([g for s, g in games])
n = len(data["label"])
sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
sellrow = data["shop_actions"][:, :, sell_col] > 0
with torch.no_grad():
    lg = torch.cat([shop_logits(policy, data, slice(i, i + 4096)) for i in range(0, n, 4096)])
prob = torch.softmax(lg, 1).numpy(); pred = lg.argmax(1).numpy()
psell = (prob * sellrow).sum(1)
pred_sell = sellrow[np.arange(n), pred]
fs = full_slot_sells(data)
pos = fs & (data["rule"] == "swap_sell")
neg = fs & ~pos
dollars = np.round(2 ** data["global"][:, 12] - 1).astype(int)
ante = data["ante"].astype(int)
rnd = np.where(seeds < 3000, 0, np.where(seeds < 4500, 1, 2))

def report(title, groups):
    print(f"\n== {title}")
    print(f"{'bin':>12} {'n_fs':>6} {'pos':>5} {'rate%':>6} {'recall(argmax)':>15} {'false-sell%':>12} {'AUC':>6} {'med psell+':>10}")
    for name, m in groups:
        p = pos & m; q = neg & m
        if (fs & m).sum() == 0: continue
        rec = pred_sell[p].mean() if p.sum() else float('nan')
        fsr = pred_sell[q].mean() * 100 if q.sum() else float('nan')
        auc = roc_auc(pos[fs & m], psell[fs & m]) if p.sum() and q.sum() else None
        med = np.median(psell[p]) if p.sum() else float('nan')
        print(f"{name:>12} {(fs&m).sum():>6} {p.sum():>5} {100*p.sum()/max(1,(fs&m).sum()):>6.1f} {rec:>15.3f} {fsr:>12.2f} {auc if auc is None else round(auc,3)!s:>6} {med:>10.3f}")

report("by ante", [(str(a), ante == a) for a in range(1, 9)])
bins = [(0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 50), (50, 100), (100, 10000)]
report("by dollars", [(f"{lo}-{hi}", (dollars >= lo) & (dollars < hi)) for lo, hi in bins])
report("by round", [(f"r{r}", rnd == r) for r in (0, 1, 2)])
# ante x dollars for ante>=4
report("ante>=4 by dollars", [(f"{lo}-{hi}", (ante >= 4) & (dollars >= lo) & (dollars < hi)) for lo, hi in bins])
# positives: what fraction has psell >= 0.5 by ante
print("\nmax dollars in held-out full-slot states:", dollars[fs].max(), " share of fs states with $>=50:", (dollars[fs] >= 50).mean().round(4), " $>=100:", (dollars[fs] >= 100).mean().round(4))
# offered joker count at positives vs negatives by ante (shop_item set==Joker?)
# shop_item features: [key, set, logcost, affordable, has_slot, edition, eternal, perishable, rental]; count entity_counts[:,3]
cnt = np.round(data["entity_counts"][:, 3]).astype(int)
print("mean offers (entity_counts[:,3]) at positives", cnt[pos].mean().round(2), "negatives", cnt[neg].mean().round(2))
# what fraction of positives has the argmax on a non-sell row = Reroll vs NextRound by ante
type_col = slice(sv.TYPE.start, sv.TYPE.stop)
types = data["shop_actions"][:, :, type_col].argmax(2)
pred_type = types[np.arange(n), pred]
names = sv.SHOP_TYPES
for a in range(2, 7):
    m = pos & (ante == a)
    if m.sum():
        c = collections.Counter(names[t] for t in pred_type[m])
        print(f"ante {a} positives argmax type:", dict(c))
