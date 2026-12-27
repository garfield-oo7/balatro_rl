"""Strict math, gradient, Metal FP32, Metal 4 NA, AMX rollout/eval, schedule, and CLI tests for
`v3_synergy_compact` (one-sided floor Reverse-KL move prior + annealed prior + compact actor).

Covers:
1. Float64 4th-order Richardson finite-difference gradient check (>= 256 cases, max_abs_err < 1e-11) for
   `mode="floor"` across single/dual/no anchors, first vs repeat entry, all 4 phases, move/tarot sub-steps,
   extreme starvation (p ~ 1e-12), extreme confidence (p ~ 0.9999 -> exact 0 gradient & 0 loss),
   zero cross-family coupling (confident JM + starved HM puts zero pull on JM), and C^1 boundary smoothness
   across `delta_m = logit(pi_0)`.
2. Real Metal FP32 vs PyTorch CPU parity (`max_param_diff < 5e-6`, `target_kl=None` & `100.0`) with
   `compact_actor=True` + `mode="floor"` (anchored & unanchored, starved & confident & repeat rows),
   plus `mode="two_sided"` default parity and Metal 4 NA finite smoke.
3. `AMXRolloutActor` & `AMXEvalActor(fast_amx=False/True)` parity (`0` mismatches, `0` fallbacks).
4. Annealed prior schedules (`linear` / `cosine`, `--move-prior-final`, `--move-prior-schedule-steps`),
   CLI/manifest/fork validation, flag-off bit-identical check, and `diag/jm_p50_frac` / `diag/jm_p90_frac`.
"""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
NATIVE_PY = ROOT / "native/python"
if str(NATIVE_PY) not in sys.path:
    sys.path.insert(0, str(NATIVE_PY))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import train_ppo_baseline as tpb  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_policy  # noqa: E402
import v3_train  # noqa: E402
from native_env import NativeEnv  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402

V3_SYNERGY = dict(
    obs_version="v3",
    actions=2304,
    honest_menu=True,
    discard_menu=True,
    shop_actions=True,
    max_steps=500,
    reward_mode="v3",
    shop_visit_cap=30,
    joker_moves=True,
    tarot_steps=True,
    hand_moves=True,
)


def _has_3way_native() -> bool:
    try:
        e = NativeEnv(**V3_SYNERGY)
        return bool(e.joker_moves and e.tarot_steps and e.hand_moves)
    except Exception:
        return False


