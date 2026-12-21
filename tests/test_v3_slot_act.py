"""Comprehensive tests for --slot-act {tanh,softsign,leaky_relu,hardtanh,silu} and --log-interval across every V3 backend."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th
import torch.nn as nn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import slot_head  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_amx  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
import v3_policy  # noqa: E402
import v3_shapes as V  # noqa: E402

th.set_num_threads(1)

needs_mps = pytest.mark.skipif(not v3_mps.mps_hybrid_available(), reason="requires Apple Silicon MPS")
needs_amx = pytest.mark.skipif(not v3_amx.amx_actor_available(), reason="requires Apple Silicon AMX")
needs_metal = pytest.mark.skipif(not v3_metal_train.metal_train_available(check_env=False), reason="requires Metal 4 trainer")
needs_eval_amx = pytest.mark.skipif(not v3_eval_amx.amx_eval_available(), reason="requires Apple Silicon eval AMX")

ALL_ACTS = slot_head.SLOT_ACTS


def _v3_space(joker_moves: bool = False) -> gym.spaces.Dict:
    box = lambda *s: gym.spaces.Box(-np.inf, np.inf, s, np.float32)  # noqa: E731
    sp = {
        "global": box(235),
        "hand_card": box(8, 15),
        "joker": box(8, 15),
        "consumable": box(4, 7),
        "shop_item": box(10, 9),
        "pack_card": box(5, 15),
        "hand_summary": box(61),
        "v3": box(V.D_V3),
        "entity_counts": gym.spaces.Box(0, np.array([8, 8, 4, 10, 5], np.float32), (5,), np.float32),
        "shop_base": box(64, 63),
        "shop_cards": box(32, 15),
        "shop_refs": box(2304, 4),
    }
    if joker_moves:
        sp["pending"] = box(16)
        sp["move_jokers"] = box(16, 15)
        sp["move_refs"] = box(32, 5)
    for k in v3_policy.MENU_KEYS:
        sp[k] = box(2304)
    return gym.spaces.Dict(sp)


def _make_policy(slot_act: str = "softsign", seed: int = 17, joker_moves: bool = False) -> v3_policy.V3Policy:
    th.manual_seed(seed)
    pol = v3_policy.V3Policy(_v3_space(joker_moves=joker_moves), gym.spaces.Discrete(2304), lambda _: 3e-4, slot_act=slot_act)
    with th.no_grad():
        pol.slot_head[2].weight.normal_(0.0, 0.2)
        pol.slot_head[2].bias.normal_(0.0, 0.1)
    return pol


def _make_hand_obs(n: int = 8, seed: int = 23, scale: float = 1.0, joker_moves: bool = False) -> tuple[dict[str, np.ndarray], np.ndarray]:
    rng = np.random.default_rng(seed)
    sp = _v3_space(joker_moves=joker_moves)
    obs = {k: np.zeros((n, *s.shape), dtype=np.float32) for k, s in sp.spaces.items()}
    if joker_moves:
        obs["pending"][:, 0] = 1.0     # top-level decision (not move substep)
    obs["global"][:, 1] = 1.0          # hand play
    obs["global"][:, 13] = 0.5         # hands > 0
    obs["global"][:, 14] = 0.5         # discards > 0
    obs["global"][:, 15] = 8.0 / 15.0  # hand_size = 8
    obs["v3"][:, V.V3_HAND] = 8.0 / 16.0
    for i in range(n):
        h = (i % 8) + 1
        obs["entity_counts"][i, 0] = float(h)
        obs["entity_counts"][i, 1] = float(i % 4)
        if i % 3 == 1:
            obs["global"][i, 14] = 0.0
        elif i % 3 == 2:
            obs["global"][i, 13] = 0.0
        obs["hand_card"][i, :h, :] = rng.uniform(0.0, 1.0, size=(h, 15)).astype(np.float32) * scale
        obs["hand_card"][i, :h, 0] = rng.integers(2, 15, size=h).astype(np.float32) / 14.0
        obs["hand_card"][i, :h, 1] = rng.integers(0, 4, size=h).astype(np.float32) / 3.0
        obs["hand_card"][i, :h, 7] = (rng.random(h) < 0.15).astype(np.float32)
    for k in v3_policy.MENU_KEYS:
        obs[k][:, :436] = rng.normal(0.0, 0.5 * scale, size=(n, 436)).astype(np.float32)
    masks = np.zeros((n, 2304), dtype=bool)
    masks[:, :64] = True
    return obs, masks


def test_slot_act_name_and_backend_guards_reject_unknown_activation():
    for act in ALL_ACTS:
        pol = _make_policy(act, seed=3)
        assert slot_head.slot_act_name(pol) == act
        assert slot_head.slot_act_id(pol) == slot_head.SLOT_ACT_IDS[act]
    with pytest.raises(ValueError, match="slot_act"):
        v3_policy.V3Policy(_v3_space(), gym.spaces.Discrete(2304), lambda _: 3e-4, slot_act="relu")

    class _DummyBuf:
        _menu_prefix = [436] * 5

    class _DummyModel:
        def __init__(self, policy):
            self.policy = policy

    buf = _DummyBuf()
    for bad_mod in (nn.ReLU(), nn.LeakyReLU(0.2), nn.Hardtanh(-2.0, 2.0)):
        pol_bad = _make_policy("tanh", seed=4)
        pol_bad.slot_head[1] = bad_mod
        with pytest.raises(ValueError, match="Unsupported slot_head activation"):
            slot_head.slot_act_name(pol_bad)
        assert not v3_mps.can_use_mps_hybrid(pol_bad, buf)
        assert not v3_amx.can_use_amx_actor(pol_bad, buf)
        assert not v3_metal_train.can_use_metal_train(pol_bad, buf, check_env=False)
        assert not v3_eval_amx.can_use_eval_amx(_DummyModel(pol_bad))


@pytest.mark.parametrize("act", ALL_ACTS)
def test_dense_preproj_matches_dense_pytorch_and_extreme_values(act: str):
    pol_fast = _make_policy(act, seed=11)
    pol_dense = copy.deepcopy(pol_fast)
    pol_dense._fast_slot_head = False
    pol_fast.train(True)
    pol_dense.train(True)

    obs_np, _ = _make_hand_obs(n=12, seed=29, scale=50.0)
    obs = {k: th.from_numpy(v) for k, v in obs_np.items()}
    lat0 = th.randn(12, 128) * 10.0

    lat_f = lat0.clone().requires_grad_(True)
    lat_d = lat0.clone().requires_grad_(True)
    out_f = pol_fast.slot_term(obs, lat_f)
    out_d = pol_dense.slot_term(obs, lat_d)
    assert th.isfinite(out_f).all()
    out_rel = (out_f - out_d).abs().max().item() / max(out_d.abs().max().item(), 1.0)
    assert out_rel < 5e-5, f"{act} out_rel={out_rel}"

    up = th.randn_like(out_f)
    (out_f * up).sum().backward()
    (out_d * up).sum().backward()
    for name, gf, gd in [
        ("lat", lat_f.grad, lat_d.grad),
        ("w1", pol_fast.slot_head[0].weight.grad, pol_dense.slot_head[0].weight.grad),
        ("b1", pol_fast.slot_head[0].bias.grad, pol_dense.slot_head[0].bias.grad),
        ("w2", pol_fast.slot_head[2].weight.grad, pol_dense.slot_head[2].weight.grad),
        ("b2", pol_fast.slot_head[2].bias.grad, pol_dense.slot_head[2].bias.grad),
    ]:
        assert th.isfinite(gf).all(), f"{act} {name} non-finite"
        rel = (gf - gd).abs().max().item() / max(gd.abs().max().item(), 1e-8)
        assert rel < 5e-5, f"{act} {name} rel diff {rel}"


@needs_mps
@pytest.mark.parametrize("act", ALL_ACTS)
def test_mps_slot_shaders_and_fast_cpu_actor_parity(act: str):
    act_id = slot_head.SLOT_ACT_IDS[act]
    th.manual_seed(41)
    lay = th.arange(36, dtype=th.long).repeat(2)
    n = len(lay)
    hc = th.rand(n, 8, 15, dtype=th.float32)
    in_hand = (th.arange(8) < (lay // 4).unsqueeze(1)).float()
    menu = th.randn(n, slot_head.N_SLOTS, 5, dtype=th.float32) * 20.0
    lat0 = th.randn(n, 128, dtype=th.float32) * 5.0
    w1_0 = th.randn(64, 200, dtype=th.float32) * 0.5
    b1_0 = th.randn(64, dtype=th.float32) * 10.0
    w2_0 = th.randn(1, 64, dtype=th.float32) * 0.2
    b2_0 = th.randn(1, dtype=th.float32) * 0.1
    up = th.randn(n, slot_head.N_SLOTS, dtype=th.float32)

    lat_c = lat0.clone().requires_grad_(True)
    w1_c, b1_c = w1_0.clone().requires_grad_(True), b1_0.clone().requires_grad_(True)
    w2_c, b2_c = w2_0.clone().requires_grad_(True), b2_0.clone().requires_grad_(True)
    out_c = slot_head._DensePreProjSlotHead.apply(hc, lay, in_hand, menu, lat_c, w1_c, b1_c, w2_c, b2_c, act_id)
    (out_c * up).sum().backward()

    scratch = v3_mps._SlotScratch(n)
    for use_turbo in (False, True):
        lat_m = lat0.to("mps").requires_grad_(True)
        w1_m, b1_m = w1_0.to("mps").requires_grad_(True), b1_0.to("mps").requires_grad_(True)
        w2_m, b2_m = w2_0.to("mps").requires_grad_(True), b2_0.to("mps").requires_grad_(True)
        if use_turbo:
            bi_hand = th.arange(n, dtype=th.int32, device="mps")
            out_m = v3_mps._TurboSlotHead.apply(
                hc.to("mps"), in_hand.to("mps"), lay.to(th.int32).to("mps"), menu.to("mps"),
                bi_hand, lat_m, w1_m, b1_m, w2_m, b2_m, scratch, n, act_id,
            )
        else:
            out_m = v3_mps.PooledMetalSlotHead.apply(
                hc.to("mps"), lay.to("mps"), in_hand.to("mps"), menu.to("mps"),
                lat_m, w1_m, b1_m, w2_m, b2_m, scratch, act_id,
            )
        (out_m * up.to("mps")).sum().backward()
        th.mps.synchronize()
        assert th.isfinite(out_m).all()
        out_rel = (out_c - out_m.cpu()).abs().max().item() / max(out_c.abs().max().item(), 1.0)
        assert out_rel < 5e-5, f"{act} turbo={use_turbo} out_rel={out_rel}"
        for name, gc, gm in [
            ("lat", lat_c.grad, lat_m.grad.cpu()),
            ("w1", w1_c.grad, w1_m.grad.cpu()),
            ("b1", b1_c.grad, b1_m.grad.cpu()),
            ("w2", w2_c.grad, w2_m.grad.cpu()),
            ("b2", b2_c.grad, b2_m.grad.cpu()),
        ]:
            rel = (gc - gm).abs().max().item() / max(gc.abs().max().item(), 1e-8)
            assert rel < 5e-5, f"{act} turbo={use_turbo} {name} rel={rel}"

    # FastCPURolloutActor vs canonical V3Policy.get_distribution
    pol = _make_policy(act, seed=43)
    pol.set_training_mode(False)
    actor = v3_mps.FastCPURolloutActor(pol)
    obs_np, masks_np = _make_hand_obs(n=8, seed=45)
    obs_t = {k: th.from_numpy(v) for k, v in obs_np.items()}
    with th.no_grad():
        ref_lsm = th.log(pol.get_distribution(obs_t, action_masks=th.from_numpy(masks_np)).distribution.probs.clamp(min=1e-30))
        ref_v = pol.predict_values(obs_t)
    th.manual_seed(99)
    a_fast, v_fast, lp_fast = actor.forward_rollout(obs_np, masks_np)
    assert (v_fast - ref_v).abs().max().item() < 1e-5
    assert (lp_fast - ref_lsm.gather(1, a_fast.unsqueeze(1)).squeeze(1)).abs().max().item() < 1e-5


@needs_amx
@pytest.mark.parametrize("act", ALL_ACTS)
@pytest.mark.parametrize("fast_tanh", [False, True])
def test_amx_actor_matches_cpu_policy(act: str, fast_tanh: bool):
    pol = _make_policy(act, seed=51)
    pol.set_training_mode(False)
    actor = v3_amx.AMXRolloutActor(pol, use_gcd=0, fast_tanh=fast_tanh)
    obs_np, masks_np = _make_hand_obs(n=8, seed=53, scale=5.0)
    obs_t = {k: th.from_numpy(v) for k, v in obs_np.items()}

    with th.no_grad():
        dist = pol.get_distribution(obs_t, action_masks=th.from_numpy(masks_np))
        ref_lsm = th.log(dist.distribution.probs.clamp(min=1e-30))
        ref_vals = pol.predict_values(obs_t)

    th.manual_seed(1234)
    a_amx, v_amx, lp_amx = actor.forward_rollout(obs_np, masks_np)
    assert th.isfinite(lp_amx).all()
    assert (v_amx - ref_vals).abs().max().item() < 2e-5
    ref_lp_taken = ref_lsm.gather(1, a_amx.unsqueeze(1)).squeeze(1)
    assert (lp_amx - ref_lp_taken).abs().max().item() < 5e-5

    # NaN in slot_head weight must propagate & be caught (never silently clamped or skipped!)
    with th.no_grad():
        pol.slot_head[0].weight[0, 67] = float("nan")
    actor.refresh_weights()
    with pytest.raises(ValueError, match="non-finite"):
        actor.forward_rollout(obs_np, masks_np)


def _hand_buf():
    """16 steps x 2 envs of hand rows, flattened the way V3RolloutBuffer.swap_and_flatten lays them out."""
    from v3_buffer import V3RolloutBuffer

    sp = _v3_space()
    buf = V3RolloutBuffer(16, sp, gym.spaces.Discrete(2304), device="cpu", n_envs=2)
    rng = np.random.default_rng(63)
    for t in range(16):
        obs_np, masks_np = _make_hand_obs(n=2, seed=100 + t, scale=3.0)
        act_step = rng.integers(0, 64, size=2)
        buf.add(
            obs_np, act_step, np.array([0.1, -0.2], dtype=np.float32),
            np.array([0.0, 0.0], dtype=np.float32),
            th.tensor([0.5, -0.3]), th.tensor([-3.0, -2.5]),
            action_masks=masks_np,
        )
    buf.compute_returns_and_advantage(th.tensor([0.1, 0.2]), np.array([False, False]))
    total = buf.buffer_size * buf.n_envs
    # Match V3RolloutBuffer.swap_and_flatten layout (env-major for scalars; step-major for observations/masks)
    buf.advantages = buf.swap_and_flatten(buf.advantages).reshape(total)
    buf.returns = buf.swap_and_flatten(buf.returns).reshape(total)
    buf.values = buf.swap_and_flatten(buf.values).reshape(total)
    buf.log_probs = buf.swap_and_flatten(buf.log_probs).reshape(total)
    buf.actions = buf.swap_and_flatten(buf.actions).reshape(total)
    return buf


def _metal_step(pol, buf, metal_na: bool, fast_silu: bool):
    tr = v3_metal_train.V3MetalTrainer(pol, fast_tanh=metal_na, metal_na=metal_na, fast_silu=fast_silu)
    np.random.seed(7)
    tr.train_epochs(
        buf, batch_size=32, n_epochs=1, clip_range=0.2, clip_range_vf=None,
        ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
    )
    tr.sync_weights_to_cpu()
    return tr


@needs_metal
@pytest.mark.parametrize("act,fast_silu", [(a, False) for a in ALL_ACTS] + [("silu", True)])
@pytest.mark.parametrize("metal_na", [False, True])
def test_metal_trainer_all_acts_match_cpu_ppo_step(act: str, fast_silu: bool, metal_na: bool):
    pol_cpu = _make_policy(act, seed=61)
    pol_mtl = copy.deepcopy(pol_cpu)
    buf = _hand_buf()
    total = buf.buffer_size * buf.n_envs

    np.random.seed(7)
    perm = np.random.permutation(total)
    sample = buf._get_samples(perm)
    obs_flat = sample.observations
    masks_flat = sample.action_masks.bool()
    act_t = sample.actions.long().flatten()
    olp_t = sample.old_log_prob.flatten()
    ret_t = sample.returns.flatten()
    adv_t = sample.advantages.flatten()
    adv_t = (adv_t - adv_t.mean()) / (adv_t.std() + 1e-8)

    pol_cpu.train(True)
    pol_cpu.optimizer.zero_grad(set_to_none=True)
    vals, lp, ent = pol_cpu.evaluate_actions(obs_flat, act_t, action_masks=masks_flat)
    ratio = th.exp(lp - olp_t)
    pg_loss = -th.min(adv_t * ratio, adv_t * th.clamp(ratio, 0.8, 1.2)).mean()
    vf_loss = th.nn.functional.mse_loss(ret_t, vals.flatten())
    ent_loss = -ent.mean()
    loss = pg_loss + 0.01 * ent_loss + 0.5 * vf_loss
    loss.backward()
    th.nn.utils.clip_grad_norm_(pol_cpu.parameters(), 0.5)
    pol_cpu.optimizer.step()

    tr = _metal_step(pol_mtl, buf, metal_na, fast_silu)
    assert tr.fast_silu is fast_silu
    tr.sync_optimizer_to_cpu()

    max_diff = max(
        (p_c.detach() - p_m.detach()).abs().max().item()
        for p_c, p_m in zip(pol_cpu.parameters(), pol_mtl.parameters())
    )
    tol = 2e-4 if metal_na else 2e-6
    assert max_diff < tol, f"{act} fast_silu={fast_silu} na={metal_na} max_param_diff={max_diff}"

    # 0-ULP intra-branch repeatability
    pol_mtl2 = copy.deepcopy(_make_policy(act, seed=61))
    _metal_step(pol_mtl2, buf, metal_na, fast_silu)
    for p1, p2 in zip(pol_mtl.parameters(), pol_mtl2.parameters()):
        assert th.equal(p1, p2)
    if fast_silu:                                       # the fast kernels really ran: not bit-equal to exact SiLU
        pol_ex = copy.deepcopy(_make_policy(act, seed=61))
        _metal_step(pol_ex, buf, metal_na, False)
        assert any(not th.equal(a, b) for a, b in zip(pol_mtl.parameters(), pol_ex.parameters()))


@needs_metal
@pytest.mark.parametrize("act", ("softsign", "leaky_relu", "hardtanh", "silu"))
def test_metal_trainer_joker_moves_with_na_and_slot_acts(act: str):
    """Verify --joker-moves + BALATRO_METAL_NA=1 + non-tanh --slot-act train cleanly with tight FP32 parity."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_v3_joker_moves as tjm

    env = tjm._make_env(joker_moves=True)
    try:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO(
            v3_policy.V3Policy, env, n_steps=32, batch_size=32, seed=77, device="cpu",
            policy_kwargs={"slot_act": act},
        )
        pol = model.policy
        with th.no_grad():
            pol.slot_head[2].weight.normal_(0.0, 0.2)
            pol.move_out.weight.normal_(0.0, 0.2)
        buf, _, _ = tjm._collect_diverse_rollout(n_steps=32, n_envs=2)
        pol_fp32 = copy.deepcopy(pol)
        pol_na = copy.deepcopy(pol)
        tr_fp32 = v3_metal_train.V3MetalTrainer(pol_fp32, fast_tanh=False, metal_na=False)
        tr_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=True, metal_na=True)
        np.random.seed(11)
        tr_fp32.train_epochs(
            buf, batch_size=32, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
        )
        tr_fp32.sync_weights_to_cpu()
        np.random.seed(11)
        tr_na.train_epochs(
            buf, batch_size=32, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.01, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=None,
        )
        tr_na.sync_weights_to_cpu()
        md = max((p1 - p2).abs().max().item() for p1, p2 in zip(pol_fp32.parameters(), pol_na.parameters()))
        assert np.isfinite(md) and md < 8e-5, f"JM {act} FP32 vs NA diff {md}"
    finally:
        env.close()


