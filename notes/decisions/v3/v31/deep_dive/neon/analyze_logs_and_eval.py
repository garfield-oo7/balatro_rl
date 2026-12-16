"""Independent deep-dive analysis of training logs, dev curves, and 3,000-game V3_DEV evaluations
for v3.1 (V31Policy) vs Ablation A2 (V3Policy).

Read-only on ~/personal_projects/balatro_rl/jobs/; writes tables only to this folder.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
JOBS = Path.home() / "personal_projects/balatro_rl/jobs"

V31_LOGS = {
    "s1": [JOBS / "v31/run/logs/v3_1_s1.1215_142136.n1.log"],
    "s2": [JOBS / "v31/run/logs/v3_1_s2.1215_142136.n1.log"],
    "s3": [JOBS / "v31/run/logs/v3_1_s3.1215_142136.n1.log"],
}
A2_LOGS = {
    "s1": [
        JOBS / "v3a2/run/logs/v3_0_short_s1.1214_172702.n1.log",
        JOBS / "v3a2/run/logs/v3_0_short_s1.1215_030019.n1.log",
    ],
    "s2": [
        JOBS / "v3a2/run/logs/v3_0_short_s2.1214_172702.n1.log",
        JOBS / "v3a2/run/logs/v3_0_short_s2.1215_030019.n1.log",
    ],
    "s3": [
        JOBS / "v3a2/run/logs/v3_0_short_s3.1214_172702.n1.log",
        JOBS / "v3a2/run/logs/v3_0_short_s3.1215_030019.n1.log",
    ],
}

ROW_RE = re.compile(r"^\|\s+([^|]+?)\s*\|\s*([^|]*?)\s*\|$")


def parse_sb3_logs(paths: list[Path]) -> list[dict[str, float]]:
    """Parse SB3 table blocks across one or more log files, stitching resumes by total_timesteps."""
    by_step: dict[int, dict[str, float]] = {}
    for path in paths:
        section = ""
        block: dict[str, float] = {}
        in_block = False
        with open(path) as f:
            for line in f:
                s = line.strip()
                if s.startswith("----"):
                    if in_block and "time/total_timesteps" in block:
                        t = int(round(block["time/total_timesteps"]))
                        by_step[t] = block
                    block = {}
                    section = ""
                    in_block = not in_block
                    continue
                if not in_block:
                    continue
                m = ROW_RE.match(s)
                if not m:
                    continue
                k, v = m.group(1).strip(), m.group(2).strip()
                if k.endswith("/") and v == "":
                    section = k
                elif v != "":
                    try:
                        block[section + k] = float(v)
                    except ValueError:
                        pass
    return [by_step[t] for t in sorted(by_step)]


def window_stats(rows: list[dict[str, float]], lo: int, hi: int, keys: list[str]) -> dict[str, float]:
    sub = [r for r in rows if lo < r["time/total_timesteps"] <= hi]
    out: dict[str, float] = {"n": len(sub)}
    for k in keys:
        vals = [r[k] for r in sub if k in r]
        out[k] = statistics.fmean(vals) if vals else float("nan")
    return out


def analyze_training_logs() -> None:
    print("=" * 96)
    print("1. TRAINING LOG TRAJECTORIES (0M -> 30M, 3-copy means and per-copy values)")
    print("=" * 96)
    v31 = {s: parse_sb3_logs(ps) for s, ps in V31_LOGS.items()}
    a2 = {s: parse_sb3_logs(ps) for s, ps in A2_LOGS.items()}
    for name, d in [("v3.1", v31), ("A2", a2)]:
        print(f"Loaded {name}: " + ", ".join(f"{s}={len(r)} rows (max {int(r[-1]['time/total_timesteps']):,})" for s, r in d.items()))

    keys = [
        "train/approx_kl", "train/clip_fraction", "train/entropy_loss",
        "train/explained_variance", "train/value_loss", "train/policy_gradient_loss",
        "train/learning_rate",
        "balatro/mean_rounds_beaten", "balatro/mean_ante_reached", "balatro/win_rate",
        "run/agent_steps", "run/skips", "run/sells", "shop/visits",
        "actions/PlayHand", "actions/Discard", "actions/BuyCard", "actions/SellJoker",
        "actions/Reroll", "actions/OpenBooster", "actions/PickPackCard", "actions/NextRound",
        "actions/SkipBlind", "actions/RedeemVoucher", "actions/UseConsumable",
        "menu/w_low", "menu/w_high", "menu/w_hidden", "menu/w_discard_p", "menu/w_discard_ratio",
        "jl/changing", "jl/would_change",
    ]
    windows = [
        (0, 500_000, "0-0.5M"),
        (500_000, 1_000_000, "0.5-1M"),
        (1_000_000, 2_000_000, "1-2M"),
        (2_000_000, 5_000_000, "2-5M"),
        (5_000_000, 10_000_000, "5-10M"),
        (10_000_000, 15_000_000, "10-15M"),
        (15_000_000, 20_000_000, "15-20M"),
        (20_000_000, 25_000_000, "20-25M"),
        (25_000_000, 30_000_000, "25-30M"),
    ]

    csv_rows = []
    header = f"{'Window':<8} {'Run':<4} {'KL':>7} {'Clip':>6} {'Ent':>7} {'EV':>6} {'VLoss':>7} {'PGLoss':>8} {'Blinds':>6} {'Ante':>5} {'Win%':>6} {'Steps':>6} {'Skips':>5}"
    print("\n" + header)
    print("-" * len(header))
    for lo, hi, label in windows:
        for rname, data in [("v3.1", v31), ("A2", a2)]:
            per = {s: window_stats(data[s], lo, hi, keys) for s in ("s1", "s2", "s3")}
            mean = {k: statistics.fmean(per[s][k] for s in ("s1", "s2", "s3")) for k in keys}
            print(
                f"{label:<8} {rname:<4} "
                f"{mean['train/approx_kl']:7.4f} {mean['train/clip_fraction']:6.3f} "
                f"{mean['train/entropy_loss']:7.3f} {mean['train/explained_variance']:6.3f} "
                f"{mean['train/value_loss']:7.4f} {mean['train/policy_gradient_loss']:8.4f} "
                f"{mean['balatro/mean_rounds_beaten']:6.2f} {mean['balatro/mean_ante_reached']:5.2f} "
                f"{mean['balatro/win_rate']*100:5.2f}% {mean['run/agent_steps']:6.1f} {mean['run/skips']:5.2f}"
            )
            for s in ("s1", "s2", "s3"):
                csv_rows.append({"window": label, "run": rname, "seed": s, **{k: round(per[s][k], 6) for k in keys}})

    # Also print per-seed trajectories for key metrics at 5M intervals
    print("\n--- Per-seed training diagnostics (window averages) ---")
    for label, lo, hi in [("2-5M", 2_000_000, 5_000_000), ("5-10M", 5_000_000, 10_000_000),
                          ("10-15M", 10_000_000, 15_000_000), ("15-20M", 15_000_000, 20_000_000),
                          ("20-25M", 20_000_000, 25_000_000), ("25-30M", 25_000_000, 30_000_000)]:
        for rname, data in [("v3.1", v31), ("A2", a2)]:
            per = {s: window_stats(data[s], lo, hi, keys) for s in ("s1", "s2", "s3")}
            kl = "/".join(f"{per[s]['train/approx_kl']:.4f}" for s in ("s1", "s2", "s3"))
            cl = "/".join(f"{per[s]['train/clip_fraction']:.3f}" for s in ("s1", "s2", "s3"))
            en = "/".join(f"{per[s]['train/entropy_loss']:.2f}" for s in ("s1", "s2", "s3"))
            ev = "/".join(f"{per[s]['train/explained_variance']:.3f}" for s in ("s1", "s2", "s3"))
            wr = "/".join(f"{per[s]['balatro/win_rate']*100:.2f}" for s in ("s1", "s2", "s3"))
            sk = "/".join(f"{per[s]['run/skips']:.2f}" for s in ("s1", "s2", "s3"))
            print(f"{label:<7} {rname:<4} KL={kl} clip={cl} ent={en} EV={ev} win%={wr} skips={sk}")

    # Menu weights & action shares over time
    print("\n--- Menu weights and shop action shares (3-copy mean) ---")
    h2 = f"{'Window':<8} {'Run':<4} {'w_low':>6} {'w_hi':>6} {'w_hid':>6} {'w_dp':>6} {'w_dr':>6} | {'BuyC':>6} {'SellJ':>6} {'Rerol':>6} {'OpenB':>6} {'NextR':>6} {'SkipB':>6} {'AOchg':>6}"
    print(h2)
    print("-" * len(h2))
    for lo, hi, label in windows:
        for rname, data in [("v3.1", v31), ("A2", a2)]:
            per = {s: window_stats(data[s], lo, hi, keys) for s in ("s1", "s2", "s3")}
            m = {k: statistics.fmean(per[s][k] for s in ("s1", "s2", "s3")) for k in keys}
            print(
                f"{label:<8} {rname:<4} "
                f"{m['menu/w_low']:6.2f} {m['menu/w_high']:6.2f} {m['menu/w_hidden']:6.2f} "
                f"{m['menu/w_discard_p']:6.2f} {m['menu/w_discard_ratio']:6.2f} | "
                f"{m['actions/BuyCard']:6.4f} {m['actions/SellJoker']:6.4f} {m['actions/Reroll']:6.4f} "
                f"{m['actions/OpenBooster']:6.4f} {m['actions/NextRound']:6.4f} {m['actions/SkipBlind']:6.4f} {m['jl/changing']:6.3f}"
            )

    # Check KL spikes (>0.05, >0.10) and EV drops (<0.5) after 2M
    print("\n--- Stability spikes after 2M steps ---")
    for rname, data in [("v3.1", v31), ("A2", a2)]:
        for s in ("s1", "s2", "s3"):
            sub = [r for r in data[s] if r["time/total_timesteps"] >= 2_000_000 and "train/approx_kl" in r]
            kls = [r["train/approx_kl"] for r in sub]
            evs = [r["train/explained_variance"] for r in sub]
            clips = [r["train/clip_fraction"] for r in sub]
            max_kl_r = max(sub, key=lambda r: r["train/approx_kl"])
            min_ev_r = min(sub, key=lambda r: r["train/explained_variance"])
            print(
                f"{rname:<4} {s}: n={len(sub)}, KL mean={statistics.fmean(kls):.4f} p95={sorted(kls)[int(0.95*len(kls))]:.4f} "
                f"max={max_kl_r['train/approx_kl']:.4f}@{int(max_kl_r['time/total_timesteps'])//1000}k "
                f"(KL>0.03: {sum(x>0.03 for x in kls)}, >0.05: {sum(x>0.05 for x in kls)}), "
                f"clip mean={statistics.fmean(clips):.3f} max={max(clips):.3f}, "
                f"EV mean={statistics.fmean(evs):.3f} min={min_ev_r['train/explained_variance']:.3f}@{int(min_ev_r['time/total_timesteps'])//1000}k"
            )

    with open(OUT_DIR / "training_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)


def analyze_curves() -> None:
    print("\n" + "=" * 96)
    print("2. DEV CURVES (first 200 V3_DEV deals x 3 copies = 600 games per point)")
    print("=" * 96)
    steps = [
        ("5M", "5013504"),
        ("10M", "10027008"),
        ("15M", "15040512"),
        ("20M", "20004864"),
        ("25M", "25018368"),
        ("30M", "final"),
    ]
    print(f"{'Step':<5} {'Run':<4} {'Wins':>9} {'s1/s2/s3':>12} {'Blinds':>7} {'A4%':>6} {'A5%':>6} {'A6%':>6} {'A7%':>6} {'A8%':>6} {'Skips':>6} {'AOchg':>6} {'$A5':>5}")
    print("-" * 96)
    out_rows = []
    for label, tag in steps:
        for rname, base, pref in [
            ("v3.1", JOBS / "v31/run/eval/curves", "v3_1"),
            ("A2", JOBS / "v3a2/run/eval/curves", "v3_0_short"),
        ]:
            p = base / f"{pref}_{tag}_dev200/summary.json"
            s = json.loads(p.read_text())
            pool = s["pooled"]
            copies = [s["copies"][f"{pref}_s{k}"] for k in (1, 2, 3)]
            cw = "/".join(str(c["wins"]) for c in copies)
            ab = pool["ante_boss_beaten"]
            m = pool["mechanics_per_game"]
            print(
                f"{label:<5} {rname:<4} {pool['wins']:>3}/600   {cw:>12} "
                f"{pool['mean_blinds']:7.2f} {ab['4']*100:5.1f}% {ab['5']*100:5.1f}% {ab['6']*100:5.1f}% "
                f"{ab['7']*100:5.1f}% {ab['8']*100:5.1f}% {m['SkipBlind']:6.2f} {pool['ao1_changed']:6d} "
                f"{pool['median_dollars_ante5_shop'] or 0:5.1f}"
            )
            out_rows.append({
                "step": label, "run": rname, "wins": pool["wins"],
                "s1": copies[0]["wins"], "s2": copies[1]["wins"], "s3": copies[2]["wins"],
                "mean_blinds": pool["mean_blinds"],
                **{f"a{a}": ab[str(a)] for a in range(1, 9)},
                "skips": m["SkipBlind"], "ao1_changed": pool["ao1_changed"],
                "open_booster": m["OpenBooster"], "buy_and_use": m["BuyAndUse"],
                "redeem_voucher": m["RedeemVoucher"],
            })
    with open(OUT_DIR / "curves_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)


def analyze_eval_results() -> None:
    print("\n" + "=" * 96)
    print("3. 3,000-GAME V3_DEV BEHAVIORAL DEEP DIVE (v3.1 vs A2)")
    print("=" * 96)
    d_v31 = json.loads((JOBS / "v31/run/eval/v3_1_30M_dev/results.json").read_text())
    d_a2 = json.loads((JOBS / "v3a2/run/eval/v3_0_short_30M_dev/results.json").read_text())

    def by_seed(doc):
        return {r["agent"].split("_")[-1]: r for r in doc["results"]}

    r_v31, r_a2 = by_seed(d_v31), by_seed(d_a2)

    # 3a. Paired deal-level comparison
    print("\n--- 3a. Paired deal-level outcomes (1,000 deals x 3 seeds = 3,000 paired games) ---")
    both = a2_only = v31_only = neither = 0
    for s in ("s1", "s2", "s3"):
        w1 = {row["seed"]: int(row["won"]) for row in r_v31[s]["rows"]}
        w2 = {row["seed"]: int(row["won"]) for row in r_a2[s]["rows"]}
        sb = sum(w1[d] and w2[d] for d in w1)
        sa = sum((not w1[d]) and w2[d] for d in w1)
        sv = sum(w1[d] and (not w2[d]) for d in w1)
        sn = sum((not w1[d]) and (not w2[d]) for d in w1)
        both += sb; a2_only += sa; v31_only += sv; neither += sn
        print(f"  {s}: both={sb}, A2_only={sa}, v3.1_only={sv}, neither={sn} (v3.1={sb+sv}, A2={sb+sa})")
    print(f"  POOLED: both={both}, A2_only={a2_only}, v3.1_only={v31_only}, neither={neither}")

    # 3b. Per-ante blind-level stats (isolates early hand play vs mid/late scaling!)
    print("\n--- 3b. Per-ante blind performance (all played blinds, pooled 3,000 games) ---")
    print(f"{'Ante':<5} {'Run':<4} {'Played':>7} {'Beat%':>6} {'Hands/W':>8} {'Disc/W':>7} {'JokersIn':>9} {'$In':>6} {'Chip/Tgt(L)':>12} {'BossBeat%':>10}")
    print("-" * 86)
    for ante in range(1, 9):
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            blinds = [b for s in ("s1", "s2", "s3") for b in rd[s]["blinds"] if b["ante"] == ante]
            beaten = [b for b in blinds if b["outcome"] == "beaten"]
            lost = [b for b in blinds if b["outcome"] != "beaten"]
            bosses = [b for b in blinds if b["slot"] == "Boss"]
            boss_beat = sum(b["outcome"] == "beaten" for b in bosses) / max(1, len(bosses))
            hw = statistics.fmean(b["hands_played"] for b in beaten) if beaten else 0
            dw = statistics.fmean(b["discards_used"] for b in beaten) if beaten else 0
            jk = statistics.fmean(b["n_jokers_entry"] for b in blinds) if blinds else 0
            dl = statistics.fmean(b["entry_dollars"] for b in blinds) if blinds else 0
            ratios = [b["chips"] / b["target"] for b in lost if b["target"] > 0]
            med_rat = statistics.median(ratios) if ratios else 0
            print(
                f"A{ante:<4} {rname:<4} {len(blinds):>7} {len(beaten)/max(1,len(blinds))*100:5.1f}% "
                f"{hw:8.2f} {dw:7.2f} {jk:9.2f} {dl:6.1f} {med_rat:12.3f} {boss_beat*100:9.1f}%"
            )

    # 3c. Isolate PURE HAND PLAY: Ante 1 blinds with 0 jokers!
    print("\n--- 3c. Pure hand-play check: Ante 1 blinds entered with 0 jokers ---")
    for slot in ("Small", "Big", "Boss"):
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            bs = [b for s in ("s1", "s2", "s3") for b in rd[s]["blinds"]
                  if b["ante"] == 1 and b["slot"] == slot and b["n_jokers_entry"] == 0]
            beat = [b for b in bs if b["outcome"] == "beaten"]
            if not bs:
                continue
            hw = statistics.fmean(b["hands_played"] for b in beat) if beat else 0
            dw = statistics.fmean(b["discards_used"] for b in beat) if beat else 0
            one_shot = sum(b["hands_played"] == 1 for b in beat) / max(1, len(beat)) * 100
            chips_per_hand = statistics.fmean(b["chips"] / max(1, b["hands_played"]) for b in bs)
            print(
                f"  A1 {slot:<5} (0 jok) {rname:<4}: n={len(bs):4d}, beat={len(beat)/len(bs)*100:5.1f}%, "
                f"hands/beat={hw:.2f}, 1-hand={one_shot:4.1f}%, disc/beat={dw:.2f}, chips/hand={chips_per_hand:.1f}"
            )

    # 3d. Shop activity NORMALIZED per shop visit (by ante bucket: Ante 1-3 vs Ante 4-6 vs Ante 7-8)
    print("\n--- 3d. Shop actions per shop visit (Ante 1-3 vs Ante 4-6 vs Ante 7-8) ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        print(f"\n  [{rname}]")
        for label, lo, hi in [("Ante 1-3", 1, 3), ("Ante 4-6", 4, 6), ("Ante 7-8", 7, 8), ("All", 1, 8)]:
            visits = [v for s in ("s1", "s2", "s3") for row in rd[s]["rows"] for v in row["visits"] if lo <= v["ante"] <= hi]
            nv = max(1, len(visits))
            evs = [e for s in ("s1", "s2", "s3") for e in rd[s]["events"] if lo <= e["ante"] <= hi]
            ec = Counter((e["action"], e["set"]) for e in evs)
            rerolls = sum(v["rerolls"] for v in visits) / nv
            r_spend = sum(v["reroll_spend"] for v in visits) / nv
            j_buy = ec[("BuyCard", "Joker")] / nv
            j_sell = ec[("SellJoker", "Joker")] / nv
            j_pick = ec[("PickPackCard", "Joker")] / nv
            pl_pick = ec[("PickPackCard", "Planet")] / nv
            pl_bu = ec[("BuyAndUse", "Planet")] / nv
            ta_bu = ec[("BuyAndUse", "Tarot")] / nv
            ta_pick = ec[("PickPackCard", "Tarot")] / nv
            vouch = sum(c for (a, _), c in ec.items() if a == "RedeemVoucher") / nv
            pack_open = sum(v["packs_opened"] for v in visits) / nv
            med_d = statistics.median([v["dollars_in"] for v in visits]) if visits else 0
            print(
                f"    {label:<8} (n={len(visits):5d}, med$={med_d:4.0f}): "
                f"Jbuy={j_buy:.3f} Jpick={j_pick:.3f} Jsell={j_sell:.3f} | "
                f"Reroll={rerolls:.2f} (${r_spend:.2f}) | "
                f"Pack={pack_open:.2f} PlPick={pl_pick:.2f} PlBU={pl_bu:.2f} TaBU={ta_bu:.3f} TaPick={ta_pick:.3f} Vouch={vouch:.3f}"
            )

    # 3e. What jokers are bought, sold, and held at game end? (Ante 4+ and All)
    print("\n--- 3e. Joker quality: top jokers bought/picked, held at Ante 5+ end, and xMult/econ/scaling share ---")
    XMULT_JOKERS = {
        "j_joker_stencil", "j_steel_joker", "j_blackboard", "j_constellation", "j_cavendish",
        "j_card_sharp", "j_madness", "j_vampire", "j_hologram", "j_baron", "j_obelisk",
        "j_photograph", "j_lucky_cat", "j_baseball", "j_ancient", "j_ramen", "j_campfire",
        "j_acrobat", "j_throwback", "j_bloodstone", "j_glass", "j_flower_pot", "j_blueprint",
        "j_idol", "j_seeing_double", "j_hit_the_road", "j_duo", "j_trio", "j_family",
        "j_order", "j_tribe", "j_stuntman", "j_brainstorm", "j_drivers_license", "j_yorick",
        "j_triboulet", "j_canio", "j_chicot", "j_perkeo",
    }
    COPIERS = {"j_blueprint", "j_brainstorm"}
    SCALING_PLUS = {
        "j_ceremonial", "j_ride_the_bus", "j_runner", "j_green_joker", "j_red_card",
        "j_square", "j_wee", "j_castle", "j_flash", "j_trousers", "j_bull", "j_bootstraps",
        "j_swashbuckler", "j_abstract", "j_supernova", "j_erosion", "j_fortune_teller",
    }
    DECAYING = {"j_ice_cream", "j_popcorn", "j_gros_michel", "j_seltzer", "j_turtle_bean"}

    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        end_boards = [g for s in ("s1", "s2", "s3") for g in rd[s]["game_end"]]
        all_end_keys = Counter()
        late_end_keys = Counter()
        late_games = 0
        editions_end = Counter()
        xmult_per_game = []
        late_xmult_per_game = []
        for g in end_boards:
            board = json.loads(g["board"])
            keys_g = [j["key"] for j in board]
            all_end_keys.update(keys_g)
            for j in board:
                editions_end[j.get("edition", "") or "none"] += 1
            xm = sum(1 for k in keys_g if k in XMULT_JOKERS) + sum(1 for j in board if j.get("edition") == "polychrome")
            xmult_per_game.append(xm)
            if g["ante"] >= 5:
                late_games += 1
                late_end_keys.update(keys_g)
                late_xmult_per_game.append(xm)
        evs = [e for s in ("s1", "s2", "s3") for e in rd[s]["events"]]
        j_buys = Counter(e["key"] for e in evs if e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker")
        j_sells = Counter(e["key"] for e in evs if e["action"] == "SellJoker")
        tot_jb = sum(j_buys.values())
        tot_js = sum(j_sells.values())
        print(f"\n  [{rname}] Total Joker acquisitions={tot_jb} ({tot_jb/3000:.2f}/game), sells={tot_js} ({tot_js/3000:.2f}/game, sell/buy={tot_js/max(1,tot_jb):.3f})")
        print(f"    Avg xMult+Poly on final board: all={statistics.fmean(xmult_per_game):.2f}, Ante5+={statistics.fmean(late_xmult_per_game):.2f} (n={late_games})")
        print(f"    Editions on final board: {dict(editions_end)}")
        print(f"    Copier acquisitions: blueprint={j_buys['j_blueprint']}, brainstorm={j_buys['j_brainstorm']}; sells: bp={j_sells['j_blueprint']}, bs={j_sells['j_brainstorm']}")
        xm_share = sum(j_buys[k] for k in XMULT_JOKERS) / max(1, tot_jb) * 100
        sc_share = sum(j_buys[k] for k in SCALING_PLUS) / max(1, tot_jb) * 100
        dc_share = sum(j_buys[k] for k in DECAYING) / max(1, tot_jb) * 100
        print(f"    Acquisition shares: xMult={xm_share:.1f}%, scaling+={sc_share:.1f}%, decaying={dc_share:.1f}%")
        print(f"    Top 12 held at end (all): {all_end_keys.most_common(12)}")
        print(f"    Top 12 sold:              {j_sells.most_common(12)}")

    # 3f. Check what jokers were SOLD vs HELD — does v3.1 sell good jokers or keep junk?
    print("\n--- 3f. Sell rate of strong xMult/copier jokers vs weak/decaying jokers ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        evs = [e for s in ("s1", "s2", "s3") for e in rd[s]["events"]]
        j_buys = Counter(e["key"] for e in evs if e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker")
        j_sells = Counter(e["key"] for e in evs if e["action"] == "SellJoker")
        for gname, gset in [("xMult", XMULT_JOKERS), ("Copiers", COPIERS), ("Scaling+", SCALING_PLUS), ("Decaying", DECAYING)]:
            b = sum(j_buys[k] for k in gset)
            s_cnt = sum(j_sells[k] for k in gset)
            print(f"  {rname:<4} {gname:<10}: acq={b:5d}, sold={s_cnt:5d}, sell/acq={s_cnt/max(1,b)*100:5.1f}%")

    # 3g. Check Boss Blind deaths (which bosses kill v3.1 disproportionately?)
    print("\n--- 3g. Loss breakdown by Ante and Boss (where do games end?) ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        lost_blinds = [b for s in ("s1", "s2", "s3") for b in rd[s]["blinds"] if b["outcome"] != "beaten"]
        by_ante = Counter(b["ante"] for b in lost_blinds)
        by_slot = Counter(b["slot"] for b in lost_blinds)
        boss_losses = Counter(b["blind_key"] for b in lost_blinds if b["slot"] == "Boss")
        print(f"  {rname:<4} total losses={len(lost_blinds)}: by_slot={dict(by_slot)}, by_ante={dict(sorted(by_ante.items()))}")
        print(f"       top 10 lethal bosses: {boss_losses.most_common(10)}")

    # 3h. Check SkipBlind behavior by Ante and Tag selectivity (Shannon entropy of tag dist)
    print("\n--- 3h. SkipBlind selectivity and by-Ante skip rate ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        for s in ("s1", "s2", "s3"):
            mechs = rd[s]["mech"]
            skips = [sk for m in mechs for sk in m.get("skips", [])]
            tag_c = Counter(sk["tag"] for sk in skips)
            tot = sum(tag_c.values())
            if tot > 0:
                ent = -sum((c / tot) * math.log(c / tot) for c in tag_c.values())
                max_ent = math.log(24)
            else:
                ent, max_ent = 0.0, math.log(24)
            by_a = Counter(sk["ante"] for sk in skips)
            print(f"  {rname:<4} {s}: skips={tot:4d} ({tot/1000:.2f}/g), tag_H={ent:.2f}/{max_ent:.2f}, top3={tag_c.most_common(3)}, by_ante={dict(sorted(by_a.items()))}")

    # 3i. Check Planet & Tarot choices (are they upgrading one hand type coherently?)
    print("\n--- 3i. Planet & Tarot choice focus (coherence of Planet upgrades) ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        evs = [e for s in ("s1", "s2", "s3") for e in rd[s]["events"]]
        planets = Counter(e["key"] for e in evs if e["set"] == "Planet" and e["action"] in ("BuyAndUse", "PickPackCard", "UseConsumable"))
        tarots = Counter(e["key"] for e in evs if e["set"] == "Tarot" and e["action"] in ("BuyAndUse", "PickPackCard", "UseConsumable"))
        tot_p = sum(planets.values())
        p_ent = -sum((c / tot_p) * math.log(c / tot_p) for c in planets.values()) if tot_p else 0
        print(f"  {rname:<4} Planets total={tot_p} ({tot_p/3000:.2f}/g), H={p_ent:.2f}, top6={planets.most_common(6)}")
        print(f"  {rname:<4} Tarots  total={sum(tarots.values())} ({sum(tarots.values())/3000:.2f}/g), top8={tarots.most_common(8)}")

    # 3j. Check hand_events (in-hand consumable uses) and hand_over_8
    print("\n--- 3j. Action totals per game (from mech stream, 3,000 games) ---")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        ac = Counter()
        for s in ("s1", "s2", "s3"):
            for m in rd[s]["mech"]:
                ac.update(m["actions"])
        tot_steps = sum(ac.values())
        print(f"  {rname:<4} total_steps/g={tot_steps/3000:.1f}: " + ", ".join(f"{k}={v/3000:.2f}" for k, v in ac.most_common()))


if __name__ == "__main__":
    analyze_training_logs()
    analyze_curves()
    analyze_eval_results()
