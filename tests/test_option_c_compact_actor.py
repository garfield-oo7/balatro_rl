"""Strict parity and invariant tests for Option C1 (`--compact-actor`) and C3 (`--late-starts` on v3)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import slot_head
import v3_amx
import v3_buffer
import v3_eval_amx
import v3_metal_train
import v3_policy


def _make_3way_env(n_envs: int = 2, prefix: str = "TESTC1"):
    from native_vec_env import NativeVecEnv
    return NativeVecEnv(
        [f"{prefix}{i}" for i in range(n_envs)],
        threads=1,
        honest_menu=True,
        discard_menu=True,
        actions=2304,
        max_steps=800,
        discard_draws=6,
        shop_actions=True,
        shop_swaps=False,
        obs_version="v3",
        reward_mode="v3",
        shop_visit_cap=30,
        hand_cap=8,
        joker_moves=True,
        tarot_steps=True,
        hand_moves=True,
    )


def _make_model(env, *, compact_actor: bool = True, seed: int = 123):
    pol_kw = dict(
        slot_act="silu",
        slot_center=True,
        jmove_anchor=True,
        jmove_init_bias=-3.0,
        hmove_anchor=True,
        hmove_init_bias=-4.0,
        move_phase_bias=True,
        compact_actor=compact_actor,
    )
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy,
        env,
        n_steps=64,
        batch_size=32,
        n_epochs=2,
        gamma=0.99,
        gae_lambda=0.95,
        ent_coef=0.01,
        learning_rate=3e-4,
        policy_kwargs=pol_kw,
        rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        seed=seed,
        device="cpu",
        mps_hybrid=False,
        amx_actor=False,
    )
    model.policy._move_prior_coef = 0.04
    model.policy._jm_prior = 0.010
    model.policy._hm_prior = 0.005
    return model


def _collect_diverse_rollout(env, model, n_steps: int = 64):
    """Collect a real rollout spanning BlindSelect, SelectingHand, Shop, Pack, and Move sub-steps."""
    buf = v3_buffer.V3RolloutBuffer(
        n_steps,
        env.observation_space,
        env.action_space,
        device="cpu",
        gae_lambda=0.95,
        gamma=0.99,
        n_envs=env.num_envs,
    )
    obs = env.reset()
    dones = np.zeros(env.num_envs, dtype=bool)
    rng = np.random.default_rng(7)
    for _ in range(n_steps):
        masks = np.asarray(env.action_masks(), dtype=bool)
        obs_t = {k: th.as_tensor(v) for k, v in obs.items()}
        with th.no_grad():
            acts_t, vals_t, lps_t = model.policy(obs_t, action_masks=masks)
        acts = acts_t.numpy()
        # Occasionally nudge into shop/move actions to exercise every head
        for i in range(env.num_envs):
            leg = np.flatnonzero(masks[i])
            if len(leg) > 1 and rng.random() < 0.25:
                acts[i] = int(rng.choice(leg))
                with th.no_grad():
                    _, lps_i, _ = model.policy.evaluate_actions(
                        {k: th.as_tensor(v[i : i + 1]) for k, v in obs.items()},
                        th.tensor([acts[i]], dtype=th.long),
                        action_masks=masks[i : i + 1],
                    )
                    lps_t[i] = lps_i[0]
        next_obs, rewards, next_dones, _infos = env.step(acts)
        buf.add(obs, acts, rewards, dones, vals_t, lps_t, action_masks=masks)
        obs, dones = next_obs, next_dones
    with th.no_grad():
        last_v = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
    buf.compute_returns_and_advantage(last_v, dones)
    return buf


def test_compact_actor_param_reduction_and_saveload(tmp_path):
    env = _make_3way_env(n_envs=2)
    try:
        m_full = _make_model(env, compact_actor=False, seed=11)
        m_comp = _make_model(env, compact_actor=True, seed=11)
        p_full = sum(p.numel() for p in m_full.policy.mlp_extractor.policy_net.parameters())
        p_comp = sum(p.numel() for p in m_comp.policy.mlp_extractor.policy_net.parameters())
        assert m_full.policy.pi_features_extractor.features_dim == 12479
        assert m_comp.policy.pi_features_extractor.features_dim == 959 + 64
        assert m_comp.policy.vf_features_extractor.features_dim == 959 + 128 + 64
        assert p_comp < 0.2 * p_full  # >80% reduction in actor trunk params

        # Save/load round-trip preserves compact_actor and exact logits
        zpath = tmp_path / "compact.zip"
        m_comp.save(zpath)
        m_load = v3_buffer.V3MaskablePPO.load(zpath, device="cpu")
        assert getattr(m_load.policy, "compact_actor", False) is True
        obs = env.reset()
        masks = np.asarray(env.action_masks(), dtype=bool)
        obs_t = {k: th.as_tensor(v) for k, v in obs.items()}
        with th.no_grad():
            d1 = m_comp.policy.get_distribution(obs_t, action_masks=masks).distribution.logits
            d2 = m_load.policy.get_distribution(obs_t, action_masks=masks).distribution.logits
        assert th.equal(d1, d2)
    finally:
        env.close()


@pytest.mark.parametrize("target_kl", [None, 100.0])
def test_compact_actor_metal_fp32_parity(target_kl):
    if not v3_metal_train.metal_train_available():
        pytest.skip("Metal trainer unavailable")
    env = _make_3way_env(n_envs=4, prefix="METALC1")
    try:
        model_ref = _make_model(env, compact_actor=True, seed=42)
        buf = _collect_diverse_rollout(env, model_ref, n_steps=64)

        pol_metal = copy.deepcopy(model_ref.policy)
        pol_na = copy.deepcopy(model_ref.policy)
        assert v3_metal_train.can_use_metal_train(pol_metal, buf)
        trainer = v3_metal_train.V3MetalTrainer(pol_metal, fast_tanh=False, metal_na=False, fast_silu=False)

        # Deterministic minibatch permutation shared by CPU PyTorch reference and Metal FP32
        total = buf.buffer_size * buf.n_envs
        np.random.seed(12345)
        perm = np.random.permutation(total)
        mb_size = 64
        clip_range = 0.2
        ent_coef = 0.01
        vf_coef = 0.5
        max_grad_norm = 0.5

        # 1. CPU PyTorch reference step using canonical SB3 `buf.get(mb_size)` (which prepares swapped buffer views)
        pol_r = model_ref.policy
        pol_r.set_training_mode(True)
        np.random.seed(12345)
        for rd in buf.get(mb_size):
            obs_b = rd.observations
            mk_b = rd.action_masks.bool()
            act_b = rd.actions.long().flatten()
            olp_b = rd.old_log_prob
            adv_b = rd.advantages
            ret_b = rd.returns
            adv_b = (adv_b - adv_b.mean()) / (adv_b.std() + 1e-8)

            vals, lp, ent = pol_r.evaluate_actions(obs_b, act_b, action_masks=mk_b)
            vals = vals.flatten()
            ratio = th.exp(lp - olp_b)
            pg1 = adv_b * ratio
            pg2 = adv_b * th.clamp(ratio, 1.0 - clip_range, 1.0 + clip_range)
            pg_loss = -th.min(pg1, pg2).mean()
            vf_loss = th.nn.functional.mse_loss(ret_b, vals)
            ent_loss = -th.mean(ent)
            prior_loss = pol_r._last_move_prior_kl.mean()
            loss = pg_loss + ent_coef * ent_loss + vf_coef * vf_loss + 0.04 * prior_loss
            pol_r.optimizer.zero_grad()
            loss.backward()
            th.nn.utils.clip_grad_norm_(pol_r.parameters(), max_grad_norm)
            pol_r.optimizer.step()

        # 2. Native Metal FP32 step on identical permutation
        np.random.seed(12345)
        trainer.train_epochs(
            buf,
            batch_size=mb_size,
            n_epochs=1,
            clip_range=clip_range,
            clip_range_vf=None,
            ent_coef=ent_coef,
            vf_coef=vf_coef,
            max_grad_norm=max_grad_norm,
            target_kl=target_kl,
            normalize_advantage=True,
            move_prior_coef=0.04,
            jm_prior=0.010,
            hm_prior=0.005,
        )
        trainer.sync_weights_to_cpu()

        max_diff = 0.0
        worst_name = ""
        for (n1, p1), (n2, p2) in zip(model_ref.policy.named_parameters(), pol_metal.named_parameters()):
            assert n1 == n2
            d = float((p1.detach() - p2.detach()).abs().max().item())
            if d > max_diff:
                max_diff = d
                worst_name = n1
        assert max_diff < 5e-6, f"Metal FP32 parity failed on {worst_name}: max_diff={max_diff:.3e}"

        # 3. Smoke Metal 4 NA path (finite grads & params)
        trainer_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=False, metal_na=True, fast_silu=False)
        np.random.seed(12345)
        trainer_na.train_epochs(
            buf,
            batch_size=mb_size,
            n_epochs=1,
            clip_range=clip_range,
            clip_range_vf=None,
            ent_coef=ent_coef,
            vf_coef=vf_coef,
            max_grad_norm=max_grad_norm,
            target_kl=target_kl,
            normalize_advantage=True,
            move_prior_coef=0.04,
            jm_prior=0.010,
            hm_prior=0.005,
        )
        trainer_na.sync_weights_to_cpu()
        for n, p in pol_na.named_parameters():
            assert th.isfinite(p).all(), f"Non-finite NA param {n}"
    finally:
        env.close()


def test_compact_actor_amx_rollout_and_eval_parity():
    if not v3_amx.amx_actor_available() or not v3_eval_amx.amx_eval_available():
        pytest.skip("AMX rollout/eval unavailable")
    env = _make_3way_env(n_envs=4, prefix="AMXC1")
    try:
        model = _make_model(env, compact_actor=True, seed=99)
        pol = model.policy
        pol.set_training_mode(False)
        assert v3_amx.can_use_amx_actor(pol, model.rollout_buffer)
        assert v3_eval_amx.can_use_eval_amx(model)

        # Break zero-init ties on output heads so we verify non-degenerate fast-path execution with 0 fallbacks
        with th.no_grad():
            pol.action_net.weight.mul_(5.0)
            pol.slot_head[2].weight.mul_(5.0)
            pol.shop_out.weight.mul_(5.0)
            th.nn.init.normal_(pol.move_out.weight, std=0.2)
            th.nn.init.normal_(pol.hmove_out.weight, std=0.2)
        amx_roll = v3_amx.AMXRolloutActor(pol, fast_tanh=False, fast_silu=False)
        ev_exact = v3_eval_amx.AMXEvalActor(model, fast_amx=False)
        ev_fast = v3_eval_amx.AMXEvalActor(model, fast_amx=True)

        obs = env.reset()
        for step in range(40):
            masks = np.asarray(env.action_masks(), dtype=bool)
            obs_t = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                v_ref = pol.predict_values(obs_t).squeeze(-1).numpy()
            v_amx = amx_roll.predict_values(obs).squeeze(-1).numpy()
            assert np.max(np.abs(v_ref - v_amx)) < 1e-4

            # Rollout forward parity (deterministic RNG state match)
            rng_state = th.get_rng_state()
            acts_amx, vals_amx, lps_amx = amx_roll.forward_rollout_np(obs, masks)
            assert np.max(np.abs(v_ref - vals_amx)) < 1e-4
            with th.no_grad():
                _, lps_ref, _ = pol.evaluate_actions(obs_t, th.as_tensor(acts_amx, dtype=th.long), action_masks=masks)
            assert np.max(np.abs(lps_ref.numpy() - lps_amx)) < 1e-4

            # Eval actor parity (both fast_amx=False and fast_amx=True)
            for i in range(env.num_envs):
                ob_i = {k: v[i] for k, v in obs.items()}
                mk_i = masks[i]
                ref_a = int(model.predict(ob_i, action_masks=mk_i, deterministic=True)[0])
                ex_a = ev_exact.predict_one(ob_i, mk_i)
                fa_a = ev_fast.predict_one(ob_i, mk_i)
                assert ex_a == ref_a, f"exact eval mismatch at step {step} env {i}: {ex_a} vs {ref_a}"
                assert fa_a == ref_a, f"fast_amx eval mismatch at step {step} env {i}: {fa_a} vs {ref_a}"

            obs, _, _, _ = env.step(acts_amx)

        assert ev_exact.fallback_count == 0
        assert ev_fast.fallback_count == 0
    finally:
        env.close()