@needs_eval_amx
@pytest.mark.parametrize("act", ALL_ACTS)
@pytest.mark.parametrize("fast_amx", [False, True])
def test_eval_amx_all_acts_match_canonical_cpu_predict(act: str, fast_amx: bool):
    pytest.importorskip("balatro_native")
    from sb3_contrib import MaskablePPO
    from native_eval import make_env

    env = make_env(
        "SLOTACTEVAL1", honest_menu=True, discard_menu=True, actions=2304,
        shop_actions=True, max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30,
    )
    try:
        model = MaskablePPO(
            v3_policy.V3Policy, env, n_steps=32, batch_size=32, seed=71, device="cpu",
            policy_kwargs={"slot_act": act},
        )
        with th.no_grad():
            model.policy.slot_head[0].weight.mul_(4.0)  # push unbounded leaky_relu/silu past |h| > 1
            model.policy.slot_head[2].weight.normal_(0.0, 0.25)
            model.policy.slot_head[2].bias.normal_(0.0, 0.1)
        assert v3_eval_amx.can_use_eval_amx(model)
        actor = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_amx)

        obs, _ = env.reset()
        for _ in range(30):
            mk = env.action_masks()
            a_ref, _ = model.predict(obs, action_masks=mk, deterministic=True)
            a_amx = actor.predict_one(obs, mk)
            assert int(a_amx) == int(a_ref)
            obs, _, term, trunc, _ = env.step(int(a_ref))
            if term or trunc:
                obs, _ = env.reset()
    finally:
        env.close()