def test_floor_prior_float64_finite_diff_256_cases_and_boundary():
    """Float64 4th-order Richardson finite-diff across 256+ diverse cases for `mode='floor'`
    (max_abs_err < 1e-11), plus explicit C^1 smoothness & zero-upper-drag verification at and above `pi_0`."""
    rng = np.random.default_rng(20261228)
    n_cases = 288
    n_act = 16
    eps = 1e-4
    max_abs_err = 0.0
    zero_upper_checked = 0
    starved_checked = 0
    repeat_checked = 0
    decoupled_checked = 0

    for ci in range(n_cases):
        jmove_anc = bool(ci & 1)
        hmove_anc = bool(ci & 2)
        jm_leg = bool((ci >> 2) & 1) or (ci % 7 == 0) or (ci % 9 == 1)
        hm_leg = bool((ci >> 3) & 1) or (ci % 5 == 0) or (ci % 9 == 1)
        jm_rep = bool((ci >> 4) & 1)
        hm_rep = bool((ci >> 5) & 1)
        sub_kind = (ci >> 6) & 3
        is_mv_sub = (sub_kind == 2 and ci % 8 == 0)
        is_tarot_sub = (sub_kind == 3 and ci % 8 == 1)
        phase_col = [0, 1, 3, 4][ci % 4]

        kappa = [0.01, 0.04, 0.1, 0.25][ci % 4]
        jm_p = [0.002, 0.01, 0.025, 0.05][(ci // 4) % 4]
        hm_p = [0.001, 0.005, 0.015, 0.03][(ci // 16) % 4]
        thresh_j = math.log(jm_p / (1.0 - jm_p))
        thresh_h = math.log(hm_p / (1.0 - hm_p))

        z_np = rng.normal(0.0, 2.0, size=(1, n_act))
        legal_np = np.zeros((1, n_act), dtype=bool)
        n_real = int(rng.integers(1, 9))
        legal_np[0, :n_real] = True
        jm_a, hm_a = 12, 13
        if jm_leg:
            legal_np[0, jm_a] = True
        if hm_leg:
            legal_np[0, hm_a] = True

        # Construct targeted regimes across cases:
        # - ci % 9 == 0: extreme starvation (p ~ 1e-12)
        # - ci % 9 == 1: confident JM (p ~ 0.99) + starved HM (p ~ 1e-6) -> zero drag on JM!
        # - ci % 9 == 2: both just below floor (thresh - 0.005)
        # - ci % 9 == 3: both just above floor (thresh + 0.005)
        lse_r0 = float(np.log(np.sum(np.exp(z_np[0, :n_real]))))
        if ci % 9 == 0:
            z_np[0, :n_real] += 40.0
            lse_r0 += 40.0
            z_np[0, jm_a] = -28.0 if jmove_anc else (lse_r0 - 28.0)
            z_np[0, hm_a] = -25.0 if hmove_anc else (lse_r0 - 25.0)
        elif ci % 9 == 1:
            z_np[0, jm_a] = 5.0 if jmove_anc else (lse_r0 + 5.0)
            z_np[0, hm_a] = -14.0 if hmove_anc else (lse_r0 - 14.0)
        elif ci % 9 == 2:
            z_np[0, jm_a] = (thresh_j - 0.01) if jmove_anc else (lse_r0 + thresh_j - 0.01)
            z_np[0, hm_a] = (thresh_h - 0.01) if hmove_anc else (lse_r0 + thresh_h - 0.01)
        elif ci % 9 == 3:
            z_np[0, jm_a] = (thresh_j + 0.01) if jmove_anc else (lse_r0 + thresh_j + 0.01)
            z_np[0, hm_a] = (thresh_h + 0.01) if hmove_anc else (lse_r0 + thresh_h + 0.01)
        else:
            # Keep random cases clear of the +-2*eps second-derivative kink at thresh_m
            dj = z_np[0, jm_a] if jmove_anc else (z_np[0, jm_a] - lse_r0)
            if abs(dj - thresh_j) < 0.01:
                z_np[0, jm_a] += 0.05
            dh = z_np[0, hm_a] if hmove_anc else (z_np[0, hm_a] - lse_r0)
            if abs(dh - thresh_h) < 0.01:
                z_np[0, hm_a] -= 0.05

        g = th.zeros((1, 8), dtype=th.float64)
        g[0, phase_col] = 1.0
        pending = th.zeros((1, 16), dtype=th.float64)
        pending[0, 0] = 0.0 if is_mv_sub else 1.0
        pending[0, 3] = 0.25 if jm_rep else 0.0
        hpending = th.zeros((1, 16), dtype=th.float64)
        hpending[0, 0] = 1.0
        hpending[0, 3] = 0.25 if hm_rep else 0.0
        tpending = th.zeros((1, 8), dtype=th.float64)
        tpending[0, 0] = 1.0 if is_tarot_sub else 0.0

        move_refs = th.zeros((1, 4, 5), dtype=th.float64)
        if jm_leg:
            move_refs[0, 0, 0] = 1.0
            move_refs[0, 0, 1] = float(jm_a)
        hmove_refs = th.zeros((1, 4, 5), dtype=th.float64)
        if hm_leg:
            hmove_refs[0, 0, 0] = 1.0
            hmove_refs[0, 0, 1] = float(hm_a)

        obs = {
            "global": g,
            "pending": pending,
            "hand_pending": hpending,
            "tarot_pending": tpending,
            "move_refs": move_refs,
            "hmove_refs": hmove_refs,
        }
        legal = th.as_tensor(legal_np, dtype=th.bool)
        real = legal.clone()
        if jm_leg:
            real[0, jm_a] = False
        if hm_leg:
            real[0, hm_a] = False
        if is_mv_sub:
            real[:] = False

        def _eval_loss(z_in: th.Tensor) -> th.Tensor:
            z_eff = v3_policy._apply_move_anchors(
                z_in, obs, legal, jmove_anchor=jmove_anc, hmove_anchor=hmove_anc
            )
            kl = v3_policy._move_prior_kl(z_eff, obs, legal, real, jm_p, hm_p, repeat_zero=True, mode="floor")
            return kappa * kl.sum()

        z_t = th.tensor(z_np, dtype=th.float64, requires_grad=True)
        loss = _eval_loss(z_t)
        assert th.isfinite(loss).all()
        assert float(loss.item()) >= -1e-15
        if loss.requires_grad:
            loss.backward()
            grad_ana = z_t.grad.detach().numpy()[0]
        else:
            grad_ana = np.zeros(n_act, dtype=np.float64)

        grad_num = np.zeros(n_act, dtype=np.float64)
        for j in range(n_act):
            z1p, z1m = z_np.copy(), z_np.copy()
            z1p[0, j] += eps
            z1m[0, j] -= eps
            z2p, z2m = z_np.copy(), z_np.copy()
            z2p[0, j] += 2.0 * eps
            z2m[0, j] -= 2.0 * eps
            d1 = (float(_eval_loss(th.tensor(z1p, dtype=th.float64)).item()) - float(_eval_loss(th.tensor(z1m, dtype=th.float64)).item())) / (2.0 * eps)
            d2 = (float(_eval_loss(th.tensor(z2p, dtype=th.float64)).item()) - float(_eval_loss(th.tensor(z2m, dtype=th.float64)).item())) / (4.0 * eps)
            grad_num[j] = (4.0 * d1 - d2) / 3.0

        err = float(np.max(np.abs(grad_ana - grad_num)))
        max_abs_err = max(max_abs_err, err)

        top_ok = (not is_mv_sub) and (not is_tarot_sub)
        # 1. Extreme starvation -> exact non-vanishing push +kappa * jm_p (grad = -kappa * jm_p)
        if top_ok and jm_leg and (not jm_rep) and ci % 9 == 0:
            assert abs(grad_ana[jm_a] - (-kappa * jm_p)) < 1e-8
            if jmove_anc and ((not hm_leg) or hmove_anc):
                assert float(np.max(np.abs(grad_ana[:n_real]))) < 1e-12
            starved_checked += 1
        # 2. Confident JM + starved HM -> ZERO upper drag & ZERO cross-family pull on JM!
        if top_ok and jm_leg and hm_leg and (not jm_rep) and (not hm_rep) and ci % 9 == 1:
            assert abs(grad_ana[jm_a]) == 0.0
            assert grad_ana[hm_a] < 0.0
            decoupled_checked += 1
        # 3. Both above floor (first entry) -> EXACT zero loss and zero gradient everywhere
        if top_ok and (not jm_rep) and (not hm_rep) and ci % 9 == 3:
            assert float(loss.item()) == 0.0
            assert float(np.max(np.abs(grad_ana))) == 0.0
            zero_upper_checked += 1
        # 4. Repeat move brake stays active (pulls down: positive gradient +kappa * sigmoid(delta))
        if top_ok and jm_leg and jm_rep and ci % 9 in (1, 2, 3):
            assert grad_ana[jm_a] > 0.0
            repeat_checked += 1

    assert max_abs_err < 1e-11, f"Float64 floor-prior finite-diff max_abs_err={max_abs_err:.3e}"
    assert starved_checked >= 8
    assert decoupled_checked >= 4
    assert zero_upper_checked >= 8
    assert repeat_checked >= 8

    # Explicit C^1 boundary continuity test at exact delta == logit(pi_0)
    pi0 = 0.01
    thresh = math.log(pi0 / (1.0 - pi0))
    obs_b = {
        "global": th.tensor([[0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]], dtype=th.float64),
        "pending": th.tensor([[1.0] + [0.0] * 15], dtype=th.float64),
        "hand_pending": th.tensor([[1.0] + [0.0] * 15], dtype=th.float64),
        "tarot_pending": th.zeros((1, 8), dtype=th.float64),
        "move_refs": th.tensor([[[1.0, 12.0, 0.0, 0.0, 0.0]]], dtype=th.float64),
        "hmove_refs": th.zeros((1, 1, 5), dtype=th.float64),
    }
    legal_b = th.zeros((1, 16), dtype=th.bool)
    legal_b[0, :4] = True
    legal_b[0, 12] = True
    real_b = legal_b.clone()
    real_b[0, 12] = False
    for offset in (-1e-7, 0.0, +1e-7):
        zb = th.zeros((1, 16), dtype=th.float64, requires_grad=True)
        with th.no_grad():
            zb[0, 12] = thresh + offset
        ze = v3_policy._apply_move_anchors(zb, obs_b, legal_b, jmove_anchor=True, hmove_anchor=False)
        lv = v3_policy._move_prior_kl(ze, obs_b, legal_b, real_b, pi0, 0.0, repeat_zero=True, mode="floor").sum()
        if lv.requires_grad:
            lv.backward()
            g_jm = float(zb.grad[0, 12].item())
        else:
            g_jm = 0.0
        assert abs(float(lv.item())) < 1e-14
        assert abs(g_jm) < 1e-8  # C^1 continuous zero derivative across the boundary!
        if offset >= 0.0:
            assert float(lv.item()) == 0.0 and g_jm == 0.0


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
@pytest.mark.parametrize(
    "cfg",
    [
        dict(name="compact_floor_anchored", compact=True, mode="floor", jmove_anchor=True, hmove_anchor=True, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="compact_floor_unanchored", compact=True, mode="floor", jmove_anchor=False, hmove_anchor=False, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="compact_floor_mixed_anchor", compact=True, mode="floor", jmove_anchor=True, hmove_anchor=False, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="compact_two_sided_default", compact=True, mode="two_sided", jmove_anchor=True, hmove_anchor=True, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="compact_prior_off", compact=True, mode="two_sided", jmove_anchor=True, hmove_anchor=True, prior_coef=0.0, jm_p=0.0, hm_p=0.0),
    ],
    ids=lambda c: c["name"],
)
def test_compact_floor_metal_fp32_parity_and_na_and_amx(cfg: dict):
    """Metal FP32 vs PyTorch parity (< 5e-6 across all 52 slices, target_kl=None & 100.0) with
    compact_actor + floor prior across starved, confident, and repeat rows, plus Metal 4 NA & AMX parity."""
    env = NativeVecEnv(["AMXC10", "AMXC11", "AMXC12", "AMXC13"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "slot_act": "silu",
            "slot_center": True,
            "hmove_anchor": cfg["hmove_anchor"],
            "hmove_init_bias": -4.0,
            "jmove_anchor": cfg["jmove_anchor"],
            "jmove_init_bias": -3.0,
            "move_phase_bias": True,
            "compact_actor": cfg["compact"],
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=48,
            batch_size=64,
            n_epochs=1,
            seed=99,
            device="cpu",
            policy_kwargs=pkw,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=1.0,
            substep_lambda=0.95,
        )
        # Set phase biases so some phases sit BELOW floor (starved) and some sit ABOVE floor (confident!)
        with th.no_grad():
            model.policy.move_out.bias.fill_(-3.5)
            model.policy.hmove_out.bias.fill_(-4.5)
            # BlindSelect below floor (-3), SelectingHand above floor (+4), Shop above floor (+3), Pack below (-2)
            model.policy.move_phase_bias.copy_(th.tensor([-3.0, +4.0, +3.0, -2.0]))
            model.policy.hmove_phase_bias.copy_(th.tensor([-2.0, -2.0, +2.0, +3.5]))
            model.policy.action_net.weight.mul_(5.0)
            model.policy.slot_head[2].weight.mul_(5.0)
            model.policy.shop_out.weight.mul_(5.0)
            th.nn.init.normal_(model.policy.move_out.weight, std=0.2)
            th.nn.init.normal_(model.policy.hmove_out.weight, std=0.2)
        model.policy.set_training_mode(False)

        amx = v3_amx.AMXRolloutActor(model.policy, fast_tanh=False, fast_silu=False)
        ev_exact = v3_eval_amx.AMXEvalActor(model, fast_amx=False)
        ev_fast = v3_eval_amx.AMXEvalActor(model, fast_amx=True)
        obs = env.reset()
        buf = model.rollout_buffer
        buf.reset()
        ep_starts = np.ones(4, dtype=bool)
        max_v_diff, max_lp_diff = 0.0, 0.0
        for step_i in range(48):
            masks = env.action_masks()
            a_amx, v_amx, lp_amx = amx.forward_rollout(obs, masks)
            ot = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                dist = model.policy.get_distribution(ot, action_masks=masks)
                v_pt = model.policy.predict_values(ot).reshape(-1).numpy()
                lp_pt = dist.log_prob(a_amx).reshape(-1).numpy()
            max_v_diff = max(max_v_diff, float(np.max(np.abs(v_amx.reshape(-1).numpy() - v_pt))))
            max_lp_diff = max(max_lp_diff, float(np.max(np.abs(lp_amx.reshape(-1).numpy() - lp_pt))))
            if step_i < 5:
                for i in range(4):
                    oi = {k: v[i] for k, v in obs.items()}
                    mi = masks[i]
                    a_ref = int(model.predict(oi, action_masks=mi, deterministic=True)[0])
                    assert ev_exact.predict_one(oi, mi) == a_ref
                    assert ev_fast.predict_one(oi, mi) == a_ref
            nobs, rew, done, _ = env.step(a_amx.numpy())
            obs_rec = {k: v.copy() for k, v in obs.items()}
            if step_i % 5 == 0:
                obs_rec["pending"][:, 3] = 0.25
            if step_i % 7 == 0:
                obs_rec["hand_pending"][:, 3] = 0.25
            buf.add(obs_rec, a_amx.numpy(), rew, ep_starts, v_amx, lp_amx, action_masks=masks)
            obs, ep_starts = nobs, done

        assert max_v_diff < 1e-4
        assert max_lp_diff < 2e-4
        assert ev_exact.fallback_count == 0
        if cfg["jmove_anchor"] and cfg["hmove_anchor"]:
            assert ev_fast.fallback_count == 0

        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)

        # Verify diag/jm_p50_frac and diag/jm_p90_frac emit cleanly
        diag = v3_train.phase_diagnostics(model.policy, buf)
        if "diag/p_joker_move_hand" in diag or "diag/p_joker_move_shop" in diag or "diag/p_joker_move_blind" in diag:
            assert "diag/jm_p50_frac" in diag and "diag/jm_p90_frac" in diag
            assert 0.0 <= diag["diag/jm_p90_frac"] <= diag["diag/jm_p50_frac"] <= 1.0

        if not v3_metal_train.metal_train_available(check_env=False):
            pytest.skip("Metal trainer unavailable on this host")

        for tkl in (None, 100.0):
            pol_pt = copy.deepcopy(model.policy)
            pol_mt = copy.deepcopy(model.policy)
            pol_pt.set_training_mode(True)
            pol_pt._move_prior_coef = cfg["prior_coef"]
            pol_pt._move_prior_mode = cfg["mode"]
            pol_pt._jm_prior = cfg["jm_p"]
            pol_pt._hm_prior = cfg["hm_p"]

            np.random.seed(321)
            pt_prior_kl = 0.0
            for batch in buf.get(192):
                obs_b = {k: v for k, v in batch.observations.items()}
                vals, lp, ent = pol_pt.evaluate_actions(
                    obs_b, batch.actions.long().flatten(), action_masks=batch.action_masks
                )
                vals = vals.flatten()
                adv = (batch.advantages - batch.advantages.mean()) / (batch.advantages.std() + 1e-8)
                ratio = th.exp(lp - batch.old_log_prob)
                pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
                vf = th.nn.functional.mse_loss(batch.returns, vals)
                loss = pg - 0.005 * ent.mean() + 0.5 * vf
                if cfg["prior_coef"] > 0.0 and pol_pt._last_move_prior_kl is not None:
                    pk = pol_pt._last_move_prior_kl.mean()
                    pt_prior_kl = float(pk.item())
                    loss = loss + cfg["prior_coef"] * pk
                pol_pt.optimizer.zero_grad()
                loss.backward()
                th.nn.utils.clip_grad_norm_(pol_pt.parameters(), 0.5)
                pol_pt.optimizer.step()
                break

            np.random.seed(321)
            mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
            mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
            res_mt = mt.train_epochs(
                buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                target_kl=tkl, jm_move_scale=1.0,
                move_prior_coef=cfg["prior_coef"], jm_prior=cfg["jm_p"], hm_prior=cfg["hm_p"],
                move_prior_mode=cfg["mode"],
            )
            mt.sync_weights_to_cpu()
            diffs = {
                name: float((pa - pb).abs().max().item())
                for (name, pa), (_, pb) in zip(pol_pt.named_parameters(), pol_mt.named_parameters())
            }
            worst_name, worst_diff = max(diffs.items(), key=lambda kv: kv[1])
            assert worst_diff < 5e-6, (
                f"Metal FP32 mismatch ({cfg['name']}, tkl={tkl}): {worst_name}={worst_diff:.3e}"
            )
            mt_prior_kl = float(res_mt["prior_kls"][0]) if res_mt["prior_kls"] else 0.0
            assert abs(mt_prior_kl - pt_prior_kl) < 1e-5, f"prior_kl mismatch: {mt_prior_kl} vs {pt_prior_kl}"

        # Metal 4 NA finite check (exact FP32 SiLU)
        pol_na = copy.deepcopy(model.policy)
        mt_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=False, fast_silu=False, metal_na=True)
        mt_na.set_lr(float(pol_na.optimizer.param_groups[0]["lr"]))
        res_na = mt_na.train_epochs(
            buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
            target_kl=None, jm_move_scale=1.0,
            move_prior_coef=cfg["prior_coef"], jm_prior=cfg["jm_p"], hm_prior=cfg["hm_p"],
            move_prior_mode=cfg["mode"],
        )
        mt_na.sync_weights_to_cpu()
        assert all(np.isfinite(x) for x in res_na["pg_losses"] + res_na["value_losses"] + res_na["entropy_losses"] + res_na["prior_kls"])
        for n, p in pol_na.named_parameters():
            assert th.isfinite(p).all(), f"Non-finite NA param {n}"
    finally:
        env.close()


def test_floor_and_annealed_prior_cli_schedules_and_bit_identical_default():
    """Verify CLI flags, Schedules.move_prior_coef_at(), fork-varying allowlist, v3_eval.TRAIN_ARGS,
    and flag-off / default-mode backward compatibility."""
    parser = tpb.build_parser()
    base = [
        "--policy", "v3", "--obs-version", "v3", "--reward", "v3", "--native",
        "--discard-menu", "--shop-actions", "--actions", "2304", "--seed-in-prefix",
        "--joker-moves", "--jmove-anchor", "--tarot-steps", "--hand-moves", "--hmove-anchor",
        "--compact-actor", "--slot-act", "silu", "--slot-center", "--move-phase-bias",
    ]
    # 1. Floor mode + constant prior
    args_fl = parser.parse_args(base + [
        "--move-prior-coef", "0.04", "--move-prior-mode", "floor",
        "--jm-prior", "0.01", "--hm-prior", "0.005",
    ])
    tpb.check_v3_args(parser, args_fl)
    s_fl = v3_train.schedules_of(args_fl)
    assert s_fl.move_prior_mode == "floor"
    assert s_fl.move_prior_coef_at(0) == pytest.approx(0.04)
    assert s_fl.move_prior_coef_at(200_000_000) == pytest.approx(0.04)
    assert s_fl.config()["move_prior_mode"] == "floor"
    assert "move_prior_kind" not in s_fl.config()

    # 2. Annealed prior (linear & cosine) with separate horizon
    args_lin = parser.parse_args(base + [
        "--move-prior-coef", "0.04", "--move-prior-schedule", "linear",
        "--move-prior-final", "0.0", "--move-prior-schedule-steps", "100000000",
        "--jm-prior", "0.01", "--hm-prior", "0.005",
    ])
    tpb.check_v3_args(parser, args_lin)
    s_lin = v3_train.schedules_of(args_lin)
    assert s_lin.move_prior_coef_at(0) == pytest.approx(0.04)
    assert s_lin.move_prior_coef_at(50_000_000) == pytest.approx(0.02)
    assert s_lin.move_prior_coef_at(100_000_000) == pytest.approx(0.0)
    assert s_lin.move_prior_coef_at(200_000_000) == pytest.approx(0.0)
    cfg_lin = s_lin.config()
    assert cfg_lin["move_prior_kind"] == "linear"
    assert cfg_lin["move_prior_final"] == 0.0
    assert cfg_lin["move_prior_steps"] == 100_000_000

    args_cos = parser.parse_args(base + [
        "--move-prior-coef", "0.04", "--move-prior-mode", "floor",
        "--move-prior-schedule", "cosine", "--move-prior-final", "0.004",
        "--schedule-steps", "200000000",
    ])
    tpb.check_v3_args(parser, args_cos)
    s_cos = v3_train.schedules_of(args_cos)
    assert s_cos.move_prior_coef_at(0) == pytest.approx(0.04)
    assert s_cos.move_prior_coef_at(100_000_000) == pytest.approx(0.022)
    assert s_cos.move_prior_coef_at(200_000_000) == pytest.approx(0.004)

    # 3. Default omitted mode keeps config identical to pre-change schema
    args_def = parser.parse_args(base + ["--move-prior-coef", "0.04", "--jm-prior", "0.01", "--hm-prior", "0.005"])
    tpb.check_v3_args(parser, args_def)
    cfg_def = v3_train.schedules_of(args_def).config()
    assert "move_prior_mode" not in cfg_def
    assert "move_prior_kind" not in cfg_def
    assert "move_prior_final" not in cfg_def
    assert "move_prior_steps" not in cfg_def

    # 4. Fork allowlist & v3_eval.TRAIN_ARGS
    new_keys = {"move_prior_mode", "move_prior_schedule", "move_prior_final", "move_prior_schedule_steps"}
    assert new_keys.issubset(tpb.V3_FORK_VARYING)
    assert new_keys.issubset(v3_eval.TRAIN_ARGS)

    # 5. Invalid flag combinations fail loudly
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-mode", "floor"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-coef", "0.04", "--move-prior-schedule", "linear"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-coef", "0.04", "--move-prior-final", "0.0"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-coef", "0.04", "--move-prior-schedule", "linear", "--move-prior-final", "0.0"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-coef", "0.04", "--move-prior-schedule-steps", "1000"]))
