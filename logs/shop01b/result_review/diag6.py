import sys, collections, numpy as np, torch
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
fs = full_slot_sells(data); pos = fs & (data["rule"] == "swap_sell")
ante = data["ante"].astype(int); dollars = np.round(2 ** data["global"][:, 12] - 1).astype(int)
def predsell(d):
    with torch.no_grad():
        lg = torch.cat([shop_logits(policy, d, slice(i, i + 4096)) for i in range(0, n, 4096)])
    p = lg.argmax(1).numpy(); return sellrow[np.arange(n), p]
rng = np.random.default_rng(0); ii = np.nonzero(fs)[0]
def shuffled(cols):
    d = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in data.items()}
    perm = rng.permutation(len(ii)); d["global"][ii[:, None], cols] = data["global"][ii[perm][:, None], cols]; return d
base = predsell(data)
sh_ante = predsell(shuffled(np.arange(10, 12)))
sh_dollars = predsell(shuffled(np.array([12])))
print("argmax recall on swap_sell by ante: base / ante+round shuffled / dollars shuffled; false-sell% base / ante-shuf / dollars-shuf")
for a in (2, 3, 4, 5):
    p = pos & (ante == a); q = fs & ~pos & (ante == a)
    print(f"  A{a} n{p.sum():4d}: {base[p].mean():.2f} / {sh_ante[p].mean():.2f} / {sh_dollars[p].mean():.2f} | {100*base[q].mean():.1f} / {100*sh_ante[q].mean():.1f} / {100*sh_dollars[q].mean():.1f}")
print("by dollars bin (recall base / ante-shuf / dollars-shuf):")
for lo, hi in ((0,5),(5,10),(10,15),(15,20),(20,30),(30,1000)):
    p = pos & (dollars >= lo) & (dollars < hi)
    print(f"  ${lo}-{hi} n{p.sum():4d}: {base[p].mean():.2f} / {sh_ante[p].mean():.2f} / {sh_dollars[p].mean():.2f}")
# buy / pick / reroll error breakdown on all shop-phase held-out decisions
from jackdaw.env import ActionType
with torch.no_grad():
    lg = torch.cat([shop_logits(policy, data, slice(i, i + 4096)) for i in range(0, n, 4096)])
pred = lg.argmax(1).numpy(); label = data["label"].astype(int)
types = data["shop_actions"][:, :, sv.TYPE.start:sv.TYPE.stop].argmax(2)
pt = types[np.arange(n), pred]; lt = types[np.arange(n), label]
names = {t: ActionType(int(t)).name for t in set(pt.tolist()) | set(lt.tolist())}
wrong = pred != label
print(f"\nheld-out decisions {n}; disagreements {wrong.sum()} ({wrong.mean():.3f}); per r0 game (299): {wrong[seeds<3000].sum()/299:.2f}")
c = collections.Counter(zip([names[x] for x in lt[wrong]], [names[x] for x in pt[wrong]]))
print("label -> pred (top 14):"); [print(f"  {k[0]:>14} -> {k[1]:<14} {v:5d}  per r0 game {sum(1 for i in np.nonzero(wrong & (seeds<3000))[0] if (names[lt[i]],names[pt[i]])==k)/299:.2f}") for k, v in c.most_common(14)]
# BuyCard label disagreements: same type wrong item vs different type
bl = (lt == 'BuyCard') if 'BuyCard' in sv.SHOP_TYPES else None
