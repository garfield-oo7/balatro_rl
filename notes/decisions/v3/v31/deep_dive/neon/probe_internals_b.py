"""Checkpoint internal probe B (read-only on jobs/, torch threads = 2, native threads = 2):
1. Saturation & latent/ctx norm evolution from 1M -> 30M (s1, v3.1 vs A2).
2. 10M->15M and 5M->30M churn ratios across ALL 3 SEEDS (s1, s2, s3).
3. Controlled 10M single-update dissection (s1, v3.1 vs A2 via v3_train.restore):
   - Exact per-phase KL & share of total KL at 10M (where v3.1 KL = 0.035 vs A2 = 0.011).
   - Module-by-module freeze ablations & LR scaling (lr/2, lr/3) on the exact same 8,192-step rollout.
   - Critic explained_variance split by phase and by ante inside the real 10M rollout.
   - Cross-phase gradient cosine similarity (hand_play vs shop+pack) on shared extractor & trunk.
"""
from __future__ import annotations

import copy
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(2)

REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
sys.path.insert(0, str(REPO / "scripts"))

from sb3_contrib import MaskablePPO
from stable_baselines3.common.callbacks import CallbackList
from stable_baselines3.common.logger import configure
from stable_baselines3.common.vec_env import VecNormalize

import joker_order_layer as jol
import v3_train as v3t
from evaluate import make_env
from v3_policy import key_inputs, shop_rows
from v31_policy import HAND_REFS, gather_sum, slot_features_n
from slot_head import G_PHASE_HAND

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
V31_RUNS = JOBS / "v31/run/runs/jackdaw_0.2.3"
A2_RUNS = JOBS / "v3a2/run/runs/jackdaw_0.2.3"
PHASE_NAMES = {0: "blind_select", 1: "hand_play", 2: "round_eval", 3: "shop", 4: "pack"}


def obs_phase(obs: dict) -> str:
    return PHASE_NAMES.get(int(np.argmax(obs["global"][:6])), "other")


def to_v3_hand8(obs32: dict) -> dict:
    out = {}
    for k, v in obs32.items():
        if k == "hand_refs":
            continue
        if k == "hand_card":
            out[k] = v[:8].copy()
        elif k == "entity_counts":
            ec = v.copy()
            ec[0] = min(ec[0], 8.0)
            out[k] = ec
        else:
            out[k] = v.copy()
    return out


def stack_obs(obs_list: list[dict]) -> dict[str, th.Tensor]:
    keys = obs_list[0].keys()
    return {k: th.as_tensor(np.stack([o[k] for o in obs_list]), dtype=th.float32) for k in keys}


def find_ckpt(run_dir: Path, target_m: int) -> Path:
    if target_m == 30:
        return run_dir / "final.zip"
    cands = list((run_dir / "ckpt").glob("ppo_*_steps.zip"))
    return min(cands, key=lambda p: abs(int(p.stem.split("_")[1]) - target_m * 1_000_000))


def collect_states(n_deals: int = 16) -> tuple[list[dict], list[np.ndarray]]:
    m31 = MaskablePPO.load(str(V31_RUNS / "v3_1_s1/final.zip"), device="cpu")
    ma2 = MaskablePPO.load(str(A2_RUNS / "v3_0_short_s1/final.zip"), device="cpu")
    env32 = make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
                     max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32)
    states, masks = [], []
    for i in range(n_deals):
        obs, _ = env32.reset(seed=1_100_000 + i)
        done = False
        use_a2 = i >= n_deals // 2
        while not done:
            m = np.asarray(env32.action_masks(), dtype=bool)
            hl = int(round(float(obs["entity_counts"][0])))
            if hl <= 8:
                states.append({k: v.copy() for k, v in obs.items()})
                masks.append(m.copy())
            if use_a2 and hl <= 8:
                act, _ = ma2.predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
            else:
                act, _ = m31.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc
    return states, masks


