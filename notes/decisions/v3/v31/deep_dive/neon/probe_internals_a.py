"""Checkpoint internal probe A (read-only on jobs/, torch threads = 2):
1. Exact parameter counts & module structure of V3Policy (A2) vs V31Policy (v3.1).
2. Real-state collection across all 4 phases (blind_select, hand_play, shop, pack) with matched obs for both
   hand_cap=8 (A2) and hand_cap=32 (v3.1).
3. Trunk input block scales BEFORE and AFTER LayerNorm, and first-layer weight norms per block, by phase.
4. Counterfactual perturbation sensitivity (all 3 seeds at 30M):
   - Skip-tag swap (Polychrome vs Juggle) in blind_select
   - Cash sweep ($5 vs $25 vs $60) in Ante 4-6 shop
   - Full-slot (5 jokers) shop_item swap (Blueprint vs Jimbo) -> SellJoker response
   - Held-joker perturbation in shop vs hand_play
5. Internal health: tanh saturation, attention query entropy, key_emb norms & separation.
6. Checkpoint drift & churn across 5M..30M and 10M->11M->12M->13M->14M->15M (per-phase KL & entropy).
"""
from __future__ import annotations

import json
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
from sb3_contrib.common.maskable.utils import get_action_masks
from evaluate import make_env
from jackdaw.env.observation import NUM_CENTER_KEYS

OUT_DIR = Path(__file__).resolve().parent
JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
V31_RUNS = JOBS / "v31/run/runs/jackdaw_0.2.3"
A2_RUNS = JOBS / "v3a2/run/runs/jackdaw_0.2.3"

# Obs global phase indices (jackdaw): 0=blind_select, 1=selecting_hand, 2=round_eval, 3=shop, 4=pack_opening
PHASE_NAMES = {0: "blind_select", 1: "hand_play", 2: "round_eval", 3: "shop", 4: "pack"}


def load_model(path: Path) -> MaskablePPO:
    return MaskablePPO.load(str(path), device="cpu")


def obs_phase(obs: dict) -> str:
    g = obs["global"]
    idx = int(np.argmax(g[:6]))
    return PHASE_NAMES.get(idx, f"other_{idx}")


def to_v3_hand8(obs32: dict) -> dict:
    """Convert a hand_cap=32 obs to an exact hand_cap=8 obs (valid whenever actual hand len <= 8)."""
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


def collect_states(model_v31: MaskablePPO, model_a2: MaskablePPO, n_deals: int = 20) -> tuple[list[dict], list[np.ndarray]]:
    """Collect real states across all phases from 10 v3.1 games and 10 A2 games (on V3_DEV deals 1100000..),
    keeping only states with hand_len <= 8 so both policies can score the EXACT same states!"""
    env32 = make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
                     max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32)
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
                o_in = to_v3_hand8(obs)
                act, _ = model_a2.predict(o_in, action_masks=m, deterministic=True)
            else:
                act, _ = model_v31.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc
    return states, masks


def param_audit(m_a2: MaskablePPO, m_v31: MaskablePPO) -> None:
    print("=" * 94)
    print("1. PARAMETER COUNT & ARCHITECTURE BREAKDOWN (V3Policy A2 vs V31Policy v3.1)")
    print("=" * 94)
    for name, m in [("A2 (V3Policy)", m_a2), ("v3.1 (V31Policy)", m_v31)]:
        by_top = defaultdict(int)
        by_sub = defaultdict(int)
        total = 0
        for pname, p in m.policy.named_parameters():
            n = p.numel()
            total += n
            parts = pname.split(".")
            by_top[parts[0]] += n
            by_sub[".".join(parts[:2])] += n
        print(f"\n  {name}: TOTAL = {total:,} params")
        for k, v in sorted(by_top.items(), key=lambda kv: -kv[1]):
            print(f"    {k:<25} {v:>10,} ({v/total*100:5.1f}%)")
        print("    Detail:")
        for k, v in sorted(by_sub.items(), key=lambda kv: -kv[1])[:16]:
            print(f"      {k:<35} {v:>10,}")


