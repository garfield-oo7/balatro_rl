"""Quick 15-second follow-up probe (2 threads, read-only on jobs/):
1. Symmetric comparison: A2 slot_head tanh saturation vs v3.1 hand_head tanh saturation (all 3 seeds, 30M).
2. Direct shop joker-ranking probe (all 3 seeds, 30M): on real shop states with an affordable BuyCard Joker row,
   swap ONLY the offered joker KEY across 6 strong jokers vs 6 weak jokers -> measure Δlogit(BuyCard - NextRound)
   and ranking accuracy! Tests whether v3.1's 90%-saturated shop_head + shared 32-d key_emb actually distinguishes
   good jokers from junk!
3. Direct latent/layer activation norms (LN -> L1 -> SiLU -> L2 -> SiLU) by phase in v3.1 vs A2 (explains WHY
   v3.1's lat_rms grew 5.6x larger than A2's!).
"""
from __future__ import annotations

import statistics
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
from shop_view import BUY, JOKER, KEY, NEXT_ROUND, SHOP, SHOP_TYPES, TYPE
from slot_head import N_CARDS, N_SLOTS, slot_features, slot_layout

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


@th.no_grad()
def main() -> None:
    m31 = {s: MaskablePPO.load(str(V31_RUNS / f"v3_1_{s}/final.zip"), device="cpu") for s in ("s1", "s2", "s3")}
    ma2 = {s: MaskablePPO.load(str(A2_RUNS / f"v3_0_short_{s}/final.zip"), device="cpu") for s in ("s1", "s2", "s3")}

    # Collect states from 14 deals
    env32 = make_env(honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
                     max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32)
    states, masks = [], []
    for i in range(14):
        obs, _ = env32.reset(seed=1_100_000 + i)
        done = False
        use_a2 = i >= 7
        while not done:
            m = np.asarray(env32.action_masks(), dtype=bool)
            hl = int(round(float(obs["entity_counts"][0])))
            if hl <= 8:
                states.append({k: v.copy() for k, v in obs.items()})
                masks.append(m.copy())
            act, _ = (ma2["s1"].predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
                      if (use_a2 and hl <= 8) else m31["s1"].predict(obs, action_masks=m, deterministic=True))
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc

    # 1. Symmetric hand/slot head tanh saturation (A2 vs v3.1, all 3 seeds)
    print("=" * 92)
    print("1. SYMMETRIC HAND/SLOT HEAD SATURATION (30M, all 3 seeds)")
    print("=" * 92)
    hp8 = stack_obs([to_v3_hand8(o) for o in states if obs_phase(o) == "hand_play"][:256])
    for s in ("s1", "s2", "s3"):
        pa2 = ma2[s].policy
        f_a2, _ = pa2.extract_features(hp8)
        lat_a2 = pa2.mlp_extractor.forward_actor(f_a2)
        menu = pa2._bias_inputs(hp8)
        kind, sel, on = slot_layout(hp8)
        idx = th.nonzero(on).squeeze(1)
        kind, sel = kind[idx], sel[idx]
        in_hand = (th.arange(N_CARDS) < th.round(hp8["entity_counts"][idx, 0]).unsqueeze(1)).float()
        x = th.cat([slot_features(hp8["hand_card"][idx].float(), sel, in_hand),
                    F.one_hot(kind, 3)[..., 1:].float(), menu[idx, :N_SLOTS],
                    lat_a2[idx].unsqueeze(1).expand(-1, N_SLOTS, -1)], -1)
        # Split linear into card/menu part (first 72 dims) vs latent part (last 128 dims)
        lin = pa2.slot_head[0]
        pre_card = x[..., :72] @ lin.weight[:, :72].T + lin.bias
        pre_lat = x[..., 72:] @ lin.weight[:, 72:].T
        valid = kind > 0
        h = th.tanh(pre_card + pre_lat)[valid]
        sat = (h.abs() > 0.95).float().mean().item() * 100
        print(f"  A2 {s} slot_head: tanh sat (>0.95)={sat:5.1f}% | card_std={pre_card[valid].std().item():.2f}, ctx_std={pre_lat[valid].std().item():.2f}")

    # 2. Direct shop BuyCard Joker valuation probe
    print("\n" + "=" * 92)
    print("2. SHOP JOKER VALUATION PROBE (swap ONLY BuyCard row's joker KEY, all other features fixed)")
    print("=" * 92)
    BUY_COL = TYPE.start + SHOP_TYPES.index(BUY)
    NEXT_COL = TYPE.start + SHOP_TYPES.index(NEXT_ROUND)
    buy_states = []
    for i, o in enumerate(states):
        if obs_phase(o) != "shop":
            continue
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

    # Compare strong scaling/xMult jokers vs weak/junk jokers!
    STRONG = ["j_blueprint", "j_brainstorm", "j_cavendish", "j_card_sharp", "j_constellation", "j_hologram", "j_abstract", "j_throwback"]
    WEAK = ["j_joker", "j_8_ball", "j_seance", "j_superposition", "j_sixth_sense", "j_ring_master", "j_credit_card", "j_splash"]
    sub_buy = buy_states[:100]
    print(f"  Probing {len(sub_buy)} real shop states with legal BuyCard + NextRound:")

    for rname, md, is_v31 in [("v3.1", m31, True), ("A2", ma2, False)]:
        print(f"\n  [{rname}] Mean (logit[BuyCard(key)] - logit[NextRound]) by joker key:")
        for s in ("s1", "s2", "s3"):
            scores = {}
            for jk in STRONG + WEAK:
                kid = float(_CENTER_KEY_TO_ID[jk])
                mod_obs = []
                ms = []
                for idx_s, buy_a, buy_b, nr_a in sub_buy:
                    o = {k: v.copy() for k, v in states[idx_s].items()}
                    o["shop_base"][buy_b, KEY] = kid
                    o["shop_base"][buy_b, SHOP.start] = kid / NUM_CENTER_KEYS
                    o["shop_base"][buy_b, JOKER.start] = kid / NUM_CENTER_KEYS
                    mod_obs.append(o if is_v31 else to_v3_hand8(o))
                    ms.append(masks[idx_s])
                batch = stack_obs(mod_obs)
                m_t = th.as_tensor(np.stack(ms), dtype=th.bool)
                lg = md[s].policy.get_distribution(batch, action_masks=m_t).distribution.logits
                vals = [float(lg[k, buy_a] - lg[k, nr_a]) for k, (_, buy_a, _, nr_a) in enumerate(sub_buy)]
                scores[jk] = statistics.fmean(vals)
            s_mean = statistics.fmean(scores[k] for k in STRONG)
            w_mean = statistics.fmean(scores[k] for k in WEAK)
            # Pairwise ranking accuracy (strong > weak)
            wins = sum(scores[a] > scores[b] for a in STRONG for b in WEAK)
            tot = len(STRONG) * len(WEAK)
            spread = statistics.stdev(scores.values())
            print(f"    {s}: strong={s_mean:+6.2f}, weak={w_mean:+6.2f}, gap={s_mean-w_mean:+6.2f}, "
                  f"rank_acc={wins}/{tot} ({wins/tot*100:4.1f}%), key_sd={spread:.2f}")
            print("       " + " ".join(f"{k[2:7]}:{scores[k]:+.1f}" for k in STRONG[:4]) + " | "
                  + " ".join(f"{k[2:7]}:{scores[k]:+.1f}" for k in WEAK[:4]))

    # 3. Layer-by-layer activation RMS through policy_net (LN -> L1 -> SiLU -> L2 -> SiLU)
    print("\n" + "=" * 92)
    print("3. LAYER-BY-LAYER ACTIVATION RMS THROUGH POLICY_NET (s1 at 30M, by phase)")
    print("=" * 92)
    for ph in ("blind_select", "hand_play", "shop", "pack"):
        o32 = stack_obs([o for o in states if obs_phase(o) == ph][:200])
        o8 = stack_obs([to_v3_hand8(o) for o in states if obs_phase(o) == ph][:200])
        parts = []
        for rname, pol, ob in [("v3.1", m31["s1"].policy, o32), ("A2", ma2["s1"].policy, o8)]:
            f, _ = pol.extract_features(ob)
            pn = pol.mlp_extractor.policy_net
            x0 = pn[0](f)          # LN
            x1 = pn[1](x0)         # L1
            x2 = pn[2](x1)         # SiLU
            x3 = pn[3](x2)         # L2
            x4 = pn[4](x3)         # SiLU (= latent_pi)
            rms = lambda t: t.pow(2).mean().sqrt().item()
            parts.append(f"{rname}: LN={rms(x0):.2f} -> L1={rms(x1):.2f} -> SiLU1={rms(x2):.2f} -> L2={rms(x3):.2f} -> lat={rms(x4):.2f}")
        print(f"  {ph:<13}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
