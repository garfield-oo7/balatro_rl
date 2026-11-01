"""shop01 follow-up diagnostic, all label games (the held-out-only probe in shop01_offer_check.py had about 160-250
sells to fit on): on every full-slot shop state of rounds 0-2 (5 jokers held, a SellJoker row legal), predict C's
swap_sell from the offers (per obs_shop_item row: one-hot center key, cost, affordable) and the held jokers' keys
alone, no network term. Fit on even game seeds, score on odd, and the reverse; linear vs a 2-layer MLP."""
import glob, sys
import numpy as np, torch
sys.path.insert(0, "scripts"); sys.path.insert(0, "logs")
import shop_view as sv
from shop01_offer_check_lib import fit_logistic, fit_mlp, roc_auc_score
NK = 300
sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
F, Y, S = [], [], []
for d in ("runs/shop01_labels_r0", "runs/shop01_labels_r1", "runs/shop01_labels_r2"):
    for f in sorted(glob.glob(d + "/game_*.npz")):
        z = np.load(f)
        if "label" not in z.files: continue
        ph, ec, sa, it, jk, rule = z["phase"], z["obs_entity_counts"], z["obs_shop_actions"], z["obs_shop_item"], z["obs_joker"], z["rule"]
        s = int(f.split("_")[-1][:-4])
        for i in range(len(ph)):
            if ph[i] != "shop" or round(ec[i, 1]) < 5 or not (sa[i, :, sell_col] > 0).any(): continue
            x = np.zeros(2 * NK + 20, np.float32)
            for r in range(int(round(ec[i, 3]))):
                x[int(round(it[i, r, 0] * 299))] = 1; x[2 * NK + min(r, 9)] = it[i, r, 2]; x[2 * NK + 10 + min(r, 9)] = it[i, r, 3]
            for r in range(5):
                x[NK + int(round(jk[i, r, 0] * 299))] = 1
            F.append(x); Y.append(rule[i] == "swap_sell"); S.append(s)
X, y, s = np.stack(F), np.array(Y), np.array(S)
print(f"full-slot states {len(y)}, swap_sell {y.sum()} ({y.mean():.3f})")
even = s % 2 == 0
for a, b, tag in ((even, ~even, "fit even, score odd"), (~even, even, "fit odd, score even")):
    lin, mlp = fit_logistic(X[a], y[a]), fit_mlp(X[a], y[a], s[a])
    print(f"{tag}: linear AUC {roc_auc_score(y[b], lin(X[b])):.3f}, MLP AUC {roc_auc_score(y[b], mlp(X[b])):.3f}")
