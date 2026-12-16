"""Quick follow-up probe (2 CPU threads, read-only):
1. Fixed ||Δz_post||=1.0 sensitivity by phase (5M, all 3 seeds).
2. Full-slot (5-joker) shop SellJoker - NextRound logit gap (why did v3_1L s1 & s3 collapse on shop sells?).
3. Blind-select skip-tag counterfactual (Polychrome vs Juggle) & trunk input pre-LN std / v3 energy share.
"""
from __future__ import annotations

import csv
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
from shop_view import NEXT_ROUND, SELL_JOKER, SHOP_TYPES, TYPE
from probe_internals import ckpt_path, get_masked_logits, kl_and_tv, obs_phase, stack_obs, to_v3_hand8

OUT = Path(__file__).resolve().parent


@th.no_grad()
def main() -> None:
    m_L_s1 = MaskablePPO.load(str(ckpt_path("v3_1L", "s1", "5M")), device="cpu")
    m_A2_s1 = MaskablePPO.load(str(ckpt_path("A2", "s1", "5M")), device="cpu")
    models = {
        "v3_1L": {"s1": m_L_s1, "s2": MaskablePPO.load(str(ckpt_path("v3_1L", "s2", "5M")), device="cpu"),
                  "s3": MaskablePPO.load(str(ckpt_path("v3_1L", "s3", "5M")), device="cpu")},
        "v3.1": {s: MaskablePPO.load(str(ckpt_path("v3.1", s, "5M")), device="cpu") for s in ("s1", "s2", "s3")},
        "A2": {"s1": m_A2_s1, "s2": MaskablePPO.load(str(ckpt_path("A2", "s2", "5M")), device="cpu"),
               "s3": MaskablePPO.load(str(ckpt_path("A2", "s3", "5M")), device="cpu")},
    }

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
            act, _ = (m_A2_s1.predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
                      if (use_a2 and hl <= 8) else m_L_s1.predict(obs, action_masks=m, deterministic=True))
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc

    by_ph = {ph: [i for i, o in enumerate(states) if obs_phase(o) == ph] for ph in ("hand_play", "shop", "pack", "blind_select")}
    caps = {"hand_play": 120, "shop": 120, "pack": 60, "blind_select": 60}
    batches = {
        ph: {
            "obs32": stack_obs([states[i] for i in by_ph[ph][:caps[ph]]]),
            "obs8": stack_obs([to_v3_hand8(states[i]) for i in by_ph[ph][:caps[ph]]]),
            "masks": th.as_tensor(np.stack([masks[i] for i in by_ph[ph][:caps[ph]]]), dtype=th.bool),
        }
        for ph in caps
    }

    # 1. Fixed ||Δz_post|| = 1.0 sensitivity by phase
    print("=" * 96)
    print("1. FIXED ||Δz_post|| = 1.0 SENSITIVITY (KL) & PRE-LN ||Δz_raw|| = 1.0 SENSITIVITY (5M, 3-copy mean)")
    print("=" * 96)
    gen = th.Generator().manual_seed(20261217)
    for r in ("v3_1L", "v3.1", "A2"):
        is_a2 = r == "A2"
        post_kls = {ph: [] for ph in caps}
        raw_kls = {ph: [] for ph in caps}
        for s in ("s1", "s2", "s3"):
            pol = models[r][s].policy
            has_ln = bool(getattr(pol, "latent_norm", False))
            for ph in caps:
                obs_t = batches[ph]["obs8" if is_a2 else "obs32"]
                m_t = batches[ph]["masks"]
                f_pi, _ = pol.extract_features(obs_t)
                z_raw = pol.mlp_extractor.forward_actor(f_pi)
                z_post = pol.latent_ln(z_raw) if has_ln else z_raw
                pol._menu = pol._bias_inputs(obs_t)
                base_l = pol._logits_from_latent(z_raw).masked_fill(~m_t, -1e8)

                # Perturb z_raw by unit L2 vector (tests full effect including LayerNorm Jacobian!)
                kl_r = []
                kl_p = []
                for _ in range(4):
                    u = th.randn(z_raw.shape, generator=gen)
                    u = u / u.norm(dim=-1, keepdim=True).clamp(min=1e-8)
                    pol._menu = pol._bias_inputs(obs_t)
                    l_r = pol._logits_from_latent(z_raw + u).masked_fill(~m_t, -1e8)
                    kl_r.append(kl_and_tv(base_l, l_r)[0])

                    if has_ln:
                        # Temporarily bypass latent_ln to perturb z_post directly
                        pol.latent_norm = False
                        pol._menu = pol._bias_inputs(obs_t)
                        l_p = pol._logits_from_latent(z_post + u).masked_fill(~m_t, -1e8)
                        pol.latent_norm = True
                        kl_p.append(kl_and_tv(base_l, l_p)[0])
                    else:
                        kl_p.append(kl_r[-1])
                raw_kls[ph].append(st.fmean(kl_r))
                post_kls[ph].append(st.fmean(kl_p))
        print(
            f"  {r:<5} ||Δz_raw||=1 : hand={st.fmean(raw_kls['hand_play']):.5f} shop={st.fmean(raw_kls['shop']):.5f} "
            f"pack={st.fmean(raw_kls['pack']):.5f} blind={st.fmean(raw_kls['blind_select']):.5f}"
        )
        print(
            f"  {r:<5} ||Δz_post||=1: hand={st.fmean(post_kls['hand_play']):.5f} shop={st.fmean(post_kls['shop']):.5f} "
            f"pack={st.fmean(post_kls['pack']):.5f} blind={st.fmean(post_kls['blind_select']):.5f}"
        )

    # 2. Full-slot (5-joker) SellJoker - NextRound logit gap
    print("\n" + "=" * 96)
    print("2. FULL-SLOT (5 JOKERS) SHOP SELLJOKER LOGIT MARGIN (best SellJoker - NextRound, 5M)")
    print("=" * 96)
    SELL_COL = TYPE.start + SHOP_TYPES.index(SELL_JOKER)
    NEXT_COL = TYPE.start + SHOP_TYPES.index(NEXT_ROUND)
    full_shops = []
    for i in by_ph["shop"]:
        o = states[i]
        if int(round(o["entity_counts"][1])) < 5:
            continue
        refs, base = o["shop_refs"], o["shop_base"]
        sell_as = []
        nr_a = None
        for a in np.nonzero(refs[:, 0] > 0.5)[0]:
            if not masks[i][a]:
                continue
            bi = int(round(refs[a, 0])) - 1
            if base[bi, SELL_COL] > 0.5:
                sell_as.append(int(a))
            elif base[bi, NEXT_COL] > 0.5:
                nr_a = int(a)
        if sell_as and nr_a is not None:
            full_shops.append((i, sell_as, nr_a))
    print(f"  Probing {len(full_shops)} real 5-joker shop states:")
    obs32_fs = stack_obs([states[i] for i, _, _ in full_shops])
    obs8_fs = stack_obs([to_v3_hand8(states[i]) for i, _, _ in full_shops])
    m_fs = th.as_tensor(np.stack([masks[i] for i, _, _ in full_shops]), dtype=th.bool)
    for r in ("v3_1L", "v3.1", "A2"):
        obs_t = obs8_fs if r == "A2" else obs32_fs
        for s in ("s1", "s2", "s3"):
            lt = get_masked_logits(models[r][s], obs_t, m_fs)
            probs = F.softmax(lt, dim=-1)
            gaps = []
            sell_ps = []
            greedy_sell = 0
            for k_i, (_, sell_as, nr_a) in enumerate(full_shops):
                best_s = max(lt[k_i, a].item() for a in sell_as)
                gaps.append(best_s - lt[k_i, nr_a].item())
                sell_ps.append(sum(probs[k_i, a].item() for a in sell_as))
                if int(lt[k_i].argmax().item()) in sell_as:
                    greedy_sell += 1
            print(
                f"    {r:<5} {s}: mean(bestSell - NextRound)={st.fmean(gaps):+6.2f} | "
                f"mean P(any Sell)={st.fmean(sell_ps)*100:5.1f}% | greedy Sell%={greedy_sell/len(full_shops)*100:5.1f}%"
            )

    # 3. Skip-tag counterfactual in blind_select (compare two tags in v3[0:24] or wherever skip tag one-hot sits)
    print("\n" + "=" * 96)
    print("3. BLIND-SELECT SKIP PROBABILITY & TAG VARIATION ACROSS REAL BLIND_SELECT STATES (5M)")
    print("=" * 96)
    # Measure SkipBlind probability mean & std across real blind_select states (small/big where SkipBlind is legal)
    # Find SelectBlind vs SkipBlind legal actions in blind_select states
    bs_sub = []
    for i in by_ph["blind_select"]:
        legal = np.nonzero(masks[i])[0]
        if len(legal) >= 2:
            # In jackdaw blind_select, usually 2 legal actions: SelectBlind and SkipBlind (or CashOut/etc.)
            # Check global[0] == 1 (blind_select)
            bs_sub.append((i, legal))
    # Identify which legal index is SkipBlind by checking action count == 2
    bs2 = [(i, leg) for i, leg in bs_sub if len(leg) == 2]
    print(f"  Real 2-action blind_select states (SelectBlind vs SkipBlind): n={len(bs2)}")
    if bs2:
        obs32_bs = stack_obs([states[i] for i, _ in bs2])
        obs8_bs = stack_obs([to_v3_hand8(states[i]) for i, _ in bs2])
        m_bs = th.as_tensor(np.stack([masks[i] for i, _ in bs2]), dtype=th.bool)
        for r in ("v3_1L", "v3.1", "A2"):
            obs_t = obs8_bs if r == "A2" else obs32_bs
            for s in ("s1", "s2", "s3"):
                lt = get_masked_logits(models[r][s], obs_t, m_bs)
                # logit difference between the two legal actions
                diffs = [(lt[k_i, leg[1]] - lt[k_i, leg[0]]).item() for k_i, (_, leg) in enumerate(bs2)]
                probs = F.softmax(lt, dim=-1)
                p1 = [probs[k_i, leg[1]].item() for k_i, (_, leg) in enumerate(bs2)]
                print(
                    f"    {r:<5} {s}: logit(act1-act0) mean={st.fmean(diffs):+5.2f} sd={st.stdev(diffs):4.2f} | "
                    f"P(act1) mean={st.fmean(p1):.3f} sd={st.stdev(p1):.3f} [min={min(p1):.2f}, max={max(p1):.2f}]"
                )

    # 4. Trunk input pre-LN std & flat vs entity energy share in shop and blind_select (s1)
    print("\n" + "=" * 96)
    print("4. TRUNK INPUT PRE-LN STD & FIRST-LAYER ENERGY SHARES (s1, 5M) — DID INPUT CRUSHING CHANGE?")
    print("=" * 96)
    for r in ("v3_1L", "v3.1"):
        pol = models[r]["s1"].policy
        for ph in ("shop", "blind_select", "pack"):
            obs_t = batches[ph]["obs32"]
            f_pi, _ = pol.extract_features(obs_t)
            pre_std = f_pi.std(dim=-1).mean().item()
            ln_out = pol.mlp_extractor.policy_net[0](f_pi)
            W = pol.mlp_extractor.policy_net[1].weight  # (256, 1446)
            # slices: global 0:235, v3 235:420, hand_summary 420:481, entity_counts 481:486,
            # sets (5 x 192 = 960): hand_card 486:678, joker 678:870, cons 870:1062, shop_item 1062:1254, pack_card 1254:1446
            slices = {
                "global": slice(0, 235), "v3": slice(235, 420), "hsum": slice(420, 481),
                "hand_c": slice(486, 678), "joker": slice(678, 870), "cons": slice(870, 1062),
                "shop_i": slice(1062, 1254), "pack_c": slice(1254, 1446),
            }
            eng = {}
            for name, sl in slices.items():
                contrib = ln_out[:, sl] @ W[:, sl].T
                eng[name] = contrib.pow(2).mean().item()
            tot = sum(eng.values())
            shares = " ".join(f"{k}:{v/tot*100:4.1f}%" for k, v in eng.items())
            print(f"  {r:<5} {ph:<12} preLN_std={pre_std:.3f} | {shares}")


if __name__ == "__main__":
    main()