@needs_eval_amx
@pytest.mark.parametrize("act", ALL_ACTS)
@pytest.mark.parametrize("fast_amx", [False, True])
def test_eval_amx_forced_card_masked_slot_premask_logsumexp_parity(act: str, fast_amx: bool):
    """Astra blocker regression: Cerulean Bell forced card masks a slot whose huge unbounded slot_head logit
    coarsens SB3's pre-mask logsumexp; AMXEvalActor must bound masked slots too and match canonical predict."""
    pytest.importorskip("balatro_native")
    from sb3_contrib import MaskablePPO
    from native_eval import make_env

    env = make_env(
        "FORCEDCARD1", honest_menu=True, discard_menu=True, actions=2304,
        shop_actions=True, max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30,
    )
    try:
        model = MaskablePPO(
            v3_policy.V3Policy, env, n_steps=32, batch_size=32, seed=71, device="cpu",
            policy_kwargs={"slot_act": act},
        )
        with th.no_grad():
            for p in model.policy.parameters():
                p.zero_()
            model.policy.slot_head[0].weight[0, 67] = 131072.0
            model.policy.slot_head[2].weight[0, 0] = 1.0
            model.policy.action_net.bias[8] = 0.002
            model.policy.action_net.bias[500] = 0.002

        obs_b, _ = _make_hand_obs(n=8, seed=23)
        obs = {k: v[7].copy() for k, v in obs_b.items()}
        for k in v3_policy.MENU_KEYS:
            obs[k].fill(0.0)
        obs[v3_policy.MENU_KEYS[0]][2] = 1.0  # slot 2 does NOT contain card 0 -> masked by Cerulean Bell

        # Case 1: Cerulean Bell forced card 0 (legal slots exist, masked slot 2 has huge raw logit)
        mk_forced = np.zeros(2304, dtype=bool)
        mk_forced[:436] = slot_head.layout_tables()[0][34, :, 0].bool().numpy()
        actor = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_amx)
        a_ref, _ = model.predict(obs, action_masks=mk_forced, deterministic=True)
        a_amx = actor.predict_one(obs, mk_forced)
        assert int(a_amx) == int(a_ref), f"{act} fast_amx={fast_amx} forced-card: got {a_amx}, ref {a_ref}"

        # Case 2: Only non-slot actions legal (n_leg_slots == 0) while masked slot 2 has huge raw logit
        mk_nonslot = np.zeros(2304, dtype=bool)
        mk_nonslot[499] = True
        mk_nonslot[500] = True
        a_ref2, _ = model.predict(obs, action_masks=mk_nonslot, deterministic=True)
        a_amx2 = actor.predict_one(obs, mk_nonslot)
        assert int(a_amx2) == int(a_ref2), f"{act} fast_amx={fast_amx} non-slot: got {a_amx2}, ref {a_ref2}"
    finally:
        env.close()