@th.no_grad()
def saturation_evolution(states: list[dict]) -> None:
    print("=" * 96)
    print("1. LATENT NORM, CTX_STD VS INP_STD, AND TANH SATURATION OVER TRAINING (s1, 1M -> 30M)")
    print("=" * 96)
    sh32 = stack_obs([o for o in states if obs_phase(o) == "shop"][:256])
    sh8 = stack_obs([to_v3_hand8(o) for o in states if obs_phase(o) == "shop"][:256])
    hp32 = stack_obs([o for o in states if obs_phase(o) == "hand_play"][:256])

    print(f"  {'Step':<5} | {'v3.1 lat_rms':>12} {'ctx_std':>8} {'inp_std':>8} {'sh_sat%':>8} {'hp_sat%':>8} {'ctxW_n':>7} | "
          f"{'A2 lat_rms':>10} {'ctx_std':>8} {'inp_std':>8} {'sh_sat%':>8} {'ctxW_n':>7}")
    print("  " + "-" * 108)
    for t in (1, 2, 5, 10, 15, 20, 25, 30):
        p31 = MaskablePPO.load(str(find_ckpt(V31_RUNS / "v3_1_s1", t)), device="cpu").policy
        pa2 = MaskablePPO.load(str(find_ckpt(A2_RUNS / "v3_0_short_s1", t)), device="cpu").policy

        # v3.1 shop
        f31, _ = p31.extract_features(sh32)
        lat31 = p31.mlp_extractor.forward_actor(f31)
        b, _, rows = shop_rows(sh32)
        x31 = key_inputs(rows, p31.pi_features_extractor.key_emb)
        inp31 = p31.shop_head["inp"](x31)
        ctx31 = p31.shop_head["ctx"](lat31)[b]
        sat31 = (th.tanh(inp31 + ctx31).abs() > 0.95).float().mean().item() * 100
        cw31 = p31.shop_head["ctx"].weight.norm().item()

        # v3.1 hand
        fh31, _ = p31.extract_features(hp32)
        lath31 = p31.mlp_extractor.forward_actor(fh31)
        mh31 = p31._bias_inputs(hp32)
        refs = hp32[HAND_REFS]
        on = (refs[..., 0] > 0.5) & (hp32["global"][:, G_PHASE_HAND] > 0.5).unsqueeze(1)
        bh, ah = th.nonzero(on, as_tuple=True)
        hc = hp32["hand_card"].float()
        r = th.round(refs[bh, ah]).long()
        cards = r[:, 1:]
        enc = p31.hand_head["enc"](p31.pi_features_extractor.encode("hand_card", hc))
        xh = th.cat([slot_features_n(hc, th.round(hp32["entity_counts"][:, 0]), bh, cards),
                     th.nn.functional.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), mh31[bh, ah]], 1)
        hh = th.tanh(p31.hand_head["inp"](xh) + gather_sum(enc, bh, cards) + p31.hand_head["ctx"](lath31)[bh])
        sath31 = (hh.abs() > 0.95).float().mean().item() * 100

        # A2 shop
        fa2, _ = pa2.extract_features(sh8)
        lata2 = pa2.mlp_extractor.forward_actor(fa2)
        b2, _, rows2 = shop_rows(sh8)
        xa2 = key_inputs(rows2, pa2.key_emb)
        inpa2 = pa2.shop_row(xa2)
        ctxa2 = pa2.shop_context(sh8, lata2)[b2]
        sata2 = (th.tanh(inpa2 + ctxa2).abs() > 0.95).float().mean().item() * 100
        cwa2 = pa2.shop_ctx.weight.norm().item()

        print(f"  {t:>2}M   | {lat31.pow(2).mean().sqrt().item():12.3f} {ctx31.std().item():8.2f} {inp31.std().item():8.2f} "
              f"{sat31:7.1f}% {sath31:7.1f}% {cw31:7.2f} | "
              f"{lata2.pow(2).mean().sqrt().item():10.3f} {ctxa2.std().item():8.2f} {inpa2.std().item():8.2f} "
              f"{sata2:7.1f}% {cwa2:7.2f}")


