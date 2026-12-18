"""Detailed behavioral and training-log follow-up probes (pure JSON/log, no torch):
1. Anti-discard joker discipline (Banner, Green Joker, Ramen, Delayed Gratification) in hand play.
2. Shop decision quality: full-slot upgrades, Blueprint/Brainstorm/xMult buying & selling, cash spending,
   reroll behavior by cash level, Planet/Tarot coherence per game.
3. Fine-grained training log around pauses (5.7M, 7.4M) and KL spikes (15-20M), plus per-seed skip evolution.
"""
from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from analyze_logs_and_eval import A2_LOGS, JOBS, V31_LOGS, parse_sb3_logs

OUT_DIR = Path(__file__).resolve().parent


def check_anti_discard_and_hand_discipline(r_v31: dict, r_a2: dict) -> None:
    print("=" * 92)
    print("1. HAND-PLAY DISCIPLINE WITH SYNERGY / ANTI-DISCARD JOKERS (3,000 V3_DEV games)")
    print("=" * 92)
    anti_discard = ["j_banner", "j_green_joker", "j_ramen", "j_delayed_grat", "j_mystic_summit"]
    for jk in anti_discard:
        row_str = f"  {jk:<18}"
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            with_j = []
            without_j = []
            for s in ("s1", "s2", "s3"):
                for b in rd[s]["blinds"]:
                    if b["ante"] < 2:
                        continue
                    board = json.loads(b["entry_board"])
                    keys = {j["key"] for j in board}
                    if jk in keys:
                        with_j.append(b["discards_used"])
                    else:
                        without_j.append(b["discards_used"])
            m_in = statistics.fmean(with_j) if with_j else float("nan")
            m_out = statistics.fmean(without_j) if without_j else float("nan")
            zero_pct = sum(x == 0 for x in with_j) / max(1, len(with_j)) * 100
            row_str += f" | {rname}: n={len(with_j):4d} disc={m_in:.2f} (0-disc={zero_pct:4.1f}%, base={m_out:.2f})"
        print(row_str)

    # Also check discards used by ante when holding NO anti-discard jokers (pure board strength vs play style)
    print("\n  Discards used per blind (Ante 2-6, EXCLUDING Banner/Green/Ramen/DelayedGrat/Mystic):")
    anti_set = set(anti_discard)
    for ante in range(2, 7):
        parts = []
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            ds, hs, beat = [], [], []
            for s in ("s1", "s2", "s3"):
                for b in rd[s]["blinds"]:
                    if b["ante"] != ante:
                        continue
                    keys = {j["key"] for j in json.loads(b["entry_board"])}
                    if keys & anti_set:
                        continue
                    ds.append(b["discards_used"])
                    hs.append(b["hands_played"])
                    beat.append(b["outcome"] == "beaten")
            parts.append(f"{rname}: n={len(ds):4d} beat={sum(beat)/len(beat)*100:4.1f}% hands={statistics.fmean(hs):.2f} disc={statistics.fmean(ds):.2f}")
        print(f"    A{ante}: " + " | ".join(parts))

    # Check Green Joker / Ride the Bus / Scaling joker average accumulated mult at end of Ante 5+ games!
    print("\n  Accumulated scaling-joker power on final board (Ante 5+ games):")
    for jk, field in [("j_green_joker", "mult"), ("j_ride_the_bus", "mult"), ("j_runner", "chips"),
                      ("j_square", "chips"), ("j_ramen", "x_mult"), ("j_constellation", "x_mult"),
                      ("j_hologram", "x_mult"), ("j_throwback", "x_mult"), ("j_lucky_cat", "x_mult")]:
        parts = []
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            vals = []
            for s in ("s1", "s2", "s3"):
                for g in rd[s]["game_end"]:
                    if g["ante"] < 5:
                        continue
                    for j in json.loads(g["board"]):
                        if j["key"] == jk:
                            ab = j.get("ability", {})
                            v = ab.get(field)
                            if v is None and isinstance(ab.get("extra"), dict):
                                v = ab["extra"].get(field)
                            if v is not None:
                                vals.append(float(v))
            if vals:
                parts.append(f"{rname}: n={len(vals):4d} mean={statistics.fmean(vals):6.2f} med={statistics.median(vals):6.2f}")
            else:
                parts.append(f"{rname}: n=   0")
        print(f"    {jk:<16} ({field:<6}): " + " | ".join(parts))


