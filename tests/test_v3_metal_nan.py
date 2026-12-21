"""Regression tests for the `v3_noao_s1` NaN post-mortem (19 Dec 2026): non-finite guards on the Metal and AMX paths.

1. Metal `tanh` beyond the fast-math cliff (pre-activation >= 43.67) matches CPU PyTorch in the native trainer and in
   both `v3_mps` slot-head shaders (`PooledMetalSlotHead`, `_TurboSlotHead`).
2. A PPO ratio that overflows to +inf (`log_ratio > 88.72`, advantage > 0) takes the clipped branch's zero gradient
   instead of `0 * inf = NaN`.
3. A NaN in the rollout (returns, advantages, old log-probs) makes `V3MetalTrainer.train_epochs` raise
   `FloatingPointError`, skips the Adam step, and never copies NaN weights to the CPU policy.
4. `AMXRolloutActor` raises `ValueError` on non-finite legal logits or values instead of picking the last legal action.
5. Out-of-range `shop_refs` in `stage_rollout` clamp exactly like `v3_amx.cpp` instead of reading past the frame.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import native_env  # noqa: E402
import slot_head  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402

needs_mps = pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
needs_amx = pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon Accelerate AMX dylib")

# tanh pre-activations: 44.0 sits in the fast-math band that returns 0.0, +-50 in the band that returns NaN.
TANH_ZERO_BAND = 44.0
TANH_NAN_BAND = 50.0


def _metal_train():
    import v3_metal_train
    if not v3_metal_train.metal_train_available():
        pytest.skip("native metal trainer unavailable")
    return v3_metal_train


def _spaces():
    return native_env.observation_space(2304, True, None, False, "v3", True, 8), gym.spaces.Discrete(2304)


def _policy(seed: int) -> v3_policy.V3Policy:
    obs_sp, act_sp = _spaces()
    th.manual_seed(seed)
    pol = v3_policy.V3Policy(obs_sp, act_sp, lambda _: 3e-4)
    with th.no_grad():
        pol.slot_head[2].weight.normal_(0.0, 0.1)
        pol.slot_head[2].bias.fill_(0.05)
        pol.shop_out.weight.normal_(0.0, 0.1)
        pol.shop_out.bias.fill_(-0.05)
    return pol


def _saturate(lin: th.nn.Linear) -> None:
    """Bias +-50 on most units (NaN band) and exactly 44.0 on unit 2 (0.0 band) with that unit's weights zeroed."""
    with th.no_grad():
        lin.bias[0::3] = TANH_NAN_BAND
        lin.bias[1::3] = -TANH_NAN_BAND
        lin.weight[2].zero_()
        lin.bias[2] = TANH_ZERO_BAND


