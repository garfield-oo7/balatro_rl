"""Mechanistic internals probe at 5M across all 12 copies (A2, v3.1, L, S; s1-s3).

Collects real states (hand_len <= 8) from the native env on V3_DEV deals 1100000.., then evaluates
every 5M model on the exact same states:
  1. Latent RMS (pre- and post-LayerNorm), shop_head ctx_std vs inp_std, and tanh saturation (|h|>0.95)
     in shop_head and hand_head/slot_head.
  2. Decomposition of shop_head["ctx"] (for S and A2): output std & weight norms for each block
     [latent, global, joker, consumable, held_joker_emb, offer_pool] and shop_offer.
  3. Cash counterfactual ($8 vs $65 in global only, shop rows fixed): Δ(Reroll - NextRound) and greedy Reroll%.
  4. Buy-joker valuation counterfactual (swap ONLY BuyCard KEY across 8 strong vs 8 weak jokers):
     mean strong-minus-weak logit gap and pairwise ranking accuracy.
  5. Skip-tag counterfactual (tag_polychrome vs tag_juggle in obs['v3']): Δ(Skip - Select) and greedy Skip%.

Read-only on jobs/. Uses torch.set_num_threads(4). Writes internals_5m.csv and shop_ctx_decomp_5m.csv.
"""
from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(4)

OUT_DIR = Path(__file__).resolve().parent
REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

sys.path.insert(0, str(REPO / "scripts"))

from sb3_contrib import MaskablePPO  # noqa: E402
from evaluate import make_env  # noqa: E402
from jackdaw.env.observation import NUM_CENTER_KEYS, _CENTER_KEY_TO_ID  # noqa: E402
from public_view import TAG_KEYS, V3_SLICES  # noqa: E402
from shop_head import E_JOKER, E_SHOP_ITEM, OFFER  # noqa: E402
from shop_view import BUY, KEY, NEXT_ROUND, REROLL, SHOP_TYPES, TYPE  # noqa: E402
from v3_policy import key_inputs, shop_rows  # noqa: E402

BUY_COL = TYPE.start + SHOP_TYPES.index(BUY)
REROLL_COL = TYPE.start + SHOP_TYPES.index(REROLL)
NEXT_COL = TYPE.start + SHOP_TYPES.index(NEXT_ROUND)

PHASE_NAMES = {0: "blind_select", 1: "hand_play", 2: "round_eval", 3: "shop", 4: "pack"}

MODEL_PATHS = {
    "A2": [JOBS / f"v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{k}/ckpt/ppo_5013504_steps.zip" for k in (1, 2, 3)],
    "v3.1": [JOBS / f"v31/run/runs/jackdaw_0.2.3/v3_1_s{k}/ckpt/ppo_5013504_steps.zip" for k in (1, 2, 3)],
    "L": [JOBS / f"v31t/run/runs/jackdaw_0.2.3/v3_1L_s{k}/final.zip" for k in (1, 2, 3)],
    "S": [JOBS / f"v31t/run/runs/jackdaw_0.2.3/v3_1S_s{k}/final.zip" for k in (1, 2, 3)],
}

STRONG_JOKERS = [
    "j_blueprint", "j_brainstorm", "j_cavendish", "j_hologram",
    "j_constellation", "j_card_sharp", "j_duo", "j_photograph",
]
WEAK_JOKERS = [
    "j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker",
    "j_gluttenous_joker", "j_jolly", "j_zany", "j_droll",
]


def obs_phase(obs: dict) -> str:
    idx = int(np.argmax(obs["global"][:6]))
    return PHASE_NAMES.get(idx, f"other_{idx}")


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


