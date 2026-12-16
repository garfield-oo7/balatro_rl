"""Checkpoint internal diagnostics for arm L (v3_1L) vs plain v3.1 vs A2 at 1M-5M.

Strictly read-only on jobs/. Caps PyTorch to 2 CPU threads, forward passes only (no training).
Writes CSVs beside this script.
"""
from __future__ import annotations

import csv
import math
import statistics as st
import sys
from pathlib import Path

import numpy as np
import torch as th
import torch.nn.functional as F

th.set_num_threads(2)

REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
sys.path.insert(0, str(REPO / "scripts"))

from sb3_contrib import MaskablePPO
from evaluate import make_env
from jackdaw.env.observation import NUM_CENTER_KEYS, _CENTER_KEY_TO_ID
from shop_view import BUY, JOKER, KEY, NEXT_ROUND, REROLL, SHOP_TYPES, TYPE
from slot_head import N_CARDS, N_SLOTS, slot_features, slot_layout
from v3_policy import key_inputs, shop_rows

OUT = Path(__file__).resolve().parent
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
RUNS = {
    "v3_1L": JOBS / "v31t/run/runs/jackdaw_0.2.3",
    "v3.1": JOBS / "v31/run/runs/jackdaw_0.2.3",
    "A2": JOBS / "v3a2/run/runs/jackdaw_0.2.3",
}
PREFIX = {"v3_1L": "v3_1L", "v3.1": "v3_1", "A2": "v3_0_short"}
PHASE_NAMES = {0: "blind_select", 1: "hand_play", 2: "round_eval", 3: "shop", 4: "pack"}

STRONG_JOKERS = [
    "j_blueprint", "j_brainstorm", "j_cavendish", "j_card_sharp",
    "j_constellation", "j_hologram", "j_abstract", "j_throwback",
]
WEAK_JOKERS = [
    "j_joker", "j_8_ball", "j_seance", "j_superposition",
    "j_sixth_sense", "j_ring_master", "j_credit_card", "j_splash",
]


def ckpt_path(recipe: str, seed: str, step: int | str) -> Path:
    base = RUNS[recipe] / f"{PREFIX[recipe]}_{seed}"
    if step == "5M":
        if recipe == "v3_1L":
            return base / "final.zip"
        return base / "ckpt/ppo_5013504_steps.zip"
    return base / f"ckpt/ppo_{step}_steps.zip"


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


@th.no_grad()
def get_masked_logits(model: MaskablePPO, obs_t: dict[str, th.Tensor], masks_t: th.Tensor) -> th.Tensor:
    pol = model.policy
    f_pi, _ = pol.extract_features(obs_t)
    lat_pi = pol.mlp_extractor.forward_actor(f_pi)
    pol._menu = pol._bias_inputs(obs_t)
    logits = pol._logits_from_latent(lat_pi)
    return logits.masked_fill(~masks_t, -1e8)


def kl_and_tv(logits_p: th.Tensor, logits_q: th.Tensor) -> tuple[float, float]:
    lp = F.log_softmax(logits_p, dim=-1)
    lq = F.log_softmax(logits_q, dim=-1)
    p = lp.exp()
    q = lq.exp()
    kl = (p * (lp - lq)).sum(-1).mean().item()
    tv = 0.5 * (p - q).abs().sum(-1).mean().item()
    return kl, tv


