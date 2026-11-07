"""shop01c facts (exploratory, read-only): where would a sell rule fire? On each shop01b_sK head's own held-out label
games (bc_log.json heldout_seeds), per decision rule, the share of states where the rule picks a SellJoker row, split by
stratum: shop full-slot (>= 5 jokers held, a SellJoker row; C sell vs not), shop not full, pack_opening. C never sells
outside full-slot shop states in the labels. Per-game counts are over all held-out games (rounds 0-2).
Usage: .balatro/bin/python logs/shop01c/facts_rule_scope.py [K ...]"""
import json, os, sys, tempfile
from pathlib import Path
import numpy as np, torch
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
torch.set_num_threads(2)
from sb3_contrib import MaskablePPO
import shop_view as sv
from train_bc import load_shop_games, stack, full_slot_sells, shop_logits

col = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
for k in [int(x) for x in sys.argv[1:]] or [1, 2, 3]:
    held = json.loads((ROOT / f"runs/shop01b_s{k}/bc_log.json").read_text())["heldout_seeds"]
    tmp = Path(tempfile.mkdtemp(prefix=f"shop01c_held_s{k}_"))
    for s in held:
        r = 0 if s < 3000 else 1 if s < 4500 else 2
        os.symlink(ROOT / f"runs/shop01_labels_r{r}/game_{s}.npz", tmp / f"game_{s}.npz")
    policy = MaskablePPO.load(str(ROOT / f"runs/shop01b_s{k}/final.zip"), device="cpu").policy.eval()
    games = load_shop_games([str(tmp)], policy)
    d = stack([g for _, g in games]); n = len(d["label"]); ng = len(games)
    sell = d["shop_actions"][:, :, col] > 0
    with torch.no_grad():
        lg = torch.cat([shop_logits(policy, d, slice(i, i + 4096)) for i in range(0, n, 4096)]).numpy()
    p = np.exp(lg - lg.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
    mass = (p * sell).sum(1); best_other = np.where(~sell & np.isfinite(lg), p, -1).max(1)
    lg3 = lg.copy(); lg3[sell] += np.log(3)
    rules = {"argmax": sell[np.arange(n), lg.argmax(1)],
             "mass>best_other": sell.any(1) & (mass > best_other),
             "logit+ln3": sell[np.arange(n), lg3.argmax(1)]}
    fs = full_slot_sells(d); pos = fs & (d["rule"] == "swap_sell")
    shop, pack = d["phase"] == "shop", d["phase"] == "pack_opening"
    strata = {"full pos": pos, "full neg": fs & ~pos, "shop notfull w/ sellrow": shop & ~fs & sell.any(1),
              "pack w/ sellrow": pack & sell.any(1)}
    print(f"shop01b_s{k}: {ng} held-out games, {n} decisions; stratum sizes " + ", ".join(f"{a} {b.sum()}" for a, b in strata.items()))
    for name, dec in rules.items():
        print(f"  {name:>16}: " + " | ".join(f"{a} {dec[m].mean():.4f} ({dec[m].sum()}, {dec[m].sum() / ng:.3f}/game)" for a, m in strata.items()))
