"""shop01 BC settings check (advisor tool, 1 Nov): does the held-out NLL minimum scale in epochs or in optimizer steps?
Trains the shop head as train_bc.py --policy shop does (lr 3e-3, batch 256, 40 epochs, seed 1) on all and on half of
the smoke training games, scored on the same held-out games as runs/shop01_smoke_bc_3e-3 (its bc_log heldout_seeds)."""
import json, sys
import numpy as np, torch
sys.path.insert(0, "scripts")
import train_bc
from shop_head import build_from
held = set(json.load(open("runs/shop01_smoke_bc_3e-3/bc_log.json"))["heldout_seeds"])
torch.set_num_threads(1)
out = {}
for frac in (1.0, 0.5):
    torch.manual_seed(1)
    model, _ = build_from("runs/ft01_s1/ckpt/ppo_1000000_steps.zip", seed=1)
    pol = model.policy
    for p in pol.parameters(): p.requires_grad_(False)
    head = pol.head_parameters()
    for p in head: p.requires_grad_(True)
    games = train_bc.load_shop_games(["runs/shop01_smoke_labels"], pol)
    tr_seeds = sorted(s for s, _ in games if s not in held)
    keep = set(tr_seeds[::2]) if frac < 1 else set(tr_seeds)
    train = train_bc.stack([g for s, g in games if s in keep]); test = train_bc.stack([g for s, g in games if s in held])
    rng = np.random.default_rng(1); opt = torch.optim.Adam(head, lr=3e-3); curve = []
    for ep in range(40):
        for b in train_bc.batches(len(train["label"]), 256, rng):
            loss = torch.nn.functional.cross_entropy(train_bc.shop_logits(pol, train, b), torch.as_tensor(train["label"][b]))
            opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(head, 0.5); opt.step()
        curve.append(train_bc.evaluate_shop(pol, test)["nll"])
    steps_per_epoch = -(-len(train["label"]) // 256)
    best = int(np.argmin(curve)) + 1
    out[frac] = {"train_decisions": int(len(train["label"])), "steps_per_epoch": steps_per_epoch, "best_epoch": best,
                 "best_steps": best * steps_per_epoch, "best_nll": round(min(curve), 4), "nll": [round(x, 4) for x in curve]}
    print(frac, {k: v for k, v in out[frac].items() if k != "nll"}, "nll every 5:", out[frac]["nll"][4::5], flush=True)
json.dump(out, open("logs/shop01_halfdata_check.json", "w"), indent=1)
