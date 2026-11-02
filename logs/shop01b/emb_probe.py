"""shop01b design probe (exploratory, round data, no panel): does a learned D-dim key embedding, sum- and max-pooled
over the offers like the planned head, keep the offer signal the 300-way one-hot linear probe found (AUC 0.89,
logs/shop01_offer_check_all.py)? Same states and split: full-slot shop states of rounds 0-2, label swap_sell, fit on
even game seeds (early stop on every third), score on odd, and the reverse."""
import glob, sys
import numpy as np, torch
sys.path.insert(0, "scripts"); sys.path.insert(0, "logs")
import shop_view as sv
from shop01_offer_check_lib import roc_auc_score
torch.set_num_threads(2)
NK = 299
sell_col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
IT, NI, JK, Y, S = [], [], [], [], []
for d in ("runs/shop01_labels_r0", "runs/shop01_labels_r1", "runs/shop01_labels_r2"):
    for f in sorted(glob.glob(d + "/game_*.npz")):
        z = np.load(f)
        if "label" not in z.files: continue
        ph, ec, sa = z["phase"], z["obs_entity_counts"], z["obs_shop_actions"]
        m = (ph == "shop") & (np.round(ec[:, 1]) >= 5) & (sa[:, :, sell_col] > 0).any(1)
        if not m.any(): continue
        IT.append(z["obs_shop_item"][m]); NI.append(np.round(ec[m, 3])); JK.append(z["obs_joker"][m])
        Y.append(z["rule"][m] == "swap_sell"); S.append(np.full(m.sum(), int(f.split("_")[-1][:-4])))
IT, NI, JK, y, s = (np.concatenate(a) for a in (IT, NI, JK, Y, S))
print(f"full-slot states {len(y)}, swap_sell {y.sum()} ({y.mean():.3f})", flush=True)
it = torch.as_tensor(IT); jk = torch.as_tensor(JK)
okey = torch.round(it[..., 0] * NK).long().clamp(0, NK); hkey = torch.round(jk[..., 0] * NK).long().clamp(0, NK)
ovalid = (torch.arange(it.shape[1]) < torch.as_tensor(NI).unsqueeze(1)).float()
hvalid = (hkey > 0).float()


class Probe(torch.nn.Module):
    def __init__(self, D, hidden, board):
        super().__init__()
        self.emb = torch.nn.Embedding(NK + 1, D, padding_idx=0)
        self.board = board
        self.off = torch.nn.Linear(D + 8 + (D if board else 0), 16)
        self.out = torch.nn.Sequential(torch.nn.Linear(32 + D + jk.shape[1] * jk.shape[2], hidden), torch.nn.Tanh(), torch.nn.Linear(hidden, 1)) if hidden \
            else torch.nn.Linear(32 + D + jk.shape[1] * jk.shape[2], 1)

    def forward(self, i):
        held = (self.emb(hkey[i]) * hvalid[i].unsqueeze(-1)).sum(1)
        x = [self.emb(okey[i]), it[i][..., 1:]]
        if self.board: x.append(held.unsqueeze(1).expand(-1, it.shape[1], -1))
        e = torch.tanh(self.off(torch.cat(x, -1)))
        v = ovalid[i].unsqueeze(-1)
        pooled = torch.cat([(e * v).sum(1), (e * v - 2 * (1 - v)).amax(1).clamp(min=-1)], -1)
        return self.out(torch.cat([pooled, held, jk[i].flatten(1)], -1)).squeeze(-1)


def fit(D, hidden, board, tr_idx, sc_idx):
    torch.manual_seed(0)
    net = Probe(D, hidden, board)
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=1e-4)
    va = tr_idx[s[tr_idx] % 3 == 0]; tr = tr_idx[s[tr_idx] % 3 != 0]
    yt = torch.as_tensor(y, dtype=torch.float32)
    best, state, g = None, None, np.random.default_rng(0)
    for ep in range(60):
        for b in np.array_split(g.permutation(tr), max(1, len(tr) // 512)):
            opt.zero_grad(); torch.nn.functional.binary_cross_entropy_with_logits(net(b), yt[b]).backward(); opt.step()
        with torch.no_grad():
            v = float(torch.nn.functional.binary_cross_entropy_with_logits(net(va), yt[va]))
        if best is None or v < best: best, state = v, {k: t.clone() for k, t in net.state_dict().items()}
    net.load_state_dict(state)
    with torch.no_grad():
        return roc_auc_score(y[sc_idx], net(sc_idx).numpy())


idx = np.arange(len(y)); even = idx[s % 2 == 0]; odd = idx[s % 2 == 1]
for D, hidden, board in ((8, 0, False), (8, 64, False), (8, 64, True), (16, 64, True), (32, 64, True)):
    a = [fit(D, hidden, board, even, odd), fit(D, hidden, board, odd, even)]
    print(f"D {D}, {'MLP 64' if hidden else 'linear'}, offer sees board {board}: AUC {a[0]:.3f} / {a[1]:.3f}", flush=True)