def _obs_frame(pol: v3_policy.V3Policy, rng: np.random.Generator, shop: bool) -> tuple[dict, np.ndarray, int]:
    obs_sp, _ = _spaces()
    o = {k: np.zeros(sp.shape, dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    mk = np.zeros(2304, dtype=bool)
    if not shop:
        h = int(rng.integers(5, 9))
        o["global"][slot_head.G_PHASE_HAND] = 1.0
        o["global"][slot_head.G_HANDS] = 0.25
        o["global"][slot_head.G_DISCARDS] = 0.25
        o["global"][slot_head.G_HAND_SIZE] = 8.0 / 15.0
        o["entity_counts"][0] = float(h)
        o["v3"][slot_head.V3_HAND] = float(h) / 16.0
        o["hand_card"] = rng.uniform(0.0, 1.0, size=(8, 15)).astype(np.float32)
        for k_m in pol.menu_keys:
            o[k_m][:436] = rng.uniform(-0.5, 0.5, size=436).astype(np.float32)
        mk[:436] = True
        return o, mk, int(rng.integers(0, 64))
    o["global"][v3_policy.G_PHASE_SHOP] = 1.0
    o["entity_counts"][1] = 2.0
    o["entity_counts"][3] = 3.0
    o["joker"][:2, 0] = np.array([5.0 / pol.n_keys, 12.0 / pol.n_keys], dtype=np.float32)
    for i, key in enumerate((7, 9, 4)):
        o["shop_item"][i] = rng.uniform(0.0, 1.0, size=9).astype(np.float32)
        o["shop_item"][i, 0] = key / pol.n_keys
    o["shop_base"][0] = rng.uniform(0.0, 1.0, size=63).astype(np.float32)
    o["shop_base"][0, v3_policy.KEY] = 11.0
    o["shop_base"][1] = rng.uniform(0.0, 1.0, size=63).astype(np.float32)
    o["shop_base"][1, v3_policy.KEY] = 6.0
    o["shop_cards"][0] = rng.uniform(0.0, 1.0, size=15).astype(np.float32)
    o["shop_refs"][0] = (1.0, 1.0, 0.0, 0.0)
    o["shop_refs"][5] = (2.0, 0.0, 0.0, 0.0)
    o["shop_refs"][9] = (1.0, 0.0, 0.0, 0.0)
    mk[[0, 5, 9]] = True
    return o, mk, 5


def _make_buf(pol: v3_policy.V3Policy, seed: int, n_steps: int = 4, frames=None) -> v3_buffer.V3RolloutBuffer:
    """A (n_steps, 2) buffer alternating hand and shop states; `frames[(t, e)] = (obs, mask, action)` overrides one."""
    obs_sp, act_sp = _spaces()
    rng = np.random.default_rng(seed)
    buf = v3_buffer.V3RolloutBuffer(n_steps, obs_sp, act_sp, "cpu", n_envs=2)
    buf.reset()
    for t in range(n_steps):
        per_env = [_obs_frame(pol, rng, shop=(t + e) % 2 == 1) for e in range(2)]
        for e in range(2):
            if frames and (t, e) in frames:
                per_env[e] = frames[(t, e)]
        o = {k: np.stack([per_env[e][0][k] for e in range(2)]) for k in obs_sp.spaces}
        mk = np.stack([per_env[e][1] for e in range(2)])
        acts = np.array([[per_env[e][2]] for e in range(2)], dtype=np.int64)
        buf.add(o, acts, np.array([0.3, -0.4], dtype=np.float32), np.array([False, False], dtype=bool),
                th.zeros(2), th.full((2,), -3.0), action_masks=mk, _menu_tail_zero=True)
    buf.returns[:] = rng.normal(0.0, 1.0, size=buf.returns.shape).astype(np.float32)
    buf.advantages[:] = rng.normal(0.0, 1.0, size=buf.advantages.shape).astype(np.float32)
    return buf


def _flatten(buf: v3_buffer.V3RolloutBuffer) -> v3_buffer.V3RolloutBuffer:
    for t in ("actions", "values", "log_probs", "advantages", "returns"):
        buf.__dict__[t] = buf.swap_and_flatten(buf.__dict__[t])
    buf.generator_ready = True
    return buf


def _cpu_ppo_step(pol: v3_policy.V3Policy, buf, perm: np.ndarray, max_log_ratio: float | None = None) -> dict:
    """One SB3 PPO minibatch on CPU. `max_log_ratio` caps the log-ratio before `exp` (zero gradient past the cap)."""
    pol.train(True)
    rd = buf._get_samples(perm)
    pol.optimizer.zero_grad(set_to_none=True)
    v, lp, ent = pol.evaluate_actions(rd.observations, rd.actions.long().flatten(), action_masks=rd.action_masks)
    adv = (rd.advantages - rd.advantages.mean()) / (rd.advantages.std() + 1e-8)
    lr_t = lp - rd.old_log_prob
    ratio = th.exp(lr_t if max_log_ratio is None else th.clamp(lr_t, max=max_log_ratio))
    pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
    vf = F.mse_loss(rd.returns, v.flatten())
    ent_l = -ent.mean()
    loss = pg + 0.03 * ent_l + 0.5 * vf
    loss.backward()
    th.nn.utils.clip_grad_norm_(pol.parameters(), 0.5)
    pol.optimizer.step()
    return {"pg": float(pg.item()), "vf": float(vf.item()), "ent": float(ent_l.item()), "loss": float(loss.item())}


def _train_kwargs(**over):
    kw = dict(clip_range=0.2, clip_range_vf=None, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5,
              normalize_advantage=True, target_kl=None)
    kw.update(over)
    return kw


def _all_finite(pol: v3_policy.V3Policy) -> list[str]:
    return [n for n, p in pol.named_parameters() if not th.isfinite(p).all()]


# --- 1. tanh beyond the fast-math cliff -------------------------------------------------------------------------------

@needs_mps
def test_metal_trainer_tanh_saturation_matches_cpu():
    """Shop-row, shop-mid, shop-offer and slot-head pre-activations at +-50 and 44.0 train like CPU PyTorch."""
    v3_metal_train = _metal_train()
    pol_cpu = _policy(71)
    for lin in (pol_cpu.shop_row, pol_cpu.shop_mid, pol_cpu.shop_offer, pol_cpu.slot_head[0]):
        _saturate(lin)
    with th.no_grad():
        pol_cpu.shop_ctx.weight[2].zero_()  # shop_row unit 2 sees exactly 44.0 (no context term)
    pol_mtl = copy.deepcopy(pol_cpu)
    buf = _flatten(_make_buf(pol_cpu, seed=3))
    total = buf.buffer_size * buf.n_envs

    np.random.seed(5)
    ref = _cpu_ppo_step(pol_cpu, buf, np.random.permutation(total))
    assert math_finite(ref.values()), f"CPU reference itself is non-finite: {ref}"

    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    np.random.seed(5)
    res = tr.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())
    assert _all_finite(pol_mtl) == []
    assert np.isfinite(tr._param_buf).all()
    assert abs(res["loss_val"] - ref["loss"]) < 1e-5
    assert abs(res["pg_losses"][0] - ref["pg"]) < 1e-5
    assert abs(res["value_losses"][0] - ref["vf"]) < 1e-5
    assert abs(res["entropy_losses"][0] - ref["ent"]) < 1e-5
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_mtl.parameters()))
    assert max_w < 1e-5, f"saturated-tanh max weight diff {max_w}"


def math_finite(vals) -> bool:
    return all(np.isfinite(v) for v in vals)


