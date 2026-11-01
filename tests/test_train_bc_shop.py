"""shop01 P3 (advisor/shop01_plan.md section B): train_bc.py --policy shop --init trains only the shop head on the
recorded shop decisions. Every other parameter equals the init bit for bit afterwards; the cached-latent training path
scores a decision exactly as the saved model does on the full observation. The default paths (menu, slot, gap weight)
are guarded by tests/test_gap_weight.py and the gapw01 golden fixture."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
FIX = ROOT / "tests/fixtures/shop01_labels"          # 4 record_shop_labels.py games (ft01_s1@1M, beta 0.5, seeds 900100-900103)


def test_only_the_head_trains_and_the_saved_model_agrees_with_the_training_path(tmp_path):
    from sb3_contrib import MaskablePPO
    from test_shop_head import _base_model
    import train_bc
    init = _base_model(tmp_path)
    out = tmp_path / "bc"
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), "--policy", "shop", "--init", str(init),
                        "--epochs", "3", "--lr", "3e-3", "--batch", "16", "--holdout", "0.25", "--seed", "2", "--out", str(out)],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-2000:]
    base = MaskablePPO.load(str(init), device="cpu").policy.state_dict()
    model = MaskablePPO.load(str(out / "final.zip"), device="cpu")
    trained = model.policy.state_dict()
    for k, v in base.items():
        assert th.equal(v, trained[k]), k                                    # frozen: bit for bit
    head = [k for k in trained if k not in base]
    assert head and all(k.split(".")[0] in ("key_emb", "shop_row", "shop_ctx", "shop_mid", "shop_out") for k in head)
    assert trained["shop_out.weight"].abs().sum() > 0                         # the zero-initialised last layer moved
    log = json.loads((out / "bc_log.json").read_text())
    assert log["games"] == 4 and log["heldout_decisions"] > 0 and log["head_parameters"] == 36449
    last = log["epochs"][-1]["heldout"]
    assert {"accuracy", "hard", "by_type", "nll"} <= set(last) and "NextRound" in last["by_type"]
    # the cached-latent path (load_shop_games + shop_logits) and the saved model on the full observation agree
    data = train_bc.stack([g for _, g in train_bc.load_shop_games([str(FIX)], model.policy)])
    with th.no_grad():
        fast = train_bc.shop_logits(model.policy, data, slice(None)).argmax(1).numpy()
    zs = [np.load(f) for f in sorted(FIX.glob("game_*.npz"))]
    keys = model.observation_space.spaces
    full = []
    for z in zs:
        for i in range(len(z["label"])):
            obs = {k: z["obs_" + k][i] for k in keys}
            full.append(int(model.predict(obs, action_masks=z["mask"][i], deterministic=True)[0]))
    assert np.array_equal(fast, np.array(full))


def test_shop_flags_are_checked(tmp_path):
    base = [sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), "--out", str(tmp_path / "x")]
    for extra in (["--policy", "shop"], ["--init", "a.zip"], ["--policy", "shop", "--init", "a.zip", "--keep-best"]):
        r = subprocess.run(base + extra, capture_output=True, text=True, cwd=ROOT)
        assert r.returncode != 0, extra


def test_val_frac_picks_the_epoch_on_validation_games_and_reports_held_out_untouched(tmp_path):
    """--val-frac F: a share of the training games (by seed, never a held-out game) chooses the epoch by its NLL; the
    saved head is that epoch's, and the held-out numbers logged for it are the saved model's."""
    from sb3_contrib import MaskablePPO
    from test_shop_head import _base_model
    import train_bc
    init = _base_model(tmp_path)
    out = tmp_path / "bc"
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), "--policy", "shop", "--init", str(init),
                        "--epochs", "6", "--lr", "1e-2", "--batch", "16", "--holdout", "0.25", "--val-frac", "0.34", "--seed", "2",
                        "--out", str(out)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-2000:]
    log = json.loads((out / "bc_log.json").read_text())
    val, held = set(log["val_seeds"]), set(log["heldout_seeds"])
    assert val and held and not (val & held)
    nll = [e["val"]["nll"] for e in log["epochs"]]
    assert log["best_epoch"] == int(np.argmin(nll)) + 1
    model = MaskablePPO.load(str(out / "final.zip"), device="cpu")
    games = train_bc.load_shop_games([str(FIX)], model.policy)
    test = train_bc.stack([g for s, g in games if s in held])
    got = train_bc.evaluate_shop(model.policy, test)
    want = log["epochs"][log["best_epoch"] - 1]["heldout"]
    assert got["accuracy"] == want["accuracy"] and abs(got["nll"] - want["nll"]) < 1e-5
    assert log["final_heldout"] == want
