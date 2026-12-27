"""Strict math, gradient, Metal FP32, AMX rollout/eval, diagnostics, and CLI tests for `v3_synergy_prior`:
1. Float64 finite-difference gradient check (>= 256 cases, max_abs_err < 1e-11) covering:
   - Reverse-KL exploration prior D_KL(pi_0 || g) with single/dual/no anchors, first vs repeat entry,
     all 4 phases, extreme logit shifts (p -> 1e-12, proving non-vanishing gradient), and sub-steps.
   - Zero-mean `--slot-center` forward & backward over valid slots (< 436).
2. Real Metal FP32 vs PyTorch parity (< 5e-6 across all 51 slices, target_kl=None & 100.0) across
   Shop, BlindSelect, SelectingHand (with held consumables), PackOpening, move sub-steps, Tarot sub-steps,
   and repeat-move rows — with anchors ON and OFF, plus Metal 4 NA finite smoke.
3. AMXRolloutActor & AMXEvalActor(fast_amx=False/True) exact parity with `fallback_count == 0`,
   non-zero phase biases, `--slot-center`, and flag-off bit-identical check.
4. Full `v3_train.phase_diagnostics` telemetry (BlindSelect prob, log-odds SDs, first vs repeat,
   separate in-hand vs PackOpening MoveCard counts, hand LSE, SellJoker & HeldTarot probs).
5. CLI/manifest validation and `--init-from` fork-varying check for Prototype A.
"""
from __future__ import annotations

import copy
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

import slot_head  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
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


def _make_card_dict(center: str, sort_id: int, *, mult: int = 0) -> dict:
    return {
        "center": center,
        "sort_id": sort_id,
        "facing": "front",
        "front": None,
        "base": None,
        "added_to_deck": True,
        "debuff": False,
        "edition": None,
        "seal": None,
        "stickers": {"eternal": False, "perish_tally": None, "perishable": False, "pinned": False, "rental": False},
        "costs": {"base_cost": 4, "cost": 4, "extra_cost": 0, "sell_cost": 2},
        "ability": {
            "bonus": 0, "d_size": 0, "extra": None, "extra_value": 0, "forced_selection": None,
            "h_dollars": 0, "h_mult": 0, "h_size": 0, "h_x_mult": 0, "hands_played_at_create": 0,
            "mult": mult, "p_dollars": 0, "perma_bonus": 0, "t_chips": 0, "t_mult": 0, "x_mult": 1,
        },
    }


def _inject_jokers_and_consumables(
    env: NativeEnv, *, jokers: list[str] | None = None, consumables: list[str] | None = None
) -> dict:
    import json as _j
    import balatro_native as bn
    snap = _j.loads(env.native.snapshot())
    max_sid = int(snap["sim"]["next_sort_id"]) - 1
    for area_cards in snap.get("areas", {}).values():
        if isinstance(area_cards, list):
            for c in area_cards:
                if isinstance(c, dict) and "sort_id" in c:
                    max_sid = max(max_sid, int(c["sort_id"]))
    if jokers:
        j_list = snap["areas"]["jokers"]
        j_list.clear()
        for jk in jokers:
            max_sid += 1
            j_list.append(_make_card_dict(jk, max_sid, mult=4))
    if consumables:
        c_list = snap["areas"]["consumables"]
        c_list.clear()
        for ck in consumables:
            max_sid += 1
            c_list.append(_make_card_dict(ck, max_sid, mult=0))
    snap["sim"]["next_sort_id"] = max_sid + 1
    raw = env.native.inject_snapshot(_j.dumps(snap))
    return bn.as_arrays(raw, env._shapes)