def _slot_inputs(n_layout_reps: int, seed: int):
    th.manual_seed(seed)
    lay = th.arange(36, dtype=th.long).repeat(n_layout_reps)
    n = len(lay)
    hc = th.rand(n, 8, 15, dtype=th.float32)
    hc[:, 0, 7] = (th.rand(n) < 0.15).float()
    in_hand = (th.arange(8) < (lay // 4).unsqueeze(1)).float()
    menu = th.rand(n, slot_head.N_SLOTS, 5, dtype=th.float32)
    lat0 = th.randn(n, 128, dtype=th.float32)
    w1_0 = th.randn(64, 200, dtype=th.float32) * 0.15
    b1_0 = th.randn(64, dtype=th.float32) * 0.1
    b1_0[0::3] = TANH_NAN_BAND
    b1_0[1::3] = -TANH_NAN_BAND
    w1_0[2] = 0.0
    b1_0[2] = TANH_ZERO_BAND
    w2_0 = th.randn(1, 64, dtype=th.float32) * 0.15
    b2_0 = th.randn(1, dtype=th.float32) * 0.1
    up = th.randn(n, slot_head.N_SLOTS, dtype=th.float32)
    return lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up


def _cpu_slot(lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up):
    lat = lat0.clone().requires_grad_(True)
    w1, b1 = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2, b2 = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out = slot_head._DensePreProjSlotHead.apply(hc, lay, in_hand, menu, lat, w1, b1, w2, b2)
    (out * up).sum().backward()
    return out.detach(), [lat.grad, w1.grad, b1.grad, w2.grad, b2.grad]


def _assert_slot_parity(out_c, grads_c, out_m, grads_m):
    assert th.isfinite(out_m).all(), "Metal slot head produced non-finite output"
    assert (out_c - out_m).abs().max().item() < 5e-6
    for name, gc, gm in zip(("latent", "w1", "b1", "w2", "b2"), grads_c, grads_m):
        assert th.isfinite(gm).all(), f"{name} grad non-finite"
        rel = (gc - gm).abs().max().item() / max(gc.abs().max().item(), 1e-8)
        assert rel < 2e-5, f"{name} rel diff {rel}"


@needs_mps
def test_pooled_metal_slot_head_tanh_saturation_matches_cpu():
    lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up = _slot_inputs(4, seed=11)
    out_c, grads_c = _cpu_slot(lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up)

    scratch = v3_mps._SlotScratch(len(lay))
    lat_m = lat0.to("mps").requires_grad_(True)
    w1_m, b1_m = w1_0.to("mps").requires_grad_(True), b1_0.to("mps").requires_grad_(True)
    w2_m, b2_m = w2_0.to("mps").requires_grad_(True), b2_0.to("mps").requires_grad_(True)
    out_m = v3_mps.PooledMetalSlotHead.apply(
        hc.to("mps"), lay.to("mps"), in_hand.to("mps"), menu.to("mps"), lat_m, w1_m, b1_m, w2_m, b2_m, scratch,
    )
    (out_m * up.to("mps")).sum().backward()
    th.mps.synchronize()
    _assert_slot_parity(out_c, grads_c, out_m.detach().cpu(),
                        [g.cpu() for g in (lat_m.grad, w1_m.grad, b1_m.grad, w2_m.grad, b2_m.grad)])


@needs_mps
def test_turbo_slot_head_tanh_saturation_matches_cpu():
    lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up = _slot_inputs(2, seed=13)
    out_c, grads_c = _cpu_slot(lay, hc, in_hand, menu, lat0, w1_0, b1_0, w2_0, b2_0, up)

    n = len(lay)
    scratch = v3_mps._SlotScratch(n)
    bi_hand = th.arange(n, dtype=th.int32, device="mps")
    lat_m = lat0.to("mps").requires_grad_(True)
    w1_m, b1_m = w1_0.to("mps").requires_grad_(True), b1_0.to("mps").requires_grad_(True)
    w2_m, b2_m = w2_0.to("mps").requires_grad_(True), b2_0.to("mps").requires_grad_(True)
    out_m = v3_mps._TurboSlotHead.apply(
        hc.to("mps"), in_hand.to("mps"), lay.to(th.int32).to("mps"), menu.to("mps"),
        bi_hand, lat_m, w1_m, b1_m, w2_m, b2_m, scratch, n,
    )
    (out_m * up.to("mps")).sum().backward()
    th.mps.synchronize()
    _assert_slot_parity(out_c, grads_c, out_m.detach().cpu(),
                        [g.cpu() for g in (lat_m.grad, w1_m.grad, b1_m.grad, w2_m.grad, b2_m.grad)])


# --- 2. PPO ratio overflow --------------------------------------------------------------------------------------------

@needs_mps
def test_metal_trainer_infinite_ratio_takes_clipped_zero_gradient():
    """`old_log_prob = -100` with a positive advantage: ratio = +inf, the clipped branch wins, its gradient is 0.

    The +inf approx_kl makes train_epochs raise, so the CPU policy is untouched; the Metal weights after the step must
    still be finite and match the reference. CPU PyTorch autograd itself returns NaN here (`ExpBackward`: 0 * inf), so
    the reference caps the log-ratio at 80 before `exp`: every loss value is the same and the clipped branch's
    gradient is exactly zero.
    """
    v3_metal_train = _metal_train()
    pol_cpu = _policy(83)
    pol_mtl = copy.deepcopy(pol_cpu)
    buf = _make_buf(pol_cpu, seed=9)
    buf.log_probs[0, 0] = -100.0
    buf.advantages[0, 0] = 5.0  # largest advantage -> positive after normalisation
    buf = _flatten(buf)
    total = buf.buffer_size * buf.n_envs

    np.random.seed(7)
    ref = _cpu_ppo_step(pol_cpu, buf, np.random.permutation(total), max_log_ratio=80.0)
    assert math_finite(ref.values())

    before = {k: v.clone() for k, v in pol_mtl.state_dict().items()}
    tr = v3_metal_train.V3MetalTrainer(pol_mtl)
    np.random.seed(7)
    with pytest.raises(FloatingPointError, match="approx_kl"):
        tr.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())
    assert np.isfinite(tr._param_buf).all(), "0 * inf = NaN reached the Metal weights"
    for k, v in pol_mtl.state_dict().items():
        assert th.equal(v, before[k]), f"CPU policy {k} changed after a failed update"

    # The Metal weights did take the (finite) step: read them out and compare with the capped CPU reference.
    gpu = copy.deepcopy(pol_mtl)
    named = dict(gpu.named_parameters())
    with th.no_grad():
        for sl in range(v3_metal_train.P_NUM_SLICES):
            if sl != v3_metal_train.P_PI_LIN1_W_ZERO and int(tr._cnt[sl]) > 0:
                tr._read_param_tensor(tr._param_buf, sl, named[v3_metal_train._SLICE_PARAM_NAMES[sl]])
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), gpu.parameters()))
    assert max_w < 1e-5, f"infinite-ratio max weight diff {max_w}"
    assert max((a - before[n]).abs().max().item() for n, a in gpu.state_dict().items()) > 0.0


