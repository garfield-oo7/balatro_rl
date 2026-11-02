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
jslots = np.round(data["global"][:, 16] * 10)
print("joker_slots among full-slot states:", __import__('collections').Counter(jslots[fs].astype(int).tolist()))
# state after each swap_sell in the same game: jokers held
nxt_same = np.zeros(n, bool); nxt_same[:-1] = (seeds[1:] == seeds[:-1])
after = np.zeros(n, bool); after[1:] = pos_[:-1] & nxt_same[:-1]
acted_sell = data["acted_type"] == 9 if "acted_type" in data else None
print("decisions right after a swap_sell label (same game):", int(after.sum()), "jokers then:", __import__('collections').Counter(np.round(data["entity_counts"][after, 1]).astype(int).tolist()), "in full-slot set:", int((after & fs).sum()), "of which swap_sell again:", int((after & pos_).sum()))

# ---- per round, repeats
for r in (0, 1, 2):
    m = fs & (rnd == r)
    print(f"round {r}: games {len(set(seeds[m].tolist()))}, full-slot {m.sum()}, swap_sell {(pos_ & m).sum()}, AUC {roc_auc(pos_[m], psell[m])}")
prev_pos = np.zeros(n, bool); prev_pos[1:] = pos_[:-1] & (seeds[1:] == seeds[:-1])
keep = fs & ~prev_pos
print(f"excluding states whose previous decision (same game) was a swap_sell label: n {keep.sum()}, swap_sell {(pos_&keep).sum()}, AUC {roc_auc(pos_[keep], psell[keep]):.4f}")
# first swap_sell of a run of consecutive positives only
# ---- by ante
for a in sorted(set(data["ante"][fs].tolist())):
    m = fs & (data["ante"] == a)
    print(f"ante {a}: n {m.sum()}, pos {(pos_&m).sum()}, AUC {roc_auc(pos_[m], psell[m])}")

# ---- clustered bootstrap
rng = np.random.default_rng(0)
gs = np.array(sorted(set(seeds[fs].tolist())))
idx_by_game = {s: np.nonzero(fs & (seeds == s))[0] for s in gs}
aucs = []
for _ in range(500):
    pick = rng.choice(gs, size=len(gs), replace=True)
    ii = np.concatenate([idx_by_game[s] for s in pick])
    a = roc_auc(pos_[ii], psell[ii])
    if a is not None: aucs.append(a)
print(f"game-clustered bootstrap 95% CI: {np.percentile(aucs, 2.5):.4f} - {np.percentile(aucs, 97.5):.4f}")

# ---- shuffle ablations (within full-slot states)
def auc_with(mod):
    d2 = {k: v.copy() for k, v in data.items() if k in ("shop_actions", "global", "joker", "consumable", "entity_counts", "shop_item", "latent", "mask")}
    ii = np.nonzero(fs)[0]
    mod(d2, ii)
    with torch.no_grad():
        lg2 = torch.cat([shop_logits(policy, d2, slice(i, i + 4096)) for i in range(0, n, 4096)])
    p2 = (torch.softmax(lg2, 1).numpy() * sellrow).sum(1)
    return roc_auc(pos_[fs], p2[fs])
perm = rng.permutation(fs.sum())
def sh_dollars(d, ii): d["global"][ii, 12] = d["global"][ii[perm], 12]
def sh_offers(d, ii):
    d["shop_item"][ii] = d["shop_item"][ii[perm]]; d["entity_counts"][ii, 3] = d["entity_counts"][ii[perm], 3]
def sh_latent(d, ii): d["latent"][ii] = d["latent"][ii[perm]]
def sh_global(d, ii): d["global"][ii] = d["global"][ii[perm]]
def sh_joker(d, ii): d["joker"][ii] = d["joker"][ii[perm]]
def sh_offer_cost(d, ii): d["shop_item"][ii, :, 2:4] = d["shop_item"][ii[perm], :, 2:4]
def sh_offer_key(d, ii): d["shop_item"][ii, :, 0] = d["shop_item"][ii[perm], :, 0]
for name, f in (("dollars global[12]", sh_dollars), ("whole global", sh_global), ("offers (shop_item + count)", sh_offers), ("offer cost+afford only", sh_offer_cost), ("offer key only", sh_offer_key), ("latent", sh_latent), ("held joker rows", sh_joker)):
    print(f"shuffle {name}: AUC {auc_with(f):.4f}")

