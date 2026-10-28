import sys, json, numpy as np, torch as th
sys.path.insert(0, "scripts")
import train_bc
from slot_head import slot_layout, N_SLOTS
g = train_bc.load_games(["runs/teacher01_data"])
d = train_bc.stack([x for _, x in g])
hand = d["phase"] == "selecting_hand"
d = {k: v[hand] for k, v in d.items()}
kind, _, on = slot_layout({k: th.as_tensor(d["obs_" + k]) for k in ("global", "entity_counts")})
kind, on = kind.numpy(), on.numpy()
lab = d["label"]
tk = np.where(lab < N_SLOTS, kind[np.arange(len(lab)), np.minimum(lab, N_SLOTS-1)], 0)
s = ~np.isnan(d["v_play"]) & ~np.isnan(d["v_discard"])
gap = np.abs(np.nan_to_num(d["v_discard"] - d["v_play"]))
nt = s & (gap > 0)
print("games", len(g), "hand", len(lab), "searched", s.sum(), "ties", (s & (gap == 0)).sum(), "both1", (s & (d["v_play"] == 1) & (d["v_discard"] == 1)).sum(), "nontie", nt.sum())
print("discard better share", ((d["v_discard"] > d["v_play"]) & nt).sum() / nt.sum())
print("gap>=0.2", (nt & (gap >= .2)).sum(), "share of gap", gap[nt & (gap >= .2)].sum() / gap[nt].sum())
print("nontie with head off", (nt & ~on).sum(), "teacher kind 0 among nontie", (nt & (tk == 0)).sum())
# label kind consistent with values? teacher picks max; ties go to play
dbetter = d["v_discard"] > d["v_play"]
print("label kind vs value argmax mismatch among nontie&on:", (nt & on & (((tk == 2) != dbetter))).sum(), "of", (nt & on).sum())
print("gap quantiles nontie", np.quantile(gap[nt], [.1, .25, .5, .75, .9, .99]).round(3))
print("granularity: distinct v values", len(np.unique(d["v_play"][s])), "smallest nonzero gap", gap[nt].min())
# per-game sum of gap
print("mean gap weight per searched nontie", gap[nt].mean())
off = nt & ~on
print("head-off nontie: label kind by layout", np.bincount(tk[off], minlength=3), "value says discard", dbetter[off].sum())
print("label kind mismatch on head-off", (off & ((tk == 2) != dbetter)).sum())
# per-held-out split for seed 1 to confirm 646 / 0.330 baseline