# --- 3. Fail fast on NaN in the rollout -------------------------------------------------------------------------------

def _poison(buf, what: str) -> None:
    if what == "returns":
        buf.returns[1] = float("nan")
    elif what == "advantages":
        buf.advantages[2] = float("nan")
    elif what == "old_log_probs":
        buf.log_probs[3] = float("nan")
    else:
        raise ValueError(what)


@needs_mps
@pytest.mark.parametrize("what", ["returns", "advantages", "old_log_probs"])
@pytest.mark.parametrize("route", ["pipelined", "target_kl", "tail"])
def test_metal_trainer_nan_rollout_raises_and_keeps_weights(what, route):
    v3_metal_train = _metal_train()
    pol = _policy(97)
    before = {k: v.clone() for k, v in pol.state_dict().items()}
    buf = _flatten(_make_buf(pol, seed=21))
    _poison(buf, what)
    bs, kl = {"pipelined": (4, None), "target_kl": (4, 1e9), "tail": (3, None)}[route]

    tr = v3_metal_train.V3MetalTrainer(pol)
    np.random.seed(1)
    with pytest.raises(FloatingPointError, match="minibatch"):
        tr.train_epochs(buf, batch_size=bs, n_epochs=2, **_train_kwargs(target_kl=kl))
    assert tr._poisoned
    assert np.isfinite(tr._param_buf).all(), "non-finite gradient reached the Metal weights"
    for k, v in pol.state_dict().items():
        assert th.equal(v, before[k]), f"CPU policy {k} changed after a failed update"
    with pytest.raises((FloatingPointError, RuntimeError)):
        tr.train_epochs(buf, batch_size=bs, n_epochs=1, **_train_kwargs(target_kl=kl))


# --- 4. AMX rollout actor fails fast -----------------------------------------------------------------------------------

def _amx_obs(B: int, seed: int):
    obs_sp, _ = _spaces()
    rng = np.random.default_rng(seed)
    obs_np = {k: np.zeros((B, *sp.shape), dtype=np.float32) for k, sp in obs_sp.spaces.items()}
    obs_np["global"][:, 1] = 1.0
    obs_np["global"][:, 13] = 1.0
    obs_np["global"][:, 14] = 1.0
    obs_np["global"][:, 15] = 8.0 / 15.0
    obs_np["v3"][:, 184] = 6.0 / 16.0
    obs_np["entity_counts"][:, 0] = 6.0
    obs_np["hand_card"][:, :6, :] = rng.uniform(-0.5, 0.5, size=(B, 6, 15)).astype(np.float32)
    obs_np["hand_card"][:, :6, 0] = rng.integers(2, 15, size=(B, 6)).astype(np.float32) / 14.0
    obs_np["hand_card"][:, :6, 1] = rng.integers(0, 4, size=(B, 6)).astype(np.float32) / 3.0
    obs_np["hand_card"][:, :6, 7] = 0.0
    masks_np = np.zeros((B, 2304), dtype=bool)
    masks_np[:, :436] = True
    return obs_np, masks_np


def _amx_actor(poison: str | None) -> v3_amx.AMXRolloutActor:
    pol = _policy(17)
    with th.no_grad():
        pol.menu_weights.normal_(0, 0.5)
        if poison == "logits":
            pol.action_net.bias[:] = float("nan")
        elif poison == "values":
            pol.value_net.bias[:] = float("nan")
    pol.train(False)
    return v3_amx.AMXRolloutActor(pol, use_gcd=1)


