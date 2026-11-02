"""shop01b (notes/decisions/shop01b_preregistration.md): ShopHeadPolicy(offers=True) adds the offered items,
obs["shop_item"], to the shop head's context. offers=False, the default, must leave every shop01 model scoring as it
did; offers=True must keep the base policy outside the shop bit for bit, read only the valid offer rows, and survive a
save and load; train_bc.py --offers trains it through the cached-latent path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop_head as sh  # noqa: E402
import shop_view as sv  # noqa: E402
from test_shop_head import _base_model, _fixture_obs, _probs, _shop_obs  # noqa: E402

ORACLE = ROOT / "tests/fixtures/shop01b_oracle.npz"     # logs/shop01b/oracle_snapshot.py, taken before the change
SHOP01_S1 = ROOT / "runs/shop01_s1/final.zip"
FIX = ROOT / "tests/fixtures/shop01_labels"


def test_shop01_s1_scores_the_recorded_decisions_exactly_as_before_the_change():
    from sb3_contrib import MaskablePPO
    if not SHOP01_S1.exists():
        pytest.skip("runs/shop01_s1 not present (runs/ is git-ignored)")
    m = MaskablePPO.load(str(SHOP01_S1), device="cpu")
    assert m.policy.offers is False and not hasattr(m.policy, "shop_offer")
    z = np.load(ORACLE)
    t = {k: th.as_tensor(z["obs_" + k]) for k in m.observation_space.spaces}
    with th.no_grad():
        got = m.policy.shop_logits(t, m.policy.extract_latent(t))
    assert th.equal(got, th.as_tensor(z["logits"]))


def _offer_model(tmp_path):
    model, report = sh.build_from(str(_base_model(tmp_path)), seed=1, offers=True)
    assert "shop_offer.weight" in report["missing"]
    with th.no_grad():                                  # zero-initialised last layer: give it weights
        for p in model.policy.shop_out.parameters():
            p.add_(0.1 * th.randn_like(p))
    return model


def test_offers_keep_the_base_policy_outside_the_shop_bit_for_bit(tmp_path):
    from sb3_contrib import MaskablePPO
    path = _base_model(tmp_path)
    base = MaskablePPO.load(str(path), device="cpu")
    model, _ = sh.build_from(str(path), seed=1, offers=True)
    obs, mask = _fixture_obs()
    obs["shop_item"] = np.random.default_rng(0).random(obs["shop_item"].shape).astype(np.float32)   # offers present, ignored
    assert th.equal(_probs(base.policy, obs, mask), _probs(model.policy, obs, mask))


def test_offers_read_the_valid_rows_only_and_round_trip(tmp_path):
    from sb3_contrib import MaskablePPO
    model = _offer_model(tmp_path)
    pol = model.policy
    obs, mask = _shop_obs()
    t = {k: th.as_tensor(v) for k, v in obs.items()}
    n = th.round(t["entity_counts"][:, sh.E_SHOP_ITEM])
    assert (n > 0).all() and (n < t["shop_item"].shape[1]).all()
    with th.no_grad():
        latent = pol.extract_latent(t)
        head = pol.shop_logits(t, latent)
        t2 = dict(t, shop_item=t["shop_item"].clone())              # change a valid offer's cost: logits move
        t2["shop_item"][:, 0, 2] += 1.0
        assert not th.allclose(pol.shop_logits(t2, latent), head)
        t3 = dict(t, shop_item=t["shop_item"].clone())              # change the padding past the count: nothing moves
        pad = th.arange(t["shop_item"].shape[1]) >= n.unsqueeze(1)
        t3["shop_item"][pad] = 0.7
        assert th.equal(pol.shop_logits(t3, latent), head)
        t4 = dict(t, entity_counts=t["entity_counts"].clone())      # no offers at all: finite, and equal to zeroed rows
        t4["entity_counts"][:, sh.E_SHOP_ITEM] = 0
        none = pol.shop_logits(t4, latent)
        assert th.isfinite(none).all()
        assert th.equal(pol.offer_pool(t4), th.zeros(len(n), 2 * sh.OFFER))
    model.save(str(tmp_path / "shop01b.zip"))
    back = MaskablePPO.load(str(tmp_path / "shop01b.zip"), device="cpu")
    assert back.policy.offers is True
    assert th.equal(_probs(back.policy, obs, mask), _probs(pol, obs, mask))


def test_train_bc_offers_trains_the_offer_encoder_and_the_saved_model_agrees(tmp_path):
    from sb3_contrib import MaskablePPO
    import train_bc
    init = _base_model(tmp_path)
    out = tmp_path / "bc"
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), "--policy", "shop", "--init", str(init),
                        "--offers", "--epochs", "3", "--lr", "3e-3", "--batch", "16", "--holdout", "0.25", "--seed", "2", "--out", str(out)],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-2000:]
    base = MaskablePPO.load(str(init), device="cpu").policy.state_dict()
    model = MaskablePPO.load(str(out / "final.zip"), device="cpu")
    trained = model.policy.state_dict()
    assert model.policy.offers is True
    for k, v in base.items():
        assert th.equal(v, trained[k]), k
    fresh = sh.build_from(str(init), seed=2, offers=True)[0].policy.state_dict()
    assert not th.equal(fresh["shop_offer.weight"], trained["shop_offer.weight"])   # the offer encoder trained
    log = json.loads((out / "bc_log.json").read_text())
    assert {"auc", "n", "swap_sell"} <= set(log["epochs"][-1]["train"]["full_slot"])
    data = train_bc.stack([g for _, g in train_bc.load_shop_games([str(FIX)], model.policy)])
    with th.no_grad():
        fast = train_bc.shop_logits(model.policy, data, slice(None)).argmax(1).numpy()
    full = []
    for f in sorted(FIX.glob("game_*.npz")):
        z = np.load(f)
        for i in range(len(z["label"])):
            obs = {k: z["obs_" + k][i] for k in model.observation_space.spaces}
            full.append(int(model.predict(obs, action_masks=z["mask"][i], deterministic=True)[0]))
    assert np.array_equal(fast, np.array(full))


def test_offers_needs_policy_shop(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), "--offers", "--out", str(tmp_path / "x")],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode != 0


def test_roc_auc_matches_the_probe_s_with_ties():
    import train_bc
    rng = np.random.default_rng(0)
    y = rng.random(500) < 0.1
    score = np.round(rng.random(500) + y * 0.3, 1)                  # coarse: many ties
    n1, n0 = y.sum(), (~y).sum()
    pairs = (score[y][:, None] > score[~y][None, :]).sum() + 0.5 * (score[y][:, None] == score[~y][None, :]).sum()
    assert train_bc.roc_auc(y, score) == pytest.approx(pairs / (n1 * n0), abs=1e-12)
    assert train_bc.roc_auc(np.zeros(3, bool), np.arange(3)) is None


def test_full_slot_states_are_the_probe_s():
    import train_bc
    sell = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
    for f in sorted(FIX.glob("game_*.npz")):
        z = np.load(f)
        want = [z["phase"][i] == "shop" and round(z["obs_entity_counts"][i, 1]) >= 5 and (z["obs_shop_actions"][i, :, sell] > 0).any()
                for i in range(len(z["label"]))]
        got = train_bc.full_slot_sells({"phase": z["phase"], "entity_counts": z["obs_entity_counts"], "shop_actions": z["obs_shop_actions"]})
        assert got.tolist() == want