@th.no_grad()
def churn_all_seeds(states: list[dict], masks: list[np.ndarray]) -> None:
    print("\n" + "=" * 96)
    print("2. SHOP & HAND CHURN RATIOS ACROSS ALL 3 SEEDS (10M->15M and 5M->30M)")
    print("=" * 96)
    by_ph = defaultdict(list)
    for i, o in enumerate(states):
        by_ph[obs_phase(o)].append(i)
    pdata = {}
    for ph in ("blind_select", "hand_play", "shop", "pack"):
        idxs = by_ph[ph][:250]
        pdata[ph] = (
            stack_obs([states[i] for i in idxs]),
            stack_obs([to_v3_hand8(states[i]) for i in idxs]),
            th.as_tensor(np.stack([masks[i] for i in idxs]), dtype=th.bool),
        )

    def dists(model, is_v31):
        out = {}
        for ph, (o32, o8, m) in pdata.items():
            lg = model.policy.get_distribution(o32 if is_v31 else o8, action_masks=m).distribution.logits
            out[ph] = (th.softmax(lg, -1), th.log_softmax(lg, -1))
        return out

    def kl(d1, d2, ph):
        p1, lp1 = d1[ph]
        _, lp2 = d2[ph]
        return (p1 * th.where(p1 > 0, lp1 - lp2, 0.0)).sum(-1).mean().item()

    for rname, root, pref, is_v31 in [("v3.1", V31_RUNS, "v3_1", True), ("A2", A2_RUNS, "v3_0_short", False)]:
        for s in ("s1", "s2", "s3"):
            rdir = root / f"{pref}_{s}"
            ds = {t: dists(MaskablePPO.load(str(find_ckpt(rdir, t)), device="cpu"), is_v31)
                  for t in (5, 10, 15, 20, 25, 30)}
            # 5M->30M churn
            sh_sum = sum(kl(ds[a], ds[b], "shop") for a, b in [(5, 10), (10, 15), (15, 20), (20, 25), (25, 30)])
            sh_net = kl(ds[5], ds[30], "shop")
            hp_sum = sum(kl(ds[a], ds[b], "hand_play") for a, b in [(5, 10), (10, 15), (15, 20), (20, 25), (25, 30)])
            hp_net = kl(ds[5], ds[30], "hand_play")
            pk_sum = sum(kl(ds[a], ds[b], "pack") for a, b in [(5, 10), (10, 15), (15, 20), (20, 25), (25, 30)])
            pk_net = kl(ds[5], ds[30], "pack")
            print(f"  {rname:<4} {s} (5->30M): "
                  f"shop sum={sh_sum:5.2f} net={sh_net:5.2f} ({sh_net/sh_sum:.2f}) | "
                  f"pack sum={pk_sum:5.2f} net={pk_net:5.2f} ({pk_net/pk_sum:.2f}) | "
                  f"hand sum={hp_sum:5.2f} net={hp_net:5.2f} ({hp_net/hp_sum:.2f})")


def build_restore_env(is_v31: bool, seed: int = 1):
    prefix = f"TRAIN{seed}x"
    kw = {"obs_version": "v3", "reward_mode": "v3", "shop_visit_cap": 30}
    if is_v31:
        kw["hand_cap"] = 32
    rec = v3t.RecordingNativeVecEnv([f"{prefix}{i}" for i in range(8)], honest_menu=True, discard_menu=True,
                                    actions=2304, max_steps=1000, discard_draws=6, threads=2,
                                    shop_actions=True, shop_swaps=False, **kw)
    jl = jol.JokerOrderLayer(rec, "ao1", None, exposure=False)
    vn = VecNormalize(jl, norm_obs=False, norm_reward=True, clip_reward=10.0, gamma=0.99)
    return vn


