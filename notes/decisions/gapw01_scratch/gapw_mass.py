import sys, json, numpy as np, torch as th
sys.path.insert(0, "scripts"); th.set_num_threads(1)
from train_bc import load_games, stack
from slot_head import N_SLOTS, slot_layout
from sb3_contrib import MaskablePPO
run = sys.argv[1]
held = set(json.load(open(f"{run}/bc_log.json"))["heldout_seeds"])
d = stack([g for s, g in load_games(["runs/teacher01_data"]) if s in held])
hand = d["phase"] == "selecting_hand"; d = {k: v[hand] for k, v in d.items()}
m = MaskablePPO.load(f"{run}/final.zip", device="cpu"); pol = m.policy; pol.eval()
keys = sorted(m.observation_space.spaces)
with th.no_grad():
    obs = {k: th.as_tensor(d["obs_" + k]) for k in keys}
    dist = pol.get_distribution(obs, action_masks=d["mask"])
    pr = dist.distribution.probs.numpy()
kind, _, on = slot_layout({k: th.as_tensor(d["obs_" + k]) for k in ("global", "entity_counts")})
kind = np.pad(kind.numpy(), ((0, 0), (0, pr.shape[1] - N_SLOTS)))
pd = (pr * (kind == 2)).sum(1); pp = (pr * (kind == 1)).sum(1)
am = pr.argmax(1); ak = kind[np.arange(len(am)), am]
lab = d["label"]; tk = kind[np.arange(len(lab)), lab]
vp, vd = d["v_play"], d["v_discard"]; nt = ~np.isnan(vp) & ~np.isnan(vd) & (vp != vd)
gap = np.abs(np.nan_to_num(vd - vp))
print(run, "non-ties", nt.sum(), "head on among them", (nt & on.numpy()).sum())
for name, sel in [("teacher discards, student argmax plays", nt & (tk == 2) & (ak == 1)),
                  ("teacher plays, student argmax discards", nt & (tk == 1) & (ak == 2)),
                  ("teacher discards, student argmax discards", nt & (tk == 2) & (ak == 2))]:
    print(f"{name}: n {sel.sum()}; mean P(discard kind) {pd[sel].mean():.3f}; share with P(discard)>0.5 {np.mean(pd[sel] > 0.5):.2f}; gap {gap[sel].sum():.2f}")
w = nt & (tk != ak)
mass_says_right = np.where(tk == 2, pd > pp, pp > pd)
print("wrong-kind argmax where the kind MASS already favours the teacher's kind:", (w & mass_says_right).sum(), "of", w.sum(),
      f"(gap share {(gap * (w & mass_says_right)).sum() / (gap * w).sum():.2f} of the lost gap)")
print("max discard-slot prob when teacher discards & argmax plays: median", np.median(pr[nt & (tk == 2) & (ak == 1)][:, :][:, :].max(1)).round(3) if True else "")
sel = nt & (tk == 2) & (ak == 1)
mx_d = (pr * (kind == 2)).max(1); mx_p = (pr * (kind == 1)).max(1)
print(f"  there: median best discard slot {np.median(mx_d[sel]):.3f}, median best play slot {np.median(mx_p[sel]):.3f}")
