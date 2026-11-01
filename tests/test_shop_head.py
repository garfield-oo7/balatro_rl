"""shop01 P2 (advisor/shop01_plan.md section B): ShopHeadPolicy keeps every parameter of the SlotHeadPolicy it starts
from, gives exactly that policy's action distribution outside the shop phases, and scores the shop phases' actions
from obs["shop_actions"] with a separate head."""
from __future__ import annotations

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

FIX = ROOT / "tests/fixtures/gapw01_games"
FT01 = ROOT / "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"


def _fixture_obs() -> tuple[dict, np.ndarray]:
    """Recorded non-shop decisions (blind_select, selecting_hand) with a zero shop_actions key added."""
    zs = [np.load(f) for f in sorted(FIX.glob("game_*.npz"))]
    obs = {k[4:]: np.concatenate([z[k] for z in zs]) for k in zs[0].files if k.startswith("obs_")}
    obs["shop_actions"] = np.zeros((len(obs["global"]), sv.N_ROWS, sv.N_FEATURES), np.float32)
    return obs, np.concatenate([z["mask"] for z in zs])


def _shop_obs(n: int = 40) -> tuple[dict, np.ndarray]:
    """Shop and pack_opening decisions from a scripted game (test_shop_view's player)."""
    from test_shop_view import _play
    states = [s for seed in (900000, 900002) for s in _play(seed, with_plain=False)[0] if s[2] in sv.SHOP_PHASES][:n]
    obs = {k: np.stack([s[0][k] for s in states]) for k in states[0][0]}
    return obs, np.stack([s[4] for s in states])


def _base_model(tmp_path) -> Path:
    """A fresh SlotHeadPolicy model in the run10 encoding (no model file needed), saved like ft01."""
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    from evaluate import make_env
    from slot_head import SlotHeadPolicy
    env = DummyVecEnv([lambda: make_env(honest_menu=True, discard_menu=True, actions=640, seed_prefix="TRAIN")])
    m = MaskablePPO(SlotHeadPolicy, env, seed=3, device="cpu", verbose=0)
    with th.no_grad():                                  # a trained-looking slot head, so the identity test is not trivial
        for p in m.policy.slot_head.parameters():
            p.add_(0.1 * th.randn_like(p))
    path = tmp_path / "base.zip"
    m.save(str(path))
    return path


def _probs(policy, obs: dict, mask: np.ndarray) -> th.Tensor:
    keys = policy.observation_space.spaces
    with th.no_grad():
        t = {k: th.as_tensor(v) for k, v in obs.items() if k in keys}
        return policy.get_distribution(t, action_masks=mask).distribution.probs


@pytest.mark.parametrize("which", ["fresh", "ft01"])
def test_outside_the_shop_the_distribution_is_the_base_policy_s_bit_for_bit(tmp_path, which):
    from sb3_contrib import MaskablePPO
    if which == "ft01" and not FT01.exists():
        pytest.skip("runs/ft01_s1 not present (runs/ is git-ignored)")
    path = FT01 if which == "ft01" else _base_model(tmp_path)
    base = MaskablePPO.load(str(path), device="cpu")
    model, report = sh.build_from(str(path), seed=1)
    assert report["missing"] and all(k.split(".")[0] in sh.HEAD_MODULES for k in report["missing"]), report
    assert not report["unexpected"]
    obs, mask = _fixture_obs()
    assert th.equal(_probs(base.policy, obs, mask), _probs(model.policy, obs, mask))
    with th.no_grad():                                  # values too: the critic is the base's
        t = {k: th.as_tensor(v) for k, v in obs.items()}
        tb = {k: v for k, v in t.items() if k in base.observation_space.spaces}
        assert th.equal(base.policy.predict_values(tb), model.policy.predict_values(t))


def test_in_the_shop_the_head_scores_the_rows_and_the_model_round_trips(tmp_path):
    from sb3_contrib import MaskablePPO
    model, _ = sh.build_from(str(_base_model(tmp_path)), seed=1)
    with th.no_grad():
        for p in model.policy.shop_out.parameters():   # zero-initialised last layer: give it weights
            p.add_(0.1 * th.randn_like(p))
    obs, mask = _shop_obs()
    t = {k: th.as_tensor(v) for k, v in obs.items()}
    with th.no_grad():
        probs = model.policy.get_distribution(t, action_masks=mask).distribution.probs
        latent = model.policy.extract_latent(t)
        head = model.policy.shop_logits(t, latent)
    legal = th.as_tensor(mask[:, :sv.N_ROWS])
    want = th.softmax(head.masked_fill(~legal, -th.inf), 1)                 # the head's distribution over legal rows
    assert th.allclose(probs[:, :sv.N_ROWS], want, atol=1e-6)
    assert (probs[:, sv.N_ROWS:] == 0).all()                                 # nothing past the cap
    t2 = dict(t)
    t2["shop_actions"] = t["shop_actions"].clone()
    t2["shop_actions"][..., sv.COST] += 1.0
    with th.no_grad():
        assert not th.allclose(model.policy.shop_logits(t2, latent), head)   # the rows' features matter
    model.save(str(tmp_path / "shop.zip"))
    back = MaskablePPO.load(str(tmp_path / "shop.zip"), device="cpu")
    assert type(back.policy).__name__ == "ShopHeadPolicy"
    assert th.equal(_probs(back.policy, obs, mask), _probs(model.policy, obs, mask))


def test_the_trunk_ignores_shop_actions(tmp_path):
    """The features extractor flattens every key but shop_actions, so its input size is the base's (3875 for run10)."""
    from sb3_contrib import MaskablePPO
    base_path = _base_model(tmp_path)
    base = MaskablePPO.load(str(base_path), device="cpu")
    model, _ = sh.build_from(str(base_path), seed=1)
    assert model.policy.features_extractor.features_dim == base.policy.features_extractor.features_dim