def _bound_actor(actor: v3_amx.AMXRolloutActor, obs_np: dict, masks_np: np.ndarray):
    obs_sp, act_sp = _spaces()
    B = masks_np.shape[0]
    buf = v3_buffer.V3RolloutBuffer(2, obs_sp, act_sp, "cpu", n_envs=B)
    buf.reset()
    for k, arr in buf.observations.items():
        src = obs_np[k]
        arr[0] = src[..., : arr.shape[-1]] if k in buf._menu_prefix else src
    buf.action_masks[0] = masks_np
    assert actor.bind_buffer(buf)
    return buf


@needs_amx
@pytest.mark.parametrize("poison", ["logits", "values"])
@pytest.mark.parametrize("entry", ["np", "buf_row", "buf_range"])
def test_amx_actor_raises_on_non_finite(poison, entry):
    B = 6
    obs_np, masks_np = _amx_obs(B, seed=5)
    actor = _amx_actor(poison)
    u = th.rand(B, dtype=th.float32)
    out_v = np.zeros(B, dtype=np.float32)
    out_a = np.zeros(B, dtype=np.int64)
    out_lp = np.zeros(B, dtype=np.float32)
    with pytest.raises(ValueError, match="non-finite"):
        if entry == "np":
            actor.forward_rollout_np(obs_np, masks_np)
        else:
            buf = _bound_actor(actor, obs_np, masks_np)
            if entry == "buf_row":
                actor.forward_rollout_buf_row(B, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)
            else:
                actor.forward_rollout_buf_range(2, 3, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)
            del buf


@needs_amx
def test_amx_actor_single_legal_nan_logit_raises():
    """A lone legal action with a NaN logit: MaskableCategorical raises; AMX must not return it with log-prob 0."""
    B = 2
    obs_np, masks_np = _amx_obs(B, seed=6)
    masks_np[:] = False
    masks_np[:, 17] = True
    actor = _amx_actor("logits")
    with pytest.raises(ValueError, match="non-finite"):
        actor.forward_rollout_np(obs_np, masks_np)


@needs_amx
def test_amx_actor_finite_inputs_unchanged():
    B = 6
    obs_np, masks_np = _amx_obs(B, seed=8)
    actor = _amx_actor(None)
    th.manual_seed(4)
    a_np, v_np, lp_np = (x.copy() for x in actor.forward_rollout_np(obs_np, masks_np))
    _bound_actor(actor, obs_np, masks_np)
    th.manual_seed(4)
    u = th.rand(B, dtype=th.float32)
    out_v = np.zeros(B, dtype=np.float32)
    out_a = np.zeros(B, dtype=np.int64)
    out_lp = np.zeros(B, dtype=np.float32)
    actor.forward_rollout_buf_row(B, 0, u.data_ptr(), out_v.ctypes.data, out_a.ctypes.data, out_lp.ctypes.data)
    assert np.isfinite(v_np).all() and np.isfinite(lp_np).all()
    assert np.array_equal(a_np, out_a) and np.array_equal(v_np, out_v) and np.array_equal(lp_np, out_lp)


# --- 5. stage_rollout shop_refs bounds ---------------------------------------------------------------------------------

@needs_mps
def test_metal_stage_rollout_clamps_out_of_range_shop_refs():
    """shop_refs (200, 99, 0, 0) must read like (64, 32, 0, 0) with a zero card 32, as `extract_shop_rows_env_u8` does:
    base row clamped to 63, card target past 32 zero-filled. Before the fix the trainer read frame 3's rows instead."""
    v3_metal_train = _metal_train()
    pol0 = _policy(29)

    def shop_frame(refs):
        o, mk, _ = _obs_frame(pol0, rng=np.random.default_rng(41), shop=True)
        o["shop_refs"][:] = 0.0
        o["shop_refs"][3] = refs
        o["shop_base"][63] = np.random.default_rng(43).uniform(0.0, 1.0, size=63).astype(np.float32)
        o["shop_base"][63, v3_policy.KEY] = 8.0
        o["shop_cards"][31] = 0.0
        mk[:] = False
        mk[[3, 9]] = True
        o["shop_refs"][9] = (1.0, 0.0, 0.0, 0.0)
        return o, mk, 3

    def run(refs):
        buf = _make_buf(pol0, seed=33, frames={(0, 0): shop_frame(refs)})
        # Distinct values in every other frame's shop slabs: an out-of-bounds read of frame 0 lands in frame 3.
        sb = buf.observations["shop_base"]
        sc = buf.observations["shop_cards"]
        sb.reshape(-1, 64, 63)[1:] += 3.0
        sc.reshape(-1, 32, 15)[1:] += 2.0
        buf = _flatten(buf)
        pol = copy.deepcopy(pol0)
        tr = v3_metal_train.V3MetalTrainer(pol)
        np.random.seed(3)
        res = tr.train_epochs(buf, batch_size=8, n_epochs=1, **_train_kwargs())
        return res, pol

    res_ref, pol_ref = run((64.0, 32.0, 0.0, 0.0))
    res_oob, pol_oob = run((200.0, 99.0, 0.0, 0.0))
    assert res_ref["loss_val"] == res_oob["loss_val"]
    for (k, a), (_, b) in zip(pol_ref.state_dict().items(), pol_oob.state_dict().items()):
        assert th.equal(a, b), f"out-of-range shop_refs changed {k}"


