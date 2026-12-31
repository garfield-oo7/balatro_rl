"""Strict math, gradient, Metal FP32, Metal 4 NA, schedule, and CLI tests for the one-sided
full-board shop `SellJoker` exploration floor prior (`--sell-prior-coef`, `--sell-prior`).

Covers:
1. Float64 4th-order Richardson finite-difference gradient check (>= 256 cases, max_abs_err < 1e-11) for
   `_sell_prior_kl` across:
   - full-board (`jokers >= 5`) top-level shop rows below floor (`delta_S < logit(pi_0)`),
   - full-board top-level shop rows above floor (`delta_S > logit(pi_0)` -> exact 0 loss & 0 grad),
   - exact `C^1` smoothness across the boundary `delta_S = logit(pi_0)`,
   - extreme starvation (`p_S ~ 1e-12`, `delta_S = -28` -> finite loss & exact `-kappa * pi_0 * q_S`),
   - non-full board (`jokers in {0, 4}` -> exact 0 loss & 0 grad),
   - non-shop phases (BlindSelect, SelectingHand, PackOpening -> exact 0),
   - move sub-steps and Tarot sub-steps -> exact 0,
   - degenerate legal sets (no legal SellJoker or no legal non-sell real action -> exact 0),
   - zero gradient on anchored and unanchored move-entry logits (`jm_ent_a`, `hm_ent_a`).
2. Real Metal FP32 vs PyTorch CPU parity (`max_param_diff < 5e-6` across all 52 slices,
   both fused `target_kl=None` and unfused `target_kl=100.0`, plus `sell_prior_kl` & `total_loss` match)
   on rollout batches that explicitly inject BOTH below-floor and above-floor full-board shop rows
   (asserting `pt_sell_kl > 0.0` so the kernel is guaranteed active!), testing:
   - `sell_prior` + `move_prior` (floor, anchored & unanchored),
   - `sell_prior` alone (`move_prior_coef = 0.0`, exercising `need_mv_meta`),
   - `sell_prior_coef = 0.0` strictly bit-identical (`0.0 ULP`) and `sell_prior_kl == 0.0`,
   - Metal 4 NA (`BALATRO_METAL_NA=1`) finite check.
3. CLI / `check_v3_args` / `Schedules` / `V3_FORK_VARYING` / `v3_eval.TRAIN_ARGS` validation.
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
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(NATIVE_PY) not in sys.path:
    sys.path.append(str(NATIVE_PY))

import shop_head  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_policy  # noqa: E402
import v3_train  # noqa: E402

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
        from native_env import NativeEnv
        e = NativeEnv(**V3_SYNERGY)
        return bool(e.joker_moves and e.tarot_steps and e.hand_moves)
    except Exception:
        return False


def test_sell_floor_float64_finite_diff_256_cases_and_boundary():
    """Float64 4th-order Richardson finite-diff across 288 diverse cases (max_abs_err < 1e-11),
    plus explicit C^1 boundary smoothness, starvation, gating, and zero-move-entry-grad checks."""
    assert int(shop_head.SELL_COL) == 4
    rng = np.random.default_rng(20261229)
    n_cases = 288
    n_act = 20
    eps = 1e-4
    max_abs_err = 0.0
    below_checked = 0
    above_checked = 0
    starved_checked = 0
    gated_off_checked = 0

    for ci in range(n_cases):
        jmove_anc = bool(ci & 1)
        hmove_anc = bool(ci & 2)
        in_shop = (ci % 8) != 0
        phase_col = shop_head.G_PHASE_SHOP if in_shop else [0, 1, shop_head.G_PHASE_PACK][ci % 3]
        n_jokers = [0, 4, 5, 5, 6, 7][ci % 6]
        is_mv_sub = (ci % 17 == 0)
        is_tarot_sub = (ci % 19 == 0) and not is_mv_sub
        no_sell_legal = (ci % 23 == 0)
        no_other_legal = (ci % 29 == 0) and not no_sell_legal

        kappa = [0.01, 0.04, 0.1, 0.25][ci % 4]
        pi0 = [0.005, 0.02, 0.05, 0.10][(ci // 4) % 4]
        thresh = math.log(pi0 / (1.0 - pi0))

        z_np = rng.normal(0.0, 2.0, size=(1, n_act))
        legal_np = np.zeros((1, n_act), dtype=bool)
        # Actions 0..3: SellJoker rows; 4..9: non-sell shop rows; 16: jm_a; 17: hm_a
        n_sell = 0 if no_sell_legal else int(rng.integers(1, 5))
        n_other = 0 if no_other_legal else int(rng.integers(1, 7))
        if n_sell > 0:
            legal_np[0, :n_sell] = True
        if n_other > 0:
            legal_np[0, 4 : 4 + n_other] = True
        jm_a, hm_a = 16, 17
        jm_leg = bool((ci >> 2) & 1)
        hm_leg = bool((ci >> 3) & 1)
        if jm_leg:
            legal_np[0, jm_a] = True
        if hm_leg:
            legal_np[0, hm_a] = True

        # Target specific regimes when both S and O exist
        if n_sell > 0 and n_other > 0:
            lse_s0 = float(np.log(np.sum(np.exp(z_np[0, :n_sell]))))
            lse_o0 = float(np.log(np.sum(np.exp(z_np[0, 4 : 4 + n_other]))))
            regime = ci % 5
            if regime == 0:
                # Extreme starvation: delta_S = -28
                shift = (-28.0) - (lse_s0 - lse_o0)
                z_np[0, :n_sell] += shift
            elif regime == 1:
                # Just below floor
                shift = (thresh - 0.02) - (lse_s0 - lse_o0)
                z_np[0, :n_sell] += shift
            elif regime == 2:
                # Above floor (e.g. healthy copy at ~0.18)
                shift = (thresh + 1.5) - (lse_s0 - lse_o0)
                z_np[0, :n_sell] += shift
            elif regime == 3:
                # Just above floor
                shift = (thresh + 0.02) - (lse_s0 - lse_o0)
                z_np[0, :n_sell] += shift
            else:
                if abs((lse_s0 - lse_o0) - thresh) < 0.02:
                    z_np[0, :n_sell] -= 0.1

        # Build minimal reference-layout shop_base / shop_cards / shop_refs obs
        g = th.zeros((1, 8), dtype=th.float64)
        g[0, phase_col] = 1.0
        ec = th.zeros((1, 5), dtype=th.float64)
        ec[0, shop_head.E_JOKER] = float(n_jokers)
        pending = th.zeros((1, 16), dtype=th.float64)
        pending[0, 0] = 0.0 if is_mv_sub else 1.0
        hpending = th.zeros((1, 16), dtype=th.float64)
        hpending[0, 0] = 1.0
        tpending = th.zeros((1, 8), dtype=th.float64)
        tpending[0, 0] = 1.0 if is_tarot_sub else 0.0

        move_refs = th.zeros((1, 2, 5), dtype=th.float64)
        if jm_leg:
            move_refs[0, 0, 0] = 1.0
            move_refs[0, 0, 1] = float(jm_a)
        hmove_refs = th.zeros((1, 2, 5), dtype=th.float64)
        if hm_leg:
            hmove_refs[0, 0, 0] = 1.0
            hmove_refs[0, 0, 1] = float(hm_a)

        shop_base = th.zeros((1, 4, 63), dtype=th.float64)
        shop_base[0, 0, shop_head.SELL_COL] = 1.0  # base 1 = SellJoker
        shop_base[0, 1, shop_head.SELL_COL] = 0.0  # base 2 = non-sell shop action
        shop_cards = th.zeros((1, 2, 15), dtype=th.float64)
        shop_refs = th.zeros((1, n_act, 4), dtype=th.float64)
        for a in range(4):
            shop_refs[0, a, 0] = 1.0  # SellJoker
        for a in range(4, 10):
            shop_refs[0, a, 0] = 2.0  # non-sell

        obs = {
            "global": g,
            "entity_counts": ec,
            "pending": pending,
            "hand_pending": hpending,
            "tarot_pending": tpending,
            "move_refs": move_refs,
            "hmove_refs": hmove_refs,
            "shop_base": shop_base,
            "shop_cards": shop_cards,
            "shop_refs": shop_refs,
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
            kl = v3_policy._sell_prior_kl(z_eff, obs, real, pi0)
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

        # Move entry logits MUST ALWAYS receive exact zero gradient (both anchored & unanchored)!
        assert grad_ana[jm_a] == 0.0
        assert grad_ana[hm_a] == 0.0

        eligible = in_shop and (n_jokers >= 5) and (not is_mv_sub) and (not is_tarot_sub) and (n_sell > 0) and (n_other > 0)
        with th.no_grad():
            z_eff_chk = v3_policy._apply_move_anchors(
                th.tensor(z_np, dtype=th.float64), obs, legal, jmove_anchor=jmove_anc, hmove_anchor=hmove_anc
            )
            kl_chk, act_chk = v3_policy._sell_prior_kl(z_eff_chk, obs, real, pi0, return_active=True)
            assert bool(act_chk[0].item()) is eligible
            assert abs(float(kl_chk.sum().item()) - float(loss.item()) / kappa) < 1e-13
        if not eligible:
            assert float(loss.item()) == 0.0
            assert float(np.max(np.abs(grad_ana))) == 0.0
            gated_off_checked += 1
        else:
            if ci % 5 == 0:
                # Extreme starvation: sum_{a in S} grad_a == -kappa * pi0, sum_{a in O} grad_a == +kappa * pi0
                assert abs(float(np.sum(grad_ana[:n_sell])) - (-kappa * pi0)) < 1e-8
                assert abs(float(np.sum(grad_ana[4 : 4 + n_other])) - (+kappa * pi0)) < 1e-8
                starved_checked += 1
            elif ci % 5 == 1:
                assert float(loss.item()) > 0.0
                assert float(np.sum(grad_ana[:n_sell])) < 0.0
                assert float(np.sum(grad_ana[4 : 4 + n_other])) > 0.0
                below_checked += 1
            elif ci % 5 in (2, 3):
                assert float(loss.item()) == 0.0
                assert float(np.max(np.abs(grad_ana))) == 0.0
                above_checked += 1

    assert max_abs_err < 1e-11, f"Float64 sell-floor finite-diff max_abs_err={max_abs_err:.3e}"
    assert starved_checked >= 15
    assert below_checked >= 15
    assert above_checked >= 30
    assert gated_off_checked >= 50

    # Explicit C^1 boundary continuity test at exact delta_S == logit(pi0)
    pi0 = 0.02
    thresh = math.log(pi0 / (1.0 - pi0))
    obs_b = {
        "global": th.tensor([[0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]], dtype=th.float64),
        "entity_counts": th.tensor([[0.0, 5.0, 0.0, 0.0, 0.0]], dtype=th.float64),
        "pending": th.tensor([[1.0] + [0.0] * 15], dtype=th.float64),
        "hand_pending": th.tensor([[1.0] + [0.0] * 15], dtype=th.float64),
        "tarot_pending": th.zeros((1, 8), dtype=th.float64),
        "shop_base": th.zeros((1, 2, 63), dtype=th.float64),
        "shop_cards": th.zeros((1, 1, 15), dtype=th.float64),
        "shop_refs": th.zeros((1, 8, 4), dtype=th.float64),
    }
    obs_b["shop_base"][0, 0, shop_head.SELL_COL] = 1.0
    obs_b["shop_refs"][0, 0, 0] = 1.0
    obs_b["shop_refs"][0, 1, 0] = 2.0
    real_b = th.zeros((1, 8), dtype=th.bool)
    real_b[0, 0] = True
    real_b[0, 1] = True
    for offset in (-1e-7, 0.0, +1e-7):
        zb = th.zeros((1, 8), dtype=th.float64, requires_grad=True)
        with th.no_grad():
            zb[0, 0] = thresh + offset
        lv = v3_policy._sell_prior_kl(zb, obs_b, real_b, pi0).sum()
        if lv.requires_grad:
            lv.backward()
            gs = float(zb.grad[0, 0].item())
        else:
            gs = 0.0
        assert abs(float(lv.item())) < 1e-14
        assert abs(gs) < 1e-8
        if offset >= 0.0:
            assert float(lv.item()) == 0.0 and gs == 0.0


def _inject_full_board_shop_rows(buf: v3_buffer.V3RolloutBuffer) -> None:
    """Inject realistic full-board shop rows (some below floor, some above floor) plus
    non-full shop rows and tarot-substep rows into a real rollout buffer so Metal & PyTorch
    parity tests unconditionally exercise every sell-floor branch."""
    obs = buf.observations
    masks = buf.action_masks
    n_steps, n_envs = obs["global"].shape[:2]
    assert n_steps >= 16 and n_envs >= 2
    sell_col = int(shop_head.SELL_COL)

    for idx_t in range(4, 16):
        for e in range(n_envs):
            # Clean top-level shop decision
            obs["global"][idx_t, e, :] = 0.0
            obs["global"][idx_t, e, shop_head.G_PHASE_SHOP] = 1.0
            obs["pending"][idx_t, e, :] = 0.0
            obs["pending"][idx_t, e, 0] = 1.0
            obs["hand_pending"][idx_t, e, :] = 0.0
            obs["hand_pending"][idx_t, e, 0] = 1.0
            obs["tarot_pending"][idx_t, e, :] = 0.0

            # Mix: jokers=5 (full, idx 4..11), jokers=6 (full, idx 12..13), jokers=4 (non-full, idx 14), tarot_sub (idx 15)
            if idx_t <= 11:
                obs["entity_counts"][idx_t, e, shop_head.E_JOKER] = 5.0
            elif idx_t <= 13:
                obs["entity_counts"][idx_t, e, shop_head.E_JOKER] = 6.0
            elif idx_t == 14:
                obs["entity_counts"][idx_t, e, shop_head.E_JOKER] = 4.0
            else:
                obs["entity_counts"][idx_t, e, shop_head.E_JOKER] = 5.0
                obs["tarot_pending"][idx_t, e, 0] = 1.0

            # Populate shop_base: row 0 = SellJoker (low feature scale so below floor for idx 4..9),
            # row 1 = SellJoker (high feature scale so above floor for idx 10..11),
            # row 2 = non-sell shop action (BuyCard/EndShop).
            obs["shop_base"][idx_t, e, :, :] = 0.0
            obs["shop_base"][idx_t, e, 0, sell_col] = 1.0
            obs["shop_base"][idx_t, e, 0, 20] = -2.0  # drives negative logit when paired with shop_row weights
            obs["shop_base"][idx_t, e, 1, sell_col] = 1.0
            obs["shop_base"][idx_t, e, 1, 20] = +2.5  # drives positive logit
            obs["shop_base"][idx_t, e, 2, sell_col] = 0.0
            obs["shop_base"][idx_t, e, 2, 21] = +1.0

            obs["shop_refs"][idx_t, e, :, :] = 0
            masks[idx_t, e, :] = False
            # Actions 500, 501 = SellJoker; actions 510, 511, 512 = non-sell real shop actions
            sell_base = 1 if idx_t < 10 else 2
            obs["shop_refs"][idx_t, e, 500, 0] = sell_base
            obs["shop_refs"][idx_t, e, 501, 0] = sell_base
            obs["shop_refs"][idx_t, e, 510, 0] = 3
            obs["shop_refs"][idx_t, e, 511, 0] = 3
            obs["shop_refs"][idx_t, e, 512, 0] = 3
            masks[idx_t, e, [500, 501, 510, 511, 512]] = True

            # Add legal MoveJoker entry at action 2200 to verify zero cross-coupling with move entries
            obs["move_refs"][idx_t, e, :, :] = 0.0
            obs["move_refs"][idx_t, e, 0, 0] = 1.0
            obs["move_refs"][idx_t, e, 0, 1] = 2200.0
            masks[idx_t, e, 2200] = True
            obs["hmove_refs"][idx_t, e, :, :] = 0.0

            # Pick a valid legal action for this step
            buf.actions[idx_t, e, 0] = 510.0


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
@pytest.mark.parametrize(
    "cfg",
    [
        dict(name="sell_plus_move_anchored", jmove_anchor=True, hmove_anchor=True, mp_coef=0.04, sp_coef=0.04, sp=0.02),
        dict(name="sell_plus_move_unanchored", jmove_anchor=False, hmove_anchor=False, mp_coef=0.04, sp_coef=0.04, sp=0.02),
        dict(name="sell_only_no_move_prior", jmove_anchor=True, hmove_anchor=True, mp_coef=0.0, sp_coef=0.04, sp=0.05),
        dict(name="sell_off_zero_ulp", jmove_anchor=True, hmove_anchor=True, mp_coef=0.04, sp_coef=0.0, sp=0.0),
    ],
    ids=lambda c: c["name"],
)
def test_sell_floor_metal_fp32_parity_and_na(cfg: dict):
    """Real Metal FP32 vs PyTorch CPU parity (< 5e-6 across all 52 slices, fused & unfused)
    with explicit below-floor and above-floor full-board shop rows."""
    from native_vec_env import NativeVecEnv
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("Metal trainer unavailable on this host")

    env = NativeVecEnv(["SELLP0", "SELLP1", "SELLP2", "SELLP3"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "slot_act": "silu",
            "slot_center": True,
            "hmove_anchor": cfg["hmove_anchor"],
            "hmove_init_bias": -4.0,
            "jmove_anchor": cfg["jmove_anchor"],
            "jmove_init_bias": -3.0,
            "move_phase_bias": True,
            "compact_actor": True,
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=32,
            batch_size=64,
            n_epochs=1,
            seed=123,
            device="cpu",
            policy_kwargs=pkw,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.995,
            substep_lambda=0.95,
        )
        # Shape shop_row / shop_out so sell_base=1 sits strongly below floor (p_S < 0.005)
        # and sell_base=2 sits well above floor (p_S > 0.30)!
        with th.no_grad():
            model.policy.shop_row.weight[:, 20].fill_(1.2)
            model.policy.shop_row.weight[:, 21].fill_(0.8)
            model.policy.shop_mid.weight.copy_(th.eye(model.policy.shop_mid.weight.shape[0]) * 0.5)
            model.policy.shop_out.weight.fill_(0.35)
            model.policy.shop_out.bias.fill_(0.0)
            model.policy.move_out.bias.fill_(-3.5)
            model.policy.hmove_out.bias.fill_(-4.5)
            th.nn.init.normal_(model.policy.move_out.weight, std=0.2)
            th.nn.init.normal_(model.policy.hmove_out.weight, std=0.2)
        model.policy.set_training_mode(False)

        obs = env.reset()
        buf = model.rollout_buffer
        buf.reset()
        ep_starts = np.ones(4, dtype=bool)
        for _ in range(32):
            masks = env.action_masks()
            ot = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                actions, vals, lps = model.policy(ot, action_masks=masks)
            nobs, rew, done, _ = env.step(actions.numpy())
            buf.add(obs, actions.numpy(), rew, ep_starts, vals, lps, action_masks=masks)
            obs, ep_starts = nobs, done

        _inject_full_board_shop_rows(buf)
        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)

        for tkl in (None, 100.0):
            pol_pt = copy.deepcopy(model.policy)
            pol_mt = copy.deepcopy(model.policy)
            pol_pt.set_training_mode(True)
            pol_pt._move_prior_coef = cfg["mp_coef"]
            pol_pt._move_prior_mode = "floor"
            pol_pt._jm_prior = 0.01 if cfg["mp_coef"] > 0 else 0.0
            pol_pt._hm_prior = 0.005 if cfg["mp_coef"] > 0 else 0.0
            pol_pt._sell_prior_coef = cfg["sp_coef"]
            pol_pt._sell_prior = cfg["sp"]

            np.random.seed(777)
            pt_prior_kl = 0.0
            pt_sell_kl = 0.0
            pt_sell_elig_frac = 0.0
            pt_sell_kl_elig = 0.0
            pt_total_loss = 0.0
            for batch in buf.get(128):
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
                if cfg["mp_coef"] > 0.0 and pol_pt._last_move_prior_kl is not None:
                    pk = pol_pt._last_move_prior_kl.mean()
                    pt_prior_kl = float(pk.item())
                    loss = loss + cfg["mp_coef"] * pk
                if cfg["sp_coef"] > 0.0 and pol_pt._last_sell_prior_kl is not None:
                    sk = pol_pt._last_sell_prior_kl.mean()
                    pt_sell_kl = float(sk.item())
                    act_t = pol_pt._last_sell_prior_active
                    assert act_t is not None
                    n_elig = int(act_t.sum().item())
                    pt_sell_elig_frac = float(n_elig) / float(len(act_t))
                    pt_sell_kl_elig = float(pol_pt._last_sell_prior_kl.sum().item()) / float(n_elig) if n_elig > 0 else 0.0
                    # Verify BOTH below-floor (kl > 0) and above-floor (kl == 0) rows existed!
                    assert int((pol_pt._last_sell_prior_kl > 0.0).sum().item()) >= 8
                    assert int((pol_pt._last_sell_prior_kl == 0.0).sum().item()) >= 8
                    assert n_elig >= 16 and pt_sell_kl_elig > pt_sell_kl
                    loss = loss + cfg["sp_coef"] * sk
                pt_total_loss = float(loss.item())
                pol_pt.optimizer.zero_grad()
                loss.backward()
                th.nn.utils.clip_grad_norm_(pol_pt.parameters(), 0.5)
                pol_pt.optimizer.step()
                break

            if cfg["sp_coef"] > 0.0:
                assert pt_sell_kl > 1e-4, f"Expected active sell_prior_kl > 1e-4, got {pt_sell_kl}"
            else:
                assert pt_sell_kl == 0.0

            np.random.seed(777)
            mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
            mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
            res_mt = mt.train_epochs(
                buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                target_kl=tkl, jm_move_scale=1.0,
                move_prior_coef=cfg["mp_coef"],
                jm_prior=0.01 if cfg["mp_coef"] > 0 else 0.0,
                hm_prior=0.005 if cfg["mp_coef"] > 0 else 0.0,
                move_prior_mode="floor",
                sell_prior_coef=cfg["sp_coef"],
                sell_prior=cfg["sp"],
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
            mt_sell_kl = float(res_mt["sell_prior_kls"][0]) if res_mt["sell_prior_kls"] else 0.0
            mt_sell_elig_frac = float(res_mt["sell_prior_elig_fracs"][0]) if res_mt["sell_prior_elig_fracs"] else 0.0
            mt_sell_kl_elig = float(res_mt["sell_prior_kl_eligs"][0]) if res_mt["sell_prior_kl_eligs"] else 0.0
            mt_total_loss = float(res_mt["loss_val"])
            assert abs(mt_prior_kl - pt_prior_kl) < 1e-5, f"prior_kl mismatch: {mt_prior_kl} vs {pt_prior_kl}"
            assert abs(mt_sell_kl - pt_sell_kl) < 1e-5, f"sell_prior_kl mismatch: {mt_sell_kl} vs {pt_sell_kl}"
            assert abs(mt_sell_elig_frac - pt_sell_elig_frac) < 1e-6, f"sell_elig_frac mismatch: {mt_sell_elig_frac} vs {pt_sell_elig_frac}"
            assert abs(mt_sell_kl_elig - pt_sell_kl_elig) < 1e-5, f"sell_kl_elig mismatch: {mt_sell_kl_elig} vs {pt_sell_kl_elig}"
            assert abs(mt_total_loss - pt_total_loss) < 1e-4, f"total_loss mismatch: {mt_total_loss} vs {pt_total_loss}"

        # Bit-identical 0.0 ULP check when sell_prior_coef == 0
        if cfg["sp_coef"] == 0.0:
            pol_a = copy.deepcopy(model.policy)
            pol_b = copy.deepcopy(model.policy)
            for pol_x, sp_val in ((pol_a, 0.0), (pol_b, 0.02)):
                np.random.seed(999)
                mtx = v3_metal_train.V3MetalTrainer(pol_x, fast_tanh=False, fast_silu=False, metal_na=False)
                mtx.set_lr(3e-4)
                resx = mtx.train_epochs(
                    buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                    ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                    target_kl=None, jm_move_scale=1.0,
                    move_prior_coef=cfg["mp_coef"], jm_prior=0.01, hm_prior=0.005,
                    move_prior_mode="floor", sell_prior_coef=0.0, sell_prior=sp_val,
                )
                assert resx["sell_prior_kls"] == [0.0]
                assert resx["sell_prior_elig_fracs"] == [0.0]
                assert resx["sell_prior_kl_eligs"] == [0.0]
            for (n, pa), (_, pb) in zip(pol_a.named_parameters(), pol_b.named_parameters()):
                assert th.equal(pa, pb), f"Non-zero ULP diff on {n} when sell_prior_coef=0"

        # Metal 4 NA finite check
        pol_na = copy.deepcopy(model.policy)
        mt_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=False, fast_silu=False, metal_na=True)
        mt_na.set_lr(3e-4)
        res_na = mt_na.train_epochs(
            buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
            target_kl=None, jm_move_scale=1.0,
            move_prior_coef=cfg["mp_coef"],
            jm_prior=0.01 if cfg["mp_coef"] > 0 else 0.0,
            hm_prior=0.005 if cfg["mp_coef"] > 0 else 0.0,
            move_prior_mode="floor",
            sell_prior_coef=cfg["sp_coef"],
            sell_prior=cfg["sp"],
        )
        mt_na.sync_weights_to_cpu()
        assert all(np.isfinite(x) for x in res_na["sell_prior_kls"] + res_na["pg_losses"] + res_na["value_losses"])
        for n, p in pol_na.named_parameters():
            assert th.isfinite(p).all(), f"Non-finite NA param {n}"
    finally:
        env.close()


def test_sell_floor_cli_schedules_and_eval_args():
    """Verify CLI parser, check_v3_args validation, Schedules config, fork flags, and v3_eval.TRAIN_ARGS."""
    p = tpb.build_parser()
    base = [
        "--policy", "v3", "--native", "--obs-version", "v3", "--honest-menu", "--discard-menu",
        "--shop-actions", "--actions", "2304", "--reward", "v3", "--shop-visit-cap", "30",
        "--joker-moves", "--tarot-steps", "--hand-moves", "--compact-actor",
        "--move-prior-coef", "0.04", "--move-prior-mode", "floor",
        "--jm-prior", "0.01", "--hm-prior", "0.005",
        "--sell-prior-coef", "0.04", "--sell-prior", "0.02",
        "--n-envs", "16", "--n-steps", "512", "--batch-size", "1024",
        "--timesteps", "50000000", "--schedule-steps", "300000000",
        "--lr", "3e-4", "--lr-schedule", "linear", "--lr-final", "3e-5",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
        "--ent-schedule-steps", "100000000",
        "--run-name", "test_sell_floor", "--seed", "4", "--seed-in-prefix",
    ]
    args = p.parse_args(base)
    tpb.check_args(p, args)
    tpb.check_v3_args(p, args)
    assert tpb.sell_prior_coef_val(args) == pytest.approx(0.04)
    assert tpb.sell_prior_val(args) == pytest.approx(0.02)

    sched = v3_train.schedules_of(args)
    assert sched.sell_prior_coef_at(0) == pytest.approx(0.04)
    assert sched.sell_prior_coef_at(50_000_000) == pytest.approx(0.04)
    cfg = sched.config()
    assert cfg["sell_prior_coef"] == pytest.approx(0.04)
    assert cfg["sell_prior"] == pytest.approx(0.02)

    # Absent sell-prior omits keys cleanly from Schedules.config()
    base_off = [x for x in base if x not in ("--sell-prior-coef", "--sell-prior")]
    # Remove the values 0.04 and 0.02 that belonged to sell-prior flags cleanly
    idx_sc = base.index("--sell-prior-coef")
    args_off = p.parse_args(base[:idx_sc] + base[idx_sc + 4 :])
    tpb.check_v3_args(p, args_off)
    cfg_off = v3_train.schedules_of(args_off).config()
    assert "sell_prior_coef" not in cfg_off and "sell_prior" not in cfg_off

    # Invalid flag combinations rejected loudly
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base[:idx_sc] + ["--sell-prior", "0.02"] + base[idx_sc + 4 :]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base[:idx_sc] + ["--sell-prior-coef", "0.04", "--sell-prior", "0.0"] + base[idx_sc + 4 :]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base[:idx_sc] + ["--sell-prior-coef", "0.04", "--sell-prior", "0.5"] + base[idx_sc + 4 :]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base[:idx_sc] + ["--sell-prior-coef", "-0.01"] + base[idx_sc + 4 :]))

    assert "sell_prior_coef" in tpb.V3_ONLY and "sell_prior" in tpb.V3_ONLY
    assert "sell_prior_coef" in tpb.V3_FORK_VARYING and "sell_prior" in tpb.V3_FORK_VARYING
    assert "sell_prior_coef" in v3_eval.TRAIN_ARGS and "sell_prior" in v3_eval.TRAIN_ARGS
    for k in ("sell_prior_schedule", "sell_prior_final", "sell_prior_schedule_steps"):
        assert k in tpb.V3_ONLY and k in tpb.V3_FORK_VARYING and k in v3_eval.TRAIN_ARGS

    # Linear annealing schedule (separate horizon + fallback to --schedule-steps)
    ann_linear = base + [
        "--sell-prior-schedule", "linear", "--sell-prior-final", "0.0", "--sell-prior-schedule-steps", "30000000",
    ]
    args_lin = p.parse_args(ann_linear)
    tpb.check_args(p, args_lin)
    tpb.check_v3_args(p, args_lin)
    sched_lin = v3_train.schedules_of(args_lin)
    assert sched_lin.sell_prior_coef_at(0) == pytest.approx(0.04)
    assert sched_lin.sell_prior_coef_at(15_000_000) == pytest.approx(0.02)
    assert sched_lin.sell_prior_coef_at(30_000_000) == pytest.approx(0.0)
    assert sched_lin.sell_prior_coef_at(50_000_000) == pytest.approx(0.0)
    cfg_lin = sched_lin.config()
    assert cfg_lin["sell_prior_kind"] == "linear"
    assert cfg_lin["sell_prior_final"] == pytest.approx(0.0)
    assert cfg_lin["sell_prior_steps"] == 30_000_000

    # Cosine annealing falling back to --schedule-steps (300M)
    ann_cos = base + ["--sell-prior-schedule", "cosine", "--sell-prior-final", "0.0"]
    args_cos = p.parse_args(ann_cos)
    tpb.check_v3_args(p, args_cos)
    sched_cos = v3_train.schedules_of(args_cos)
    assert sched_cos.sell_prior_coef_at(0) == pytest.approx(0.04)
    assert sched_cos.sell_prior_coef_at(150_000_000) == pytest.approx(0.02)
    assert sched_cos.sell_prior_coef_at(300_000_000) == pytest.approx(0.0)
    assert "sell_prior_steps" not in sched_cos.config()

    # Invalid schedule combinations rejected loudly
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base + ["--sell-prior-schedule", "linear"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base + ["--sell-prior-final", "0.0"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base + ["--sell-prior-schedule-steps", "30000000"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base + ["--sell-prior-schedule", "linear", "--sell-prior-final", "-0.01", "--sell-prior-schedule-steps", "30000000"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base + ["--sell-prior-schedule", "linear", "--sell-prior-final", "0.0", "--sell-prior-schedule-steps", "0"]))
    with pytest.raises(SystemExit):
        tpb.check_v3_args(p, p.parse_args(base[:idx_sc] + ["--sell-prior-schedule", "linear", "--sell-prior-final", "0.0"] + base[idx_sc + 4 :]))


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
@pytest.mark.parametrize("tw,hw", [(128, 64), (256, 128)])
def test_capacity_compact_3way_sell_floor_metal_amx_and_eval_parity(tw: int, hw: int):
    """Verify (256, 128) + compact_actor + 3-way stack + sell_prior across Metal FP32 (< 5e-6, fused & unfused,
    zero-eligible and active-eligible batches), Metal 4 NA, AMX rollout, and AMX eval (exact & --fast-amx)."""
    import v3_amx
    import v3_eval_amx
    from native_vec_env import NativeVecEnv
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("Metal trainer unavailable on this host")

    env = NativeVecEnv(["CAP0", "CAP1", "CAP2", "CAP3"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "net_arch": {"pi": [tw, tw], "vf": [tw, tw]},
            "head_width": hw,
            "slot_act": "silu",
            "slot_center": True,
            "hmove_anchor": True,
            "hmove_init_bias": -4.0,
            "jmove_anchor": True,
            "jmove_init_bias": -3.0,
            "move_phase_bias": True,
            "compact_actor": True,
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env,
            n_steps=32, batch_size=64, n_epochs=1, seed=42, device="cpu",
            policy_kwargs=pkw, rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.997, substep_lambda=0.95,
        )
        with th.no_grad():
            model.policy.action_net.bias.copy_(th.linspace(0.0, 20.0, 2304))
            model.policy.shop_row.weight[:, 20].fill_(1.2)
            model.policy.shop_row.weight[:, 21].fill_(0.8)
            model.policy.shop_mid.weight.copy_(th.eye(hw) * 0.5)
            model.policy.shop_out.weight.fill_(0.35)
            model.policy.shop_out.bias.fill_(0.0)
            model.policy.move_out.bias.fill_(-3.5)
            model.policy.hmove_out.bias.fill_(-4.5)
            th.nn.init.normal_(model.policy.move_out.weight, std=0.2)
            th.nn.init.normal_(model.policy.hmove_out.weight, std=0.2)
        model.policy.set_training_mode(False)

        obs = env.reset()
        buf = model.rollout_buffer
        buf.reset()
        ep_starts = np.ones(4, dtype=bool)
        for _ in range(32):
            masks = env.action_masks()
            ot = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                actions, vals, lps = model.policy(ot, action_masks=masks)
            nobs, rew, done, _ = env.step(actions.numpy())
            buf.add(obs, actions.numpy(), rew, ep_starts, vals, lps, action_masks=masks)
            obs, ep_starts = nobs, done

        # Snapshot real rollout rows (distinct logits -> 0 ties) before injecting synthetic rows
        obs_real = {}
        for k, v in buf.observations.items():
            arr = v[0:16, 0].copy()
            if k in model.policy.menu_keys and arr.shape[-1] < 2304:
                padded = np.zeros((*arr.shape[:-1], 2304), dtype=arr.dtype)
                padded[..., : arr.shape[-1]] = arr
                arr = padded
            obs_real[k] = arr
        masks_real = buf.action_masks[0:16, 0].copy()

        # 1. Zero-eligible-row safety check (initial deal has 0 jokers -> 0 eligible rows -> finite 0.0!)
        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)
        pol_zero = copy.deepcopy(model.policy)
        mt_z = v3_metal_train.V3MetalTrainer(pol_zero, fast_tanh=False, fast_silu=False, metal_na=False)
        mt_z.set_lr(3e-4)
        res_z = mt_z.train_epochs(
            buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
            target_kl=None, jm_move_scale=1.0,
            move_prior_coef=0.04, jm_prior=0.01, hm_prior=0.005, move_prior_mode="floor",
            sell_prior_coef=0.04, sell_prior=0.02,
        )
        assert res_z["sell_prior_elig_fracs"] == [0.0]
        assert res_z["sell_prior_kl_eligs"] == [0.0]
        assert res_z["sell_prior_kls"] == [0.0]

        # 2. Inject full-board shop rows and check Metal FP32 vs PyTorch CPU (< 5e-6, fused & unfused)
        _inject_full_board_shop_rows(buf)
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)
        for tkl in (None, 100.0):
            pol_pt = copy.deepcopy(model.policy)
            pol_mt = copy.deepcopy(model.policy)
            pol_pt.set_training_mode(True)
            pol_pt._move_prior_coef = 0.04
            pol_pt._move_prior_mode = "floor"
            pol_pt._jm_prior = 0.01
            pol_pt._hm_prior = 0.005
            pol_pt._sell_prior_coef = 0.04
            pol_pt._sell_prior = 0.02
            np.random.seed(515)
            for batch in buf.get(128):
                obs_b = {k: v for k, v in batch.observations.items()}
                vals, lp, ent = pol_pt.evaluate_actions(obs_b, batch.actions.long().flatten(), action_masks=batch.action_masks)
                adv = (batch.advantages - batch.advantages.mean()) / (batch.advantages.std() + 1e-8)
                ratio = th.exp(lp - batch.old_log_prob)
                pg = -th.min(adv * ratio, adv * th.clamp(ratio, 0.8, 1.2)).mean()
                vf = th.nn.functional.mse_loss(batch.returns, vals.flatten())
                pk = pol_pt._last_move_prior_kl.mean()
                sk = pol_pt._last_sell_prior_kl.mean()
                act_t = pol_pt._last_sell_prior_active
                pt_ef = float(act_t.float().mean().item())
                pt_ke = float(pol_pt._last_sell_prior_kl.sum().item()) / float(act_t.sum().item())
                loss = pg - 0.005 * ent.mean() + 0.5 * vf + 0.04 * pk + 0.04 * sk
                pol_pt.optimizer.zero_grad()
                loss.backward()
                th.nn.utils.clip_grad_norm_(pol_pt.parameters(), 0.5)
                pol_pt.optimizer.step()
                break
            np.random.seed(515)
            mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
            mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
            res_mt = mt.train_epochs(
                buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                target_kl=tkl, jm_move_scale=1.0,
                move_prior_coef=0.04, jm_prior=0.01, hm_prior=0.005, move_prior_mode="floor",
                sell_prior_coef=0.04, sell_prior=0.02,
            )
            mt.sync_weights_to_cpu()
            worst = max(float((pa - pb).abs().max().item()) for pa, pb in zip(pol_pt.parameters(), pol_mt.parameters()))
            assert worst < 5e-6, f"Metal FP32 mismatch ({tw}/{hw}, tkl={tkl}): {worst:.3e}"
            assert abs(float(res_mt["sell_prior_elig_fracs"][0]) - pt_ef) < 1e-6
            assert abs(float(res_mt["sell_prior_kl_eligs"][0]) - pt_ke) < 1e-5

        # 3. Metal 4 NA finite check
        pol_na = copy.deepcopy(model.policy)
        mt_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=False, fast_silu=False, metal_na=True)
        mt_na.set_lr(3e-4)
        res_na = mt_na.train_epochs(
            buf, batch_size=128, n_epochs=1, clip_range=0.2, clip_range_vf=None,
            ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
            target_kl=None, jm_move_scale=1.0,
            move_prior_coef=0.04, jm_prior=0.01, hm_prior=0.005, move_prior_mode="floor",
            sell_prior_coef=0.04, sell_prior=0.02,
        )
        mt_na.sync_weights_to_cpu()
        assert all(np.isfinite(x) for x in res_na["sell_prior_kls"] + res_na["sell_prior_elig_fracs"] + res_na["sell_prior_kl_eligs"])
        for n, p in pol_na.named_parameters():
            assert th.isfinite(p).all(), f"Non-finite NA param {n}"

        # 4. AMX rollout & AMX eval (exact + --fast-amx) parity on real + injected rows: 0 mismatches, 0 fallbacks on real rows
        pol = model.policy
        pol.eval()
        obs_b = {}
        for k, v in buf.observations.items():
            arr = v[0:16, 0].copy()
            if k in pol.menu_keys and arr.shape[-1] < 2304:
                padded = np.zeros((*arr.shape[:-1], 2304), dtype=arr.dtype)
                padded[..., : arr.shape[-1]] = arr
                arr = padded
            obs_b[k] = arr
        masks_b = buf.action_masks[0:16, 0].copy()
        obs_t = {k: th.as_tensor(v) for k, v in obs_b.items()}
        masks_t = th.as_tensor(masks_b)
        with th.no_grad():
            greedy_real_pt = pol.get_distribution(
                {k: th.as_tensor(v) for k, v in obs_real.items()},
                action_masks=th.as_tensor(masks_real),
            ).mode().numpy()
            dist_pt = pol.get_distribution(obs_t, action_masks=masks_t)
            vals_pt = pol.predict_values(obs_t).squeeze(-1).numpy()
            greedy_pt = dist_pt.mode().numpy()
        assert v3_amx.can_use_amx_actor(pol, buf)
        actor = v3_amx.AMXRolloutActor(pol, fast_tanh=False, fast_silu=False)
        vals_amx = actor.predict_values(obs_b).squeeze(-1).numpy()
        assert float(np.max(np.abs(vals_amx - vals_pt))) < 1e-4
        acts_amx, vals_f, logp_amx = actor.forward_rollout_np(obs_b, masks_b)[:3]
        vals_f_np = vals_f.squeeze(-1).numpy() if hasattr(vals_f, "numpy") else np.asarray(vals_f).reshape(-1)
        logp_amx_np = logp_amx.numpy() if hasattr(logp_amx, "numpy") else np.asarray(logp_amx)
        logp_pt = dist_pt.log_prob(th.as_tensor(acts_amx)).detach().numpy()
        assert float(np.max(np.abs(vals_f_np - vals_pt))) < 1e-4
        assert float(np.max(np.abs(logp_amx_np - logp_pt))) < 1e-4

        assert v3_eval_amx.can_use_eval_amx(model)
        for fast_amx in (False, True):
            ev_real = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_amx)
            for i in range(len(greedy_real_pt)):
                o_i = {k: v[i] for k, v in obs_real.items()}
                a_ev = ev_real.predict_one(o_i, masks_real[i])
                assert int(a_ev) == int(greedy_real_pt[i]), f"real eval mismatch ({tw}/{hw}, fast_amx={fast_amx}, i={i})"
            assert ev_real.fallback_count == 0, f"unexpected real eval fallbacks ({tw}/{hw}, fast_amx={fast_amx}): {ev_real.fallback_count}"
            ev_inj = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_amx)
            for i in range(len(greedy_pt)):
                o_i = {k: v[i] for k, v in obs_b.items()}
                a_ev = ev_inj.predict_one(o_i, masks_b[i])
                a_ref = int(model.predict(o_i, action_masks=masks_b[i], deterministic=True)[0])
                assert int(a_ev) == a_ref, f"injected eval mismatch ({tw}/{hw}, fast_amx={fast_amx}, i={i})"

        # 5. V3MaskablePPO.train() CPU vs Metal logging parity for eligible-row diagnostics
        from stable_baselines3.common.logger import configure as sb3_configure
        logged = {}
        for use_mps in (False, True):
            m_cmp = v3_buffer.V3MaskablePPO(
                v3_policy.V3Policy, env,
                n_steps=32, batch_size=128, n_epochs=1, seed=42, device="cpu",
                policy_kwargs=pkw, rollout_buffer_class=v3_buffer.V3RolloutBuffer,
                mps_hybrid=use_mps, amx_actor=use_mps,
                substep_gamma=0.997, substep_lambda=0.95,
            )
            m_cmp.policy.load_state_dict(copy.deepcopy(model.policy.state_dict()))
            m_cmp.policy._balatro_force_metal_na = False
            m_cmp.policy._balatro_force_metal_fast_silu = False
            m_cmp.policy._balatro_force_metal_fast_tanh = False
            m_cmp.policy._move_prior_coef = 0.04
            m_cmp.policy._move_prior_mode = "floor"
            m_cmp.policy._jm_prior = 0.01
            m_cmp.policy._hm_prior = 0.005
            m_cmp.policy._sell_prior_coef = 0.04
            m_cmp.policy._sell_prior = 0.02
            m_cmp.rollout_buffer = copy.deepcopy(buf)
            m_cmp.set_logger(sb3_configure(None, []))
            np.random.seed(616)
            m_cmp.train()
            logged[use_mps] = dict(m_cmp.logger.name_to_value)
        for key in ("train/sell_prior_kl", "train/sell_prior_eligible_frac", "train/sell_prior_kl_eligible", "train/sell_prior_coef"):
            assert key in logged[False] and key in logged[True]
            assert abs(float(logged[False][key]) - float(logged[True][key])) < 1e-5, f"log mismatch on {key}: CPU={logged[False][key]} vs Metal={logged[True][key]}"
        assert float(logged[True]["train/sell_prior_eligible_frac"]) > 0.2
        assert float(logged[True]["train/sell_prior_kl_eligible"]) > float(logged[True]["train/sell_prior_kl"])
    finally:
        env.close()


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
@pytest.mark.parametrize("sp_coef,tw,hw", [(0.0, 128, 64), (0.04, 128, 64), (0.04, 256, 128)])
def test_sell_floor_hybrid_ppo_train_end_to_end(sp_coef: float, tw: int, hw: int):
    """End-to-end V3MaskablePPO.learn() through V3MPSHybridTrainer (catches wrapper signature & logging mismatches)."""
    from native_vec_env import NativeVecEnv
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("Metal trainer unavailable on this host")

    env = NativeVecEnv(["SELLHYB0", "SELLHYB1"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "net_arch": {"pi": [tw, tw], "vf": [tw, tw]},
            "head_width": hw,
            "slot_act": "silu",
            "slot_center": True,
            "hmove_anchor": True,
            "hmove_init_bias": -4.0,
            "jmove_anchor": True,
            "jmove_init_bias": -3.0,
            "move_phase_bias": True,
            "compact_actor": True,
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=32,
            batch_size=32,
            n_epochs=1,
            seed=7,
            device="cpu",
            policy_kwargs=pkw,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            mps_hybrid=True,
            amx_actor=True,
            substep_gamma=0.997,
            substep_lambda=0.95,
        )
        model.policy._move_prior_coef = 0.04
        model.policy._move_prior_mode = "floor"
        model.policy._jm_prior = 0.01
        model.policy._hm_prior = 0.005
        model.policy._sell_prior_coef = sp_coef
        model.policy._sell_prior = 0.02 if sp_coef > 0.0 else 0.0
        model.learn(total_timesteps=64, progress_bar=False)
        vals = model.logger.name_to_value
        if sp_coef > 0.0:
            assert "train/sell_prior_kl" in vals
            assert "train/sell_prior_eligible_frac" in vals
            assert "train/sell_prior_kl_eligible" in vals
            assert vals["train/sell_prior_coef"] == pytest.approx(sp_coef)
            # Anneal to 0.0 and verify train/sell_prior_coef logs 0.0 cleanly
            model.policy._sell_prior_coef = 0.0
            model.learn(total_timesteps=64, reset_num_timesteps=False, progress_bar=False)
            assert model.logger.name_to_value["train/sell_prior_coef"] == pytest.approx(0.0)
        for name, p in model.policy.named_parameters():
            assert th.isfinite(p).all(), f"Non-finite parameter {name}"
    finally:
        env.close()


@pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")
def test_sell_floor_without_move_heads_retires_hybrid_cleanly(tmp_path: Path):
    """Regression (Astra pre-launch blocker): sell_prior_coef > 0 without move/tarot heads must
    retire the MPS hybrid trainer before CPU fallback so save() and annealing to 0.0 never
    overwrite CPU progress with stale GPU weights."""
    from native_vec_env import NativeVecEnv
    if not v3_metal_train.metal_train_available(check_env=False):
        pytest.skip("Metal trainer unavailable on this host")

    base_env_cfg = dict(V3_SYNERGY, joker_moves=False, tarot_steps=False, hand_moves=False, threads=2)
    env = NativeVecEnv(["NOMV0", "NOMV1"], **base_env_cfg)
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=32,
            batch_size=32,
            n_epochs=1,
            seed=11,
            device="cpu",
            policy_kwargs={"slot_act": "silu", "compact_actor": True},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            mps_hybrid=True,
            amx_actor=True,
        )
        init_sd = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}
        model.policy._sell_prior_coef = 0.04
        model.policy._sell_prior = 0.02
        model.learn(total_timesteps=64, progress_bar=False)
        assert model._mps_trainer is None
        assert model._mps_retired is True
        assert model.mps_hybrid is False
        after_cpu_sd = {k: v.detach().clone() for k, v in model.policy.state_dict().items()}
        assert any(not th.equal(init_sd[k], after_cpu_sd[k]) for k in init_sd)

        # save() must keep CPU weights intact (not overwrite from stale GPU buffer)
        zp = tmp_path / "nomv_check.zip"
        model.save(zp)
        for k in init_sd:
            assert th.equal(after_cpu_sd[k], model.policy.state_dict()[k])

        # Annealing sell_prior_coef -> 0.0 must continue on CPU without resurrecting stale GPU weights
        model.policy._sell_prior_coef = 0.0
        model.learn(total_timesteps=64, reset_num_timesteps=False, progress_bar=False)
        assert model._mps_trainer is None
        assert model._mps_retired is True
        assert model.logger.name_to_value["train/sell_prior_coef"] == pytest.approx(0.0)
    finally:
        env.close()