@th.no_grad()
def measure_model_internals(model: MaskablePPO, recipe: str, phase_batches: dict) -> dict:
    """Measure latent norms (raw, post-LN, critic), LN affine stats, head saturation & active units."""
    pol = model.policy
    is_a2 = recipe == "A2"
    has_ln = bool(getattr(pol, "latent_norm", False))
    res: dict = {}

    if has_ln:
        w = pol.latent_ln.weight.detach()
        b = pol.latent_ln.bias.detach()
        res["ln_w_mean"] = w.mean().item()
        res["ln_w_rms"] = w.pow(2).mean().sqrt().item()
        res["ln_w_min"] = w.min().item()
        res["ln_w_max"] = w.max().item()
        res["ln_b_rms"] = b.pow(2).mean().sqrt().item()
        res["ln_b_maxabs"] = b.abs().max().item()
    else:
        for k in ("ln_w_mean", "ln_w_rms", "ln_w_min", "ln_w_max", "ln_b_rms", "ln_b_maxabs"):
            res[k] = float("nan")

    for ph in ("hand_play", "shop", "pack", "blind_select"):
        obs_t = phase_batches[ph]["obs8" if is_a2 else "obs32"]
        f_pi, f_vf = pol.extract_features(obs_t)
        z_raw = pol.mlp_extractor.forward_actor(f_pi)
        z_vf = pol.mlp_extractor.forward_critic(f_vf)
        z_post = pol.latent_ln(z_raw) if has_ln else z_raw
        res[f"{ph}_zraw_norm"] = z_raw.norm(dim=-1).mean().item()
        res[f"{ph}_zraw_rms"] = z_raw.pow(2).mean(dim=-1).sqrt().mean().item()
        res[f"{ph}_zpost_norm"] = z_post.norm(dim=-1).mean().item()
        res[f"{ph}_zpost_rms"] = z_post.pow(2).mean(dim=-1).sqrt().mean().item()
        res[f"{ph}_zvf_norm"] = z_vf.norm(dim=-1).mean().item()
        res[f"{ph}_zvf_rms"] = z_vf.pow(2).mean(dim=-1).sqrt().mean().item()

        if ph == "shop":
            b_idx, _, rows = shop_rows(obs_t)
            if is_a2:
                key = th.round(rows[..., KEY]).long().clamp(0, pol.n_keys)
                x = th.cat([rows[..., :KEY], rows[..., KEY + 1:], pol.key_emb(key)], -1)
                pre_inp = pol.shop_row(x)
                pre_ctx = pol.shop_context(obs_t, z_post)[b_idx]
                h1 = th.tanh(pre_inp + pre_ctx)
                h2 = th.tanh(pol.shop_mid(h1))
            else:
                x = key_inputs(rows, pol.pi_features_extractor.key_emb)
                pre_inp = pol.shop_head["inp"](x)
                pre_ctx = pol.shop_head["ctx"](pol.shop_context(obs_t, z_post))[b_idx]
                h1 = th.tanh(pre_inp + pre_ctx)
                h2 = th.tanh(pol.shop_head["mid"](h1))
            res["shop_inp_std"] = pre_inp.std().item()
            res["shop_ctx_std"] = pre_ctx.std().item()
            res["shop_sat95"] = (h1.abs() > 0.95).float().mean().item() * 100.0
            res["shop_sat99"] = (h1.abs() > 0.99).float().mean().item() * 100.0
            res["shop_mid_sat95"] = (h2.abs() > 0.95).float().mean().item() * 100.0
            # Active units: units whose 1-h1^2 > 0.1 on average (i.e. |h1| < 0.95) AND vary across rows of same state
            # Per-state row discrimination: mean over states of number of units with within-state row-std > 0.05
            act_counts = []
            for bi in range(obs_t["global"].shape[0]):
                hb = h1[b_idx == bi]
                if hb.shape[0] >= 3:
                    act_counts.append((hb.std(dim=0) > 0.05).sum().item())
            res["shop_active_units"] = st.fmean(act_counts) if act_counts else float("nan")

        if ph == "hand_play":
            menu = pol._bias_inputs(obs_t)
            pol._obs = None
            pol._menu = None
            if is_a2:
                kind, sel, on = slot_layout(obs_t)
                idx = th.nonzero(on).squeeze(1)
                kind, sel = kind[idx], sel[idx]
                in_hand = (th.arange(N_CARDS) < th.round(obs_t["entity_counts"][idx, 0]).unsqueeze(1)).float()
                x = th.cat([
                    slot_features(obs_t["hand_card"][idx].float(), sel, in_hand),
                    F.one_hot(kind, 3)[..., 1:].float(),
                    menu[idx, :N_SLOTS],
                    z_post[idx].unsqueeze(1).expand(-1, N_SLOTS, -1),
                ], -1)
                lin = pol.slot_head[0]
                pre_card = x[..., :72] @ lin.weight[:, :72].T + lin.bias
                pre_ctx = x[..., 72:] @ lin.weight[:, 72:].T
                valid = kind > 0
                h = th.tanh(pre_card + pre_ctx)[valid]
                res["hand_inp_std"] = pre_card[valid].std().item()
                res["hand_ctx_std"] = pre_ctx[valid].std().item()
                res["hand_sat95"] = (h.abs() > 0.95).float().mean().item() * 100.0
                res["hand_sat99"] = (h.abs() > 0.99).float().mean().item() * 100.0
            else:
                from v31_policy import HAND_REFS, G_PHASE_HAND, gather_sum, slot_features_n
                refs = obs_t[HAND_REFS]
                on = (refs[..., 0] > 0.5) & (obs_t["global"][:, G_PHASE_HAND] > 0.5).unsqueeze(1)
                b_idx, a_idx = th.nonzero(on, as_tuple=True)
                hc = obs_t["hand_card"].float()
                r = th.round(refs[b_idx, a_idx]).long()
                cards = r[:, 1:]
                head = pol.hand_head
                enc = head["enc"](pol.pi_features_extractor.encode("hand_card", hc))
                x = th.cat([
                    slot_features_n(hc, th.round(obs_t["entity_counts"][:, 0]), b_idx, cards),
                    F.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(),
                    menu[b_idx, a_idx],
                ], 1)
                pre_card = head["inp"](x) + gather_sum(enc, b_idx, cards)
                pre_ctx = head["ctx"](z_post)[b_idx]
                h = th.tanh(pre_card + pre_ctx)
                res["hand_inp_std"] = pre_card.std().item()
                res["hand_ctx_std"] = pre_ctx.std().item()
                res["hand_sat95"] = (h.abs() > 0.95).float().mean().item() * 100.0
                res["hand_sat99"] = (h.abs() > 0.99).float().mean().item() * 100.0

    # Weight Frobenius norms
    def wnorm(name_list: list[str]) -> float:
        tot = 0.0
        for pname, p in pol.named_parameters():
            if any(pname.startswith(pref) for pref in name_list):
                tot += p.detach().pow(2).sum().item()
        return math.sqrt(tot)

    res["w_policy_net"] = wnorm(["mlp_extractor.policy_net"])
    res["w_action_net"] = wnorm(["action_net"])
    if is_a2:
        res["w_shop_ctx"] = wnorm(["shop_ctx"])
        res["w_shop_out"] = wnorm(["shop_out"])
        res["w_hand_ctx"] = pol.slot_head[0].weight[:, 72:].detach().norm().item()
        res["w_hand_out"] = wnorm(["slot_head.2"])
    else:
        res["w_shop_ctx"] = wnorm(["shop_head.ctx"])
        res["w_shop_out"] = wnorm(["shop_head.out"])
        res["w_hand_ctx"] = wnorm(["hand_head.ctx"])
        res["w_hand_out"] = wnorm(["hand_head.out"])

    return res


