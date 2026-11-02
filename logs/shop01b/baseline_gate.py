"""shop01b gate baseline: shop01_sK's head (no offers) scored with train_bc.evaluate_shop on its own held-out games
(bc_log heldout_seeds), so the G0b numbers have the shop01 values beside them. Usage: logs/shop01b/baseline_gate.py K"""
import json, sys
sys.path.insert(0, "scripts")
import torch
import train_bc
from sb3_contrib import MaskablePPO
torch.set_num_threads(2)
k = sys.argv[1]
log = json.loads(open(f"runs/shop01_s{k}/bc_log.json").read())
held = set(log["heldout_seeds"])
pol = MaskablePPO.load(f"runs/shop01_s{k}/final.zip", device="cpu").policy
games = [g for s, g in train_bc.load_shop_games(log["args"]["data"], pol) if s in held]
e = train_bc.evaluate_shop(pol, train_bc.stack(games))
print(json.dumps({"seed": k, "n": e["n"], "accuracy": e["accuracy"], "hard": e["hard"], "SellJoker": e["by_type"].get("SellJoker"),
                  "full_slot": e["full_slot"], "bc_log_final_heldout_accuracy": log["final_heldout"]["accuracy"]}))