def controlled_10m_update() -> None:
    print("\n" + "=" * 96)
    print("3. CONTROLLED 10M SINGLE-UPDATE DISSECTION (s1, v3.1 vs A2, exact v3_train.restore)")
    print("=" * 96)

    sched = v3t.Schedules(lr=3e-4, lr_kind="linear", lr_final=3e-5,
                          ent=0.03, ent_kind="linear", ent_final=0.005, steps=30_000_000)

    for rname, rdir, is_v31 in [("v3.1 s1", V31_RUNS / "v3_1_s1", True), ("A2 s1", A2_RUNS / "v3_0_short_s1", False)]:
        ckpt = find_ckpt(rdir, 10)
        print(f"\n--- [{rname}] Restoring {ckpt.name} ---")
        env = build_restore_env(is_v31, seed=1)
        bundle = v3t.load_bundle(ckpt)
        model = MaskablePPO.load(str(ckpt), env=env, device="cpu", verbose=0)
        model.set_logger(configure(None, []))
        v3t.restore(model, bundle)
        v3t.base_of(env)._reset_seeds()
        v3t.apply_schedules(model, sched)
        v3t.restore_rng(model, bundle)

        # Collect the exact 8,192-step rollout once!
        _, cb = model._setup_learn(total_timesteps=model.num_timesteps + 8192, reset_num_timesteps=False, callback=CallbackList([]))
        # Re-restore exact bundle state right after _setup_learn
        v3t.restore(model, bundle)
        v3t.restore_rng(model, bundle)
        model.collect_rollouts(env, cb, model.rollout_buffer, n_rollout_steps=model.n_steps)

        buf = model.rollout_buffer
        # Flatten buffer (n_steps, n_envs, ...) -> (8192, ...)
        obs_flat = {k: th.as_tensor(v.reshape(-1, *v.shape[2:]), dtype=th.float32) for k, v in buf.observations.items()}
        masks_flat = th.as_tensor(buf.action_masks.reshape(-1, buf.action_masks.shape[-1]), dtype=th.bool)
        acts_flat = th.as_tensor(buf.actions.reshape(-1), dtype=th.long)
        adv_flat = th.as_tensor(buf.advantages.reshape(-1), dtype=th.float32)
        rets_flat = buf.returns.reshape(-1)
        vals_flat = buf.values.reshape(-1)

        g_np = obs_flat["global"].numpy()
        phases = np.argmax(g_np[:, :6], axis=1)
        antes = np.round(g_np[:, 10] * 8).astype(int)

        # 3a. Critic explained_variance split by phase and ante INSIDE the real 10M rollout!
        def ev_fn(y_true, y_pred):
            vy = np.var(y_true)
            return float("nan") if vy < 1e-12 else float(1.0 - np.var(y_true - y_pred) / vy)

        print(f"  3a. Critic explained_variance in 10M rollout (N={len(rets_flat)}, overall EV={ev_fn(rets_flat, vals_flat):.3f}):")
        for pid, pname in PHASE_NAMES.items():
            idx = phases == pid
            if idx.sum() < 10:
                continue
            r_p, v_p = rets_flat[idx], vals_flat[idx]
            corr = float(np.corrcoef(r_p, v_p)[0, 1]) if np.std(r_p) > 1e-8 else float("nan")
            print(f"    phase={pname:<13} n={int(idx.sum()):4d} ({idx.mean()*100:4.1f}%) EV={ev_fn(r_p, v_p):6.3f} r={corr:6.3f} ret_sd={np.std(r_p):.3f} err_rms={np.sqrt(np.mean((r_p-v_p)**2)):.3f}")
        for alabel, mask_a in [("Ante 1-3", antes <= 3), ("Ante 4+", antes >= 4)]:
            idx = mask_a & (phases == 3)  # shop phase split by ante
            if idx.sum() >= 10:
                r_p, v_p = rets_flat[idx], vals_flat[idx]
                print(f"    shop {alabel:<9}  n={int(idx.sum()):4d} EV={ev_fn(r_p, v_p):6.3f} ret_sd={np.std(r_p):.3f}")

        # 3b. Cross-phase gradient cosine similarity (hand_play vs shop+pack) on shared extractor & trunk!
        hp_sel = np.where(phases == 1)[0][:1024]
        sp_sel = np.where((phases == 3) | (phases == 4))[0][:1024]

        def pg_grads_on(indices):
            model.policy.zero_grad()
            sub_o = {k: v[indices] for k, v in obs_flat.items()}
            sub_m = masks_flat[indices]
            sub_a = acts_flat[indices]
            sub_adv = adv_flat[indices]
            sub_adv = (sub_adv - sub_adv.mean()) / (sub_adv.std() + 1e-8)
            _, log_prob, entropy = model.policy.evaluate_actions(sub_o, sub_a, action_masks=sub_m)
            loss = -(log_prob * sub_adv).mean() - model.ent_coef * entropy.mean()
            loss.backward()
            return {n: (p.grad.detach().clone() if p.grad is not None else th.zeros_like(p))
                    for n, p in model.policy.named_parameters()}

        g_hp = pg_grads_on(hp_sel)
        g_sp = pg_grads_on(sp_sel)
        model.policy.zero_grad()

        def cos_group(prefix_list):
            v1 = th.cat([g_hp[n].flatten() for n in g_hp if any(n.startswith(p) for p in prefix_list)])
            v2 = th.cat([g_sp[n].flatten() for n in g_sp if any(n.startswith(p) for p in prefix_list)])
            n1, n2 = v1.norm().item(), v2.norm().item()
            cos = float((v1 @ v2).item() / max(1e-12, n1 * n2))
            return n1, n2, cos

        print(f"  3b. Cross-phase PG gradient norms & cosine(hand_play, shop+pack) at 10M:")
        groups = [("policy_net", ["mlp_extractor.policy_net."])]
        if is_v31:
            groups = [
                ("pi_extractor(all)", ["features_extractor."]),
                ("pi_key_emb", ["features_extractor.key_emb."]),
                ("pi_sets.joker", ["features_extractor.sets.joker."]),
                ("policy_net", ["mlp_extractor.policy_net."]),
            ]
        else:
            groups = [
                ("policy_net", ["mlp_extractor.policy_net."]),
                ("key_emb(shop)", ["key_emb."]),
            ]
        for gname, prefs in groups:
            n1, n2, c = cos_group(prefs)
            print(f"    {gname:<20}: ||g_hand||={n1:.4f}  ||g_shop||={n2:.4f}  cos={c:+.4f}")

        # 3c. Snapshot old distributions on the rollout states for exact per-phase KL after 1 update
        with th.no_grad():
            old_p = {}
            old_lp = {}
            for pid, pname in PHASE_NAMES.items():
                idx = np.where(phases == pid)[0]
                if len(idx) == 0:
                    continue
                sub_o = {k: v[idx] for k, v in obs_flat.items()}
                lg = model.policy.get_distribution(sub_o, action_masks=masks_flat[idx]).distribution.logits
                old_p[pname] = th.softmax(lg, -1)
                old_lp[pname] = th.log_softmax(lg, -1)

        # Save clean policy + optimizer state so every ablation runs on the EXACT same rollout & minibatch RNG
        base_policy_sd = copy.deepcopy(model.policy.state_dict())
        base_opt_sd = copy.deepcopy(model.policy.optimizer.state_dict())
        base_lr = model.lr_schedule(1.0)
        rng_after_rollout = (th.get_rng_state(), np.random.get_state())

        if is_v31:
            variants = [
                ("base", None, 1.0),
                ("freeze_extractor", ("features_extractor.",), 1.0),
                ("freeze_key_emb", ("features_extractor.key_emb.",), 1.0),
                ("freeze_trunk", ("mlp_extractor.policy_net.",), 1.0),
                ("freeze_shop_head", ("shop_head.",), 1.0),
                ("freeze_hand_head", ("hand_head.",), 1.0),
                ("freeze_action_net", ("action_net.",), 1.0),
                ("lr_div2", None, 0.5),
                ("lr_div3", None, 1 / 3),
            ]
        else:
            variants = [
                ("base", None, 1.0),
                ("freeze_trunk", ("mlp_extractor.policy_net.",), 1.0),
                ("freeze_shop_head", ("shop_row.", "shop_ctx.", "shop_mid.", "shop_out.", "shop_offer.", "key_emb."), 1.0),
                ("freeze_hand_head", ("slot_head.",), 1.0),
                ("freeze_action_net", ("action_net.",), 1.0),
            ]

        print(f"  3c. One controlled 5-epoch PPO update at 10M (lr={base_lr:.6f}):")
        print(f"    {'Variant':<18} {'approxKL':>9} {'clip':>6} {'pgLoss':>8} | {'allKL':>7} {'handKL':>7} {'shopKL':>7} {'packKL':>7} {'blndKL':>7} | {'%hand':>5} {'%shop':>5} {'%pack':>5}")
        for vname, freeze_prefs, lr_mult in variants:
            model.policy.load_state_dict(base_policy_sd)
            model.policy.optimizer.load_state_dict(base_opt_sd)
            for pname, p in model.policy.named_parameters():
                p.requires_grad_(not (freeze_prefs and any(pname.startswith(pr) for pr in freeze_prefs)))
            from stable_baselines3.common.utils import ConstantSchedule
            model.lr_schedule = ConstantSchedule(base_lr * lr_mult)
            th.set_rng_state(rng_after_rollout[0])
            np.random.set_state(rng_after_rollout[1])
            model.train()
            nv = model.logger.name_to_value
            akl = float(nv.get("train/approx_kl", 0.0))
            cf = float(nv.get("train/clip_fraction", 0.0))
            pgl = float(nv.get("train/policy_gradient_loss", 0.0))

            with th.no_grad():
                ph_kl = {}
                ph_cnt = {}
                for pid, pname in PHASE_NAMES.items():
                    idx = np.where(phases == pid)[0]
                    if len(idx) == 0:
                        ph_kl[pname] = 0.0
                        ph_cnt[pname] = 0
                        continue
                    sub_o = {k: v[idx] for k, v in obs_flat.items()}
                    lg = model.policy.get_distribution(sub_o, action_masks=masks_flat[idx]).distribution.logits
                    lp2 = th.log_softmax(lg, -1)
                    p1, lp1 = old_p[pname], old_lp[pname]
                    ph_kl[pname] = (p1 * th.where(p1 > 0, lp1 - lp2, 0.0)).sum(-1).mean().item()
                    ph_cnt[pname] = len(idx)
                tot_n = sum(ph_cnt.values())
                all_kl = sum(ph_kl[k] * ph_cnt[k] for k in ph_kl) / max(1, tot_n)
                sh_h = (ph_kl["hand_play"] * ph_cnt["hand_play"]) / max(1e-12, all_kl * tot_n) * 100
                sh_s = (ph_kl["shop"] * ph_cnt["shop"]) / max(1e-12, all_kl * tot_n) * 100
                sh_p = (ph_kl["pack"] * ph_cnt["pack"]) / max(1e-12, all_kl * tot_n) * 100
            print(f"    {vname:<18} {akl:9.5f} {cf:6.3f} {pgl:8.4f} | {all_kl:7.4f} {ph_kl['hand_play']:7.4f} "
                  f"{ph_kl['shop']:7.4f} {ph_kl['pack']:7.4f} {ph_kl['blind_select']:7.4f} | {sh_h:4.1f}% {sh_s:4.1f}% {sh_p:4.1f}%")