@th.no_grad()
def layernorm_and_scale_audit(m_a2: MaskablePPO, m_v31: MaskablePPO, states: list[dict]) -> None:
    print("\n" + "=" * 94)
    print("2. TRUNK INPUT SCALE BEFORE/AFTER LAYERNORM & FIRST-LAYER WEIGHT NORMS BY BLOCK")
    print("=" * 94)
    by_phase = defaultdict(list)
    for o in states:
        by_phase[obs_phase(o)].append(o)

    # V31Policy slices in V31Extractor.forward:
    # flat = global(235), v3(185), hand_summary(61), entity_counts(5) => 486
    # sets = hand_card(192), joker(192), consumable(192), shop_item(192), pack_card(192) => 960
    # each set is [sum(64), max(64), attn(64)]
    v31_slices = [
        ("global", 0, 235),
        ("v3(tags/boss/deck)", 235, 420),
        ("hand_summary", 420, 481),
        ("entity_counts", 481, 486),
        ("hand_card[sum]", 486, 550),
        ("hand_card[max+att]", 550, 678),
        ("joker[sum]", 678, 742),
        ("joker[max+att]", 742, 870),
        ("consumable[all]", 870, 1062),
        ("shop_item[sum]", 1062, 1126),
        ("shop_item[max+att]", 1126, 1254),
        ("pack_card[all]", 1254, 1446),
    ]
    # A2 V3ActorExtractor: sorted keys except ROW_KEYS
    a2_keys = sorted(k for k in m_a2.policy.pi_features_extractor.extractors.keys())
    a2_slices = []
    off = 0
    for k in a2_keys:
        d = int(np.prod(m_a2.observation_space.spaces[k].shape))
        a2_slices.append((k, off, off + d))
        off += d

    # First layer weights of policy_net: LayerNorm is [0], Linear is [1]
    w_v31 = m_v31.policy.mlp_extractor.policy_net[1].weight  # (256, 1446)
    ln_v31 = m_v31.policy.mlp_extractor.policy_net[0]
    w_a2 = m_a2.policy.mlp_extractor.policy_net[1].weight    # (128, 12425)
    ln_a2 = m_a2.policy.mlp_extractor.policy_net[0]

    for phase in ("blind_select", "hand_play", "shop", "pack"):
        obs_p = by_phase[phase][:256]
        if not obs_p:
            continue
        batch32 = stack_obs(obs_p)
        batch8 = stack_obs([to_v3_hand8(o) for o in obs_p])

        feat_v31 = m_v31.policy.pi_features_extractor(batch32)
        norm_v31 = ln_v31(feat_v31)
        std_v31 = feat_v31.std(dim=1).mean().item()

        feat_a2 = m_a2.policy.pi_features_extractor(batch8)
        norm_a2 = ln_a2(feat_a2)
        std_a2 = feat_a2.std(dim=1).mean().item()

        print(f"\n  Phase={phase} (n={len(obs_p)}): pre-LN global std: v3.1={std_v31:.3f} vs A2={std_a2:.3f}")
        print(f"    v3.1 block contributions to ||W * LN(x)||^2 (energy share of Linear1 pre-activation):")
        tot_e_v31 = (norm_v31 @ w_v31.T).pow(2).mean().item()
        for name, a, b in v31_slices:
            pre_rms = feat_v31[:, a:b].pow(2).mean().sqrt().item()
            post_rms = norm_v31[:, a:b].pow(2).mean().sqrt().item()
            w_rms = w_v31[:, a:b].pow(2).mean().sqrt().item()
            contrib = (norm_v31[:, a:b] @ w_v31[:, a:b].T).pow(2).mean().item()
            ln_g = ln_v31.weight[a:b].abs().mean().item()
            print(f"      {name:<20} dim={b-a:>4} pre_rms={pre_rms:6.3f} post_rms={post_rms:6.3f} ln_g={ln_g:5.2f} w_rms={w_rms:6.4f} out_energy={contrib/max(1e-9,tot_e_v31)*100:5.1f}%")

        print(f"    A2 block contributions to ||W * LN(x)||^2:")
        tot_e_a2 = (norm_a2 @ w_a2.T).pow(2).mean().item()
        for name, a, b in a2_slices:
            pre_rms = feat_a2[:, a:b].pow(2).mean().sqrt().item()
            post_rms = norm_a2[:, a:b].pow(2).mean().sqrt().item()
            w_rms = w_a2[:, a:b].pow(2).mean().sqrt().item()
            contrib = (norm_a2[:, a:b] @ w_a2[:, a:b].T).pow(2).mean().item()
            ln_g = ln_a2.weight[a:b].abs().mean().item()
            if contrib / max(1e-9, tot_e_a2) > 0.005 or name in ("global", "v3", "joker", "shop_item", "entity_counts"):
                print(f"      {name:<20} dim={b-a:>5} pre_rms={pre_rms:6.3f} post_rms={post_rms:6.3f} ln_g={ln_g:5.2f} w_rms={w_rms:6.4f} out_energy={contrib/max(1e-9,tot_e_a2)*100:5.1f}%")


