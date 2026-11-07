"""shop02 drift readout (no panel): a checkpoint's agreement with shop C's labels on its seed's BC held-out games
(runs/shop01b_sK/bc_log.json heldout_seeds, 597 games from runs/shop01_labels_r0..r2), via train_bc.load_shop_games +
evaluate_shop: overall accuracy, NLL, hard-set accuracy, per label type, full-slot sell AUC. One torch thread.
Usage: .balatro/bin/python logs/shop02/drift_readout.py --model runs/shop02_s1/ckpt/ppo_250000_steps.zip --k 1 --out X.json"""
import argparse, json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import torch
torch.set_num_threads(1)
from sb3_contrib import MaskablePPO
from train_bc import evaluate_shop, load_shop_games, stack

p = argparse.ArgumentParser()
p.add_argument("--model", required=True); p.add_argument("--k", type=int, required=True); p.add_argument("--out", required=True)
a = p.parse_args()
t = time.time()
log = json.load(open(f"runs/shop01b_s{a.k}/bc_log.json"))
held = set(log["heldout_seeds"])
pol = MaskablePPO.load(a.model, device="cpu").policy.eval()
with tempfile.TemporaryDirectory() as tmp:
    dirs = []
    for d in log["args"]["data"]:
        sub = Path(tmp) / Path(d).name; sub.mkdir()
        (sub / "config.json").symlink_to(Path(d, "config.json").resolve())
        for f in Path(d).glob("game_*.npz"):
            if not f.name.endswith(".tmp.npz") and int(f.stem.split("_")[1]) in held:
                (sub / f.name).symlink_to(f.resolve())
        dirs.append(str(sub))
    games = load_shop_games(dirs, pol)
assert len({s for s, _ in games}) == len(held), (len(games), len(held))
res = evaluate_shop(pol, stack([g for _, g in games]))
res.update(model=a.model, k=a.k, games=len(games), seconds=round(time.time() - t))
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
json.dump(res, open(a.out, "w"), indent=1)
print(json.dumps({k: res[k] for k in ("model", "accuracy", "nll", "n", "hard", "full_slot", "games", "seconds")}))