# ---- hand-built money rule
dollars = 2 ** data["global"][:, 12] - 1
it = data["shop_item"]; nit = np.round(data["entity_counts"][:, 3]).astype(int)
jk = data["joker"]; njk = np.round(data["entity_counts"][:, 1]).astype(int)
JOKER_SET = 2
score_money = np.zeros(n); any_joker_offer = np.zeros(n, bool)
for i in np.nonzero(fs)[0]:
    offers = it[i, :nit[i]]
    jokers_off = offers[(np.round(offers[:, 1] * 9) == np.round(offers[:, 1] * 9)) & (offers[:, 1] > 0)]
    # set index for Joker: find via _CARD_SET_IDX
    sells = 2 ** jk[i, :njk[i], 3] - 1
    minsell = sells.min() if len(sells) else 0
    best = -1e9
    for o in offers:
        if abs(o[1] * 9 - JOKER_SET) < 0.01 and o[5] * 4 < 3.99:  # a Joker, not negative (edition idx 4?)
            any_joker_offer[i] = True
            best = max(best, dollars[i] + minsell - (2 ** o[2] - 1))
    score_money[i] = best
print(f"money rule (dollars + min sell - cost >= 0 for some non-negative joker offer): AUC {roc_auc(pos_[fs], score_money[fs]):.4f}; "
      f"binary version AUC {roc_auc(pos_[fs], (score_money[fs] >= 0).astype(float)):.4f}; states with a joker offer {any_joker_offer[fs].sum()}; "
      f"positives with a joker offer {(any_joker_offer & pos_).sum()} of {pos_.sum()}; positives with money>=0: {((score_money>=0)&pos_).sum()}")
print(f"AUC among states with a non-negative joker offer only: n {(fs&any_joker_offer).sum()}, AUC {roc_auc(pos_[fs&any_joker_offer], psell[fs&any_joker_offer])}")

# ---- greedy play
argmax_sell = sellrow[np.arange(n), pred]
P, N = pos_, fs & ~pos_
print(f"positives {P.sum()}: argmax is a SellJoker row {argmax_sell[P].mean():.3f}; argmax == label row {(pred[P]==data['label'][P]).mean():.3f}; "
      f"right joker given sell {(pred[P&argmax_sell]==data['label'][P&argmax_sell]).mean():.3f}; psell>0.5 {(psell[P]>0.5).mean():.3f}; median psell {np.median(psell[P]):.3f}")
print(f"negatives {N.sum()}: argmax is a SellJoker row {argmax_sell[N].mean():.4f} ({argmax_sell[N].sum()} states); median psell {np.median(psell[N]):.4f}; psell>0.5 {(psell[N]>0.5).sum()}")
print("C's rule where the head argmax-sells on a negative:", __import__('collections').Counter(data["rule"][N & argmax_sell].tolist()))
print("psell quantiles on positives:", np.round(np.quantile(psell[P], [0.1, 0.25, 0.5, 0.75, 0.9]), 3), "negatives:", np.round(np.quantile(psell[N], [0.5, 0.9, 0.95, 0.99, 0.999]), 4))
# threshold tradeoff
for thr in (0.5, 0.3, 0.2, 0.1):
    print(f"  thr {thr}: recall {(psell[P]>=thr).mean():.3f}, FP {(psell[N]>=thr).sum()} of {N.sum()} ({(psell[N]>=thr).mean():.4f})")
# argmax sells elsewhere (not full-slot shop states)
other = ~fs
print(f"argmax SellJoker outside full-slot set: {argmax_sell[other].sum()} of {other.sum()}; labels there:", __import__('collections').Counter(ActionType(int(t)).name for t in data["label_type"][other & argmax_sell]))
# per game sells on r0 held-out
for r in (0, 1, 2):
    gsr = sorted(set(seeds[rnd == r].tolist()))
    m = rnd == r
    c_sells = (data["label_type"][m] == 9).sum() / len(gsr)
    h_sells = argmax_sell[m].sum() / len(gsr)
    h_sells_fs = (argmax_sell & fs)[m].sum() / len(gsr)
    tp = (argmax_sell & P)[m].sum() / len(gsr)
    print(f"round {r}: games {len(gsr)}; C SellJoker labels/game {c_sells:.3f}; head argmax sells/game {h_sells:.3f} (in full-slot set {h_sells_fs:.3f}, of which on C's swap_sell {tp:.3f})")
print("all SellJoker argmax: by rule of C's label:", __import__('collections').Counter(data["rule"][argmax_sell].tolist()))
print(f"done {time.time()-t0:.0f}s")