def check_shop_and_economy_detail(r_v31: dict, r_a2: dict) -> None:
    print("\n" + "=" * 92)
    print("2. SHOP ECONOMY, REROLLS BY CASH, AND JOKER UPGRADE QUALITY")
    print("=" * 92)

    # Rerolls conditioned on dollars_in at Ante 4-6!
    print("  Rerolls per shop visit at Ante 4-6 conditioned on entry cash ($):")
    buckets = [("$0-14", 0, 14), ("$15-24", 15, 24), ("$25-39", 25, 39), ("$40-59", 40, 59), ("$60+", 60, 9999)]
    for label, lo, hi in buckets:
        parts = []
        for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
            vs = [v for s in ("s1", "s2", "s3") for row in rd[s]["rows"] for v in row["visits"]
                  if 4 <= v["ante"] <= 6 and lo <= v["dollars_in"] <= hi]
            if vs:
                rr = statistics.fmean(v["rerolls"] for v in vs)
                jb = statistics.fmean(v["joker_buys"] for v in vs)
                pk = statistics.fmean(v["packs_opened"] for v in vs)
                parts.append(f"{rname}: n={len(vs):5d} reroll={rr:.2f} jbuy={jb:.2f} pack={pk:.2f}")
            else:
                parts.append(f"{rname}: n=0")
        print(f"    {label:<7}: " + " | ".join(parts))

    # Per-seed breakdown of shop activity (Ante 4-6) and final xMult
    print("\n  Per-seed breakdown (Ante 4-6 shop visits, rerolls, sells, skips, wins):")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        for s in ("s1", "s2", "s3"):
            wins = sum(int(r["won"]) for r in rd[s]["rows"])
            vs = [v for r in rd[s]["rows"] for v in r["visits"] if 4 <= v["ante"] <= 6]
            nv = max(1, len(vs))
            rr = sum(v["rerolls"] for v in vs) / nv
            evs46 = [e for e in rd[s]["events"] if 4 <= e["ante"] <= 6]
            js = sum(e["action"] == "SellJoker" for e in evs46) / nv
            jb = sum(e["action"] == "BuyCard" and e["set"] == "Joker" for e in evs46) / nv
            sk = sum(m["actions"].get("SkipBlind", 0) for m in rd[s]["mech"]) / 1000
            a5 = sum(any(b["ante"] == 5 and b["slot"] == "Boss" and b["outcome"] == "beaten"
                         for b in []) for _ in [])  # unused
            b_a5 = len({b["seed"] for b in rd[s]["blinds"] if b["ante"] == 5 and b["slot"] == "Boss" and b["outcome"] == "beaten"})
            print(f"    {rname:<4} {s}: wins={wins:3d} A5boss={b_a5:3d} skips={sk:.2f} | A4-6(n={len(vs):4d}): reroll={rr:.2f} jbuy={jb:.2f} jsell={js:.2f}")

    # Check if v3.1 s2 (0 skips!) has DIFFERENT or SIMILAR shop weakness to s1/s3
    # Also check Planet concentration WITHIN each game (do agents stick to 1-2 hand types per game?)
    print("\n  Within-game Planet focus (games with >= 4 Planet uses: share of top-1 planet in that game):")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        by_game = defaultdict(Counter)
        for s in ("s1", "s2", "s3"):
            for e in rd[s]["events"]:
                if e["set"] == "Planet" and e["action"] in ("BuyAndUse", "PickPackCard", "UseConsumable"):
                    by_game[(s, e["seed"])][e["key"]] += 1
        shares = [c.most_common(1)[0][1] / sum(c.values()) for c in by_game.values() if sum(c.values()) >= 4]
        print(f"    {rname:<4}: n_games(>=4 planets)={len(shares)}, mean top-1 share={statistics.fmean(shares)*100:.1f}%, med={statistics.median(shares)*100:.1f}%")

    # Check shop offers vs buys (if offers stream is populated)
    print("\n  Non-empty stream sizes (s1):")
    for rname, rd in [("v3.1", r_v31), ("A2", r_a2)]:
        lens = {k: len(v) for k, v in rd["s1"].items() if isinstance(v, list) and len(v) > 0}
        print(f"    {rname:<4}: {lens}")