def test_cli_slot_act_and_log_interval_checks_and_resume(monkeypatch, tmp_path, capsys):
    pytest.importorskip("balatro_native")
    p = tpb.build_parser()

    base = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3",
        "--actions", "2304", "--max-steps", "1000", "--reward", "v3", "--shop-visit-cap", "30",
        "--n-envs", "2", "--n-steps", "32", "--batch-size", "64", "--n-epochs", "2",
        "--seed-in-prefix", "--seed", "7", "--torch-threads", "1", "--native-threads", "1",
        "--ckpt-updates", "1", "--timesteps", "64",
    ]
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args([*base, "--log-interval", "0"]))
    with pytest.raises(SystemExit):
        tpb.check_args(p, p.parse_args(["--native", "--honest-menu", "--slot-act", "softsign"]))
    with pytest.raises(SystemExit):
        v31_args = [x if x != "v3" else "v31" for x in base]
        v31_args[v31_args.index("--obs-version") + 1] = "v3"
        v31_args[v31_args.index("--reward") + 1] = "v3"
        tpb.check_args(p, p.parse_args([*v31_args, "--hand-cap", "32", "--slot-act", "softsign"]))

    for act in ALL_ACTS:
        args_ok = p.parse_args([*base, "--slot-act", act, "--log-interval", "10", "--run-name", f"ss_{act}"])
        tpb.check_args(p, args_ok)
        args_ok.honest_menu = True
        assert v3_eval.manifest_arm(vars(args_ok), "test") == "V3"

    # End-to-end fresh train + resume with changed --log-interval + refused activation mismatch
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "0")
    monkeypatch.setattr(sys, "argv", ["train_ppo_baseline.py", *base, "--slot-act", "silu", "--log-interval", "5", "--run-name", "ss1"])
    tpb.main()
    (out,) = list((tmp_path / "runs").glob("*/ss1"))
    man = json.loads((out / "manifest.json").read_text())
    assert man["args"]["slot_act"] == "silu"
    assert man["args"]["log_interval"] == 5
    assert man["effective"]["v3"]["slot_act"] == "silu"

    ckpt = str(out / "ckpt/ppo_64_steps.zip")
    monkeypatch.setattr(
        sys, "argv",
        ["train_ppo_baseline.py", *base[:-2], "--timesteps", "128", "--slot-act", "silu", "--log-interval", "10", "--run-name", "ss1", "--resume", ckpt],
    )
    tpb.main()

    with pytest.raises(SystemExit):
        monkeypatch.setattr(
            sys, "argv",
            ["train_ppo_baseline.py", *base[:-2], "--timesteps", "192", "--run-name", "ss1", "--resume", ckpt],
        )
        tpb.main()
    assert "slot_act" in capsys.readouterr().err

    with pytest.raises(SystemExit, match="slot_act"):
        monkeypatch.setattr(
            sys, "argv",
            ["train_ppo_baseline.py", *base[:-2], "--timesteps", "192", "--run-name", "ss_bad_init", "--init-from", str(out / "final.zip")],
        )
        tpb.main()


