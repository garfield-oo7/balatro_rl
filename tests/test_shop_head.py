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


def test_the_trunk_ignores_shop_actions(tmp_path):
    """The features extractor flattens every key but shop_actions, so its input size is the base's (3875 for run10)."""
    from sb3_contrib import MaskablePPO
    base_path = _base_model(tmp_path)
    base = MaskablePPO.load(str(base_path), device="cpu")
    model, _ = sh.build_from(str(base_path), seed=1)
    assert model.policy.features_extractor.features_dim == base.policy.features_extractor.features_dim