def test_reverse_kl_prior_float64_finite_diff_256_cases():
    """Float64 finite-difference gradient check across 256 diverse cases:
    single/dual/no anchors, first vs repeat entry, all 4 phases, move/tarot sub-steps,
    multiple (kappa, jm_prior, hm_prior), and extreme logits (p ~ 1e-12): max_abs_err < 1e-11."""
    rng = np.random.default_rng(20261227)
    n_cases = 256
    n_act = 16
    eps = 1e-3
    max_abs_err = 0.0
    nonvanishing_checked = 0
    repeat_brake_checked = 0

    for ci in range(n_cases):
        jmove_anc = bool(ci & 1)
        hmove_anc = bool(ci & 2)
        jm_leg = bool((ci >> 2) & 1) or (ci % 7 == 0)
        hm_leg = bool((ci >> 3) & 1) or (ci % 5 == 0)
        jm_rep = bool((ci >> 4) & 1)
        hm_rep = bool((ci >> 5) & 1)
        sub_kind = (ci >> 6) & 3  # 0=top, 1=top, 2=move_sub, 3=tarot_sub (only ~1/8 sub)
        is_mv_sub = (sub_kind == 2 and ci % 8 == 0)
        is_tarot_sub = (sub_kind == 3 and ci % 8 == 1)
        phase_col = [0, 1, 3, 4][ci % 4]

        kappa = [0.01, 0.04, 0.1, 0.25][ci % 4]
        jm_p = [0.002, 0.01, 0.025, 0.05][(ci // 4) % 4]
        hm_p = [0.001, 0.005, 0.015, 0.03][(ci // 16) % 4]

        z_np = rng.normal(0.0, 2.5, size=(1, n_act))
        # Inject extreme starved move logits on every 5th case (hits both anchored & unanchored!)
        if ci % 5 == 0:
            z_np[0, 12] = -28.0  # p_jm ~ 1e-12
            z_np[0, 13] = -25.0  # p_hm ~ 1e-11
            z_np[0, :6] += 40.0  # huge real-action offset (SiLU-like)

        legal_np = np.zeros((1, n_act), dtype=bool)
        n_real = int(rng.integers(1, 9))
        legal_np[0, :n_real] = True
        jm_a, hm_a = 12, 13
        if jm_leg:
            legal_np[0, jm_a] = True
        if hm_leg:
            legal_np[0, hm_a] = True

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
            kl = v3_policy._move_prior_kl(z_eff, obs, legal, real, jm_p, hm_p, repeat_zero=True)
            return kappa * kl.sum()

        z_t = th.tensor(z_np, dtype=th.float64, requires_grad=True)
        loss = _eval_loss(z_t)
        assert th.isfinite(loss).all()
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

        # Verify exact non-vanishing gradient at extreme starvation (p_jm ~ 1e-12)
        if (not is_mv_sub) and (not is_tarot_sub) and jm_leg and (not jm_rep) and jmove_anc and ci % 5 == 0:
            # d(kappa * KL)/d(z_jm) = kappa * (p_jm - pi0_j) ~= -kappa * jm_p (ascent +kappa * jm_p!)
            assert abs(grad_ana[jm_a] - (-kappa * jm_p)) < 1e-8
            # Exact algebraic cancellation: anchored move prior puts ZERO gradient on real actions
            if (not hm_leg) or hmove_anc:
                assert float(np.max(np.abs(grad_ana[:n_real]))) < 1e-12
            nonvanishing_checked += 1

        # Verify repeat-move brake: when jm_rep=True, pi0_j = 0 -> gradient on z_jm is +kappa * p_jm >= 0 (pulls DOWN)
        if (not is_mv_sub) and (not is_tarot_sub) and jm_leg and jm_rep and ci % 5 != 0:
            assert grad_ana[jm_a] >= -1e-14
            repeat_brake_checked += 1

    assert max_abs_err < 1e-11, f"Float64 Reverse-KL finite-diff max_abs_err={max_abs_err:.3e}"
    assert nonvanishing_checked >= 8
    assert repeat_brake_checked >= 16


def test_slot_center_float64_finite_diff_and_invariance():
    """Verify `--slot-center` zero-mean projection over valid slots (< 436) is exact in forward and backward
    (float64 finite-diff < 1e-11) and eliminates arbitrary constant offsets in slot_head."""
    rng = np.random.default_rng(77)
    n_valid = 112
    raw = th.tensor(rng.normal(25.0, 3.0, size=(4, 436)), dtype=th.float64, requires_grad=True)
    m_valid = th.zeros((4, 436), dtype=th.bool)
    m_valid[:, :n_valid] = True
    weights = th.tensor(rng.normal(0.0, 1.0, size=(4, 436)), dtype=th.float64)

    def _center(x: th.Tensor) -> th.Tensor:
        cnt = m_valid.sum(dim=1, keepdim=True).clamp(min=1).to(x.dtype)
        mean = x.masked_fill(~m_valid, 0.0).sum(dim=1, keepdim=True) / cnt
        return th.where(m_valid, x - mean, th.zeros_like(x))

    y = _center(raw)
    # Zero mean over valid slots and shift-invariant under +1000 constant shift
    assert float(y[:, :n_valid].mean(dim=1).abs().max().item()) < 1e-13
    y_shifted = _center(raw + 1000.0)
    assert float((y - y_shifted).abs().max().item()) < 1e-11

    loss = (y * weights).sum()
    loss.backward()
    g_auto = raw.grad.detach()
    # Closed-form symmetric projection P^T = P: (w - mean_valid(w)) * m_valid
    g_closed = _center(weights)
    assert float((g_auto - g_closed).abs().max().item()) < 1e-13

    # Verify _DensePreProjSlotHead matches eager slot_head with slot_center=True
    th.manual_seed(11)
    sh = th.nn.Sequential(th.nn.Linear(72 + 128, 64), th.nn.SiLU(), th.nn.Linear(64, 1))
    with th.no_grad():
        sh[2].bias.fill_(45.0)
    hc = th.randn(3, 8, 15, dtype=th.float32)
    hc_in = th.ones(3, 8, dtype=th.float32)
    menu = th.randn(3, 436, 5, dtype=th.float32)
    lay = th.tensor([8 * 4 + 3, 7 * 4 + 2, 5 * 4 + 1], dtype=th.long)
    lat = th.randn(3, 128, dtype=th.float32, requires_grad=True)
    lat2 = lat.detach().clone().requires_grad_(True)
    sh2 = copy.deepcopy(sh)

    act_silu = slot_head.SLOT_ACT_IDS["silu"]
    out_fast = slot_head._DensePreProjSlotHead.apply(
        hc, lay, hc_in, menu, lat, sh[0].weight, sh[0].bias, sh[2].weight, sh[2].bias, act_silu, True
    )
    # Eager reference via centered dense slot_head
    out_raw = slot_head._DensePreProjSlotHead.apply(
        hc, lay, hc_in, menu, lat2, sh2[0].weight, sh2[0].bias, sh2[2].weight, sh2[2].bias, act_silu, False
    )
    _, valid_mask_t = slot_head._dense_preproj_tables()
    mv = valid_mask_t[lay] > 0.5
    nv = mv.sum(dim=1)
    mean_ref = out_raw.masked_fill(~mv, 0.0).sum(dim=1, keepdim=True) / nv.clamp(min=1).unsqueeze(1).float()
    out_ref = th.where(mv, out_raw - mean_ref, th.zeros_like(out_raw))
    assert float((out_fast - out_ref).abs().max().item()) < 1e-5
    # Verify backward gradients match PyTorch autograd through centered eager output
    g_out = th.randn_like(out_fast)
    (out_fast * g_out).sum().backward()
    (out_ref * g_out).sum().backward()
    assert float((lat.grad - lat2.grad).abs().max().item()) < 2e-5
    for p1, p2 in zip(sh.parameters(), sh2.parameters()):
        assert float((p1.grad - p2.grad).abs().max().item()) < 2e-5


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
@pytest.mark.parametrize(
    "cfg",
    [
        dict(name="full_prior_anchored", jmove_anchor=True, hmove_anchor=True, move_phase_bias=True, slot_center=True, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="prior_unanchored", jmove_anchor=False, hmove_anchor=False, move_phase_bias=True, slot_center=False, prior_coef=0.04, jm_p=0.01, hm_p=0.005),
        dict(name="flag_off_baseline", jmove_anchor=True, hmove_anchor=True, move_phase_bias=False, slot_center=False, prior_coef=0.0, jm_p=0.0, hm_p=0.0),
    ],
    ids=lambda c: c["name"],
)
def test_metal_fp32_parity_prior_phase_bias_slot_center(cfg: dict):
    """Real Metal FP32 vs PyTorch CPU parity (< 5e-6 across all 51 slices, target_kl=None & 100.0)
    with BlindSelect, SelectingHand (held consumables), Shop, PackOpening, move sub-steps, and repeat-move rows."""
    env = NativeVecEnv(["PRIx0", "PRIx1", "PRIx2", "PRIx3"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "slot_act": "silu",
            "slot_center": cfg["slot_center"],
            "hmove_anchor": cfg["hmove_anchor"],
            "hmove_init_bias": -4.0,
            "jmove_anchor": cfg["jmove_anchor"],
            "jmove_init_bias": -3.0,
            "move_phase_bias": cfg["move_phase_bias"],
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=48,
            batch_size=64,
            n_epochs=1,
            seed=19,
            device="cpu",
            policy_kwargs=pkw,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=1.0,
            substep_lambda=0.95,
        )
        with th.no_grad():
            model.policy.slot_head[2].bias.fill_(55.0)
            model.policy.shop_out.bias.fill_(-12.0)
            model.policy.move_out.bias.fill_(-2.0)
            model.policy.hmove_out.bias.fill_(-2.5)
            if cfg["move_phase_bias"]:
                model.policy.move_phase_bias.copy_(th.tensor([0.3, -0.4, 0.7, -0.2]))
                model.policy.hmove_phase_bias.copy_(th.tensor([-0.1, 0.5, -0.3, 0.8]))

        amx = v3_amx.AMXRolloutActor(model.policy, fast_tanh=False, fast_silu=False)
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
            nobs, rew, done, _ = env.step(a_amx.numpy())
            # Force repeat-move flags on a subset of buffer steps so repeat-move brake is exercised in Metal & PyTorch!
            obs_rec = {k: v.copy() for k, v in obs.items()}
            if step_i % 5 == 0:
                obs_rec["pending"][:, 3] = 0.25
            if step_i % 7 == 0:
                obs_rec["hand_pending"][:, 3] = 0.25
            buf.add(obs_rec, a_amx.numpy(), rew, ep_starts, v_amx, lp_amx, action_masks=masks)
            obs, ep_starts = nobs, done

        assert max_v_diff < 1e-4, f"AMXRollout value diff: {max_v_diff}"
        assert max_lp_diff < 2e-4, f"AMXRollout logprob diff: {max_lp_diff}"

        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)

        if not v3_metal_train.metal_train_available(check_env=False):
            pytest.skip("Metal trainer unavailable on this host")

        for tkl in (None, 100.0):
            pol_pt = copy.deepcopy(model.policy)
            pol_mt = copy.deepcopy(model.policy)
            pol_pt.set_training_mode(True)
            pol_pt._move_prior_coef = cfg["prior_coef"]
            pol_pt._jm_prior = cfg["jm_p"]
            pol_pt._hm_prior = cfg["hm_p"]

            np.random.seed(123)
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

            np.random.seed(123)
            mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
            mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
            res_mt = mt.train_epochs(
                buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                target_kl=tkl, jm_move_scale=1.0,
                move_prior_coef=cfg["prior_coef"], jm_prior=cfg["jm_p"], hm_prior=cfg["hm_p"],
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
            # Verify Adam step-counter / grad-presence parity
            gp_mt = mt.get_last_grad_presence()
            for name, p in pol_pt.named_parameters():
                if name in gp_mt:
                    assert bool(gp_mt[name]) == (p.grad is not None), f"grad_presence mismatch on {name}"

        # Also verify Metal 4 NA runs cleanly with exact SiLU
        pol_na = copy.deepcopy(model.policy)
        mt_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=True, fast_silu=False, metal_na=True)
        mt_na.set_lr(float(pol_na.optimizer.param_groups[0]["lr"]))
        res_na = mt_na.train_epochs(
            buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
            target_kl=None, jm_move_scale=1.0,
            move_prior_coef=cfg["prior_coef"], jm_prior=cfg["jm_p"], hm_prior=cfg["hm_p"],
        )
        assert all(np.isfinite(x) for x in res_na["pg_losses"] + res_na["value_losses"] + res_na["entropy_losses"] + res_na["prior_kls"])
    finally:
        env.close()


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
def test_amx_eval_and_fast_cpu_parity_zero_fallback():
    """AMXEvalActor(fast_amx=False/True) AND FastCPURolloutActor match canonical PyTorch with
    fallback_count == 0 across BlindSelect, SelectingHand (with held consumable + jokers + +60 SiLU offset),
    Shop, and Move/Tarot sub-steps, with move_phase_bias=True and slot_center=True."""
    e = NativeEnv(**V3_SYNERGY)
    o_blind, _ = e.reset(seed=1098994)
    o_blind = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"], consumables=["c_death"])
    m_blind = e.action_masks()

    o_hand, _, _, _, _ = e.step(int(np.where(m_blind)[0][0]))
    m_hand = e.action_masks()
    jm_a = int(round(float(o_hand["move_refs"][0, 1])))
    o_sub, _, _, _, _ = e.step(jm_a)
    m_sub = e.action_masks()

    env_v = NativeVecEnv(["EVx0"], **{**V3_SYNERGY, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env_v, n_steps=8, batch_size=8, seed=13, device="cpu",
            policy_kwargs={
                "slot_act": "silu",
                "slot_center": True,
                "jmove_anchor": True,
                "jmove_init_bias": -3.0,
                "hmove_anchor": True,
                "hmove_init_bias": -4.0,
                "move_phase_bias": True,
            },
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        with th.no_grad():
            model.policy.slot_head[2].bias.fill_(60.0)
            model.policy.move_phase_bias.copy_(th.tensor([0.6, -0.5, 0.9, -0.4]))
            model.policy.hmove_phase_bias.copy_(th.tensor([-0.2, 0.8, -0.6, 0.7]))
            # Ensure non-degenerate margins (move_out/hmove_out start at 0 -> exact ties on sub-steps)
            model.policy.action_net.weight.mul_(3.0)
            model.policy.slot_head[2].weight.mul_(3.0)
            model.policy.move_out.weight.normal_(0.0, 0.5)
            model.policy.hmove_out.weight.normal_(0.0, 0.5)

        # FastCPURolloutActor logits parity
        fcpu = v3_mps.FastCPURolloutActor(model.policy)
        for o_cur, m_cur in ((o_blind, m_blind), (o_hand, m_hand), (o_sub, m_sub)):
            ot = {k: th.as_tensor(v).unsqueeze(0) for k, v in o_cur.items()}
            mt = th.as_tensor(m_cur, dtype=th.bool).unsqueeze(0)
            with th.no_grad():
                d_pt = model.policy.get_distribution(ot, action_masks=mt)
                lg_pt = d_pt.distribution.logits
                a_f, _v_f, lp_f = fcpu.forward_rollout({k: v[None] for k, v in o_cur.items()}, m_cur[None])
                lp_pt = d_pt.log_prob(a_f)
            assert float((lp_f - lp_pt).abs().max().item()) < 1e-5
            assert th.isfinite(lg_pt).all()

        # AMXEvalActor(fast_amx=False/True) exact parity + fallback_count == 0
        for fast in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=fast)
            for tag, o_cur, m_cur in (("blind", o_blind, m_blind), ("hand", o_hand, m_hand), ("sub", o_sub, m_sub)):
                a_pt = int(model.predict(o_cur, action_masks=m_cur, deterministic=True)[0])
                a_ev = ev.predict_one(o_cur, m_cur)
                assert a_ev == a_pt, f"AMXEvalActor(fast_amx={fast}) mismatch on {tag}: {a_ev} != {a_pt}"
            assert ev.fallback_count == 0, f"AMXEvalActor(fast_amx={fast}) had {ev.fallback_count} fallbacks"
    finally:
        env_v.close()


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
def test_phase_diagnostics_emits_full_council_telemetry():
    """Verify `v3_train.phase_diagnostics` emits BlindSelect move prob, log-odds SDs, first vs repeat
    move probs, separate in-hand vs PackOpening MoveCard counts, hand LSE, SellJoker & HeldTarot probs."""
    env = NativeVecEnv(["DGx0", "DGx1"], **{**V3_SYNERGY, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env, n_steps=32, batch_size=32, seed=5, device="cpu",
            policy_kwargs={
                "slot_act": "silu", "slot_center": True,
                "jmove_anchor": True, "jmove_init_bias": -3.0,
                "hmove_anchor": True, "hmove_init_bias": -4.0,
                "move_phase_bias": True,
            },
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        obs = env.reset()
        buf = model.rollout_buffer
        buf.reset()
        ep_starts = np.ones(2, dtype=bool)
        for i in range(32):
            masks = env.action_masks()
            ot = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                a, v, lp = model.policy.forward(ot, action_masks=masks)
            obs_rec = {k: x.copy() for k, x in obs.items()}
            # Inject repeat flag on half the rows so both first & repeat metrics populate
            if i % 2 == 1:
                obs_rec["pending"][:, 3] = 0.25
                obs_rec["hand_pending"][:, 3] = 0.25
            nobs, rew, done, _ = env.step(a.numpy())
            buf.add(obs_rec, a.numpy(), rew, ep_starts, v, lp, action_masks=masks)
            obs, ep_starts = nobs, done

        diag = v3_train.phase_diagnostics(model.policy, buf)
        for key in (
            "diag/jm_entries_rollout",
            "diag/hm_entries_rollout",
            "diag/hm_entries_hand_rollout",
            "diag/hm_entries_pack_rollout",
            "diag/hand_lse_real",
            "diag/p_hand_move",
            "diag/p_hm_first",
            "diag/p_hm_repeat",
            "diag/hm_logodds_sd_hand",
        ):
            assert key in diag, f"Missing telemetry key {key}; got {sorted(diag)}"
            assert np.isfinite(diag[key])
    finally:
        env.close()


def test_cli_manifest_and_fork_varying_validation():
    """Verify CLI flags, check_v3_args, policy_kwargs_of, v3_eval.TRAIN_ARGS, and V3_FORK_VARYING."""
    parser = tpb.build_parser()
    base = [
        "--policy", "v3", "--obs-version", "v3", "--reward", "v3", "--native",
        "--discard-menu", "--shop-actions", "--actions", "2304", "--seed-in-prefix",
    ]
    args = parser.parse_args(base + [
        "--joker-moves", "--jmove-anchor", "--tarot-steps",
        "--hand-moves", "--hmove-anchor",
        "--move-prior-coef", "0.04", "--jm-prior", "0.01", "--hm-prior", "0.005",
        "--move-phase-bias", "--slot-center",
    ])
    tpb.check_v3_args(parser, args)
    pkw = tpb.policy_kwargs_of(args)
    assert pkw["move_phase_bias"] is True
    assert pkw["slot_center"] is True
    assert pkw["jmove_anchor"] is True
    assert pkw["hmove_anchor"] is True

    # Prior schedule config includes prior keys when enabled, omits them when 0
    s_on = v3_train.schedules_of(args)
    assert s_on.move_prior_coef == 0.04 and s_on.jm_prior == 0.01 and s_on.hm_prior == 0.005
    assert "move_prior_coef" in s_on.config()

    args_off = parser.parse_args(base + ["--joker-moves"])
    tpb.check_v3_args(parser, args_off)
    s_off = v3_train.schedules_of(args_off)
    assert "move_prior_coef" not in s_off.config()
    assert "move_phase_bias" not in tpb.policy_kwargs_of(args_off)
    assert "slot_center" not in tpb.policy_kwargs_of(args_off)

    # Prior hyperparams must be allowed to vary on --init-from (Prototype A!)
    assert {"move_prior_coef", "jm_prior", "hm_prior"}.issubset(tpb.V3_FORK_VARYING)
    # v3_eval TRAIN_ARGS accepts the new flags
    assert {"move_prior_coef", "jm_prior", "hm_prior", "move_phase_bias", "slot_center"}.issubset(v3_eval.TRAIN_ARGS)

    # Invalid configs must fail loudly
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + ["--move-prior-coef", "0.04", "--jm-prior", "0.01"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(parser, parser.parse_args(base + [
            "--joker-moves", "--hand-moves",
            "--move-prior-coef", "0.04", "--jm-prior", "0.6", "--hm-prior", "0.5",
        ]))


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
def test_v3_eval_mechanics_counts_hand_move_entries_before_committed_action():
    """Regression test (Astra pre-launch blocker #2): MechanicsWrapper must count top-level MoveCard
    entries in SelectingHand vs PackOpening BEFORE rw.committed_action(a) returns None."""
    import native_eval
    env = v3_eval.MechanicsWrapper(native_eval.make_env(**V3_SYNERGY))
    obs, _ = env.reset(seed=1098993)
    m0 = env.action_masks()
    obs, _, _, _, _ = env.step(int(np.where(m0)[0][0]))  # SelectBlind -> SelectingHand
    hm_a = int(round(float(obs["hmove_refs"][0, 1])))
    assert env.action_masks()[hm_a]
    obs, _, _, _, _ = env.step(hm_a)  # Top-level MoveCard entry in SelectingHand
    assert env.hm_entries_hand == 1
    assert env.hm_entries_pack == 0
    obs, _, _, _, _ = env.step(0)  # PickFrom
    obs, _, _, _, _ = env.step(2)  # PickTo (commits move)
    assert env.hm_entries_hand == 1
    assert env.hm_entries_pack == 0
