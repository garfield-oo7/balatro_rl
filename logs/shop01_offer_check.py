"""shop01 follow-up diagnostic (advisor/shop01_result.md section 3): on held-out full-slot shop states (5 jokers held,
a SellJoker row legal), can C's swap_sell label be predicted from the offered items? L2 logistic regressions (torch LBFGS), games split
by seed (fit on even held-out game seeds of shop01_s1's bc_log, scored on odd ones):
 (i)  the shop01_s1 head's P(any SellJoker row)
 (ii) (i) plus the shop offers (per obs_shop_item row: one-hot center key, cost, affordable) and the held jokers' keys
AUC on the scoring games. (ii) well above 0.9: identity and price carry C's sale (shop01b can learn it); near 0.8:
the signal is C's hidden valuation."""
import glob, json, sys
import numpy as np, torch
sys.path.insert(0, "scripts")
import shop_view as sv
from sb3_contrib import MaskablePPO


def roc_auc_score(y, score):
    """Rank AUC (ties averaged)."""
    score = np.asarray(score, dtype=float)
    order = np.argsort(score, kind="mergesort"); r = np.empty(len(score)); r[order] = np.arange(1, len(score) + 1)
    for v in np.unique(score):                       # average ranks over ties
        m = score == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    n1 = int(np.sum(y)); n0 = len(y) - n1
    return (r[np.asarray(y, bool)].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def fit_logistic(X, y, l2=1e-3, steps=2000):
    """L2-penalised logistic regression by LBFGS; returns a scoring function."""
    X = torch.as_tensor(X, dtype=torch.float32); y = torch.as_tensor(y, dtype=torch.float32)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    w = torch.zeros(X.shape[1], requires_grad=True); b = torch.zeros(1, requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=steps)
    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits((X - mu) / sd @ w + b, y) + l2 * (w ** 2).sum()
        loss.backward(); return loss
    opt.step(closure)
    return lambda Z: (((torch.as_tensor(Z, dtype=torch.float32) - mu) / sd @ w + b).detach().numpy())
torch.set_num_threads(2)
model = MaskablePPO.load("runs/shop01_s1/final.zip", device="cpu")
keys = sorted(model.observation_space.spaces)
held = set(json.load(open("runs/shop01_s1/bc_log.json"))["heldout_seeds"])
NK = 300
sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
rows = []
for d in ("runs/shop01_labels_r0", "runs/shop01_labels_r1", "runs/shop01_labels_r2"):
    for f in sorted(glob.glob(d + "/game_*.npz")):
        s = int(f.split("_")[-1][:-4])
        if s not in held: continue
        z = np.load(f)
        if "label" not in z.files: continue
        ph, ec, sa = z["phase"], z["obs_entity_counts"], z["obs_shop_actions"]
        idx = [i for i in range(len(ph)) if ph[i] == "shop" and round(ec[i, 1]) >= 5 and (sa[i, :, sell_col] > 0).any()]
        if not idx: continue
        with torch.no_grad():
            p = model.policy.get_distribution({k: torch.as_tensor(z["obs_" + k][idx]) for k in keys}, action_masks=z["mask"][idx]).distribution.probs.numpy()
        for j, i in enumerate(idx):
            psell = float(p[j, :32][sa[i, :, sell_col] > 0].sum())
            f2 = np.zeros(NK * 2 + 20)
            n_items = int(round(ec[i, 3]))
            for r in range(n_items):
                it = z["obs_shop_item"][i, r]
                k = int(round(it[0] * 299))
                f2[k] = 1; f2[2 * NK + min(r, 9)] = it[2]; f2[2 * NK + 10 + min(r, 9)] = it[3]
            for r in range(5):
                f2[NK + int(round(z["obs_joker"][i, r, 0] * 299))] = 1
            rows.append((s, psell, f2, z["rule"][i] == "swap_sell"))
s = np.array([r[0] for r in rows]); y = np.array([r[3] for r in rows])
x1 = np.array([[r[1]] for r in rows]); x2 = np.hstack([x1, np.array([r[2] for r in rows])])
fit, ev = s % 2 == 0, s % 2 == 1
print(f"full-slot states {len(y)} (fit {fit.sum()}, score {ev.sum()}), swap_sell {y.sum()} ({y.mean():.3f})")
print(f"head P(sell) alone, AUC on scoring games: {roc_auc_score(y[ev], x1[ev, 0]):.3f}")
for name, X in (("(i) head P(sell)", x1), ("(ii) + offers and held keys", x2)):
    m = fit_logistic(X[fit], y[fit])
    print(f"{name}: AUC {roc_auc_score(y[ev], m(X[ev])):.3f}")


def fit_mlp(X, y, seeds, wd=1e-3, epochs=300):
    """2-layer MLP (64 Tanh) on standardised inputs; early stop on a by-seed split of the fitting games (every third
    seed). Returns a scoring function. It can form "this offer against this board", which the linear model cannot."""
    torch.manual_seed(0)
    X = torch.as_tensor(X, dtype=torch.float32); yt = torch.as_tensor(y, dtype=torch.float32)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Xs = (X - mu) / sd
    va = torch.as_tensor(seeds % 3 == 0); tr = ~va
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.Tanh(), torch.nn.Linear(64, 1))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=wd)
    best, state = None, None
    for _ in range(epochs):
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(net(Xs[tr]).squeeze(1), yt[tr]); loss.backward(); opt.step()
        with torch.no_grad():
            v = float(torch.nn.functional.binary_cross_entropy_with_logits(net(Xs[va]).squeeze(1), yt[va]))
        if best is None or v < best:
            best, state = v, {k: t.clone() for k, t in net.state_dict().items()}
    net.load_state_dict(state)
    return lambda Z: net((torch.as_tensor(Z, dtype=torch.float32) - mu) / sd).squeeze(1).detach().numpy()


for a_half, b_half, tag in ((fit, ev, "fit even, score odd"), (ev, fit, "fit odd, score even")):
    for name, X in (("(i) head P(sell)", x1), ("(ii) + offers and held keys", x2)):
        lin = fit_logistic(X[a_half], y[a_half])
        mlp = fit_mlp(X[a_half], y[a_half], s[a_half])
        print(f"{tag}: {name}: linear AUC {roc_auc_score(y[b_half], lin(X[b_half])):.3f}, MLP AUC {roc_auc_score(y[b_half], mlp(X[b_half])):.3f}")