# --- 6. Batch B1: opt-in clamped fast::tanh in slot_fwd_paired_f2 (+ parallel reductions) -----------------------------

@needs_mps
def test_metal_fast_tanh_saturation_nan_and_determinism():
    """B1 clamped fast::tanh preserves +-50/44.0 saturation, NaN->NaN fail-fast, bounded diff, and 0.0 ULP determinism."""
    v3_metal_train = _metal_train()
    pol_cpu = _policy(73)
    for lin in (pol_cpu.shop_row, pol_cpu.shop_mid, pol_cpu.shop_offer, pol_cpu.slot_head[0]):
        _saturate(lin)
    with th.no_grad():
        pol_cpu.shop_ctx.weight[2].zero_()
    buf = _flatten(_make_buf(pol_cpu, seed=7, n_steps=8))
    total = buf.buffer_size * buf.n_envs

    pol_exact = copy.deepcopy(pol_cpu)
    pol_fast1 = copy.deepcopy(pol_cpu)
    pol_fast2 = copy.deepcopy(pol_cpu)

    np.random.seed(19)
    ref = _cpu_ppo_step(pol_cpu, buf, np.random.permutation(total))
    tr_ex = v3_metal_train.V3MetalTrainer(pol_exact, fast_tanh=False)
    np.random.seed(19)
    res_ex = tr_ex.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())

    tr_f1 = v3_metal_train.V3MetalTrainer(pol_fast1, fast_tanh=True)
    np.random.seed(19)
    res_f1 = tr_f1.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())

    tr_f2 = v3_metal_train.V3MetalTrainer(pol_fast2, fast_tanh=True)
    np.random.seed(19)
    res_f2 = tr_f2.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())

    assert _all_finite(pol_fast1) == []
    assert abs(res_f1["loss_val"] - ref["loss"]) < 1e-5
    assert abs(res_f1["loss_val"] - res_ex["loss_val"]) < 1e-5
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_exact.parameters(), pol_fast1.parameters()))
    assert max_w < 1e-5, f"B1 saturated-tanh max weight diff {max_w}"
    # 0.0 ULP intra-branch determinism
    assert res_f1["loss_val"] == res_f2["loss_val"]
    for (k, a), (_, b) in zip(pol_fast1.state_dict().items(), pol_fast2.state_dict().items()):
        assert th.equal(a, b), f"B1 fast_tanh nondeterministic on {k}"

    # NaN injected into slot_head pre-activation MUST propagate NaN -> FloatingPointError without mutating CPU weights
    pol_nan = _policy(79)
    with th.no_grad():
        pol_nan.slot_head[0].bias[3] = float("nan")
    snap = {k: v.detach().clone() for k, v in pol_nan.state_dict().items()}
    tr_nan = v3_metal_train.V3MetalTrainer(pol_nan, fast_tanh=True)
    with pytest.raises(FloatingPointError):
        tr_nan.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())
    assert tr_nan._poisoned
    for k, v in snap.items():
        assert np.array_equal(v.numpy(), pol_nan.state_dict()[k].numpy(), equal_nan=True)


@needs_mps
def test_metal_fast_tanh_manifest_and_resume_enforcement(monkeypatch, tmp_path, capsys):
    """manifest['v3']['metal_fast_tanh'] is recorded and enforced strictly in both directions on --resume."""
    import json
    import test_v3_trainer as tvt

    v3_metal_train = _metal_train()
    pytest.importorskip("balatro_native")
    base_argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions",
        "--obs-version", "v3", "--actions", "2304", "--max-steps", "200",
        "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "32",
        "--batch-size", "32", "--n-epochs", "1", "--seed", "13", "--seed-in-prefix",
        "--native-threads", "1", "--torch-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "1")
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "1")
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")

    # 1. Straight vs split resume with BALATRO_METAL_FAST_TANH=1 matches bit-for-bit
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "1")
    d_str = tmp_path / "b1_str"
    d_str.mkdir()
    tvt.run_main(monkeypatch, d_str, [*base_argv, "--timesteps", "128", "--run-name", "S"])
    d_res = tmp_path / "b1_res"
    d_res.mkdir()
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "64", "--run-name", "R"])
    root_r = d_res / "runs" / "jackdaw_1.3.0" / "R"
    man_r = json.loads((root_r / "manifest.json").read_text())
    assert man_r["v3"]["metal_fast_tanh"] is True
    ckpt_r = root_r / "ckpt" / "ppo_64_steps.zip"

    # Refuses resume when BALATRO_METAL_FAST_TANH=0
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "0")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    assert "v3.metal_fast_tanh=True" in capsys.readouterr().err

    # Resumes cleanly with BALATRO_METAL_FAST_TANH=1 and matches straight run 0.0 ULP
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "1")
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    s_pol = v3_buffer.V3MaskablePPO.load(d_str / "runs" / "jackdaw_1.3.0" / "S" / "final.zip", device="cpu").policy
    r_pol = v3_buffer.V3MaskablePPO.load(root_r / "final.zip", device="cpu").policy
    for k, vs in s_pol.state_dict().items():
        assert th.equal(vs, r_pol.state_dict()[k]), f"B1 resume drifted on {k}"

    # 2. Default exact run records metal_fast_tanh=False and refuses resume when BALATRO_METAL_FAST_TANH=1
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "0")
    d_ex = tmp_path / "b1_ex"
    d_ex.mkdir()
    tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "64", "--run-name", "E"])
    root_e = d_ex / "runs" / "jackdaw_1.3.0" / "E"
    man_e = json.loads((root_e / "manifest.json").read_text())
    assert man_e["v3"]["metal_fast_tanh"] is False
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "1")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "128", "--resume", str(root_e / "ckpt" / "ppo_64_steps.zip"), "--run-name", "E"])
    assert "v3.metal_fast_tanh=False" in capsys.readouterr().err