@th.no_grad()
def get_logits(model: MaskablePPO, obs_t: dict[str, th.Tensor], masks_t: th.Tensor | None = None) -> th.Tensor:
    dist = model.policy.get_distribution(obs_t, action_masks=masks_t)
    return dist.distribution.logits


@th.no_grad()
def perturbation_tests(models_a2: dict[str, MaskablePPO], models_v31: dict[str, MaskablePPO],
                       states: list[dict], masks: list[np.ndarray]) -> None:
    print("\n" + "=" * 94)
    print("3. COUNTERFACTUAL SENSITIVITY TESTS AT 30M (ALL 3 SEEDS: v3.1 vs A2)")
    print("=" * 94)

    # Find exact tag offsets in obs["v3"] from public_view
    from public_view import TAG_KEYS, V3_SLICES
    from jackdaw.env.observation import _CENTER_KEY_TO_ID
    tag_poly = TAG_KEYS.index("tag_polychrome")
    tag_juggle = TAG_KEYS.index("tag_juggle")
    bs_idx = [i for i, o in enumerate(states) if obs_phase(o) == "blind_select" and masks[i][0] and masks[i][1]]
    tag_small_off = V3_SLICES["tag_small"].start
    tag_big_off = V3_SLICES["tag_big"].start
    # Double check on bs_idx states!
    n_small_hit = sum(int(states[i]["v3"][tag_small_off:tag_small_off + 24].sum() > 0.5) for i in bs_idx)
    n_big_hit = sum(int(states[i]["v3"][tag_big_off:tag_big_off + 24].sum() > 0.5) for i in bs_idx)
    print(f"  [check] blind_select states with 2 legal actions: {len(bs_idx)} (small_tag active={n_small_hit}, big_tag active={n_big_hit})")

    # Test 3.1: Skip-tag swap (Polychrome vs Juggle) on blind_select
    print("\n  3.1 Skip-tag sensitivity in blind_select: swap offered tag to tag_polychrome vs tag_juggle")
    bs_sub = bs_idx[:150]
    bs_poly32, bs_jug32, bs_masks = [], [], []
    for i in bs_sub:
        o_p = {k: v.copy() for k, v in states[i].items()}
        o_j = {k: v.copy() for k, v in states[i].items()}
        # Determine which blind is currently selectable: Small has small_tag active, or set BOTH slots to test cleanly
        # Actually, set whichever tag slot is non-zero (or both if both shown — in Balatro both Small and Big tags are visible!)
        # Wait: let's replace BOTH small and big tag one-hots with poly vs juggle so whichever blind is active sees the tag!
        for off in (tag_small_off, tag_big_off):
            if o_p["v3"][off:off + 24].sum() > 0.5:
                o_p["v3"][off:off + 24] = 0.0
                o_p["v3"][off + tag_poly] = 1.0
                o_j["v3"][off:off + 24] = 0.0
                o_j["v3"][off + tag_juggle] = 1.0
        bs_poly32.append(o_p)
        bs_jug32.append(o_j)
        bs_masks.append(masks[i])
    m_bs = th.as_tensor(np.stack(bs_masks), dtype=th.bool)
    for rname, md, conv in [("v3.1", models_v31, lambda xs: stack_obs(xs)),
                            ("A2", models_a2, lambda xs: stack_obs([to_v3_hand8(o) for o in xs]))]:
        tp, tj = conv(bs_poly32), conv(bs_jug32)
        for s in ("s1", "s2", "s3"):
            lp = get_logits(md[s], tp, m_bs)
            lj = get_logits(md[s], tj, m_bs)
            # In blind_select with 2 actions, action 0=SelectBlind, 1=SkipBlind
            dp = lp[:, 1] - lp[:, 0]
            dj = lj[:, 1] - lj[:, 0]
            delta = dp - dj
            p_poly = (dp > 0).float().mean().item() * 100
            p_jug = (dj > 0).float().mean().item() * 100
            print(f"    {rname:<4} {s}: mean Δ(skip-select)={delta.mean().item():+6.3f} (sd={delta.std().item():.3f}) | "
                  f"greedy skip%: poly={p_poly:5.1f}%, juggle={p_jug:5.1f}%")

    # Test 3.2: Cash sensitivity in Ante 4-6 shop ($8 vs $65)
    shop_idx = [i for i, o in enumerate(states) if obs_phase(o) == "shop"]
    from shop_view import NEXT_ROUND, REROLL, SELL_JOKER, SHOP_TYPES, TYPE
    REROLL_COL = TYPE.start + SHOP_TYPES.index(REROLL)
    NEXT_COL = TYPE.start + SHOP_TYPES.index(NEXT_ROUND)
    SELL_COL = TYPE.start + SHOP_TYPES.index(SELL_JOKER)

    rr_states = []
    for i in shop_idx:
        o = states[i]
        refs = o["shop_refs"]
        base = o["shop_base"]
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

    # Test 3.2: Cash sensitivity in shop ($8 vs $65 via global[12], [229], [233] only!)
    print(f"\n  3.2 Cash sensitivity in shop (n={len(rr_states[:150])}): vary global dollars ($8 vs $65, shop rows fixed) -> Reroll - NextRound")
    if rr_states:
        rr_sub = rr_states[:150]
        sh_lo, sh_hi, sh_m = [], [], []
        for i, rr_a, nr_a in rr_sub:
            o_lo = {k: v.copy() for k, v in states[i].items()}
            o_hi = {k: v.copy() for k, v in states[i].items()}
            # global[12] = log2(dollars+1), global[229] = min(dollars//5,5)/5, global[233] = log2(max(0, dollars-25)+1) or log2(dollars+1)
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
        for rname, md, conv in [("v3.1", models_v31, lambda xs: stack_obs(xs)),
                                ("A2", models_a2, lambda xs: stack_obs([to_v3_hand8(o) for o in xs]))]:
            tlo, thi = conv(sh_lo), conv(sh_hi)
            for s in ("s1", "s2", "s3"):
                llo = get_logits(md[s], tlo, m_rr)
                lhi = get_logits(md[s], thi, m_rr)
                diffs = []
                p_lo = p_hi = 0
                for k_i, (_, rr_a, nr_a) in enumerate(rr_sub):
                    d_lo = llo[k_i, rr_a].item() - llo[k_i, nr_a].item()
                    d_hi = lhi[k_i, rr_a].item() - lhi[k_i, nr_a].item()
                    diffs.append(d_hi - d_lo)
                    p_lo += int(llo[k_i].argmax().item() == rr_a)
                    p_hi += int(lhi[k_i].argmax().item() == rr_a)
                n_k = len(diffs)
                print(f"    {rname:<4} {s}: mean Δ(Reroll - NextRound, $65-$8)={statistics.fmean(diffs):+6.3f} | "
                      f"greedy Reroll%: $8={p_lo/n_k*100:5.1f}%, $65={p_hi/n_k*100:5.1f}%")

    # Test 3.3: Full-slot (5 jokers) shop_item swap: Blueprint vs Jimbo -> SellJoker response!
    bp_key = _CENTER_KEY_TO_ID["j_blueprint"] / NUM_CENTER_KEYS
    jimbo_key = _CENTER_KEY_TO_ID["j_joker"] / NUM_CENTER_KEYS

    full_shop = []
    for i in shop_idx:
        o = states[i]
        n_j = int(round(o["entity_counts"][1]))
        n_si = int(round(o["entity_counts"][3]))
        if n_j < 5 or n_si < 1:
            continue
        refs = o["shop_refs"]
        base = o["shop_base"]
        sell_as = []
        nr_a = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            b_idx = int(round(refs[a, 0])) - 1
            if base[b_idx, SELL_COL] > 0.5:
                sell_as.append(int(a))
            elif base[b_idx, NEXT_COL] > 0.5:
                nr_a = int(a)
        if sell_as and nr_a is not None:
            full_shop.append((i, sell_as, nr_a))

    print(f"\n  3.3 Full-slot (>=5 jokers) shop_item sensitivity (n={len(full_shop)}): swap shop_item[0] j_blueprint vs j_joker")
    if full_shop:
        fs_bp, fs_jm, fs_m = [], [], []
        for i, sell_as, nr_a in full_shop[:150]:
            o_bp = {k: v.copy() for k, v in states[i].items()}
            o_jm = {k: v.copy() for k, v in states[i].items()}
            o_bp["shop_item"][0, 0] = bp_key
            o_jm["shop_item"][0, 0] = jimbo_key
            fs_bp.append(o_bp)
            fs_jm.append(o_jm)
            fs_m.append(masks[i])
        m_fs = th.as_tensor(np.stack(fs_m), dtype=th.bool)
        for rname, md, conv in [("v3.1", models_v31, lambda xs: stack_obs(xs)),
                                ("A2", models_a2, lambda xs: stack_obs([to_v3_hand8(o) for o in xs]))]:
            tbp, tjm = conv(fs_bp), conv(fs_jm)
            for s in ("s1", "s2", "s3"):
                lbp = get_logits(md[s], tbp, m_fs)
                ljm = get_logits(md[s], tjm, m_fs)
                diffs = []
                sell_bp = sell_jm = 0
                for k_i, (_, sell_as, nr_a) in enumerate(full_shop[:150]):
                    s_bp = lbp[k_i, sell_as].max().item() - lbp[k_i, nr_a].item()
                    s_jm = ljm[k_i, sell_as].max().item() - ljm[k_i, nr_a].item()
                    diffs.append(s_bp - s_jm)
                    sell_bp += int(lbp[k_i].argmax().item() in sell_as)
                    sell_jm += int(ljm[k_i].argmax().item() in sell_as)
                n_k = len(diffs)
                print(f"    {rname:<4} {s}: mean Δ(maxSell - NextRound)={statistics.fmean(diffs):+6.3f} (med={statistics.median(diffs):+6.3f}) | "
                      f"greedy SellJoker%: bp={sell_bp/n_k*100:5.1f}%, jimbo={sell_jm/n_k*100:5.1f}%")

    # Test 3.4: Held-joker perturbation in SHOP vs HAND_PLAY (replace all held jokers with empty vs real)
    print("\n  3.4 Held-joker sensitivity: zero out held jokers (keep entity_counts=0) -> KL(real || no_jokers)")
    hp_idx = [i for i, o in enumerate(states) if obs_phase(o) == "hand_play" and o["entity_counts"][1] >= 2][:150]
    sh_idx = [i for i, o in enumerate(states) if obs_phase(o) == "shop" and o["entity_counts"][1] >= 2][:150]
    for pname, idxs in [("hand_play", hp_idx), ("shop", sh_idx)]:
        real32 = [states[i] for i in idxs]
        zero32 = []
        for i in idxs:
            o = {k: v.copy() for k, v in states[i].items()}
            o["joker"][:] = 0.0
            o["entity_counts"][1] = 0.0
            zero32.append(o)
        ms = th.as_tensor(np.stack([masks[i] for i in idxs]), dtype=th.bool)
        for rname, md, conv in [("v3.1", models_v31, lambda xs: stack_obs(xs)),
                                ("A2", models_a2, lambda xs: stack_obs([to_v3_hand8(o) for o in xs]))]:
            tr, tz = conv(real32), conv(zero32)
            vals = []
            for s in ("s1", "s2", "s3"):
                lr = get_logits(md[s], tr, ms)
                lz = get_logits(md[s], tz, ms)
                # KL(real || zero) over legal actions
                pr = th.softmax(lr, dim=-1)
                log_pr = th.log_softmax(lr, dim=-1)
                log_pz = th.log_softmax(lz, dim=-1)
                kl = (pr * (log_pr - log_pz)).sum(-1).mean().item()
                vals.append(kl)
            print(f"    {pname:<10} {rname:<4}: KL(real || no_jokers) s1/s2/s3 = {' / '.join(f'{x:.3f}' for x in vals)}")


