import sys, json, numpy as np, torch as th
sys.path.insert(0, "scripts"); th.set_num_threads(1)
import train_bc
from agreement_readout import agreement_metrics, predict
from slot_head import slot_layout
from sb3_contrib import MaskablePPO
g2 = train_bc.load_games(["runs/teacher01_data2"])
print("batch2 seeds", min(s for s, _ in g2), max(s for s, _ in g2), "n", len(g2))
d = train_bc.stack([x for _, x in g2]); h = d["phase"] == "selecting_hand"; d = {k: v[h] for k, v in d.items()}
for k in (1, 2, 3):
    m = MaskablePPO.load(f"runs/slot01_s{k}/final.zip", device="cpu")
    r = agreement_metrics(d, predict(m.policy, d, sorted(m.observation_space.spaces)))
    print(k, "b2 share lost", round(r["value_weighted_kind_error"]["share_of_gap"], 3), "exact", round(r["exact"]["accuracy"], 3), "nontie n", r["non_tie"]["n"])
# head-off share of lost gap on held-out s1
held = set(json.load(open("runs/slot01_s1/bc_log.json"))["heldout_seeds"])
t = train_bc.stack([x for s, x in train_bc.load_games(["runs/teacher01_data"]) if s in held]); h = t["phase"] == "selecting_hand"; t = {k: v[h] for k, v in t.items()}
m = MaskablePPO.load("runs/slot01_s1/final.zip", device="cpu")
_, _, on = slot_layout({k: th.as_tensor(t["obs_" + k]) for k in ("global", "entity_counts")}); on = on.numpy()
for name, sel in (("on", on), ("off", ~on)):
    sub = {k: v[sel] for k, v in t.items()}
    r = agreement_metrics(sub, predict(m.policy, sub, sorted(m.observation_space.spaces)))
    gap = np.abs(np.nan_to_num(t["v_discard"] - t["v_play"]))
    s = ~np.isnan(t["v_play"]) & ~np.isnan(t["v_discard"])
    print(name, "gap lost / total held-out gap", round(r["value_weighted_kind_error"]["mean_gap_lost"] * r["value_weighted_kind_error"]["n"] / gap[s].sum(), 3))