@th.no_grad()
def adam_step_sensitivity(model: MaskablePPO, recipe: str, phase_batches: dict, eps: float = 2.55e-4, n_draws: int = 4) -> dict:
    """Estimate per-phase KL induced by an Adam-like random ±eps parameter step (sign-noise at 5M lr),
    decomposed by module group (all actor, trunk+extractor only, heads only). Restores exact weights after."""
    pol = model.policy
    is_a2 = recipe == "A2"
    base_logits = {}
    for ph in ("hand_play", "shop", "pack", "blind_select"):
        b = phase_batches[ph]
        base_logits[ph] = get_masked_logits(model, b["obs8" if is_a2 else "obs32"], b["masks"])

    def is_actor_param(name: str) -> bool:
        if name.startswith("vf_features_extractor") or name.startswith("mlp_extractor.value_net") or name.startswith("value_net"):
            return False
        return True

    def is_trunk_ext(name: str) -> bool:
        return name.startswith("pi_features_extractor") or name.startswith("mlp_extractor.policy_net") or name.startswith("latent_ln")

    groups = {
        "all_actor": [p for n, p in pol.named_parameters() if is_actor_param(n)],
        "trunk_ext": [p for n, p in pol.named_parameters() if is_actor_param(n) and is_trunk_ext(n)],
        "heads_only": [p for n, p in pol.named_parameters() if is_actor_param(n) and not is_trunk_ext(n)],
    }
    out = {}
    gen = th.Generator().manual_seed(20261217)
    for gname, plist in groups.items():
        ph_kls = {ph: [] for ph in ("hand_play", "shop", "pack", "blind_select")}
        for _ in range(n_draws):
            deltas = []
            for p in plist:
                d = th.randint(0, 2, p.shape, generator=gen, dtype=p.dtype) * 2.0 - 1.0
                d.mul_(eps)
                p.add_(d)
                deltas.append(d)
            for ph in ("hand_play", "shop", "pack", "blind_select"):
                b = phase_batches[ph]
                l_new = get_masked_logits(model, b["obs8" if is_a2 else "obs32"], b["masks"])
                kl, _ = kl_and_tv(base_logits[ph], l_new)
                ph_kls[ph].append(kl)
            for p, d in zip(plist, deltas):
                p.sub_(d)
        for ph in ("hand_play", "shop", "pack", "blind_select"):
            out[f"{gname}_{ph}_kl"] = st.fmean(ph_kls[ph])
    return out