@th.no_grad()
def internal_health_audit(models_a2: dict[str, MaskablePPO], models_v31: dict[str, MaskablePPO],
                          states: list[dict], masks: list[np.ndarray]) -> None:
    print("\n" + "=" * 94)
    print("4. INTERNAL HEALTH: TANH SATURATION, ATTENTION ENTROPY, KEY_EMB NORMS & SEPARATION")
    print("=" * 94)
    hp_obs = stack_obs([o for o in states if obs_phase(o) == "hand_play"][:256])
    sh_obs = stack_obs([o for o in states if obs_phase(o) == "shop"][:256])
    hp_obs8 = stack_obs([to_v3_hand8(o) for o in states if obs_phase(o) == "hand_play"][:256])
    sh_obs8 = stack_obs([to_v3_hand8(o) for o in states if obs_phase(o) == "shop"][:256])

    from v3_policy import key_inputs, shop_rows
    from v31_policy import HAND_REFS, SETS, gather_sum, slot_features_n
    from slot_head import G_PHASE_HAND, N_SLOTS, slot_features, slot_layout

    for s in ("s1", "s2", "s3"):
        p31 = models_v31[s].policy
        pa2 = models_a2[s].policy

        # v3.1 shop head tanh saturation
        feat_pi_sh, _ = p31.extract_features(sh_obs)
        lat_sh = p31.mlp_extractor.forward_actor(feat_pi_sh)
        b, _, rows = shop_rows(sh_obs)
        x_sh = key_inputs(rows, p31.pi_features_extractor.key_emb)
        h1_31 = th.tanh(p31.shop_head["inp"](x_sh) + p31.shop_head["ctx"](lat_sh)[b])
        h2_31 = th.tanh(p31.shop_head["mid"](h1_31))
        sat1_31 = (h1_31.abs() > 0.95).float().mean().item() * 100
        sat2_31 = (h2_31.abs() > 0.95).float().mean().item() * 100
        # Also compare std of inp(x_sh) vs ctx(lat_sh)[b]!
        inp_std_31 = p31.shop_head["inp"](x_sh).std().item()
        ctx_std_31 = p31.shop_head["ctx"](lat_sh)[b].std().item()

        # A2 shop head tanh saturation & inp vs ctx std
        feat_pi_a2, _ = pa2.extract_features(sh_obs8)
        lat_a2 = pa2.mlp_extractor.forward_actor(feat_pi_a2)
        b2, _, rows2 = shop_rows(sh_obs8)
        x_a2 = key_inputs(rows2, pa2.key_emb)
        ctx_a2 = pa2.shop_context(sh_obs8, lat_a2)[b2]
        h1_a2 = th.tanh(pa2.shop_row(x_a2) + ctx_a2)
        h2_a2 = th.tanh(pa2.shop_mid(h1_a2))
        sat1_a2 = (h1_a2.abs() > 0.95).float().mean().item() * 100
        sat2_a2 = (h2_a2.abs() > 0.95).float().mean().item() * 100
        inp_std_a2 = pa2.shop_row(x_a2).std().item()
        ctx_std_a2 = ctx_a2.std().item()

        # v3.1 hand head tanh saturation
        feat_pi_hp, _ = p31.extract_features(hp_obs)
        lat_hp = p31.mlp_extractor.forward_actor(feat_pi_hp)
        menu_hp = p31._bias_inputs(hp_obs)
        refs = hp_obs[HAND_REFS]
        on = (refs[..., 0] > 0.5) & (hp_obs["global"][:, G_PHASE_HAND] > 0.5).unsqueeze(1)
        bh, ah = th.nonzero(on, as_tuple=True)
        hc = hp_obs["hand_card"].float()
        r = th.round(refs[bh, ah]).long()
        cards = r[:, 1:]
        enc = p31.hand_head["enc"](p31.pi_features_extractor.encode("hand_card", hc))
        xh = th.cat([slot_features_n(hc, th.round(hp_obs["entity_counts"][:, 0]), bh, cards),
                     th.nn.functional.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), menu_hp[bh, ah]], 1)
        hh = th.tanh(p31.hand_head["inp"](xh) + gather_sum(enc, bh, cards) + p31.hand_head["ctx"](lat_hp)[bh])
        sath_31 = (hh.abs() > 0.95).float().mean().item() * 100

        # Attention query norms & key_emb norms
        q_norms_pi = p31.pi_features_extractor.queries.norm(dim=-1).tolist()
        q_norms_vf = p31.vf_features_extractor.queries.norm(dim=-1).tolist()
        ke_31 = p31.pi_features_extractor.key_emb.weight[1:].norm(dim=-1).mean().item()
        ke_a2 = pa2.key_emb.weight[1:].norm(dim=-1).mean().item()

        print(f"\n  [{s}]")
        print(f"    Shop head tanh sat (>0.95): v3.1 h1={sat1_31:4.1f}% h2={sat2_31:4.1f}% (inp_std={inp_std_31:.2f}, ctx_std={ctx_std_31:.2f}) | "
              f"A2 h1={sat1_a2:4.1f}% h2={sat2_a2:4.1f}% (inp_std={inp_std_a2:.2f}, ctx_std={ctx_std_a2:.2f})")
        print(f"    v3.1 hand_head tanh sat (>0.95): {sath_31:4.1f}%")
        print(f"    key_emb mean L2 norm (non-pad): v3.1(d=32)={ke_31:.3f} vs A2(d=8)={ke_a2:.3f}")
        print(f"    v3.1 attention query norms pi ({SETS}): {[round(x, 2) for x in q_norms_pi]}")
        print(f"    v3.1 attention query norms vf ({SETS}): {[round(x, 2) for x in q_norms_vf]}")