# --- 7. Opt-in Tier B (B-NA1 v2): Metal 4 Neural Accelerators (FP16-fwd / BF16-bwd, FP32 accum) ----------------------

def test_metal_na_env_validation(monkeypatch):
    """BALATRO_METAL_NA defaults OFF when unset, accepts only '0' or '1', and rejects aliases or other values."""
    v3_metal_train = _metal_train()
    monkeypatch.delenv("BALATRO_METAL_NA", raising=False)
    assert v3_metal_train.metal_na_enabled() is False
    monkeypatch.setenv("BALATRO_METAL_NA", "0")
    assert v3_metal_train.metal_na_enabled() is False
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    assert v3_metal_train.metal_na_enabled() is True
    for bad in ("", "false", "False", "true", "True", "2", "bf16", "yes"):
        monkeypatch.setenv("BALATRO_METAL_NA", bad)
        with pytest.raises(ValueError, match="BALATRO_METAL_NA"):
            v3_metal_train.metal_na_enabled()


@needs_mps
def test_metal_na_parity_nan_kl_and_determinism():
    """B-NA1 v2 preserves finite saturation, NaN fail-fast, 0.0 ULP check_kl=0/1 & determinism, and tight CPU parity."""
    v3_metal_train = _metal_train()
    pol_cpu = _policy(83)
    buf = _flatten(_make_buf(pol_cpu, seed=11, n_steps=8))
    total = buf.buffer_size * buf.n_envs

    pol_na1 = copy.deepcopy(pol_cpu)
    pol_na2 = copy.deepcopy(pol_cpu)
    pol_kl = copy.deepcopy(pol_cpu)

    np.random.seed(23)
    ref = _cpu_ppo_step(pol_cpu, buf, np.random.permutation(total))

    tr1 = v3_metal_train.V3MetalTrainer(pol_na1, fast_tanh=False, metal_na=True)
    np.random.seed(23)
    res1 = tr1.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())

    tr2 = v3_metal_train.V3MetalTrainer(pol_na2, fast_tanh=False, metal_na=True)
    np.random.seed(23)
    res2 = tr2.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())

    tr_kl = v3_metal_train.V3MetalTrainer(pol_kl, fast_tanh=False, metal_na=True)
    np.random.seed(23)
    res_kl = tr_kl.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs(target_kl=1e6))

    assert _all_finite(pol_na1) == []
    assert abs(res1["loss_val"] - ref["loss"]) < 2e-3
    max_w = max((a.detach() - b.detach()).abs().max().item() for a, b in zip(pol_cpu.parameters(), pol_na1.parameters()))
    assert max_w < 5e-4, f"B-NA1 max weight diff {max_w}"
    # 0.0 ULP intra-branch determinism & check_kl=0 == check_kl=1 bit-identity
    assert res1["loss_val"] == res2["loss_val"] == res_kl["loss_val"]
    for k, a in pol_na1.state_dict().items():
        assert th.equal(a, pol_na2.state_dict()[k]), f"B-NA1 nondeterministic on {k}"
        assert th.equal(a, pol_kl.state_dict()[k]), f"B-NA1 check_kl mismatch on {k}"

    # NaN injected into rollout advantages MUST fail fast & poison without mutating CPU weights
    buf_nan = copy.deepcopy(buf)
    buf_nan.advantages[0] = np.nan
    snap = {k: v.detach().clone() for k, v in pol_na1.state_dict().items()}
    with pytest.raises(FloatingPointError):
        tr1.train_epochs(buf_nan, batch_size=total, n_epochs=1, **_train_kwargs())
    assert tr1._poisoned
    for k, v in snap.items():
        assert np.array_equal(v.numpy(), pol_na1.state_dict()[k].numpy(), equal_nan=True)

    # Saturated tanh (+-50 / 44.0) stays strictly finite on B-NA1
    pol_sat = _policy(89)
    for lin in (pol_sat.shop_row, pol_sat.shop_mid, pol_sat.shop_offer, pol_sat.slot_head[0]):
        _saturate(lin)
    tr_sat = v3_metal_train.V3MetalTrainer(pol_sat, fast_tanh=False, metal_na=True)
    np.random.seed(29)
    res_sat = tr_sat.train_epochs(buf, batch_size=total, n_epochs=1, **_train_kwargs())
    assert not tr_sat._poisoned
    assert np.isfinite(res_sat["loss_val"])
    assert _all_finite(pol_sat) == []


