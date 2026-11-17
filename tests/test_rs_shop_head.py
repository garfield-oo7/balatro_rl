"""Stage 3 step 9 (plan_draft step 9): the shop head (`shop_head.py`, unchanged since pre-rust-port) on jackdaw 0.2.3.

1. Forward pass equal across the venvs (as tests/test_rs_slot_head.py): a ShopHeadPolicy (offers off and on) with fixed
   weights, built in py-rust023 and, from the same state dict, in a py-42404f6 subprocess on the frozen modules; on
   42404f6's recorded 2.3 label observations (shop and pack decisions with 42404f6's `shop_actions`) and Rust
   observations (`rust_shop_view.ShopActionsWrapper` rows from a native run10-stack game with the minimal shop player
   of tests/test_rs_shop_view.py, seed 793714), the masked logits, the values and the head logits are equal bit for
   bit.
2. tests/test_shop_head.py's behaviour tests, ported with policies built from the observation space (build_from needs
   evaluate.make_env(shop_actions=True), which still wraps the 42404f6 shop_view; Stage 3 step 10 wires the Rust
   wrapper): outside the shop the distribution is the base SlotHeadPolicy's bit for bit; in the shop the head scores
   the rows; save and load; the trunk ignores shop_actions.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_slot_head as H  # noqa: E402

import shop_view as SV  # noqa: E402


def label_obs(n: int = 64) -> tuple[dict, np.ndarray]:
    files = sorted(glob.glob(str(H.TEACH / "labels_*" / "game_*.npz")))
    if not files:
        pytest.skip(f"{H.TEACH}/labels_*/ missing: stage3/regen/run_mac.sh lane 4 (notes_123.md)")
    zs = [np.load(f) for f in files]
    obs = {k[4:]: np.concatenate([z[k] for z in zs])[:n] for k in zs[0].files if k.startswith("obs_")}
    return obs, np.concatenate([z["mask"] for z in zs])[:n]


def rust_shop_obs(n: int = 48) -> tuple[dict, np.ndarray]:
    import test_rs_shop_view as V
    states, _ = V._play(793714, with_plain=False)
    states = [s for s in states if s[2] in SV.SHOP_PHASES][:n]
    assert states
    return {k: np.stack([s[0][k] for s in states]) for k in states[0][0]}, np.stack([s[4] for s in states])


@pytest.mark.parametrize("offers", [False, True])
def test_forward_pass_equals_42404f6_s_on_the_same_observations(tmp_path, offers):
    from shop_head import ShopHeadPolicy
    lobs, lmask = label_obs()
    robs, rmask = rust_shop_obs()
    assert set(lobs) == set(robs), set(lobs) ^ set(robs)
    obs = {k: np.concatenate([lobs[k], robs[k]]).astype(np.float32) for k in lobs}
    mask = np.concatenate([lmask, rmask]).astype(bool)
    shapes = {k: v.shape[1:] for k, v in sorted(obs.items())}
    kw = {"offers": True} if offers else {}
    pol = H.build(ShopHeadPolicy, shapes, **kw)
    H.perturb(pol, ("shop_out", "slot_head.2"))
    here = H.forward_here(pol, obs, mask, "ShopHeadPolicy")
    there = H.forward_42404f6(tmp_path, "shop_head", "ShopHeadPolicy", shapes, pol, obs, mask, kw)
    print(f"\n{len(mask)} observations ({len(lmask)} 42404f6 labels, {len(rmask)} Rust); offers={offers}")
    assert np.abs(here["head"]).sum() > 0 and robs["shop_actions"].any()
    for k in here:
        assert here[k].dtype == there[k].dtype and np.array_equal(here[k], there[k]), k


def _shapes(obs):
    return {k: tuple(v.shape[1:]) for k, v in sorted(obs.items())}


def _base_and_head(obs_with_shop):
    """A SlotHeadPolicy with a trained-looking slot head and a ShopHeadPolicy holding its parameters (build_from's
    load_state_dict(strict=False))."""
    from shop_head import HEAD_MODULES, ShopHeadPolicy
    from slot_head import SlotHeadPolicy
    shapes = _shapes(obs_with_shop)
    base = H.build(SlotHeadPolicy, {k: v for k, v in shapes.items() if k != "shop_actions"}, seed=3)
    H.perturb(base, ("slot_head",), seed=9)
    head = H.build(ShopHeadPolicy, shapes, seed=1)
    res = head.load_state_dict(base.state_dict(), strict=False)
    assert res.missing_keys and all(k.split(".")[0] in HEAD_MODULES for k in res.missing_keys), res
    assert not res.unexpected_keys
    return base, head


def _probs(policy, obs, mask):
    keys = policy.observation_space.spaces
    with th.no_grad():
        t = {k: th.as_tensor(v) for k, v in obs.items() if k in keys}
        return policy.get_distribution(t, action_masks=mask).distribution.probs


def test_outside_the_shop_the_distribution_is_the_base_policy_s_bit_for_bit():
    obs, mask = H.teacher_obs(48)
    obs = dict(obs, shop_actions=np.zeros((len(mask), SV.N_ROWS, SV.N_FEATURES), np.float32))
    base, head = _base_and_head(obs)
    assert th.equal(_probs(base, obs, mask), _probs(head, obs, mask))
    with th.no_grad():
        t = {k: th.as_tensor(v) for k, v in obs.items()}
        tb = {k: v for k, v in t.items() if k in base.observation_space.spaces}
        assert th.equal(base.predict_values(tb), head.predict_values(t))


def test_in_the_shop_the_head_scores_the_rows_and_the_policy_round_trips(tmp_path):
    from shop_head import ShopHeadPolicy
    obs, mask = rust_shop_obs()
    _, model = _base_and_head(obs)
    with th.no_grad():
        for p in model.shop_out.parameters():
            p.add_(0.1 * th.randn(p.shape, generator=th.Generator().manual_seed(2)))
    t = {k: th.as_tensor(v) for k, v in obs.items()}
    with th.no_grad():
        probs = model.get_distribution(t, action_masks=mask).distribution.probs
        latent = model.extract_latent(t)
        head = model.shop_logits(t, latent)
    legal = th.as_tensor(mask[:, :SV.N_ROWS])
    want = th.softmax(head.masked_fill(~legal, -th.inf), 1)
    assert th.allclose(probs[:, :SV.N_ROWS], want, atol=1e-6)
    assert (probs[:, SV.N_ROWS:] == 0).all()
    t2 = dict(t)
    t2["shop_actions"] = t["shop_actions"].clone()
    t2["shop_actions"][..., SV.COST] += 1.0
    with th.no_grad():
        assert not th.allclose(model.shop_logits(t2, latent), head)
    model.save(str(tmp_path / "shop.pt"))
    back = ShopHeadPolicy.load(str(tmp_path / "shop.pt"), device="cpu")
    assert type(back).__name__ == "ShopHeadPolicy"
    assert th.equal(_probs(back, obs, mask), _probs(model, obs, mask))


def test_the_trunk_ignores_shop_actions():
    obs, mask = H.teacher_obs(8)
    obs = dict(obs, shop_actions=np.zeros((len(mask), SV.N_ROWS, SV.N_FEATURES), np.float32))
    base, head = _base_and_head(obs)
    assert head.features_extractor.features_dim == base.features_extractor.features_dim