def check_pauses_and_skip_evolution() -> None:
    print("\n" + "=" * 92)
    print("3. TRAINING LOG CHECK AROUND PAUSES (5.7M, 7.4M), KL SPIKES, AND PER-SEED SKIPS")
    print("=" * 92)
    v31 = {s: parse_sb3_logs(ps) for s, ps in V31_LOGS.items()}
    a2 = {s: parse_sb3_logs(ps) for s, ps in A2_LOGS.items()}

    # Check around B10 pause (~5.70M) and B12 pause (~7.40M) on v3.1 s1
    print("  v3.1 s1 around pause 1 (5.70M) and pause 2 (7.40M):")
    for target in (5_701_632, 7_405_568):
        near = [r for r in v31["s1"] if abs(r["time/total_timesteps"] - target) <= 40_000]
        print(f"    Around {target:,}:")
        for r in near:
            print(f"      t={int(r['time/total_timesteps']):>9,} KL={r.get('train/approx_kl',0):.4f} clip={r.get('train/clip_fraction',0):.3f} "
                  f"EV={r.get('train/explained_variance',0):.3f} ent={r.get('train/entropy_loss',0):.3f} "
                  f"blinds={r.get('balatro/mean_rounds_beaten',0):.2f} lr={r.get('train/learning_rate',0):.6f}")

    # Check per-seed actions/SkipBlind and actions/Reroll and actions/SellJoker over time
    print("\n  Per-seed SkipBlind share & Reroll share & SellJoker share across training:")
    for lo, hi, label in [(0, 1_000_000, "0-1M"), (1_000_000, 3_000_000, "1-3M"),
                          (3_000_000, 6_000_000, "3-6M"), (6_000_000, 10_000_000, "6-10M"),
                          (10_000_000, 15_000_000, "10-15M"), (15_000_000, 20_000_000, "15-20M"),
                          (20_000_000, 25_000_000, "20-25M"), (25_000_000, 30_000_000, "25-30M")]:
        for rname, data in [("v3.1", v31), ("A2", a2)]:
            sk = []
            rr = []
            sj = []
            for s in ("s1", "s2", "s3"):
                sub = [r for r in data[s] if lo < r["time/total_timesteps"] <= hi]
                sk.append(statistics.fmean(r["actions/SkipBlind"] for r in sub if "actions/SkipBlind" in r))
                rr.append(statistics.fmean(r["actions/Reroll"] for r in sub if "actions/Reroll" in r))
                sj.append(statistics.fmean(r["actions/SellJoker"] for r in sub if "actions/SellJoker" in r))
            print(f"    {label:<6} {rname:<4}: SkipB={'/'.join(f'{x:.4f}' for x in sk)} | Reroll={'/'.join(f'{x:.4f}' for x in rr)} | SellJ={'/'.join(f'{x:.4f}' for x in sj)}")


def main() -> None:
    d_v31 = json.loads((JOBS / "v31/run/eval/v3_1_30M_dev/results.json").read_text())
    d_a2 = json.loads((JOBS / "v3a2/run/eval/v3_0_short_30M_dev/results.json").read_text())
    r_v31 = {r["agent"].split("_")[-1]: r for r in d_v31["results"]}
    r_a2 = {r["agent"].split("_")[-1]: r for r in d_a2["results"]}
    check_anti_discard_and_hand_discipline(r_v31, r_a2)
    check_shop_and_economy_detail(r_v31, r_a2)
    check_pauses_and_skip_evolution()


if __name__ == "__main__":
    main()