@th.no_grad()
def main() -> None:
    print("Loading 5M s1 models to collect fixed real observation set (16 deals, hand_len <= 8)...")
    m_L_s1 = MaskablePPO.load(str(ckpt_path("v3_1L", "s1", "5M")), device="cpu")
    m_A2_s1 = MaskablePPO.load(str(ckpt_path("A2", "s1", "5M")), device="cpu")

    env32 = make_env(
        honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
        max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32,
    )
    states, masks = [], []
    for di in range(16):
        obs, _ = env32.reset(seed=1_100_000 + di)
        done = False
        use_a2 = di >= 8
        while not done:
            m = np.asarray(env32.action_masks(), dtype=bool)
            hl = int(round(float(obs["entity_counts"][0])))
            if hl <= 8:
                states.append({k: v.copy() for k, v in obs.items()})
                masks.append(m.copy())
            if use_a2 and hl <= 8:
                act, _ = m_A2_s1.predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
            else:
                act, _ = m_L_s1.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc

    by_ph = {ph: [] for ph in ("hand_play", "shop", "pack", "blind_select")}
    for i, o in enumerate(states):
        ph = obs_phase(o)
        if ph in by_ph:
            by_ph[ph].append(i)
    caps = {"hand_play": 180, "shop": 160, "pack": 80, "blind_select": 80}
    phase_batches = {}
    for ph, idxs in by_ph.items():
        sub = idxs[:caps[ph]]
        phase_batches[ph] = {
            "idxs": sub,
            "obs32": stack_obs([states[i] for i in sub]),
            "obs8": stack_obs([to_v3_hand8(states[i]) for i in sub]),
            "masks": th.as_tensor(np.stack([masks[i] for i in sub]), dtype=th.bool),
        }
        print(f"  Phase {ph:<12}: collected {len(idxs)}, using {len(sub)} real states")

    # ---------------------------------------------------------------- 1. Trajectory 1M..5M on s1
    print("\n" + "=" * 100)
    print("1. LATENT NORM, LAYERNORM AFFINE, AND HEAD SATURATION TRAJECTORY (s1, 1M -> 5M)")
    print("=" * 100)
    steps = [1032192, 2015232, 3047424, 4030464, "5M"]
    step_labels = ["1M", "2M", "3M", "4M", "5M"]
    traj_rows = []
    hdr = (
        f"{'Step':>4} {'Run':<5} | {'hand_zRaw':>9} {'hand_zPost':>10} {'shop_zPost':>10} {'zVF_hand':>8} | "
        f"{'LN_w_rms':>8} {'LN_w_max':>8} | {'sh_ctx':>6} {'sh_inp':>6} {'sh_sat95':>8} {'sh_act':>6} | {'hd_sat95':>8}"
    )
    print(hdr)
    print("-" * len(hdr))
    for stp, lbl in zip(steps, step_labels):
        for r in ("v3_1L", "v3.1", "A2"):
            mdl = m_L_s1 if (r == "v3_1L" and stp == "5M") else (m_A2_s1 if (r == "A2" and stp == "5M") else MaskablePPO.load(str(ckpt_path(r, "s1", stp)), device="cpu"))
            m = measure_model_internals(mdl, r, phase_batches)
            print(
                f"{lbl:>4} {r:<5} | {m['hand_play_zraw_norm']:9.2f} {m['hand_play_zpost_norm']:10.2f} "
                f"{m['shop_zpost_norm']:10.2f} {m['hand_play_zvf_norm']:8.2f} | "
                f"{m['ln_w_rms']:8.3f} {m['ln_w_max']:8.3f} | "
                f"{m['shop_ctx_std']:6.2f} {m['shop_inp_std']:6.2f} {m['shop_sat95']:7.1f}% {m['shop_active_units']:6.1f} | "
                f"{m['hand_sat95']:7.1f}%"
            )
            traj_rows.append({"step": lbl, "recipe": r, "seed": "s1"} | {k: round(v, 4) if isinstance(v, float) and not math.isnan(v) else "" for k, v in m.items()})
    with open(OUT / "internals_trajectory.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(traj_rows[0].keys()))
        w.writeheader()
        w.writerows(traj_rows)

    # ---------------------------------------------------------------- 2. All 3 seeds at 5M
    print("\n" + "=" * 100)
    print("2. ALL 3 SEEDS AT 5M: LATENT NORMS, SATURATION, ACTIVE UNITS, AND WEIGHT NORMS")
    print("=" * 100)
    models_5m = {
        "v3_1L": {"s1": m_L_s1, "s2": MaskablePPO.load(str(ckpt_path("v3_1L", "s2", "5M")), device="cpu"),
                  "s3": MaskablePPO.load(str(ckpt_path("v3_1L", "s3", "5M")), device="cpu")},
        "v3.1": {s: MaskablePPO.load(str(ckpt_path("v3.1", s, "5M")), device="cpu") for s in ("s1", "s2", "s3")},
        "A2": {"s1": m_A2_s1, "s2": MaskablePPO.load(str(ckpt_path("A2", "s2", "5M")), device="cpu"),
               "s3": MaskablePPO.load(str(ckpt_path("A2", "s3", "5M")), device="cpu")},
    }
    seed_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        for s in ("s1", "s2", "s3"):
            m = measure_model_internals(models_5m[r][s], r, phase_batches)
            print(
                f"  {r:<5} {s}: hand_zRaw={m['hand_play_zraw_norm']:5.2f} zPost={m['hand_play_zpost_norm']:5.2f} "
                f"shop_zPost={m['shop_zpost_norm']:5.2f} (rms={m['shop_zpost_rms']:.2f}) | "
                f"LNw={m['ln_w_rms']:.3f} | sh_ctx={m['shop_ctx_std']:.2f} sh_inp={m['shop_inp_std']:.2f} "
                f"sh_sat95={m['shop_sat95']:5.1f}% act={m['shop_active_units']:4.1f} | "
                f"hd_sat95={m['hand_sat95']:5.1f}% | w(pnet/shCtx/shOut/hdCtx)={m['w_policy_net']:.1f}/{m['w_shop_ctx']:.1f}/{m['w_shop_out']:.1f}/{m['w_hand_ctx']:.1f}"
            )
            seed_rows.append({"recipe": r, "seed": s} | {k: round(v, 4) if isinstance(v, float) and not math.isnan(v) else "" for k, v in m.items()})
        print("-" * 100)
    with open(OUT / "internals_5m_seeds.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(seed_rows[0].keys()))
        w.writeheader()
        w.writerows(seed_rows)

    # ---------------------------------------------------------------- 3. Per-phase Checkpoint Drift & Adam-Step KL Sensitivity
    print("\n" + "=" * 100)
    print("3. WHY IS v3_1L approx_kl STILL 0.022 (vs v3.1 0.029, A2 0.013)?")
    print("   3A. Per-phase KL drift: 4M -> 5M (all recipes) and 4.964M -> 5.005M (v3_1L, 5 updates)")
    print("=" * 100)
    drift_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        ph_kls = {ph: [] for ph in ("hand_play", "shop", "pack", "blind_select")}
        dz_post_shop = []
        dz_raw_shop = []
        dtheta = []
        for s in ("s1", "s2", "s3"):
            m4 = MaskablePPO.load(str(ckpt_path(r, s, 4030464)), device="cpu")
            m5 = models_5m[r][s]
            is_a2 = r == "A2"
            # Actor parameter L2 delta 4M -> 5M
            sq = 0.0
            for (n4, p4), (n5, p5) in zip(m4.policy.named_parameters(), m5.policy.named_parameters()):
                if n4.startswith("vf_") or n4.startswith("mlp_extractor.value_net") or n4.startswith("value_net"):
                    continue
                sq += (p5.detach() - p4.detach()).pow(2).sum().item()
            dtheta.append(math.sqrt(sq))
            row = {"pair": "4M->5M", "recipe": r, "seed": s, "actor_dtheta": round(math.sqrt(sq), 4)}
            for ph in ("hand_play", "shop", "pack", "blind_select"):
                b = phase_batches[ph]
                obs_t = b["obs8" if is_a2 else "obs32"]
                l4 = get_masked_logits(m4, obs_t, b["masks"])
                l5 = get_masked_logits(m5, obs_t, b["masks"])
                kl, tv = kl_and_tv(l4, l5)
                ph_kls[ph].append(kl)
                row[f"{ph}_kl"] = round(kl, 5)
                row[f"{ph}_tv"] = round(tv, 5)
                if ph == "shop":
                    f4, _ = m4.policy.extract_features(obs_t)
                    z4_raw = m4.policy.mlp_extractor.forward_actor(f4)
                    z4_post = m4.policy.latent_ln(z4_raw) if getattr(m4.policy, "latent_norm", False) else z4_raw
                    f5, _ = m5.policy.extract_features(obs_t)
                    z5_raw = m5.policy.mlp_extractor.forward_actor(f5)
                    z5_post = m5.policy.latent_ln(z5_raw) if getattr(m5.policy, "latent_norm", False) else z5_raw
                    dz_raw_shop.append((z5_raw - z4_raw).norm(dim=-1).mean().item())
                    dz_post_shop.append((z5_post - z4_post).norm(dim=-1).mean().item())
                    row["shop_dz_raw"] = round(dz_raw_shop[-1], 3)
                    row["shop_dz_post"] = round(dz_post_shop[-1], 3)
            drift_rows.append(row)
        print(
            f"  4M->5M {r:<5} (3-copy mean): handKL={st.fmean(ph_kls['hand_play']):.4f} "
            f"shopKL={st.fmean(ph_kls['shop']):.4f} packKL={st.fmean(ph_kls['pack']):.4f} "
            f"blindKL={st.fmean(ph_kls['blind_select']):.4f} | "
            f"shop ||Δz_raw||={st.fmean(dz_raw_shop):.2f} ||Δz_post||={st.fmean(dz_post_shop):.2f} | ||Δθ_actor||={st.fmean(dtheta):.2f}"
        )

    # Short-window 5-update drift for v3_1L: 4,964,352 -> 5,005,312 (5 updates!)
    ph_short = {ph: [] for ph in ("hand_play", "shop", "pack", "blind_select")}
    for s in ("s1", "s2", "s3"):
        ma = MaskablePPO.load(str(ckpt_path("v3_1L", s, 4964352)), device="cpu")
        mb = models_5m["v3_1L"][s]
        row = {"pair": "4.964M->5.005M(5upd)", "recipe": "v3_1L", "seed": s, "actor_dtheta": ""}
        for ph in ("hand_play", "shop", "pack", "blind_select"):
            b = phase_batches[ph]
            la = get_masked_logits(ma, b["obs32"], b["masks"])
            lb = get_masked_logits(mb, b["obs32"], b["masks"])
            kl, tv = kl_and_tv(la, lb)
            ph_short[ph].append(kl)
            row[f"{ph}_kl"] = round(kl, 5)
            row[f"{ph}_tv"] = round(tv, 5)
        drift_rows.append(row)
    print(
        f"  4.964M->5.005M (5 upd) v3_1L (3-copy mean): handKL={st.fmean(ph_short['hand_play']):.4f} "
        f"shopKL={st.fmean(ph_short['shop']):.4f} packKL={st.fmean(ph_short['pack']):.4f} "
        f"blindKL={st.fmean(ph_short['blind_select']):.4f}"
    )

    print("\n   3B. Adam-like ±lr (2.55e-4) random sign-step KL sensitivity by module & phase (5M, 3-copy mean):")
    sens_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        agg = {}
        for s in ("s1", "s2", "s3"):
            d = adam_step_sensitivity(models_5m[r][s], r, phase_batches, eps=2.55e-4, n_draws=4)
            sens_rows.append({"recipe": r, "seed": s} | {k: round(v, 6) for k, v in d.items()})
            for k, v in d.items():
                agg.setdefault(k, []).append(v)
        print(
            f"  {r:<5} ALL_ACTOR : hand={st.fmean(agg['all_actor_hand_play_kl']):.5f} "
            f"shop={st.fmean(agg['all_actor_shop_kl']):.5f} pack={st.fmean(agg['all_actor_pack_kl']):.5f} "
            f"blind={st.fmean(agg['all_actor_blind_select_kl']):.5f}"
        )
        print(
            f"        TRUNK+EXT : hand={st.fmean(agg['trunk_ext_hand_play_kl']):.5f} "
            f"shop={st.fmean(agg['trunk_ext_shop_kl']):.5f} pack={st.fmean(agg['trunk_ext_pack_kl']):.5f} "
            f"blind={st.fmean(agg['trunk_ext_blind_select_kl']):.5f}"
        )
        print(
            f"        HEADS_ONLY: hand={st.fmean(agg['heads_only_hand_play_kl']):.5f} "
            f"shop={st.fmean(agg['heads_only_shop_kl']):.5f} pack={st.fmean(agg['heads_only_pack_kl']):.5f} "
            f"blind={st.fmean(agg['heads_only_blind_select_kl']):.5f}"
        )

    with open(OUT / "internals_phase_drift.csv", "w", newline="") as f:
        keys = sorted({k for row in drift_rows for k in row.keys()})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(drift_rows)

    with open(OUT / "internals_adam_sensitivity.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sens_rows[0].keys()))
        w.writeheader()
        w.writerows(sens_rows)

    # ---------------------------------------------------------------- 4. Counterfactual Probes at 5M
    print("\n" + "=" * 100)
    print("4. COUNTERFACTUAL SHOP & SKIP PROBES AT 5M (ALL 3 SEEDS)")
    print("=" * 100)
    REROLL_COL = TYPE.start + SHOP_TYPES.index(REROLL)
    NEXT_COL = TYPE.start + SHOP_TYPES.index(NEXT_ROUND)
    BUY_COL = TYPE.start + SHOP_TYPES.index(BUY)

    cf_rows = []
    # 4A: Cash sensitivity ($8 vs $65 in global only, shop rows fixed)
    rr_states = []
    for i in by_ph["shop"]:
        o = states[i]
        refs, base = o["shop_refs"], o["shop_base"]
        rr_a = nr_a = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            bi = int(round(refs[a, 0])) - 1
            if base[bi, REROLL_COL] > 0.5:
                rr_a = int(a)
            elif base[bi, NEXT_COL] > 0.5:
                nr_a = int(a)
        if rr_a is not None and nr_a is not None:
            rr_states.append((i, rr_a, nr_a))
    rr_sub = rr_states[:120]
    sh_lo, sh_hi, sh_m = [], [], []
    for i, rr_a, nr_a in rr_sub:
        o_lo = {k: v.copy() for k, v in states[i].items()}
        o_hi = {k: v.copy() for k, v in states[i].items()}
        o_lo["global"][12], o_lo["global"][229], o_lo["global"][233] = math.log2(9), 1 / 5.0, math.log2(4)
        o_hi["global"][12], o_hi["global"][229], o_hi["global"][233] = math.log2(66), 1.0, math.log2(41)
        sh_lo.append(o_lo)
        sh_hi.append(o_hi)
        sh_m.append(masks[i])
    m_rr = th.as_tensor(np.stack(sh_m), dtype=th.bool)

    print(f"  4A. Global cash counterfactual ($8 -> $65, shop rows fixed, n={len(rr_sub)}):")
    for r in ("v3_1L", "v3.1", "A2"):
        is_a2 = r == "A2"
        tlo = stack_obs([to_v3_hand8(o) for o in sh_lo] if is_a2 else sh_lo)
        thi = stack_obs([to_v3_hand8(o) for o in sh_hi] if is_a2 else sh_hi)
        for s in ("s1", "s2", "s3"):
            llo = get_masked_logits(models_5m[r][s], tlo, m_rr)
            lhi = get_masked_logits(models_5m[r][s], thi, m_rr)
            diffs = [(lhi[k_i, rr_a] - lhi[k_i, nr_a] - (llo[k_i, rr_a] - llo[k_i, nr_a])).item() for k_i, (_, rr_a, nr_a) in enumerate(rr_sub)]
            p_lo = sum(int(llo[k_i].argmax().item() == rr_a) for k_i, (_, rr_a, _) in enumerate(rr_sub)) / len(rr_sub)
            p_hi = sum(int(lhi[k_i].argmax().item() == rr_a) for k_i, (_, rr_a, _) in enumerate(rr_sub)) / len(rr_sub)
            print(f"    {r:<5} {s}: Δ(Reroll-NextRound)={st.fmean(diffs):+6.3f} | greedy Reroll%: $8={p_lo*100:4.1f}% -> $65={p_hi*100:4.1f}%")
            cf_rows.append({"probe": "cash_8_to_65", "recipe": r, "seed": s, "metric1": round(st.fmean(diffs), 4), "metric2": round(p_lo, 4), "metric3": round(p_hi, 4)})

    # 4B: Strong vs Weak Joker BuyCard valuation
    buy_states = []
    for i in by_ph["shop"]:
        o = states[i]
        refs, base = o["shop_refs"], o["shop_base"]
        buy_a = nr_a = buy_b = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            bi = int(round(refs[a, 0])) - 1
            if base[bi, BUY_COL] > 0.5 and base[bi, JOKER.start] > 0.0:
                buy_a, buy_b = int(a), bi
            elif base[bi, NEXT_COL] > 0.5:
                nr_a = int(a)
        if buy_a is not None and nr_a is not None:
            buy_states.append((i, buy_a, buy_b, nr_a))
    buy_sub = buy_states[:80]
    print(f"\n  4B. Shop BuyCard Joker valuation (8 strong vs 8 weak jokers swapped in row KEY, n={len(buy_sub)}):")
    for r in ("v3_1L", "v3.1", "A2"):
        is_a2 = r == "A2"
        for s in ("s1", "s2", "s3"):
            scores = {}
            for jk in STRONG_JOKERS + WEAK_JOKERS:
                kid = float(_CENTER_KEY_TO_ID[jk])
                mod = []
                ms = []
                for idx_s, buy_a, buy_b, nr_a in buy_sub:
                    o = {k: v.copy() for k, v in states[idx_s].items()}
                    o["shop_base"][buy_b, KEY] = kid
                    mod.append(to_v3_hand8(o) if is_a2 else o)
                    ms.append(masks[idx_s])
                lt = get_masked_logits(models_5m[r][s], stack_obs(mod), th.as_tensor(np.stack(ms), dtype=th.bool))
                scores[jk] = st.fmean((lt[k_i, buy_a] - lt[k_i, nr_a]).item() for k_i, (_, buy_a, _, nr_a) in enumerate(buy_sub))
            m_str = st.fmean(scores[j] for j in STRONG_JOKERS)
            m_wk = st.fmean(scores[j] for j in WEAK_JOKERS)
            wins_pair = sum(scores[a] > scores[b] for a in STRONG_JOKERS for b in WEAK_JOKERS)
            acc = wins_pair / (len(STRONG_JOKERS) * len(WEAK_JOKERS))
            print(f"    {r:<5} {s}: strong={m_str:+6.2f} weak={m_wk:+6.2f} gap={m_str-m_wk:+6.2f} | pairwise_acc={acc*100:5.1f}% ({wins_pair}/64)")
            cf_rows.append({"probe": "joker_rank", "recipe": r, "seed": s, "metric1": round(m_str - m_wk, 4), "metric2": round(acc, 4), "metric3": round(m_str, 4)})

    with open(OUT / "internals_counterfactuals.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cf_rows[0].keys()))
        w.writeheader()
        w.writerows(cf_rows)


if __name__ == "__main__":
    main()