# --- Opt-in fast SiLU (BALATRO_METAL_FAST_SILU / BALATRO_AMX_FAST_SILU, Neon perf review, 21 Dec 2026) ---------------
@pytest.mark.parametrize("var,fn", [("BALATRO_METAL_FAST_SILU", lambda: v3_metal_train.metal_fast_silu_enabled()),
                                    ("BALATRO_AMX_FAST_SILU", lambda: v3_amx.amx_fast_silu_enabled())])
def test_fast_silu_env_accepts_only_0_or_1(monkeypatch, var, fn):
    monkeypatch.delenv(var, raising=False)
    assert fn() is False
    monkeypatch.setenv(var, "0")
    assert fn() is False
    monkeypatch.setenv(var, "1")
    assert fn() is True
    for bad in ("", "true", "True", "false", "2", "yes"):
        monkeypatch.setenv(var, bad)
        with pytest.raises(ValueError, match=var):
            fn()


@needs_amx
def test_amx_fast_silu_kernel_error_and_special_values():
    lib = v3_amx._load_amx_lib()
    xs = np.concatenate([np.linspace(-100, 100, 2_000_001, dtype=np.float32),
                         np.geomspace(1e-38, 100, 200_000, dtype=np.float32),
                         -np.geomspace(1e-38, 100, 200_000, dtype=np.float32)])
    out = np.empty_like(xs)
    lib.amx_fast_silu_test(xs.ctypes.data, out.ctypes.data, int(xs.size))
    x64 = xs.astype(np.float64)
    ref = x64 / (1.0 + np.exp(-x64))
    err = np.abs(out - ref)
    assert err.max() <= 1.5e-6, err.max()                         # measured 1.27e-6 (1 ulp near x = 13.8)
    big = np.abs(ref) > 1e-3
    assert (err[big] / np.abs(ref[big])).max() <= 1e-6            # measured 6.6e-7
    sp = np.array([0.0, -0.0, 20.0, -20.0, 44.0, -44.0, 50.0, -50.0, -80.0, -88.0, -100.0,
                   np.inf, -np.inf, np.nan], dtype=np.float32)
    so = np.empty_like(sp)
    lib.amx_fast_silu_test(sp.ctypes.data, so.ctypes.data, int(sp.size))
    assert so[0].view(np.uint32) == np.float32(0.0).view(np.uint32)
    assert so[1].view(np.uint32) == np.float32(-0.0).view(np.uint32)
    for i in (2, 4, 6):
        assert so[i] == sp[i]                                      # silu(x) == x in float32 for x >= 20
    for i in (3, 5, 7, 8):
        r = float(sp[i]) / (1.0 + np.exp(-float(sp[i])))
        assert abs(float(so[i]) - r) <= 2e-6 * abs(r), (sp[i], so[i], r)   # measured 1.23e-6 at x = -50
    assert abs(float(so[9])) < 2e-36 and so[10] == 0.0              # true values 5.3e-37 and 3.7e-42
    assert so[11] == np.inf and so[12] == 0.0 and np.isnan(so[13])