def weight_norm_audit() -> None:
    print("\n" + "=" * 96)
    print("4. TRUNK & HEAD WEIGHT NORMS + LATENT NORM (s1, s2, s3 at 30M, and s1 over time)")
    print("=" * 96)
    for rname, root, pref in [("v3.1", V31_RUNS, "v3_1"), ("A2", A2_RUNS, "v3_0_short")]:
        print(f"\n  [{rname}] policy_net layer norms (1M, 5M, 10M, 20M, 30M on s1; and s2/s3 at 30M):")
        for tag, path in [("s1 1M", find_ckpt(root / f"{pref}_s1", 1)),
                          ("s1 5M", find_ckpt(root / f"{pref}_s1", 5)),
                          ("s1 10M", find_ckpt(root / f"{pref}_s1", 10)),
                          ("s1 20M", find_ckpt(root / f"{pref}_s1", 20)),
                          ("s1 30M", root / f"{pref}_s1/final.zip"),
                          ("s2 30M", root / f"{pref}_s2/final.zip"),
                          ("s3 30M", root / f"{pref}_s3/final.zip")]:
            p = MaskablePPO.load(str(path), device="cpu").policy
            pn = p.mlp_extractor.policy_net
            vn = p.mlp_extractor.value_net
            # pn[0]=LN, pn[1]=Lin1, pn[3]=Lin2
            l1w = pn[1].weight.norm().item()
            l2w = pn[3].weight.norm().item()
            l1b = pn[1].bias.norm().item()
            l2b = pn[3].bias.norm().item()
            v1w = vn[1].weight.norm().item()
            v2w = vn[3].weight.norm().item()
            # Spectral norm (largest singular value) of Lin1 and Lin2!
            s1 = th.linalg.svdvals(pn[1].weight)[0].item()
            s2 = th.linalg.svdvals(pn[3].weight)[0].item()
            print(f"    {tag:<7}: pi_L1 F={l1w:6.2f} σmax={s1:5.2f} b={l1b:5.2f} | "
                  f"pi_L2 F={l2w:6.2f} σmax={s2:5.2f} b={l2b:5.2f} | vf_L1={v1w:6.2f} vf_L2={v2w:6.2f}")


def main() -> None:
    controlled_10m_update()
    weight_norm_audit()


if __name__ == "__main__":
    main()
