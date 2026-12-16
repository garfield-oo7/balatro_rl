"""Extra targeted checks for Arm S vs A2, v3.1, and L at 5M:
1. State-to-state variance (std across shop states) vs static mean offset in shop_head["ctx"] blocks (A2 vs S),
   plus weight norms on global dollar columns (12, 229, 233) vs other global columns.
2. Total shop spending breakdown per shop visit (Ante 4-6 & all antes) from results.json events
   to explain S's cash hoarding ($30 median, 17.1% >= $60) and low booster/planet rates.
3. SB3 training log action shares & menu weights at (4.5M, 5.0M] across all 4 arms.
4. Full-slot (>=5 jokers) shop sells per visit in Antes 4-6 (when selling actually matters!).

Read-only on jobs/. Uses torch.set_num_threads(4). Writes extra_checks_5m.csv.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch as th

th.set_num_threads(4)

OUT_DIR = Path(__file__).resolve().parent
REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "notes/decisions/v3/v31/kl_analysis"))

import parse_logs  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402
from evaluate import make_env  # noqa: E402
from shop_head import E_JOKER, E_SHOP_ITEM  # noqa: E402

ARMS_RES = {
    "A2": (JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200/results.json", "v3_0_short_s"),
    "v3.1": (JOBS / "v31/run/eval/curves/v3_1_5013504_dev200/results.json", "v3_1_s"),
    "L": (JOBS / "v31t/run/eval/v3_1L_5M_dev200/results.json", "v3_1L_s"),
    "S": (JOBS / "v31t/run/eval/v3_1S_5M_dev200/results.json", "v3_1S_s"),
}

ARMS_LOGS = {
    "A2": str(JOBS / "v3a2/run/logs/v3_0_short_s{k}.*.log"),
    "v3.1": str(JOBS / "v31/run/logs/v3_1_s{k}.*.log"),
    "L": str(JOBS / "v31t/run/logs/v3_1L_s{k}.*.log"),
    "S": str(JOBS / "v31t/run/logs/v3_1S_s{k}.*.log"),
}

MODEL_PATHS = {
    "A2": [JOBS / f"v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{k}/ckpt/ppo_5013504_steps.zip" for k in (1, 2, 3)],
    "S": [JOBS / f"v31t/run/runs/jackdaw_0.2.3/v3_1S_s{k}/final.zip" for k in (1, 2, 3)],
}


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
    return {k: th.as_tensor(np.stack([o[k] for o in obs_list]), dtype=th.float32) for k in obs_list[0]}


def main() -> None:
    # 1. Spending & full-slot sells breakdown from results.json
    print("=== 1. SHOP SPENDING PER VISIT (ALL ANTES & ANTES 4-6) + FULL-SLOT SELLS ===")
    spend_rows = []
    for arm, (path, pref) in ARMS_RES.items():
        raw = json.loads(path.read_text())
        print(f"\n-- {arm} --")
        arm_v_all = arm_v_a46 = 0
        arm_sp_all = arm_sp_a46 = 0.0
        arm_sp_by_act_a46 = {"BuyCard": 0.0, "OpenBooster": 0.0, "BuyAndUse": 0.0, "Reroll": 0.0, "RedeemVoucher": 0.0}
        arm_full_v_a46 = arm_full_sells_a46 = 0
        for entry in raw["results"]:
            k = entry["agent"].replace(pref, "")
            rows = entry["rows"]
            events = entry["events"]
            ao_log = entry["ao_log"]
            v_all = sum(len(r["visits"]) for r in rows)
            v_a46 = sum(1 for r in rows for v in r["visits"] if 4 <= int(v["ante"]) <= 6)

            # Spend from shop events (cost field) + reroll_spend from visits
            sp_all = sum(float(e.get("cost", 0) or 0) for e in events if e.get("phase") == "shop" and e.get("action") in ("BuyCard", "OpenBooster", "BuyAndUse", "RedeemVoucher"))
            rr_sp_all = sum(float(v["reroll_spend"]) for r in rows for v in r["visits"])
            sp_all_tot = sp_all + rr_sp_all

            sp_by_act = {"BuyCard": 0.0, "OpenBooster": 0.0, "BuyAndUse": 0.0, "RedeemVoucher": 0.0}
            for e in events:
                if e.get("phase") == "shop" and 4 <= int(e.get("ante", 0)) <= 6 and e.get("action") in sp_by_act:
                    sp_by_act[e["action"]] += float(e.get("cost", 0) or 0)
            rr_sp_a46 = sum(float(v["reroll_spend"]) for r in rows for v in r["visits"] if 4 <= int(v["ante"]) <= 6)
            sp_a46_tot = sum(sp_by_act.values()) + rr_sp_a46

            # Count A4-6 visits exiting with >=5 jokers (from ao_log, one per shop exit!)
            full_exits_a46 = sum(1 for x in ao_log if 4 <= int(x["ante"]) <= 6 and int(x["n_jokers"]) >= 5)
            # Sells in A4-6 shop
            sells_a46 = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "SellJoker" and 4 <= int(e.get("ante", 0)) <= 6)

            print(
                f"  s{k}: spend/v(all)=${sp_all_tot/v_all:.2f} | A4-6 spend/v=${sp_a46_tot/v_a46:.2f} "
                f"(Buy=${sp_by_act['BuyCard']/v_a46:.2f} Boost=${sp_by_act['OpenBooster']/v_a46:.2f} "
                f"B&U=${sp_by_act['BuyAndUse']/v_a46:.2f} RR=${rr_sp_a46/v_a46:.2f} Vch=${sp_by_act['RedeemVoucher']/v_a46:.2f}) | "
                f"A4-6 >=5j exits={full_exits_a46}/{v_a46} ({full_exits_a46/v_a46:.1%}) sells/full_exit={sells_a46/max(1,full_exits_a46):.3f}"
            )
            spend_rows.append({
                "arm": arm, "copy": f"s{k}",
                "spend_per_visit_all": round(sp_all_tot / v_all, 3),
                "spend_per_visit_a46": round(sp_a46_tot / v_a46, 3),
                "buy_spend_a46": round(sp_by_act["BuyCard"] / v_a46, 3),
                "booster_spend_a46": round(sp_by_act["OpenBooster"] / v_a46, 3),
                "buyuse_spend_a46": round(sp_by_act["BuyAndUse"] / v_a46, 3),
                "reroll_spend_a46": round(rr_sp_a46 / v_a46, 3),
                "voucher_spend_a46": round(sp_by_act["RedeemVoucher"] / v_a46, 3),
                "full_exits_a46_share": round(full_exits_a46 / v_a46, 4),
                "sells_per_full_exit_a46": round(sells_a46 / max(1, full_exits_a46), 4),
            })
            arm_v_all += v_all
            arm_v_a46 += v_a46
            arm_sp_all += sp_all_tot
            arm_sp_a46 += sp_a46_tot
            for ak in ("BuyCard", "OpenBooster", "BuyAndUse", "RedeemVoucher"):
                arm_sp_by_act_a46[ak] += sp_by_act[ak]
            arm_sp_by_act_a46["Reroll"] += rr_sp_a46
            arm_full_v_a46 += full_exits_a46
            arm_full_sells_a46 += sells_a46
        print(
            f"  POOLED: spend/v(all)=${arm_sp_all/arm_v_all:.2f} | A4-6 spend/v=${arm_sp_a46/arm_v_a46:.2f} "
            f"(Buy=${arm_sp_by_act_a46['BuyCard']/arm_v_a46:.2f} Boost=${arm_sp_by_act_a46['OpenBooster']/arm_v_a46:.2f} "
            f"B&U=${arm_sp_by_act_a46['BuyAndUse']/arm_v_a46:.2f} RR=${arm_sp_by_act_a46['Reroll']/arm_v_a46:.2f} "
            f"Vch=${arm_sp_by_act_a46['RedeemVoucher']/arm_v_a46:.2f}) | "
            f"A4-6 >=5j exits={arm_full_v_a46/arm_v_a46:.1%} sells/full_exit={arm_full_sells_a46/max(1,arm_full_v_a46):.3f}"
        )

    with open(OUT_DIR / "shop_spending_5m.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(spend_rows[0].keys()))
        w.writeheader()
        w.writerows(spend_rows)

    # 2. SB3 log action shares & menu weights at (4.5M, 5.0M]
    print("\n=== 2. TRAINING LOG ACTION SHARES & MENU WEIGHTS AT (4.5M, 5.0M] ===")
    cols = ["actions/PlayHand", "actions/Discard", "actions/BuyCard", "actions/SkipBlind", "actions/Reroll", "actions/SellJoker",
            "menu/w_low", "menu/w_high", "menu/w_hidden", "menu/w_discard_p", "menu/w_discard_ratio"]
    for arm, pat in ARMS_LOGS.items():
        parse_logs.RUNS[arm] = pat
        # check which actions/ keys exist in first copy
        rows1 = parse_logs.series(arm, 1)
        avail_act = sorted(k for k in rows1[-1] if k.startswith("actions/") or k.startswith("menu/"))
        if arm == "A2":
            print("  Logged action/menu keys:", avail_act)
        means = {c: [] for c in avail_act}
        for k in (1, 2, 3):
            rows = parse_logs.series(arm, k)
            sel = [r for r in rows if 4_500_000 < r["time/total_timesteps"] <= 5_000_000]
            for c in avail_act:
                vs = [r[c] for r in sel if c in r]
                if vs:
                    means[c].append(float(np.mean(vs)))
        summary = " | ".join(f"{c.split('/')[1]}={np.mean(means[c]):.3f}" for c in avail_act if means[c])
        print(f"  {arm:4s}: {summary}")

    # 3. State-to-state std vs static mean offset in shop_head["ctx"] (A2 vs S)
    print("\n=== 3. SHOP_HEAD CTX STATE-TO-STATE VARIATION VS STATIC OFFSET (A2 vs S) ===")
    m_s1 = MaskablePPO.load(str(MODEL_PATHS["S"][0]), device="cpu")
    m_a1 = MaskablePPO.load(str(MODEL_PATHS["A2"][0]), device="cpu")
    env32 = make_env(
        honest_menu=True, discard_menu=True, actions=2304, shop_actions=True,
        max_steps=1000, obs_version="v3", reward_mode="v3", shop_visit_cap=30, hand_cap=32,
    )
    shop_obs = []
    for deal_i in range(20):
        obs, _ = env32.reset(seed=1_100_000 + deal_i)
        done = False
        while not done:
            m = np.asarray(env32.action_masks(), dtype=bool)
            hl = int(round(float(obs["entity_counts"][0])))
            if int(np.argmax(obs["global"][:6])) == 3 and hl <= 8:
                shop_obs.append({k: v.copy() for k, v in obs.items()})
            if deal_i >= 10 and hl <= 8:
                act, _ = m_a1.predict(to_v3_hand8(obs), action_masks=m, deterministic=True)
            else:
                act, _ = m_s1.predict(obs, action_masks=m, deterministic=True)
            obs, _, term, trunc, _ = env32.step(int(act))
            done = term or trunc
    shop32 = stack_obs(shop_obs[:200])
    shop8 = stack_obs([to_v3_hand8(o) for o in shop_obs[:200]])

    decomp_rows = []
    with th.no_grad():
        for arm in ("A2", "S"):
            print(f"\n-- {arm} --")
            st = shop8 if arm == "A2" else shop32
            for k, path in zip((1, 2, 3), MODEL_PATHS[arm]):
                mod = MaskablePPO.load(str(path), device="cpu")
                pol = mod.policy
                pol.eval()
                pi_f, _ = pol.extract_features(st)
                lat = pol.mlp_extractor.forward_actor(pi_f)
                if arm == "A2":
                    jk = th.round(st["joker"][..., 0].float() * pol.n_keys).long().clamp(0, pol.n_keys)
                    held = (th.arange(jk.shape[1]) < th.round(st["entity_counts"][:, E_JOKER]).unsqueeze(1)).float()
                    pooled_j = (pol.key_emb(jk) * held.unsqueeze(-1)).sum(1)
                    off_p = pol.offer_pool(st)
                    W = pol.shop_ctx.weight
                    g_off = 128
                else:
                    emb, n_keys = pol.pi_features_extractor.key_emb, pol.pi_features_extractor.n_keys
                    counts = th.round(st["entity_counts"].float())
                    jk = th.round(st["joker"][..., 0].float() * n_keys).long().clamp(0, n_keys)
                    held = (th.arange(jk.shape[1]) < counts[:, E_JOKER:E_JOKER + 1]).unsqueeze(-1)
                    pooled_j = th.where(held, emb(jk), 0.0).sum(1)
                    it = st["shop_item"].float()
                    key = th.round(it[..., 0] * n_keys).long().clamp(0, n_keys)
                    e = th.tanh(pol.shop_offer(th.cat([emb(key), it[..., 1:]], -1)))
                    valid = (th.arange(it.shape[1]) < counts[:, E_SHOP_ITEM:E_SHOP_ITEM + 1]).unsqueeze(-1)
                    top = th.where(valid.any(1), th.where(valid, e, -math.inf).amax(1), 0.0)
                    off_p = th.cat([th.where(valid, e, 0.0).sum(1), top], 1)
                    W = pol.shop_head["ctx"].weight
                    g_off = 256
                blocks = [
                    ("latent", lat),
                    ("global", st["global"].float()),
                    ("joker", st["joker"].float().flatten(1)),
                    ("consumable", st["consumable"].float().flatten(1)),
                    ("held_emb", pooled_j),
                    ("offer_pool", off_p),
                ]
                col = 0
                row_d = {"arm": arm, "copy": f"s{k}"}
                parts = []
                for name, tensor in blocks:
                    d = tensor.shape[1]
                    proj = tensor @ W[:, col:col + d].T  # (200, 64)
                    # state-to-state std: how much this block varies across the 200 shop states
                    dyn_std = float(proj.std(dim=0).pow(2).mean().sqrt().item())
                    stat_rms = float(proj.mean(dim=0).pow(2).mean().sqrt().item())
                    row_d[f"{name}_dyn_std"] = round(dyn_std, 4)
                    row_d[f"{name}_stat_rms"] = round(stat_rms, 4)
                    parts.append(f"{name}=dyn:{dyn_std:.2f}/stat:{stat_rms:.2f}")
                    col += d
                # Dollar columns in global: [12, 229, 233]
                W_g = W[:, g_off:g_off + 235]
                w_dol = float(W_g[:, [12, 229, 233]].norm().item())
                w_g_percol = float(W_g.norm(dim=0).mean().item())
                w_dol_percol = float(W_g[:, [12, 229, 233]].norm(dim=0).mean().item())
                # Dynamic std of dollar cols alone
                dol_proj = st["global"][:, [12, 229, 233]].float() @ W_g[:, [12, 229, 233]].T
                dol_dyn = float(dol_proj.std(dim=0).pow(2).mean().sqrt().item())
                row_d["dollar_cols_w_percol"] = round(w_dol_percol, 4)
                row_d["global_avg_w_percol"] = round(w_g_percol, 4)
                row_d["dollar_cols_dyn_std"] = round(dol_dyn, 4)
                print(f"  s{k}: " + " | ".join(parts))
                print(f"      dollar cols [12,229,233]: dyn_std={dol_dyn:.3f} | col_norm={w_dol_percol:.3f} (vs global avg {w_g_percol:.3f})")
                decomp_rows.append(row_d)

    with open(OUT_DIR / "ctx_dynamic_vs_static_5m.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(decomp_rows[0].keys()))
        w.writeheader()
        w.writerows(decomp_rows)


if __name__ == "__main__":
    main()