@needs_amx
def test_amx_fast_silu_actor_matches_cpu_and_is_gated_to_silu(monkeypatch):
    monkeypatch.delenv("BALATRO_AMX_FAST_SILU", raising=False)
    pol = _make_policy("silu", seed=51)
    pol.set_training_mode(False)
    obs_np, masks_np = _make_hand_obs(n=8, seed=53, scale=5.0)
    obs_t = {k: th.from_numpy(v) for k, v in obs_np.items()}
    with th.no_grad():
        ref_lsm = th.log(pol.get_distribution(obs_t, action_masks=th.from_numpy(masks_np)).distribution.probs.clamp(min=1e-30))
    lps = {}
    for fast in (False, True):
        actor = v3_amx.AMXRolloutActor(pol, use_gcd=0, fast_silu=fast)
        assert actor.fast_silu is fast
        th.manual_seed(1234)
        a, _, lp = actor.forward_rollout(obs_np, masks_np)
        assert (lp - ref_lsm.gather(1, a.unsqueeze(1)).squeeze(1)).abs().max().item() < 5e-5
        lps[fast] = (a, actor.out_logits[:8].copy())
    # The sampled log-probs can round to the same float32 values; the slot logits show the fast kernel ran.
    legal = masks_np.astype(bool)
    d = np.abs(lps[False][1][legal] - lps[True][1][legal])
    assert th.equal(lps[False][0], lps[True][0]) and 0.0 < d.max() < 1e-4, d.max()
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "1")
    assert v3_amx.AMXRolloutActor(pol, use_gcd=0).fast_silu is True
    assert v3_amx.AMXRolloutActor(_make_policy("tanh", seed=51), use_gcd=0).fast_silu is False


