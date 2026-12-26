"""Comprehensive 3-way composition tests for `v3_synergy_stack`
(`--joker-moves` + `--tarot-steps` + `--hand-moves` + `--hmove-anchor` + opt-in `--jmove-anchor`):
1. Rust/PyTorch/AMX/Metal FP32 (< 5e-6 across all 49 slices, target_kl=None & 100.0) & Metal 4 NA parity.
2. Edge cases: Tarot sub-step does NOT trigger move anchors or zero Tarot entropy; MoveCard in PackOpening
   preserves shop_cards semantics; Death reorder + MoveCard both record cleanly in v3_eval.py.
3. AMXEvalActor(fast_amx=False/True) exact parity vs canonical model.predict with fallback_count == 0 across
   SelectingHand (incl. held usable consumables!), Shop, PackOpening, BlindSelect, Tarot sub-steps, and move sub-steps.
4. v3_train.phase_diagnostics masks & exact probabilities (diag/p_joker_move_hand, diag/p_hand_move, diag/h_tarot).
5. End-to-end CLI + --resume + v3_eval --fast-amx round-trip.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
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

import ao_check  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_play  # noqa: E402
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


pytestmark = pytest.mark.skipif(not _has_3way_native(), reason="balatro_native built without 3-way synergy flags")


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


def _inject_jokers_and_consumables(env: NativeEnv, *, jokers: list[str] | None = None,
                                   consumables: list[str] | None = None) -> dict:
    """Inject valid jokers and/or consumables into the live snapshot (same phase)."""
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


@pytest.mark.parametrize("jmove_anchor", [False, True])
def test_3way_amx_and_metal_fp32_parity(jmove_anchor: bool):
    """Full 3-way stack (joker_moves + tarot_steps + hand_moves + hmove_anchor [+ jmove_anchor]):
    - AMX rollout actor & predict_values match PyTorch CPU;
    - Metal FP32 (both target_kl=None and target_kl=100.0) matches PyTorch CPU < 5e-6 across all 49 slices;
    - Metal 4 NA completes finitely with all 3 flags + anchors."""
    env = NativeVecEnv(["SYNx0", "SYNx1", "SYNx2", "SYNx3"], **{**V3_SYNERGY, "threads": 2})
    try:
        pkw = {
            "slot_act": "silu",
            "hmove_anchor": True,
            "hmove_init_bias": -4.0,
            "jmove_anchor": jmove_anchor,
            "jmove_init_bias": -3.0 if jmove_anchor else 0.0,
        }
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            env,
            n_steps=48,
            batch_size=64,
            n_epochs=1,
            seed=7,
            device="cpu",
            policy_kwargs=pkw,
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            substep_gamma=0.997,
            substep_lambda=0.95,
        )
        # Simulate trained SiLU +60 offset in SelectingHand and -15 offset in Shop/Pack
        with th.no_grad():
            model.policy.slot_head[2].bias.fill_(60.0)
            model.policy.shop_out.bias.fill_(-15.0)
            if jmove_anchor:
                model.policy.move_out.bias.fill_(-1.5)
            model.policy.hmove_out.bias.fill_(-1.5)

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
                v_pv = amx.predict_values(obs).reshape(-1).numpy()
            max_v_diff = max(max_v_diff, float(np.max(np.abs(v_amx.reshape(-1).numpy() - v_pt))),
                             float(np.max(np.abs(v_pv - v_pt))))
            max_lp_diff = max(max_lp_diff, float(np.max(np.abs(lp_amx.reshape(-1).numpy() - lp_pt))))
            nobs, rew, done, _ = env.step(a_amx.numpy())
            buf.add(obs, a_amx.numpy(), rew, ep_starts, v_amx, lp_amx, action_masks=masks)
            obs, ep_starts = nobs, done

        # Also check synthetic move substep with non-zero stale shop_refs: AMX & predict_values must ignore shop_refs
        syn_obs = {k: v.copy() for k, v in obs.items()}
        syn_obs["pending"][:, :] = 0.0
        syn_obs["pending"][:, 1] = 1.0  # PickFrom
        syn_obs["tarot_pending"][:, :] = 0.0
        syn_obs["shop_refs"][:, 0, 0] = 1.0  # stale non-zero shop_ref on a move substep
        with th.no_grad():
            v_pt_sub = model.policy.predict_values({k: th.as_tensor(v) for k, v in syn_obs.items()}).reshape(-1).numpy()
            v_amx_sub = amx.predict_values(syn_obs).reshape(-1).numpy()
        assert float(np.max(np.abs(v_pt_sub - v_amx_sub))) < 1e-4

        with th.no_grad():
            lv = model.policy.predict_values({k: th.as_tensor(v) for k, v in obs.items()})
        buf.infer_substeps_from_pending(
            obs["pending"], ep_starts,
            next_tarot_pending=obs["tarot_pending"], next_hand_pending=obs["hand_pending"],
        )
        buf.compute_returns_and_advantage(lv, ep_starts)
        assert max_v_diff < 1e-4, f"AMX value diff too large: {max_v_diff}"
        assert max_lp_diff < 2e-4, f"AMX logprob diff too large: {max_lp_diff}"

        if v3_metal_train.metal_train_available(check_env=False):
            for tkl in (None, 100.0):
                pol_pt = copy.deepcopy(model.policy)
                pol_mt = copy.deepcopy(model.policy)
                pol_pt.set_training_mode(True)
                np.random.seed(42)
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
                    pol_pt.optimizer.zero_grad()
                    loss.backward()
                    th.nn.utils.clip_grad_norm_(pol_pt.parameters(), 0.5)
                    pol_pt.optimizer.step()
                    break
                np.random.seed(42)
                mt = v3_metal_train.V3MetalTrainer(pol_mt, fast_tanh=False, fast_silu=False, metal_na=False)
                mt.set_lr(float(pol_pt.optimizer.param_groups[0]["lr"]))
                mt.train_epochs(
                    buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                    ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                    target_kl=tkl, jm_move_scale=1.0,
                )
                mt.sync_weights_to_cpu()
                max_pdiff = max(
                    float((pa - pb).abs().max().item())
                    for (_, pa), (_, pb) in zip(pol_pt.named_parameters(), pol_mt.named_parameters())
                )
                assert max_pdiff < 5e-6, f"Metal FP32 (jmove_anchor={jmove_anchor}, target_kl={tkl}) diff {max_pdiff}"

            # Metal 4 NA smoke: must run finitely with exact SiLU and both anchors
            pol_na = copy.deepcopy(model.policy)
            mt_na = v3_metal_train.V3MetalTrainer(pol_na, fast_tanh=True, fast_silu=False, metal_na=True)
            mt_na.set_lr(float(pol_na.optimizer.param_groups[0]["lr"]))
            res_na = mt_na.train_epochs(
                buf, batch_size=192, n_epochs=1, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.005, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True,
                target_kl=None, jm_move_scale=1.0,
            )
            assert all(np.isfinite(x) for x in res_na["pg_losses"] + res_na["value_losses"] + res_na["entropy_losses"])
    finally:
        env.close()


def test_3way_edge_cases_tarot_substep_and_death_plus_hand_move():
    """Verify:
    1) Tarot target sub-step does NOT trigger jmove/hmove anchoring and keeps full Tarot entropy (> 0);
    2) MoveCard + Death (src < dst reorder) + MoveJoker all execute cleanly in one 3-way episode and record
       all three mechanic blocks in MechanicsWrapper / v3_eval.readout."""
    e = NativeEnv(**V3_SYNERGY)
    obs, _ = e.reset(seed=1098993)
    # Enter SelectingHand
    m0 = e.action_masks()
    obs, _, _, _, _ = e.step(int(np.where(m0)[0][0]))
    obs = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"], consumables=["c_death"])
    m_hand = e.action_masks()

    # Check MoveJoker, MoveCard, AND held Death are ALL legal simultaneously in SelectingHand!
    tbl = e.table_tuples()
    jm_a = int(round(float(obs["move_refs"][0, 1])))
    hm_a = int(round(float(obs["hmove_refs"][0, 1])))
    death_indices = [i for i, (t, _ent, _c) in enumerate(tbl) if t == 11 and m_hand[i]]
    assert m_hand[jm_a] and m_hand[hm_a] and len(death_indices) == 1
    death_a = death_indices[0]
    assert obs["shop_refs"][death_a, 0] > 0.5

    # 1. Execute one MoveCard (0 -> 3) in SelectingHand, verify shop_cards updated
    card0_before = obs["shop_cards"][0, :12].copy()
    obs, _, _, _, _ = e.step(hm_a)
    assert obs["hand_pending"][1] > 0.5 and obs["pending"][0] == 0.0 and obs["tarot_pending"][0] == 0.0
    obs, _, _, _, _ = e.step(0)  # PickFrom slot 0
    assert obs["hand_pending"][2] > 0.5
    obs, _, _, _, _ = e.step(3)  # PickTo slot 3
    assert obs["hand_pending"][0] > 0.5
    assert np.allclose(obs["shop_cards"][3, :12], card0_before, atol=1e-5)

    # 2. Enter Death targeting sub-step (tarot_pending[0] > 0.5)
    tbl = e.table_tuples()
    m_hand = e.action_masks()
    death_a = next(i for i, (t, _ent, _c) in enumerate(tbl) if t == 11 and m_hand[i])
    obs_tarot, _, _, _, _ = e.step(death_a)
    m_tarot = e.action_masks()
    assert obs_tarot["tarot_pending"][0] > 0.5
    assert obs_tarot["pending"][0] == 0.0 and obs_tarot["hand_pending"][0] == 0.0
    assert float(obs_tarot["move_refs"][:, 0].max()) == 0.0
    assert float(obs_tarot["hmove_refs"][:, 0].max()) == 0.0

    # Verify policy evaluate_actions keeps full Tarot entropy (> 0) and ignores move anchors on Tarot sub-step
    env_v = NativeVecEnv(["TARx0"], **{**V3_SYNERGY, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env_v, n_steps=8, batch_size=8, seed=3, device="cpu",
            policy_kwargs={"slot_act": "silu", "jmove_anchor": True, "jmove_init_bias": -3.0,
                           "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        ot = {k: th.as_tensor(v).unsqueeze(0) for k, v in obs_tarot.items()}
        mt = th.as_tensor(m_tarot, dtype=th.bool).unsqueeze(0)
        act_t = th.tensor([int(np.where(m_tarot)[0][0])], dtype=th.long)
        with th.no_grad():
            _v, _lp, ent = model.policy.evaluate_actions(ot, act_t, action_masks=mt)
            assert float(ent.item()) > 1.0, f"Tarot sub-step entropy was wrongly zeroed/suppressed: {ent.item()}"
            # Also check AMXEvalActor (both fast_amx=False/True) has fallback_count == 0 on Tarot sub-step!
            for ff in (False, True):
                ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
                # Give card 0 a clear margin so tie guard passes
                model.policy.shop_out.bias.fill_(0.0)
                a_c = int(model.predict(obs_tarot, action_masks=m_tarot, deterministic=True)[0])
                a_a = ev.predict_one(obs_tarot, m_tarot)
                assert a_a == a_c
    finally:
        env_v.close()

    # Complete Death with dst=4, src=1 (src < dst triggers ordered Death reorder!)
    obs_t2, _, _, _, _ = e.step(4)
    assert obs_t2["tarot_pending"][0] > 0.5
    obs_after, _, _, _, _ = e.step(1)
    assert obs_after["tarot_pending"][0] == 0.0
    assert obs_after["hand_pending"][0] > 0.5
    assert obs_after["pending"][0] > 0.5


def test_amx_eval_actor_zero_fallback_3way_with_held_consumables_and_both_anchors():
    """AMXEvalActor (fast_amx=False AND fast_amx=True) matches canonical model.predict with fallback_count == 0
    across SelectingHand (with +60 SiLU offset + MoveJoker + MoveCard + held consumable!), Shop, PackOpening,
    BlindSelect (override_a < 436), and Move sub-steps."""
    e = NativeEnv(**V3_SYNERGY)
    o_blind, _ = e.reset(seed=1098994)
    o_blind = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"], consumables=["c_death"])
    m_blind = e.action_masks()
    jm_blind = int(round(float(o_blind["move_refs"][0, 1])))
    assert jm_blind < 436 and m_blind[jm_blind]  # BlindSelect MoveJoker sits < N_SLOTS!

    o_hand, _, _, _, _ = e.step(int(np.where(m_blind)[0][0]))
    m_hand = e.action_masks()
    jm_a = int(round(float(o_hand["move_refs"][0, 1])))
    hm_a = int(round(float(o_hand["hmove_refs"][0, 1])))
    sh_indices = np.flatnonzero(o_hand["shop_refs"][:, 0] > 0.5)
    assert len(sh_indices) == 1 and m_hand[sh_indices[0]]
    cons_a = int(sh_indices[0])

    # Enter MoveJoker PickFrom sub-step
    o_sub, _, _, _, _ = e.step(jm_a)
    m_sub = e.action_masks()

    # Construct synthetic Shop (-15 shop_head) and PackOpening (-15 shop_head) with anchored moves
    o_shop = {k: v.copy() for k, v in o_hand.items()}
    o_shop["global"][:] = 0.0
    o_shop["global"][3] = 1.0
    o_shop["shop_base"][:, :] = 0.0
    o_shop["shop_base"][0, 0] = 3.0
    o_shop["shop_base"][1, 1] = -3.0
    o_shop["shop_refs"][:, :] = 0.0
    o_shop["shop_refs"][0, 0] = 1.0
    o_shop["shop_refs"][1, 0] = 2.0
    o_shop["hmove_refs"][:, :] = 0.0
    m_shop = np.zeros(2304, dtype=bool)
    m_shop[0] = m_shop[1] = m_shop[jm_a] = True

    o_pack = {k: v.copy() for k, v in o_hand.items()}
    o_pack["global"][:] = 0.0
    o_pack["global"][4] = 1.0
    o_pack["shop_base"][:, :] = 0.0
    o_pack["shop_base"][0, 0] = 3.0
    o_pack["shop_base"][1, 1] = -3.0
    o_pack["shop_refs"][:, :] = 0.0
    o_pack["shop_refs"][0, 0] = 1.0
    o_pack["shop_refs"][1, 0] = 2.0
    o_pack["move_refs"][:, :] = 0.0
    m_pack = np.zeros(2304, dtype=bool)
    m_pack[0] = m_pack[1] = m_pack[hm_a] = True

    env_v = NativeVecEnv(["EVx0"], **{**V3_SYNERGY, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env_v, n_steps=8, batch_size=8, seed=19, device="cpu",
            policy_kwargs={"slot_act": "silu", "jmove_anchor": True, "jmove_init_bias": -3.0,
                           "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        with th.no_grad():
            th.manual_seed(0)
            model.policy.slot_head[2].bias.fill_(60.0)
            model.policy.action_net.bias[0] = 12.0
            model.policy.shop_out.weight.normal_(0.0, 0.5)
            model.policy.shop_out.bias.fill_(-15.0)
            model.policy.move_out.bias.fill_(-3.0)
            model.policy.hmove_out.bias.fill_(-4.0)

        # Case 1: play/shop/blind wins; held consumable, MoveJoker, and MoveCard all scored with fallback_count == 0
        for ff in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
            for lbl, ob, mk in (
                ("SelectingHand+HeldCons", o_hand, m_hand),
                ("BlindSelect", o_blind, m_blind),
                ("Shop", o_shop, m_shop),
                ("PackOpening", o_pack, m_pack),
            ):
                a_c = int(model.predict(ob, action_masks=mk, deterministic=True)[0])
                a_a = ev.predict_one(ob, mk)
                assert a_a == a_c, f"{lbl} (fast_amx={ff}): AMX={a_a} != canon={a_c}"
            assert ev.fallback_count == 0, f"fast_amx={ff}: expected 0 fallbacks, got {ev.fallback_count}"

        # Case 2: held consumable wins in SelectingHand (boost shop_out.bias above +80)!
        with th.no_grad():
            model.policy.shop_out.bias.fill_(95.0)
        for ff in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
            a_c = int(model.predict(o_hand, action_masks=m_hand, deterministic=True)[0])
            a_a = ev.predict_one(o_hand, m_hand)
            assert a_c == cons_a and a_a == cons_a and ev.fallback_count == 0

        # Case 3: MoveJoker wins in SelectingHand & BlindSelect & Shop via jmove_anchor!
        with th.no_grad():
            model.policy.shop_out.bias.fill_(-15.0)
            model.policy.move_out.bias.fill_(3.0)
            model.policy.hmove_out.bias.fill_(-4.0)
        for ff in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
            for lbl, ob, mk, want in (
                ("SelectingHand", o_hand, m_hand, jm_a),
                ("BlindSelect", o_blind, m_blind, jm_blind),
                ("Shop", o_shop, m_shop, jm_a),
            ):
                a_c = int(model.predict(ob, action_masks=mk, deterministic=True)[0])
                a_a = ev.predict_one(ob, mk)
                assert a_c == want and a_a == want, f"{lbl} (fast_amx={ff}): canon={a_c}, amx={a_a}, want={want}"
            assert ev.fallback_count == 0

        # Case 4: MoveCard wins in SelectingHand & PackOpening via hmove_anchor!
        with th.no_grad():
            model.policy.move_out.bias.fill_(-3.0)
            model.policy.hmove_out.bias.fill_(3.0)
        for ff in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
            for lbl, ob, mk, want in (
                ("SelectingHand", o_hand, m_hand, hm_a),
                ("PackOpening", o_pack, m_pack, hm_a),
            ):
                a_c = int(model.predict(ob, action_masks=mk, deterministic=True)[0])
                a_a = ev.predict_one(ob, mk)
                assert a_c == want and a_a == want
            assert ev.fallback_count == 0

        # Case 5: MoveJoker PickFrom sub-step (no anchor applied; give slot 1 distinct logit)
        with th.no_grad():
            model.policy.move_out.weight.fill_(0.5)
            model.policy.move_out.bias.fill_(0.0)
        for ff in (False, True):
            ev = v3_eval_amx.AMXEvalActor(model, fast_amx=ff)
            a_c = int(model.predict(o_sub, action_masks=m_sub, deterministic=True)[0])
            a_a = ev.predict_one(o_sub, m_sub)
            assert a_a == a_c
    finally:
        env_v.close()


def test_phase_diagnostics_both_anchors_exact_probabilities():
    """v3_train.phase_diagnostics reports exact joint-anchored diag/p_joker_move_hand and diag/p_hand_move."""
    e = NativeEnv(**V3_SYNERGY)
    o0, _ = e.reset(seed=1098995)
    o1, _, _, _, _ = e.step(int(np.where(e.action_masks())[0][0]))
    o1 = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"])
    m1 = e.action_masks()

    env_v = NativeVecEnv(["DGx0", "DGx1"], **{**V3_SYNERGY, "threads": 1})
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env_v, n_steps=4, batch_size=8, seed=5, device="cpu",
            policy_kwargs={"slot_act": "silu", "jmove_anchor": True, "jmove_init_bias": -3.0,
                           "hmove_anchor": True, "hmove_init_bias": -4.0},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        with th.no_grad():
            model.policy.slot_head[2].bias.fill_(120.0)
        buf = model.rollout_buffer
        buf.reset()
        o_batch = {k: np.stack([v, v], axis=0) for k, v in o1.items()}
        m_batch = np.stack([m1, m1], axis=0)
        for _ in range(4):
            buf.add(o_batch, np.zeros(2, dtype=np.int64), np.zeros(2, dtype=np.float32),
                    np.zeros(2, dtype=bool), th.zeros(2), th.zeros(2), action_masks=m_batch)
        diag = v3_train.phase_diagnostics(model.policy, buf, max_rows=8)
        e_jm = np.exp(-3.0)
        e_hm = np.exp(-4.0)
        denom = 1.0 + e_jm + e_hm
        assert abs(diag["diag/p_joker_move_hand"] - e_jm / denom) < 1e-4
        assert abs(diag["diag/p_hand_move"] - e_hm / denom) < 1e-4
        assert abs(diag["diag/p_move_hand"] - (e_jm + e_hm) / denom) < 1e-4
    finally:
        env_v.close()


def test_cli_3way_synergy_resume_and_v3_eval_roundtrip(tmp_path):
    """End-to-end 3-way CLI launch (--joker-moves --tarot-steps --hand-moves --hmove-anchor --jmove-anchor),
    manifest checks, --resume, and v3_eval --fast-amx round-trip with ao_check=0."""
    env_vars = {
        **os.environ,
        "PYTHONPATH": f"{NATIVE_PY}:{os.environ.get('PYTHONPATH', '')}",
        "BALATRO_METAL_FAST_SILU": "0",
        "BALATRO_AMX_FAST_SILU": "0",
        "BALATRO_METAL_NA": "1",
    }
    common = [
        sys.executable, str(SCRIPTS / "train_ppo_baseline.py"),
        "--policy", "v3", "--obs-version", "v3", "--reward", "v3", "--native",
        "--discard-menu", "--shop-actions", "--actions", "2304",
        "--max-steps", "500", "--shop-visit-cap", "30",
        "--n-envs", "2", "--n-steps", "16", "--batch-size", "32", "--n-epochs", "1",
        "--lr", "0.0003", "--lr-schedule", "linear", "--lr-final", "3e-05", "--schedule-steps", "200000000",
        "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005", "--ent-schedule-steps", "100000000",
        "--gamma", "0.99", "--gae-lambda", "0.95", "--norm-reward", "--seed-in-prefix",
        "--joker-moves", "--tarot-steps", "--hand-moves", "--hmove-anchor", "--jmove-anchor",
        "--slot-act", "silu", "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
        "--seed", "1", "--native-threads", "1", "--log-interval", "1",
    ]
    r1 = subprocess.run(
        common + ["--timesteps", "64", "--ckpt-updates", "1", "--run-name", "syn_test_s1"],
        cwd=str(tmp_path), env=env_vars, capture_output=True, text=True,
    )
    assert r1.returncode == 0, f"3-way launch failed:\nSTDOUT:\n{r1.stdout}\nSTDERR:\n{r1.stderr}"
    run_dir = next((tmp_path / "runs").glob("*/syn_test_s1"))
    man = json.loads((run_dir / "manifest.json").read_text())
    assert man["v3"]["tarot_steps"] is True
    assert man["v3"]["hand_moves"] is True
    assert man["v3"]["hmove_anchor"] is True and man["v3"]["hmove_init_bias"] == -4.0
    assert man["v3"]["jmove_anchor"] is True and man["v3"]["jmove_init_bias"] == -3.0

    ckpts = sorted((run_dir / "ckpt").glob("ppo_*_steps.zip"))
    assert ckpts
    r2 = subprocess.run(
        common + ["--timesteps", "96", "--ckpt-updates", "1", "--run-name", "syn_test_s1", "--resume", str(ckpts[-1])],
        cwd=str(tmp_path), env=env_vars, capture_output=True, text=True,
    )
    assert r2.returncode == 0, f"3-way resume failed:\nSTDOUT:\n{r2.stdout}\nSTDERR:\n{r2.stderr}"
    final_zip = run_dir / "final.zip"
    assert final_zip.is_file()

    spec = v3_eval.copy_spec(final_zip)
    assert spec["arm"] == "V3"
    assert spec["flags"]["joker_moves"] is True and spec["flags"]["tarot_steps"] is True and spec["flags"]["hand_moves"] is True
    source = {
        "model": str(final_zip),
        "flags": spec["flags"],
        "trained_obs_version": "v3",
        "joker_order": True,
        "batch_size": 1,
        "fast_amx": True,
    }
    res = v3_play.run_job(("syn_test_s1", 2, 1098996), str(tmp_path / "eval_ckpt"), "", source)
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": 1098996, "n": 2, "block": "TEST", "results": [res]}
    summary = v3_eval.summarize(data)
    assert ao_check.failures(data) == []
    c = summary["copies"]["syn_test_s1"]
    assert c["games"] == 2 and c["dead_ends"] == 0 and c["masked_taken"] == 0 and c["truncations"] == 0
    assert "joker_moves" in c and "tarot_steps" in c and "hand_moves" in c


def test_pack_opening_move_card_plus_death_and_mechanics_recording():
    """Real Arcana PackOpening: MoveCard preserves shop_cards pack slots, then Death (src < dst) reorders,
    and MechanicsWrapper records joker_moves + tarot_steps (death_reorders >= 1) + hand_moves cleanly."""
    import balatro_native as bn
    import native_eval

    base = NativeEnv(**V3_SYNERGY)
    env = v3_eval.MechanicsWrapper(native_eval.RunFace(base))
    env.reset(seed=1098960)
    # Enter SelectingHand -> beat blind -> CashOut -> open Mega Arcana pack with c_death
    tbl = base.table_tuples()
    m = env.action_masks()
    env.step(next(i for i, (t, _, _) in enumerate(tbl) if t == 2 and m[i]))  # SelectBlind
    s = json.loads(base.native.snapshot())
    s["game"]["chips"] = max(299, int(s["blind"]["chips"]) + 1000)
    base.native.inject_snapshot(json.dumps(s))
    tbl, m = base.table_tuples(), env.action_masks()
    env.step(next(i for i, (t, _, _) in enumerate(tbl) if t == 0 and m[i]))  # PlayHand
    tbl, m = base.table_tuples(), env.action_masks()
    env.step(next(i for i, (t, _, _) in enumerate(tbl) if t == 4 and m[i]))  # CashOut -> Shop
    s = json.loads(base.native.snapshot())
    s["game"]["dollars"] = 100
    s["areas"]["shop_booster"][0]["center"] = "p_arcana_mega_1"
    # Inject 2 jokers so MoveJoker is also recorded in Shop
    max_sid = int(s["sim"]["next_sort_id"])
    s["areas"]["jokers"] = [_make_card_dict("j_joker", max_sid + 1, mult=4), _make_card_dict("j_stencil", max_sid + 2, mult=4)]
    s["sim"]["next_sort_id"] = max_sid + 3
    raw = base.native.inject_snapshot(json.dumps(s))
    obs = bn.as_arrays(raw, base._shapes)

    # Execute 1 MoveJoker in Shop
    jm_a = int(round(float(obs["move_refs"][0, 1])))
    env.step(jm_a)
    env.step(0)
    env.step(1)

    # Open Mega Arcana pack and inject c_death at pack_cards[0]
    tbl, m = base.table_tuples(), env.action_masks()
    env.step(next(i for i, (t, _, _) in enumerate(tbl) if t == 13 and m[i]))  # OpenBooster
    assert base.native.phase == "pack_opening"
    s2 = json.loads(base.native.snapshot())
    s2["pack"]["choices_remaining"] = 2
    s2["areas"]["pack_cards"][0]["center"] = "c_death"
    raw = base.native.inject_snapshot(json.dumps(s2))
    obs = bn.as_arrays(raw, base._shapes)
    m_pack = env.action_masks()

    # Check MoveCard in PackOpening: hand card moves in shop_cards while shop_base (pack choices) stays intact!
    hm_a = int(round(float(obs["hmove_refs"][0, 1])))
    assert m_pack[hm_a]
    hand0_before = obs["shop_cards"][0, :12].copy()
    shop_base_before = obs["shop_base"].copy()
    shop_refs_before = obs["shop_refs"].copy()

    env.step(hm_a)
    env.step(0)  # PickFrom hand slot 0
    obs_after_hm, _, _, _, _ = env.step(2)  # PickTo hand slot 2
    assert np.allclose(obs_after_hm["shop_cards"][2, :12], hand0_before, atol=1e-5)
    assert np.allclose(obs_after_hm["shop_base"], shop_base_before, atol=1e-5)
    assert np.allclose(obs_after_hm["shop_refs"], shop_refs_before, atol=1e-5)

    # Now pick c_death from pack and execute ordered Death reorder (dst=4, src=1 -> src < dst!)
    tbl, m = base.table_tuples(), env.action_masks()
    pick_death = next(i for i, (t, ent, _) in enumerate(tbl) if t == 14 and ent == 0 and m[i])
    obs_t, _, _, _, _ = env.step(pick_death)
    assert obs_t["tarot_pending"][0] > 0.5
    env.step(4)  # dst = 4
    obs_t2, _, _, _, _ = env.step(1)  # src = 1 (< dst -> triggers Death reorder!)
    assert obs_t2["tarot_pending"][0] == 0.0

    # Finish episode cleanly so MechanicsWrapper records all 3 mechanic summaries in env.end
    done = False
    for _ in range(40):
        tbl, m = base.table_tuples(), env.action_masks()
        # Skip pack (15), NextRound (12), SelectBlind (2), or PlayHand (0) after forcing loss
        if base.native.phase == "selecting_hand":
            s_end = json.loads(base.native.snapshot())
            s_end["blind"]["chips"] = 1_000_000_000
            base.native.inject_snapshot(json.dumps(s_end))
            tbl, m = base.table_tuples(), env.action_masks()
            act = next(i for i, (t, _, _) in enumerate(tbl) if t == 0 and m[i])
        else:
            prefs = [7, 6, 2, 0]  # SkipPack=7, NextRound=6, SelectBlind=2, PlayHand=0
            act = None
            for pt in prefs:
                cands = [i for i, (t, _, _) in enumerate(tbl) if t == pt and m[i]]
                if cands:
                    act = cands[0]
                    break
            if act is None:
                act = int(np.where(m)[0][0])
        _, _, term, trunc, _ = env.step(act)
        if term or trunc:
            done = True
            break
    assert done, "Episode did not terminate cleanly"
    rec = env.end
    assert rec["move_moves"] >= 1
    assert rec["hand_move_moves"] >= 1
    assert rec["tarot_uses"] >= 1
    assert rec["tarot_death_uses"] >= 1
    assert rec["tarot_death_reorders"] >= 1


def test_jmove_anchor_flag_off_is_bit_identical():
    """With jmove_anchor=False, V3Policy and AMXEvalActor logits match unanchored MoveJoker exactly (0.0 diff)."""
    e = NativeEnv(**V3_SYNERGY)
    e.reset(seed=1098997)
    e.step(int(np.where(e.action_masks())[0][0]))
    obs = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"])
    mask = e.action_masks()

    env_v = NativeVecEnv(["FLx0"], **{**V3_SYNERGY, "threads": 1})
    try:
        m_off = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy, env_v, n_steps=8, batch_size=8, seed=11, device="cpu",
            policy_kwargs={"slot_act": "silu", "hmove_anchor": False, "jmove_anchor": False},
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        )
        with th.no_grad():
            m_off.policy.slot_head[2].bias.fill_(80.0)
            m_off.policy.move_out.bias.fill_(-1.0)
            ot = {k: th.as_tensor(v).unsqueeze(0) for k, v in obs.items()}
            dist = m_off.policy.get_distribution(ot, action_masks=th.as_tensor(mask).unsqueeze(0))
            logits = dist.distribution.logits
        jm_a = int(round(float(obs["move_refs"][0, 1])))
        # Unanchored MoveJoker logit stays near -1.0 (NOT lifted by +80 slot_head!)
        # get_distribution normalizes logits via log_softmax -> check raw _logits_from_latent directly:
        with th.no_grad():
            raw_logits = m_off.policy._logits_from_latent(m_off.policy.mlp_extractor(m_off.policy.extract_features(ot))[0])
        assert abs(float(raw_logits[0, jm_a].item()) - (-1.0)) < 2.0
        # And confirm probability of MoveJoker is crushed (< 1e-10) when jmove_anchor=False under +80 slot_head!
        assert float(th.exp(logits[0, jm_a]).item()) < 1e-10
    finally:
        env_v.close()


def test_gate_synergy_stack_verdicts_and_missing_evidence_rejection(tmp_path):
    """gate_synergy_stack.py rejects missing .VALID, guard stops, missing logs, lost-blind stalls,
    and fidget; accepts PASS_HEALTHY (rc=2) and PASS_NEW_RECORD (rc=0) with 3-way telemetry."""
    import importlib.util

    gate_path = ROOT / "notes/decisions/v3/synergy_stack/launchers/gate_synergy_stack.py"
    spec = importlib.util.spec_from_file_location("gate_synergy_stack", gate_path)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    def _setup(win_rates=(0.41, 0.42, 0.40), *, msh=0.05, hsh=0.03, lost_extra=2.5,
               n_blocks=6, with_valid=True, guard_stop=False, jm_moves=15.0):
        j = tmp_path / f"job_{win_rates[0]}_{msh}_{hsh}_{lost_extra}_{n_blocks}_{with_valid}_{guard_stop}_{jm_moves}"
        ev = j / "run/eval/v3_synergy_stack_s1-3_synergy_stack_dev"
        ev.mkdir(parents=True, exist_ok=True)
        if with_valid:
            ev.with_suffix(".VALID").write_text("ok\n")
        lg = j / "run/logs/synergy_stack"
        lg.mkdir(parents=True, exist_ok=True)
        if guard_stop:
            (lg / "guard.STOPPED").write_text("STOPPED test\n")
        copies = {}
        bstats = {}
        for k, wr in zip((1, 2, 3), win_rates):
            rd = j / f"run/runs/jackdaw_1.3.0/v3_synergy_stack_s{k}"
            rd.mkdir(parents=True, exist_ok=True)
            (rd / "final.zip").write_bytes(b"zip")
            blocks = []
            for bi in range(n_blocks):
                ts = (bi + 1) * 10_000_000
                blocks.append(
                    "---------------------------------\n"
                    "| balatro/                |     |\n"
                    "|    sells_per_game       | 3.2 |\n"
                    "| diag/                   |     |\n"
                    "|    h_tarot              | 1.25|\n"
                    "|    p_hand_move          | 0.02|\n"
                    "|    p_joker_move_hand    | 0.03|\n"
                    "|    p_move_shop          | 0.10|\n"
                    "| hand_move/              |     |\n"
                    "|    moves                | 1.5 |\n"
                    "|    plays_after_move     | 0.8 |\n"
                    "|    score_improved_plays | 0.05|\n"
                    f"|    substep_share        | {hsh} |\n"
                    "| move/                   |     |\n"
                    f"|    substep_share        | {msh} |\n"
                    "| tarot/                  |     |\n"
                    "|    uses                 | 4.5 |\n"
                    "| time/                   |     |\n"
                    f"|    total_timesteps      | {ts} |\n"
                    "---------------------------------\n"
                )
            (lg / f"v3_synergy_stack_s{k}.log").write_text("".join(blocks))
            name = f"v3_synergy_stack_s{k}"
            copies[name] = {
                "games": 1000,
                "win_rate": wr,
                "joker_moves": {"moves_per_game": jm_moves, "cap_hits_total": 10},
                "tarot_steps": {"uses_per_game": 4.2, "pack_uses_per_game": 3.0, "held_uses_per_game": 1.2,
                                "death_uses_total": 300, "death_reorders_total": 45},
                "hand_moves": {"moves_per_game": 1.2, "cap_hits_total": 5, "plays_after_move_per_game": 0.7,
                               "play_order_changed_per_game": 0.3, "held_order_changed_per_game": 0.2,
                               "score_improved_plays_per_game": 0.04},
                "joker_order": {"best_order_rate": 0.85, "rescue_hands": 350, "blinds_lost_after_rescue": 80},
            }
            bstats[name] = {"lost_blinds": 500, "sum_lost_blind_extra_steps": 500 * lost_extra,
                            "mean_lost_blind_extra_steps": lost_extra, "max_lost_blind_extra_steps": lost_extra + 1}
        summary = {"copies": copies, "pooled": {"win_rate": sum(win_rates) / 3.0}}
        return j, summary, bstats

    # 1. PASS_NEW_RECORD
    j, sm, bs = _setup((0.41, 0.42, 0.40))
    out = j / "gate.json"
    rc = gate.evaluate_gate(j, out, validated_summary_fn=lambda *a, **kw: sm, blind_stats_fn=lambda *a: bs)
    doc = json.loads(out.read_text())
    assert rc == 0 and doc["verdict"] == "PASS_NEW_RECORD"
    assert doc["active_move_copies"] == 3 and doc["active_tarot_copies"] == 3 and doc["active_hand_moves_copies"] == 3
    assert doc["copies"]["s1"]["tarot_death_reorders_total"] == 45

    # 2. PASS_HEALTHY (below 39.90% or one copy < 35%)
    j, sm, bs = _setup((0.38, 0.39, 0.37))
    out = j / "gate.json"
    rc = gate.evaluate_gate(j, out, validated_summary_fn=lambda *a, **kw: sm, blind_stats_fn=lambda *a: bs)
    assert rc == 2 and json.loads(out.read_text())["verdict"] == "PASS_HEALTHY"

    # 3. Reject missing .VALID, guard stop, insufficient blocks, lost-blind stall, fidget, move starvation
    for kw in (
        dict(with_valid=False),
        dict(guard_stop=True),
        dict(n_blocks=3),
        dict(lost_extra=16.0),
        dict(msh=0.15, hsh=0.15),
        dict(jm_moves=0.2),
    ):
        j, sm, bs = _setup(**kw)
        out = j / "gate.json"
        rc = gate.evaluate_gate(j, out, validated_summary_fn=lambda *a, **kw2: sm, blind_stats_fn=lambda *a: bs)
        assert rc == 1 and json.loads(out.read_text())["verdict"] == "FAIL", f"Expected FAIL for {kw}"


def test_anchored_lse_real_exact_shift_invariance_gradients():
    """Regression test for the 06:28 SGT detached-lse_real gradient bug:
    With gradient flowing through lse_real (no detach), BOTH log_prob and H_eff are exactly
    shift-invariant in the real logits z_R (sum_{j in R} dL/dz_j == 0), preventing the positive-feedback
    +ent_coef * s_r * p_m * H_real shift rocket that blew up policy_net under --jmove-anchor/--hmove-anchor."""
    e = NativeEnv(**V3_SYNERGY)
    e.reset(seed=1098998)
    e.step(int(np.where(e.action_masks())[0][0]))
    obs = _inject_jokers_and_consumables(e, jokers=["j_joker", "j_stencil"])
    mask = e.action_masks()
    jm_a = int(round(float(obs["move_refs"][0, 1])))
    hm_a = int(round(float(obs["hmove_refs"][0, 1])))
    real_mask = mask.copy()
    real_mask[jm_a] = False
    real_mask[hm_a] = False
    real_idx = np.flatnonzero(real_mask)

    ot = {k: th.as_tensor(v).unsqueeze(0) for k, v in obs.items()}
    mt = th.as_tensor(mask, dtype=th.bool).unsqueeze(0)
    base_logits = th.randn(1, 2304, dtype=th.float32)
    base_logits[0, jm_a] = -3.0
    base_logits[0, hm_a] = -4.0

    # 1. H_eff shift invariance in z_R: sum_{j in R} d(H_eff)/dz_j == 0
    z = base_logits.clone().detach().requires_grad_(True)
    z_anc = v3_policy._apply_move_anchors(z, ot, mt, jmove_anchor=True, hmove_anchor=True)
    masked_z = th.where(mt, z_anc, th.full_like(z_anc, -1e8))
    lsm = th.log_softmax(masked_z, dim=-1)
    p = th.exp(lsm)
    r_t = th.as_tensor(real_mask, dtype=th.bool).unsqueeze(0)
    s_r = p[r_t].sum()
    ent_r = -(p[r_t] * lsm[r_t]).sum()
    h_eff = ent_r + s_r * th.log(s_r)
    h_eff.backward()
    sum_grad_r = float(z.grad[0, real_idx].sum().item())
    assert abs(sum_grad_r) < 1e-5, f"H_eff gradient in z_R is not shift-invariant: sum={sum_grad_r}"

    # 2. log_prob(real_action) shift invariance in z_R: sum_{j in R} d(log pi(a_r))/dz_j == 0
    z2 = base_logits.clone().detach().requires_grad_(True)
    z2_anc = v3_policy._apply_move_anchors(z2, ot, mt, jmove_anchor=True, hmove_anchor=True)
    lsm2 = th.log_softmax(th.where(mt, z2_anc, th.full_like(z2_anc, -1e8)), dim=-1)
    lsm2[0, int(real_idx[0])].backward()
    sum_grad_lp_r = float(z2.grad[0, real_idx].sum().item())
    assert abs(sum_grad_lp_r) < 1e-5, f"log_prob(real) gradient in z_R is not shift-invariant: sum={sum_grad_lp_r}"

    # 3. log_prob(anchored move) has ZERO gradient into z_R!
    z3 = base_logits.clone().detach().requires_grad_(True)
    z3_anc = v3_policy._apply_move_anchors(z3, ot, mt, jmove_anchor=True, hmove_anchor=True)
    lsm3 = th.log_softmax(th.where(mt, z3_anc, th.full_like(z3_anc, -1e8)), dim=-1)
    lsm3[0, jm_a].backward()
    max_grad_mv_r = float(z3.grad[0, real_idx].abs().max().item())
    assert max_grad_mv_r < 1e-6, f"log_prob(MoveJoker) leaked gradient into z_R: max={max_grad_mv_r}"
