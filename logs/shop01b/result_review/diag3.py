"""Held-out (shop01b_s1): alternative decision rules on the same head. Recall / false-sell by ante, per-game sells on r0 games."""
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
best_sell_row = np.where(sellrow, prob, -1).argmax(1)
best_nonsell_p = np.where(~sellrow, prob, -1).max(1)
fs = full_slot_sells(data)
pos = fs & (data["rule"] == "swap_sell")
neg = fs & ~pos
ante = data["ante"].astype(int)
rnd = np.where(seeds < 3000, 0, np.where(seeds < 4500, 1, 2))
label = data["label"].astype(int)
lab_is_sell = sellrow[np.arange(n), label]

rules = {}
rules["argmax (current)"] = sellrow[np.arange(n), pred]
rules["sum-sell vs best non-sell"] = psell > best_nonsell_p
for t in (0.2, 0.3, 0.4, 0.5):
    rules[f"sum-sell >= {t}"] = psell >= t
for w in (2, 3, 5, 10):
    lg2 = lg.numpy().copy(); lg2[sellrow] += np.log(w)
    rules[f"sell logit + log{w}"] = sellrow[np.arange(n), lg2.argmax(1)]

r0games = sorted(set(seeds[rnd == 0].tolist()))
print(f"r0 held-out games {len(r0games)}; C sells per r0 game {pos[rnd==0].sum()/len(r0games):.2f}")
print(f"{'rule':>28} {'recall':>7} {'false%':>7} {'rightJ':>7} | by ante recall A2 A3 A4 A5 | false% A2 A3 A4 A5 | sells/r0 game (true,false)")
for name, dec in rules.items():
    dec = dec & fs
    rec = dec[pos].mean(); fsr = 100 * dec[neg].mean()
    right = (best_sell_row[pos & dec] == label[pos & dec]).mean() if (pos & dec).sum() else float('nan')
    ra = [dec[pos & (ante == a)].mean() for a in (2, 3, 4, 5)]
    fa = [100 * dec[neg & (ante == a)].mean() for a in (2, 3, 4, 5)]
    m0 = rnd == 0
    tg = (dec & pos & m0).sum() / len(r0games); fg = (dec & neg & m0).sum() / len(r0games)
    print(f"{name:>28} {rec:>7.3f} {fsr:>7.2f} {right:>7.3f} | {' '.join(f'{x:.2f}' for x in ra)} | {' '.join(f'{x:.1f}' for x in fa)} | {tg:.2f} {fg:.2f}")

# what C does at false-sell states under argmax and under +log3
from collections import Counter
for name in ("argmax (current)", "sell logit + log3", "sum-sell >= 0.3"):
    dec = rules[name] & neg
    print(name, "false-sell states, C's rule:", dict(Counter(data["rule"][dec].tolist())), "ante:", dict(sorted(Counter(ante[dec].tolist()).items())))