@needs_metal
@pytest.mark.parametrize("metal_na", [False, True])
def test_metal_fast_silu_saturated_preactivations_and_nan(metal_na):
    """Slot-head weights x30 push pre-activations far past the [-80, 20] clamp; fast and exact SiLU Metal steps stay
    finite and close. A NaN weight still stops the step (FloatingPointError) instead of being clamped away."""
    buf = _hand_buf()
    base = _make_policy("silu", seed=61)
    with th.no_grad():
        base.slot_head[0].weight.mul_(30.0)
    pols = {f: copy.deepcopy(base) for f in (False, True)}
    for f, pol in pols.items():
        _metal_step(pol, buf, metal_na, f)
        assert all(th.isfinite(q).all() for q in pol.parameters())
    d = max((a - b).abs().max().item() for a, b in zip(pols[False].parameters(), pols[True].parameters()))
    assert 0.0 < d < (2e-4 if metal_na else 2e-5), d
    bad = copy.deepcopy(base)
    with th.no_grad():
        bad.slot_head[0].weight[0, 0] = float("nan")
    with pytest.raises(FloatingPointError, match="non-finite"):
        _metal_step(bad, buf, metal_na, True)


def test_cli_fast_silu_needs_silu_and_resume_enforces_manifest(monkeypatch, tmp_path, capsys):
    pytest.importorskip("balatro_native")
    if not (v3_metal_train.metal_train_available(check_env=False) and v3_amx.amx_actor_available()):
        pytest.skip("requires the Metal trainer and the AMX actor")
    base = [
        "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3",
        "--actions", "2304", "--max-steps", "1000", "--reward", "v3", "--shop-visit-cap", "30",
        "--n-envs", "2", "--n-steps", "32", "--batch-size", "64", "--n-epochs", "1",
        "--seed-in-prefix", "--seed", "7", "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1",
    ]
    monkeypatch.chdir(tmp_path)
    for k, v in (("BALATRO_MPS_HYBRID", "1"), ("BALATRO_AMX_ACTOR", "1"), ("BALATRO_METAL_TRAIN", "1")):
        monkeypatch.setenv(k, v)

    def run(*extra):
        monkeypatch.setattr(sys, "argv", ["train_ppo_baseline.py", *base, *extra])
        tpb.main()

    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "1")
    with pytest.raises(SystemExit):
        run("--timesteps", "64", "--slot-act", "tanh", "--run-name", "fs_tanh")
    assert "requires --slot-act silu" in capsys.readouterr().err

    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "1")
    run("--timesteps", "64", "--slot-act", "silu", "--run-name", "fs1")
    (out,) = list((tmp_path / "runs").glob("*/fs1"))
    man = json.loads((out / "manifest.json").read_text())
    assert man["v3"]["metal_fast_silu"] is True and man["v3"]["amx_fast_silu"] is True
    ckpt = str(out / "ckpt/ppo_64_steps.zip")
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    with pytest.raises(SystemExit):
        run("--timesteps", "128", "--slot-act", "silu", "--run-name", "fs1", "--resume", ckpt)
    assert "v3.metal_fast_silu=True" in capsys.readouterr().err
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "1")
    run("--timesteps", "128", "--slot-act", "silu", "--run-name", "fs1", "--resume", ckpt)

    # A manifest from before the flags existed (no keys) trained with exact SiLU: resuming it with a flag on is refused.
    old = json.loads((out / "manifest.json").read_text())
    for k in ("metal_fast_silu", "amx_fast_silu"):
        old["v3"].pop(k)
    (out / "manifest.json").write_text(json.dumps(old))
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    with pytest.raises(SystemExit):
        run("--timesteps", "192", "--slot-act", "silu", "--run-name", "fs1", "--resume", str(out / "ckpt/ppo_128_steps.zip"))
    assert "v3.amx_fast_silu=False" in capsys.readouterr().err