def collect_states(model_s: MaskablePPO, model_a2: MaskablePPO, n_deals: int = 24) -> tuple[list[dict], list[np.ndarray]]:
    env32 = make_env(
        honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
        max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32,
    )
    states: list[dict] = []
    masks: list[np.ndarray] = []
    for deal_i in range(n_deals):
        seed = 1_100_000 + deal_i
        use_a2 = deal_i >= n_deals // 2
        obs, _ = env32.reset(seed=seed)
        done = False
        while not done:
            m = np.asarray(env32.action_masks(), dtype=bool)
            hand_len = int(round(float(obs["entity_counts"][0])))
            if hand_len <= 8:
                states.append({k: v.copy() for k, v in obs.items()})
                masks.append(m.copy())
            if use_a2 and hand_len <= 8:
                act, _ = model_a2.predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
            else:
                act, _ = model_s.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc
    return states, masks


@th.no_grad()
def get_logits(model: MaskablePPO, obs_t: dict[str, th.Tensor], mask_t: th.Tensor) -> th.Tensor:
    pol = model.policy
    pol.eval()
    dist = pol.get_distribution(obs_t, action_masks=mask_t)
    logits = dist.distribution.logits.clone()
    logits[~mask_t] = -1e9
    return logits


@th.no_grad()
def inspect_activations(model: MaskablePPO, arm: str, shop_obs_t: dict[str, th.Tensor], hand_obs_t: dict[str, th.Tensor]) -> tuple[dict, dict]:
    pol = model.policy
    pol.eval()
    is_a2 = (arm == "A2")

    # Shop phase latent & shop_head saturation
    pi_feat_s, _ = pol.extract_features(shop_obs_t)
    lat_raw_s = pol.mlp_extractor.forward_actor(pi_feat_s)
    lat_raw_rms_s = float(th.sqrt((lat_raw_s ** 2).mean()).item())
    if not is_a2 and getattr(pol, "latent_norm", False):
        lat_eff_s = pol.latent_ln(lat_raw_s)
    else:
        lat_eff_s = lat_raw_s
    lat_eff_rms_s = float(th.sqrt((lat_eff_s ** 2).mean()).item())

    b_s, _, rows_s = shop_rows(shop_obs_t)
    decomp = {}
    if is_a2:
        x_s = key_inputs(rows_s, pol.key_emb)
        inp_h = pol.shop_row(x_s)
        ctx_proj = pol.shop_context(shop_obs_t, lat_eff_s)
        h_s = th.tanh(inp_h + ctx_proj[b_s])
        # Decompose shop_ctx input blocks
        jk = th.round(shop_obs_t["joker"][..., 0].float() * pol.n_keys).long().clamp(0, pol.n_keys)
        held = (th.arange(jk.shape[1]) < th.round(shop_obs_t["entity_counts"][:, E_JOKER]).unsqueeze(1)).float()
        pooled_j = (pol.key_emb(jk) * held.unsqueeze(-1)).sum(1)
        off_p = pol.offer_pool(shop_obs_t)
        blocks = [
            ("latent", lat_eff_s),
            ("global", shop_obs_t["global"].float()),
            ("joker", shop_obs_t["joker"].float().flatten(1)),
            ("consumable", shop_obs_t["consumable"].float().flatten(1)),
            ("held_emb", pooled_j),
            ("offer_pool", off_p),
        ]
        W = pol.shop_ctx.weight  # (64, 551)
        off_w_norm = float(pol.shop_offer.weight.norm().item())
    else:
        x_s = key_inputs(rows_s, pol.pi_features_extractor.key_emb)
        inp_h = pol.shop_head["inp"](x_s)
        ctx_in = pol.shop_context(shop_obs_t, lat_eff_s)
        ctx_proj = pol.shop_head["ctx"](ctx_in)
        h_s = th.tanh(inp_h + ctx_proj[b_s])
        W = pol.shop_head["ctx"].weight
        off_w_norm = float(pol.shop_offer.weight.norm().item()) if getattr(pol, "shop_direct", False) else 0.0
        if getattr(pol, "shop_direct", False):
            emb, n_keys = pol.pi_features_extractor.key_emb, pol.pi_features_extractor.n_keys
            counts = th.round(shop_obs_t["entity_counts"].float())
            jk = th.round(shop_obs_t["joker"][..., 0].float() * n_keys).long().clamp(0, n_keys)
            held = (th.arange(jk.shape[1]) < counts[:, E_JOKER:E_JOKER + 1]).unsqueeze(-1)
            it = shop_obs_t["shop_item"].float()
            key = th.round(it[..., 0] * n_keys).long().clamp(0, n_keys)
            e = th.tanh(pol.shop_offer(th.cat([emb(key), it[..., 1:]], -1)))
            valid = (th.arange(it.shape[1]) < counts[:, E_SHOP_ITEM:E_SHOP_ITEM + 1]).unsqueeze(-1)
            top = th.where(valid.any(1), th.where(valid, e, -math.inf).amax(1), 0.0)
            off_p = th.cat([th.where(valid, e, 0.0).sum(1), top], 1)
            blocks = [
                ("latent", lat_eff_s),
                ("global", shop_obs_t["global"].float()),
                ("joker", shop_obs_t["joker"].float().flatten(1)),
                ("consumable", shop_obs_t["consumable"].float().flatten(1)),
                ("held_emb", th.where(held, emb(jk), 0.0).sum(1)),
                ("offer_pool", off_p),
            ]
        else:
            blocks = [("latent", lat_eff_s)]

    # Compute block-wise projection std & weight norm
    col = 0
    for name, tensor in blocks:
        d = tensor.shape[1]
        W_blk = W[:, col:col + d]
        proj_blk = tensor @ W_blk.T  # (B, 64)
        decomp[f"{name}_proj_rms"] = float(th.sqrt((proj_blk ** 2).mean()).item())
        decomp[f"{name}_proj_std"] = float(proj_blk.std().item())
        decomp[f"{name}_w_norm"] = float(W_blk.norm().item())
        col += d
    decomp["shop_offer_w_norm"] = off_w_norm
    decomp["ctx_total_std"] = float(ctx_proj.std().item())
    decomp["inp_std"] = float(inp_h.std().item())

    shop_sat95 = float((h_s.abs() > 0.95).float().mean().item())
    shop_active_units = float(((h_s.abs() <= 0.95).float().mean(0) > 0.10).float().sum().item())

    # Hand phase latent & hand_head saturation
    pi_feat_h, _ = pol.extract_features(hand_obs_t)
    lat_raw_h = pol.mlp_extractor.forward_actor(pi_feat_h)
    lat_raw_rms_h = float(th.sqrt((lat_raw_h ** 2).mean()).item())
    if not is_a2 and getattr(pol, "latent_norm", False):
        lat_eff_h = pol.latent_ln(lat_raw_h)
    else:
        lat_eff_h = lat_raw_h
    lat_eff_rms_h = float(th.sqrt((lat_eff_h ** 2).mean()).item())

    if is_a2:
        saved = []
        hook = pol.slot_head[-1].register_forward_hook(lambda mod, inp, out: saved.append(inp[0].detach()))
        _ = pol.get_distribution(hand_obs_t)
        hook.remove()
        h_hand = saved[0] if saved else th.zeros(1)
        hand_sat95 = float((h_hand.abs() > 0.95).float().mean().item())
    else:
        saved = []
        hook = pol.hand_head["out"].register_forward_hook(lambda mod, inp, out: saved.append(inp[0].detach()))
        _ = pol.get_distribution(hand_obs_t)
        hook.remove()
        h_hand = saved[0] if saved else th.zeros(1)
        hand_sat95 = float((h_hand.abs() > 0.95).float().mean().item())

    act_stats = {
        "lat_raw_rms_shop": lat_raw_rms_s,
        "lat_eff_rms_shop": lat_eff_rms_s,
        "lat_raw_rms_hand": lat_raw_rms_h,
        "lat_eff_rms_hand": lat_eff_rms_h,
        "shop_ctx_std": float(ctx_proj.std().item()),
        "shop_inp_std": float(inp_h.std().item()),
        "shop_sat95": shop_sat95,
        "hand_sat95": hand_sat95,
    }
    return act_stats, decomp