@th.no_grad()
def checkpoint_drift_and_churn(states: list[dict], masks: list[np.ndarray]) -> None:
    print("\n" + "=" * 94)
    print("5. CHECKPOINT DRIFT, PER-PHASE ENTROPY, AND CHURN RATIO (s1, 5M -> 30M)")
    print("=" * 94)
    by_phase_idx = defaultdict(list)
    for i, o in enumerate(states):
        by_phase_idx[obs_phase(o)].append(i)

    # Build phase tensors (up to 300 states per phase)
    phase_data = {}
    for ph in ("blind_select", "hand_play", "shop", "pack"):
        idxs = by_phase_idx[ph][:300]
        if not idxs:
            continue
        phase_data[ph] = (
            stack_obs([states[i] for i in idxs]),
            stack_obs([to_v3_hand8(states[i]) for i in idxs]),
            th.as_tensor(np.stack([masks[i] for i in idxs]), dtype=th.bool),
        )

    def dist_stats(model: MaskablePPO, is_v31: bool) -> dict[str, tuple[th.Tensor, th.Tensor, float]]:
        out = {}
        for ph, (o32, o8, m) in phase_data.items():
            logits = get_logits(model, o32 if is_v31 else o8, m)
            p = th.softmax(logits, dim=-1)
            log_p = th.log_softmax(logits, dim=-1)
            ent = -(p * th.where(p > 0, log_p, 0.0)).sum(-1).mean().item()
            out[ph] = (p, log_p, ent)
        return out

    def kl_between(d1, d2) -> dict[str, float]:
        res = {}
        for ph in d1:
            p1, lp1, _ = d1[ph]
            _, lp2, _ = d2[ph]
            res[ph] = (p1 * th.where(p1 > 0, lp1 - lp2, 0.0)).sum(-1).mean().item()
        return res

    # Discover exact checkpoint files near 1M, 5M, 10M, 11M, 12M, 13M, 14M, 15M, 20M, 25M, 30M for s1
    def find_ckpt(run_dir: Path, target_m: int) -> Path:
        if target_m == 30:
            return run_dir / "final.zip"
        cands = list((run_dir / "ckpt").glob("ppo_*_steps.zip"))
        best = min(cands, key=lambda p: abs(int(p.stem.split("_")[1]) - target_m * 1_000_000))
        return best

    targets = [1, 5, 10, 11, 12, 13, 14, 15, 20, 25, 30]
    for rname, rdir, is_v31 in [("v3.1 s1", V31_RUNS / "v3_1_s1", True), ("A2 s1", A2_RUNS / "v3_0_short_s1", False)]:
        print(f"\n  [{rname}] Per-phase entropy across checkpoints:")
        dists = {}
        for t in targets:
            cp = find_ckpt(rdir, t)
            m = load_model(cp)
            dists[t] = dist_stats(m, is_v31)
            if t in (1, 5, 10, 15, 20, 25, 30):
                ents = "  ".join(f"{ph}={dists[t][ph][2]:.3f}" for ph in ("blind_select", "hand_play", "shop", "pack"))
                print(f"    {t:>2}M ({cp.name:<24}): {ents}")

        print(f"\n  [{rname}] 1M-step KL (10M->15M) and CHURN RATIO = net KL(10->15) / sum of 1M KLs:")
        step_kls = [kl_between(dists[t], dists[t + 1]) for t in (10, 11, 12, 13, 14)]
        net_kl = kl_between(dists[10], dists[15])
        for ph in ("blind_select", "hand_play", "shop", "pack"):
            s_kl = sum(k[ph] for k in step_kls)
            per_str = "/".join(f"{k[ph]:.3f}" for k in step_kls)
            ratio = net_kl[ph] / max(1e-9, s_kl)
            print(f"    {ph:<13}: 1M KLs=[{per_str}] sum={s_kl:.3f} net(10->15)={net_kl[ph]:.3f} net/sum={ratio:.3f}")

        print(f"\n  [{rname}] 5M-step KL (5M->10M->15M->20M->25M->30M) and net(5->30)/sum:")
        five_kls = [kl_between(dists[a], dists[b]) for a, b in [(5, 10), (10, 15), (15, 20), (20, 25), (25, 30)]]
        net_5_30 = kl_between(dists[5], dists[30])
        for ph in ("blind_select", "hand_play", "shop", "pack"):
            s_kl = sum(k[ph] for k in five_kls)
            per_str = "/".join(f"{k[ph]:.3f}" for k in five_kls)
            ratio = net_5_30[ph] / max(1e-9, s_kl)
            print(f"    {ph:<13}: 5M KLs=[{per_str}] sum={s_kl:.3f} net(5->30)={net_5_30[ph]:.3f} net/sum={ratio:.3f}")


def main() -> None:
    models_v31 = {s: load_model(V31_RUNS / f"v3_1_{s}/final.zip") for s in ("s1", "s2", "s3")}
    models_a2 = {s: load_model(A2_RUNS / f"v3_0_short_{s}/final.zip") for s in ("s1", "s2", "s3")}
    param_audit(models_a2["s1"], models_v31["s1"])
    states, masks = collect_states(models_v31["s1"], models_a2["s1"], n_deals=20)
    print(f"\nCollected {len(states)} states with hand_len <= 8 across 20 V3_DEV deals: "
          + str({ph: sum(obs_phase(o) == ph for o in states) for ph in PHASE_NAMES.values()}))
    layernorm_and_scale_audit(models_a2["s1"], models_v31["s1"], states)
    perturbation_tests(models_a2, models_v31, states, masks)
    internal_health_audit(models_a2, models_v31, states, masks)
    checkpoint_drift_and_churn(states, masks)


if __name__ == "__main__":
    main()