@needs_mps
def test_metal_na_manifest_and_resume_enforcement(monkeypatch, tmp_path, capsys):
    """manifest['v3']['metal_na'] is recorded and enforced strictly in both directions on --resume."""
    import json
    import test_v3_trainer as tvt

    pytest.importorskip("balatro_native")
    base_argv = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions",
        "--obs-version", "v3", "--actions", "2304", "--max-steps", "200",
        "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "2", "--n-steps", "32",
        "--batch-size", "32", "--n-epochs", "1", "--seed", "17", "--seed-in-prefix",
        "--native-threads", "1", "--torch-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "1")
    monkeypatch.setenv("BALATRO_AMX_ACTOR", "1")
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    monkeypatch.setenv("BALATRO_METAL_FAST_TANH", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_TANH", "0")

    # 1. Straight vs split resume with BALATRO_METAL_NA=1 matches bit-for-bit
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    d_str = tmp_path / "na_str"
    d_str.mkdir()
    tvt.run_main(monkeypatch, d_str, [*base_argv, "--timesteps", "128", "--run-name", "S"])
    d_res = tmp_path / "na_res"
    d_res.mkdir()
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "64", "--run-name", "R"])
    root_r = d_res / "runs" / "jackdaw_1.3.0" / "R"
    man_r = json.loads((root_r / "manifest.json").read_text())
    assert man_r["v3"]["metal_na"] is True
    ckpt_r = root_r / "ckpt" / "ppo_64_steps.zip"

    # Refuses resume when BALATRO_METAL_NA=0
    monkeypatch.setenv("BALATRO_METAL_NA", "0")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    assert "v3.metal_na=True" in capsys.readouterr().err

    # Resumes cleanly with BALATRO_METAL_NA=1 and matches straight run 0.0 ULP
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    tvt.run_main(monkeypatch, d_res, [*base_argv, "--timesteps", "128", "--resume", str(ckpt_r), "--run-name", "R"])
    s_pol = v3_buffer.V3MaskablePPO.load(d_str / "runs" / "jackdaw_1.3.0" / "S" / "final.zip", device="cpu").policy
    r_pol = v3_buffer.V3MaskablePPO.load(root_r / "final.zip", device="cpu").policy
    for k, vs in s_pol.state_dict().items():
        assert th.equal(vs, r_pol.state_dict()[k]), f"B-NA1 resume drifted on {k}"

    # 2. Default exact run records metal_na=False and refuses resume when BALATRO_METAL_NA=1
    monkeypatch.setenv("BALATRO_METAL_NA", "0")
    d_ex = tmp_path / "na_ex"
    d_ex.mkdir()
    tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "64", "--run-name", "E"])
    root_e = d_ex / "runs" / "jackdaw_1.3.0" / "E"
    man_e = json.loads((root_e / "manifest.json").read_text())
    assert man_e["v3"]["metal_na"] is False
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_ex, [*base_argv, "--timesteps", "128", "--resume", str(root_e / "ckpt" / "ppo_64_steps.zip"), "--run-name", "E"])
    assert "v3.metal_na=False" in capsys.readouterr().err

    # 3. Non-Metal run (no metal_na key in manifest) refuses resume with BALATRO_METAL_NA=1 (no silent FP32 fallback)
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "0")
    monkeypatch.setenv("BALATRO_METAL_NA", "0")
    d_nom = tmp_path / "na_nometal"
    d_nom.mkdir()
    tvt.run_main(monkeypatch, d_nom, [*base_argv, "--timesteps", "64", "--run-name", "NM"])
    root_nm = d_nom / "runs" / "jackdaw_1.3.0" / "NM"
    man_nm_path = root_nm / "manifest.json"
    man_nm = json.loads(man_nm_path.read_text())
    man_nm["v3"].pop("metal_na", None)
    man_nm_path.write_text(json.dumps(man_nm, indent=2))
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_nom, [*base_argv, "--timesteps", "128", "--resume", str(root_nm / "ckpt" / "ppo_64_steps.zip"), "--run-name", "NM"])
    assert "v3.metal_na=False" in capsys.readouterr().err

    # 4. Fresh launch with BALATRO_METAL_NA=1 refuses when native Metal trainer is disabled/unavailable
    d_fail = tmp_path / "na_fail"
    d_fail.mkdir()
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "0")
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_fail, [*base_argv, "--timesteps", "64", "--run-name", "F"])
    assert "BALATRO_METAL_NA=1 requires the native Metal trainer" in capsys.readouterr().err

    # 5. Omitting --policy with BALATRO_METAL_NA=1 refuses before writing manifest or selecting CPU training
    d_nonv3 = tmp_path / "na_nonv3"
    d_nonv3.mkdir()
    monkeypatch.setenv("BALATRO_METAL_TRAIN", "1")
    monkeypatch.setenv("BALATRO_METAL_NA", "1")
    non_v3_argv = [
        "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3",
        "--actions", "2304", "--max-steps", "200", "--shop-visit-cap", "30",
        "--n-envs", "2", "--n-steps", "32", "--batch-size", "32", "--n-epochs", "1",
        "--seed", "17", "--seed-in-prefix", "--native-threads", "1", "--torch-threads", "1",
    ]
    with pytest.raises(SystemExit):
        tvt.run_main(monkeypatch, d_nonv3, [*non_v3_argv, "--timesteps", "64", "--run-name", "NV3"])
    assert "BALATRO_METAL_NA=1 requires --policy v3" in capsys.readouterr().err
    assert not (d_nonv3 / "runs" / "jackdaw_1.3.0" / "NV3" / "manifest.json").exists()