def main() -> None:
    print("Loading 5M models...")
    models: dict[str, dict[str, MaskablePPO]] = {}
    for arm, paths in MODEL_PATHS.items():
        models[arm] = {f"s{k}": MaskablePPO.load(str(p), device="cpu") for k, p in zip((1, 2, 3), paths)}

    print("Collecting real states (24 deals: 12 S_s1 + 12 A2_s1)...")
    states, masks = collect_states(models["S"]["s1"], models["A2"]["s1"], n_deals=24)
    by_phase = {}
    for i, o in enumerate(states):
        by_phase.setdefault(obs_phase(o), []).append(i)
    print("Collected states by phase:", {k: len(v) for k, v in by_phase.items()})

    shop_idx = by_phase["shop"][:200]
    hand_idx = by_phase["hand_play"][:200]
    bs_idx = [i for i in by_phase["blind_select"] if masks[i][0] and masks[i][1]][:150]

    # Prepare cash counterfactual states (shop states with legal Reroll & NextRound)
    rr_states = []
    for i in by_phase["shop"]:
        o = states[i]
        refs, base = o["shop_refs"], o["shop_base"]
        rr_a = nr_a = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            b_idx = int(round(refs[a, 0])) - 1
            if base[b_idx, REROLL_COL] > 0.5:
                rr_a = int(a)
            elif base[b_idx, NEXT_COL] > 0.5:
                nr_a = int(a)
        if rr_a is not None and nr_a is not None:
            rr_states.append((i, rr_a, nr_a))
    rr_sub = rr_states[:150]

    sh_lo, sh_hi, sh_m = [], [], []
    for i, _, _ in rr_sub:
        o_lo = {k: v.copy() for k, v in states[i].items()}
        o_hi = {k: v.copy() for k, v in states[i].items()}
        o_lo["global"][12] = math.log2(8 + 1)
        o_lo["global"][229] = 1 / 5.0
        o_lo["global"][233] = math.log2(3 + 1)
        o_hi["global"][12] = math.log2(65 + 1)
        o_hi["global"][229] = 1.0
        o_hi["global"][233] = math.log2(40 + 1)
        sh_lo.append(o_lo)
        sh_hi.append(o_hi)
        sh_m.append(masks[i])
    m_rr = th.as_tensor(np.stack(sh_m), dtype=th.bool)

    # Prepare buy-joker valuation counterfactual states (shop states with legal BuyCard for a Joker)
    buy_states = []
    for i in by_phase["shop"]:
        o = states[i]
        refs, base = o["shop_refs"], o["shop_base"]
        buy_a = nr_a = buy_bidx = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            b_idx = int(round(refs[a, 0])) - 1
            if base[b_idx, BUY_COL] > 0.5 and base[b_idx, KEY] > 0.5 and base[b_idx, 21:36].sum() > 0:
                buy_a, buy_bidx = int(a), b_idx
            elif base[b_idx, NEXT_COL] > 0.5:
                nr_a = int(a)
        if buy_a is not None and nr_a is not None:
            buy_states.append((i, buy_a, buy_bidx, nr_a))
    buy_sub = buy_states[:100]

    # Prepare skip-tag counterfactual states
    tag_poly = TAG_KEYS.index("tag_polychrome")
    tag_juggle = TAG_KEYS.index("tag_juggle")
    tag_small_off = V3_SLICES["tag_small"].start
    tag_big_off = V3_SLICES["tag_big"].start
    bs_poly, bs_jug, bs_m = [], [], []
    for i in bs_idx:
        o_p = {k: v.copy() for k, v in states[i].items()}
        o_j = {k: v.copy() for k, v in states[i].items()}
        for off in (tag_small_off, tag_big_off):
            if o_p["v3"][off:off + 24].sum() > 0.5:
                o_p["v3"][off:off + 24] = 0.0
                o_p["v3"][off + tag_poly] = 1.0
                o_j["v3"][off:off + 24] = 0.0
                o_j["v3"][off + tag_juggle] = 1.0
        bs_poly.append(o_p)
        bs_jug.append(o_j)
        bs_m.append(masks[i])
    m_bs = th.as_tensor(np.stack(bs_m), dtype=th.bool)

    print(f"Probe sets: shop={len(shop_idx)}, hand={len(hand_idx)}, cash_rr={len(rr_sub)}, buy_joker={len(buy_sub)}, blind_select={len(bs_idx)}")

    # Pre-stack 32 and 8 tensors
    shop32 = stack_obs([states[i] for i in shop_idx])
    shop8 = stack_obs([to_v3_hand8(states[i]) for i in shop_idx])
    hand32 = stack_obs([states[i] for i in hand_idx])
    hand8 = stack_obs([to_v3_hand8(states[i]) for i in hand_idx])

    rr_lo32, rr_hi32 = stack_obs(sh_lo), stack_obs(sh_hi)
    rr_lo8, rr_hi8 = stack_obs([to_v3_hand8(o) for o in sh_lo]), stack_obs([to_v3_hand8(o) for o in sh_hi])

    bs_p32, bs_j32 = stack_obs(bs_poly), stack_obs(bs_jug)
    bs_p8, bs_j8 = stack_obs([to_v3_hand8(o) for o in bs_poly]), stack_obs([to_v3_hand8(o) for o in bs_jug])

    # Pre-build buy-joker key-swapped batches (16 jokers x len(buy_sub))
    all_jkeys = STRONG_JOKERS + WEAK_JOKERS
    buy_batches32 = {}
    buy_batches8 = {}
    buy_m = th.as_tensor(np.stack([masks[i] for i, _, _, _ in buy_sub]), dtype=th.bool)
    for jk_name in all_jkeys:
        kid = float(_CENTER_KEY_TO_ID[jk_name])
        obs_list = []
        for i, _, buy_bidx, _ in buy_sub:
            o = {k: v.copy() for k, v in states[i].items()}
            o["shop_base"][buy_bidx, KEY] = kid
            obs_list.append(o)
        buy_batches32[jk_name] = stack_obs(obs_list)
        buy_batches8[jk_name] = stack_obs([to_v3_hand8(o) for o in obs_list])

    rows_out = []
    decomp_out = []

    print("\n=== MODEL INTERNALS & COUNTERFACTUALS AT 5M ===")
    for arm in ("A2", "v3.1", "L", "S"):
        is_a2 = (arm == "A2")
        s_t = shop8 if is_a2 else shop32
        h_t = hand8 if is_a2 else hand32
        tlo, thi = (rr_lo8, rr_hi8) if is_a2 else (rr_lo32, rr_hi32)
        tp, tj = (bs_p8, bs_j8) if is_a2 else (bs_p32, bs_j32)
        bb = buy_batches8 if is_a2 else buy_batches32
        print(f"\n-- {arm} --")
        for s in ("s1", "s2", "s3"):
            m = models[arm][s]
            act_stats, decomp = inspect_activations(m, arm, s_t, h_t)

            # Cash counterfactual
            llo = get_logits(m, tlo, m_rr)
            lhi = get_logits(m, thi, m_rr)
            cash_diffs = []
            p_lo = p_hi = 0
            for idx_k, (_, rr_a, nr_a) in enumerate(rr_sub):
                d_lo = llo[idx_k, rr_a].item() - llo[idx_k, nr_a].item()
                d_hi = lhi[idx_k, rr_a].item() - lhi[idx_k, nr_a].item()
                cash_diffs.append(d_hi - d_lo)
                p_lo += int(llo[idx_k].argmax().item() == rr_a)
                p_hi += int(lhi[idx_k].argmax().item() == rr_a)
            cash_delta = float(statistics.fmean(cash_diffs))
            cash_rr_lo = p_lo / len(rr_sub)
            cash_rr_hi = p_hi / len(rr_sub)

            # Joker valuation counterfactual (BuyCard - NextRound logit per joker key)
            j_scores = {}
            for jk_name in all_jkeys:
                lg = get_logits(m, bb[jk_name], buy_m)
                vals = [lg[idx_k, buy_a].item() - lg[idx_k, nr_a].item() for idx_k, (_, buy_a, _, nr_a) in enumerate(buy_sub)]
                j_scores[jk_name] = float(statistics.fmean(vals))
            strong_mean = statistics.fmean(j_scores[k] for k in STRONG_JOKERS)
            weak_mean = statistics.fmean(j_scores[k] for k in WEAK_JOKERS)
            joker_gap = strong_mean - weak_mean
            n_pairs = len(STRONG_JOKERS) * len(WEAK_JOKERS)
            pair_acc = sum(1 for ks in STRONG_JOKERS for kw in WEAK_JOKERS if j_scores[ks] > j_scores[kw]) / n_pairs

            # Skip-tag counterfactual
            lp = get_logits(m, tp, m_bs)
            lj = get_logits(m, tj, m_bs)
            # action 0 = SelectBlind, action 1 = SkipBlind
            skip_diffs = [(lp[idx_k, 1].item() - lp[idx_k, 0].item()) - (lj[idx_k, 1].item() - lj[idx_k, 0].item()) for idx_k in range(len(bs_idx))]
            skip_delta = float(statistics.fmean(skip_diffs))
            skip_poly_pct = float((lp[:, 1] > lp[:, 0]).float().mean().item())
            skip_jug_pct = float((lj[:, 1] > lj[:, 0]).float().mean().item())

            print(
                f"  {s}: lat_raw={act_stats['lat_raw_rms_shop']:.2f}(eff={act_stats['lat_eff_rms_shop']:.2f}) "
                f"ctx_std={act_stats['shop_ctx_std']:.2f} inp_std={act_stats['shop_inp_std']:.2f} "
                f"sat(sh={act_stats['shop_sat95']:.1%},hd={act_stats['hand_sat95']:.1%}) | "
                f"cashΔ={cash_delta:+.2f} (rr:$8={cash_rr_lo:.1%}->$65={cash_rr_hi:.1%}) | "
                f"jGap={joker_gap:+.2f} (acc={pair_acc:.1%}) | "
                f"skipΔ={skip_delta:+.2f} (jug={skip_jug_pct:.1%},poly={skip_poly_pct:.1%})"
            )
            if arm in ("A2", "S"):
                print(
                    f"      ctx_proj_rms: latent={decomp['latent_proj_rms']:.2f} global={decomp['global_proj_rms']:.2f} "
                    f"joker={decomp['joker_proj_rms']:.2f} cons={decomp['consumable_proj_rms']:.2f} "
                    f"held_emb={decomp['held_emb_proj_rms']:.2f} offer={decomp['offer_pool_proj_rms']:.2f} "
                    f"(offer_W={decomp['shop_offer_w_norm']:.2f})"
                )

            rows_out.append({
                "arm": arm, "copy": s,
                **{k: round(v, 4) for k, v in act_stats.items()},
                "cash_delta_rr_nr": round(cash_delta, 4),
                "cash_greedy_rr_8": round(cash_rr_lo, 4),
                "cash_greedy_rr_65": round(cash_rr_hi, 4),
                "joker_strong_weak_gap": round(joker_gap, 4),
                "joker_pair_acc": round(pair_acc, 4),
                "skip_delta_poly_jug": round(skip_delta, 4),
                "skip_greedy_jug": round(skip_jug_pct, 4),
                "skip_greedy_poly": round(skip_poly_pct, 4),
            })
            decomp_out.append({"arm": arm, "copy": s, **{k: round(v, 4) for k, v in decomp.items()}})

    with open(OUT_DIR / "internals_5m.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)

    # All keys union for decomp_out
    all_keys = ["arm", "copy", "ctx_total_std", "inp_std", "shop_offer_w_norm",
                "latent_proj_rms", "global_proj_rms", "joker_proj_rms", "consumable_proj_rms",
                "held_emb_proj_rms", "offer_pool_proj_rms",
                "latent_w_norm", "global_w_norm", "joker_w_norm", "consumable_w_norm",
                "held_emb_w_norm", "offer_pool_w_norm"]
    with open(OUT_DIR / "shop_ctx_decomp_5m.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(decomp_out)


if __name__ == "__main__":
    main()
