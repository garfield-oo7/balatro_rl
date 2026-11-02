"""G0b review diagnostics on shop01b_s1's held-out games (read-only; 2 threads)."""
import sys, json, time
import numpy as np, torch
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
torch.set_num_threads(2)
from sb3_contrib import MaskablePPO
import shop_view as sv
from train_bc import load_shop_games, stack, evaluate_shop, full_slot_sells, roc_auc, shop_logits

t0 = time.time()
model = MaskablePPO.load("/home/lostcase/personal_projects/balatro_rl/runs/shop01b_s1/final.zip", device="cpu")
policy = model.policy
policy.eval()
print("offers", policy.offers, "n_rows", policy.n_rows)
games = load_shop_games(["/tmp/g0b_review/held"], policy)
seeds = np.concatenate([np.full(len(g["label"]), s) for s, g in games])
# position within game and round
pos = np.concatenate([np.arange(len(g["label"])) for s, g in games])
data = stack([g for s, g in games])
rnd = np.where(seeds < 3000, 0, np.where(seeds < 4500, 1, 2))
print(f"loaded {len(games)} games, {len(data['label'])} decisions in {time.time()-t0:.0f}s")

ev = evaluate_shop(policy, data)
print("REPRODUCE evaluate_shop:", json.dumps({"acc": ev["accuracy"], "hard": ev["hard"], "SellJoker": ev["by_type"].get("SellJoker"), "full_slot": ev["full_slot"]}))

sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
sellrow = data["shop_actions"][:, :, sell_col] > 0
n = len(data["label"])
with torch.no_grad():
    lg = torch.cat([shop_logits(policy, data, slice(i, i + 4096)) for i in range(0, n, 4096)])
prob = torch.softmax(lg, 1).numpy()
pred = lg.argmax(1).numpy()
psell = (prob * sellrow).sum(1)
pmax_sell = np.where(sellrow, prob, 0).max(1)
fs = full_slot_sells(data)
pos_ = fs & (data["rule"] == "swap_sell")
print(f"full-slot states {fs.sum()}, swap_sell {pos_.sum()}; AUC(sum) {roc_auc(pos_[fs], psell[fs]):.4f}  AUC(max row) {roc_auc(pos_[fs], pmax_sell[fs]):.4f}")

# ---- hygiene
from jackdaw.env import ActionType
print("rules among full-slot negatives:", dict(sorted(__import__('collections').Counter(data["rule"][fs & ~pos_].tolist()).items(), key=lambda x: -x[1])))
print("label types among positives:", __import__('collections').Counter(ActionType(int(t)).name for t in data["label_type"][pos_]))
sj = data["label_type"] == 9
print("SellJoker labels outside full-slot set:", int((sj & ~fs).sum()), "phases", __import__('collections').Counter(data["phase"][sj & ~fs].tolist()), "rules", __import__('collections').Counter(data["rule"][sj & ~fs].tolist()))
print("swap_sell labels with <5 jokers or not shop:", int(((data["rule"] == "swap_sell") & ~fs).sum()))
rng = np.random.default_rng(0)
perm = rng.permutation(fs.sum())
def auc_with(mod):
    d2 = {k: v.copy() for k, v in data.items() if k in ("shop_actions", "global", "joker", "consumable", "entity_counts", "shop_item", "latent", "mask")}
    ii = np.nonzero(fs)[0]
    mod(d2, ii)
    with torch.no_grad():
        lg2 = torch.cat([shop_logits(policy, d2, slice(i, i + 4096)) for i in range(0, n, 4096)])
    p2 = (torch.softmax(lg2, 1).numpy() * sellrow).sum(1)
    return roc_auc(pos_[fs], p2[fs])
def sl(a, b):
    def f(d, ii): d["global"][ii, a:b] = d["global"][ii[perm], a:b]
    return f
for name, f in (("ante+round [10:12]", sl(10, 12)), ("hand levels [30:90]", sl(30, 90)), ("scalars [10:30]", sl(10, 30)), ("vouchers+blind+tags+discard [90:235]", sl(90, 235)),
                ("reroll cost/free [21:23]", sl(21, 23)), ("shop_actions rows (all)", lambda d, ii: d.__setitem__("shop_actions", np.where(True, d["shop_actions"], 0)) ),
                ("consumables", lambda d, ii: d["consumable"].__setitem__(ii, d["consumable"][ii[perm]]))):
    if "rows" in name: continue
    print(f"shuffle {name}: AUC {auc_with(f):.4f}")
# non-sell rows shuffled: swap only the non-SellJoker rows between states is not well-defined; skip.
# after-sell behaviour
sb = data["rule"] == "swap_buy"
print(f"swap_buy states {sb.sum()}: argmax == label {(pred[sb]==data['label'][sb]).mean():.3f}; argmax type:", __import__('collections').Counter(ActionType(int(t)).name for t in data["shop_actions"][np.arange(n), pred][sb][:, :10].argmax(1) + 5))
from jackdaw.env import ActionType as AT
print("  argmax action types on swap_buy states:", __import__('collections').Counter(AT(int(np.argmax(data["shop_actions"][i, pred[i], :10]) + 5)).name if data["shop_actions"][i, pred[i], 61] > 0 else "none" for i in np.nonzero(sb)[0]))
# FP sells: which joker (rank of its sell value among held, position)
N = fs & ~pos_
argmax_sell = sellrow[np.arange(n), pred]
fp = N & argmax_sell
ent = np.round(data["shop_actions"][np.arange(n), pred, 59] * 10 - 1).astype(int)
print("FP sells: joker position chosen:", __import__('collections').Counter(ent[fp].tolist()), " ante:", __import__('collections').Counter(data["ante"][fp].tolist()))
P = pos_
lab_ent = np.round(data["shop_actions"][np.arange(n), data["label"], 59] * 10 - 1).astype(int)
print("C's swap_sell: joker position C sells:", __import__('collections').Counter(lab_ent[P].tolist()))
print(f"done {time.time()-t0:.0f}s")
