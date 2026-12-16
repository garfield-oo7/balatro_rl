"""Independent recomputation of Gate Bar 2 and full 600-game behavioral comparison at 5M.

Compares v3_1L (5,005,312 steps), plain v3.1 (5,013,504 steps), and A2 (5,013,504 steps)
on the exact same 200 V3_DEV deals (1100000..1100199) x 3 copies = 600 games each.
Read-only on jobs/. Writes CSVs beside this script.
"""
from __future__ import annotations

import csv
import json
import math
import random
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

RESULTS_PATHS = {
    "v3_1L": JOBS / "v31t/run/eval/v3_1L_5M_dev200/results.json",
    "v3.1": JOBS / "v31/run/eval/curves/v3_1_5013504_dev200/results.json",
    "A2": JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200/results.json",
}

Z95 = 1.959963984540054
T_2DF = 4.302652729911275

# Standard xMult jokers from Balatro (matches deep_dive/neon definitions)
XMULT_KEYS = {
    "j_stencil", "j_loyalty_card", "j_steel_joker", "j_blackboard", "j_constellation",
    "j_cavendish", "j_card_sharp", "j_madness", "j_vampire", "j_hologram", "j_baron",
    "j_obelisk", "j_photograph", "j_lucky_cat", "j_baseball", "j_ancient", "j_ramen",
    "j_campfire", "j_acrobat", "j_throwback", "j_bloodstone", "j_glass", "j_flower_pot",
    "j_idol", "j_seeing_double", "j_hit_the_road", "j_duo", "j_trio", "j_family",
    "j_order", "j_tribe", "j_drivers_license", "j_caino", "j_triboulet", "j_yorick",
    "j_blueprint", "j_brainstorm",
}


def wilson(w: int, n: int) -> tuple[float, float]:
    p = w / n
    den = 1 + Z95 ** 2 / n
    mid = (p + Z95 ** 2 / (2 * n)) / den
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95 ** 2 / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def sign_test_p(b: int, c: int) -> float:
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def load_recipe(path: Path) -> dict[str, dict]:
    raw = json.loads(path.read_text())
    by_seed_name = {}
    for job in raw["results"]:
        agent = job["agent"]
        k = agent.split("_")[-1]  # s1, s2, s3
        assert k in ("s1", "s2", "s3"), f"unexpected copy name {agent}"
        by_seed_name[k] = job
    return by_seed_name


def extract_game_boss_clears(job: dict) -> dict[int, set[int]]:
    """Return {deal_seed: set of antes (1..8) whose Boss Blind was beaten}."""
    beaten = {r["seed"]: set() for r in job["rows"]}
    for b in job["blinds"]:
        if b["boss"] and b["outcome"] == "beaten" and 1 <= b["ante"] <= 8:
            beaten[b["seed"]].add(int(b["ante"]))
    return beaten


def shannon_entropy(counter: Counter) -> float:
    total = sum(counter.values())
    if total == 0:
        return 0.0
    return -sum((c / total) * math.log(c / total) for c in counter.values() if c > 0)


def main() -> None:
    data = {r: load_recipe(p) for r, p in RESULTS_PATHS.items()}

    # ------------------------------------------------------------------ 1. Gate Bar 2 & Health
    print("=" * 96)
    print("1. GATE BAR 2 RECOMPUTATION (DIRECT FROM results.json) & EVALUATION HEALTH")
    print("   Bar: >= 30.0% of 600 curve games beating Ante 5 Boss (pooled)")
    print("=" * 96)

    # Verify exact deal set match across all 9 copy runs
    expected_deals = set(range(1_100_000, 1_100_200))
    for r in ("v3_1L", "v3.1", "A2"):
        for k in ("s1", "s2", "s3"):
            deals = {row["seed"] for row in data[r][k]["rows"]}
            assert deals == expected_deals, f"deal mismatch in {r} {k}"
    print("  Verified: all 9 copy evaluations played exact same 200 deals (1100000..1100199).")

    boss_clears = {r: {k: extract_game_boss_clears(data[r][k]) for k in ("s1", "s2", "s3")} for r in data}
    deals = sorted(expected_deals)

    # Check health fields
    for r in ("v3_1L", "v3.1", "A2"):
        fe = tr = de = mt = ho8 = ho32 = hro = ao_f = ao_c = 0
        for k in ("s1", "s2", "s3"):
            j = data[r][k]
            de += sum(row["dead_end"] for row in j["rows"])
            mt += sum(row["masked_taken"] for row in j["rows"])
            ao_f += len(j["ao_log"])
            ao_c += sum(1 for x in j["ao_log"] if x["changed"])
            for m in j["mech"]:
                fe += m.get("forced_exits", 0)
                tr += m.get("truncated", 0)
                ho8 += m.get("hand_over_8", 0)
                ho32 += m.get("hand_over_32", 0)
                hro += m.get("hand_ref_overflow", 0)
        print(
            f"  Health {r:5s}: dead_ends={de} masked={mt} forced_exits={fe} trunc={tr} "
            f"hand_over_8={ho8} hand_over_32={ho32} hand_ref_ovf={hro} "
            f"ao_firings={ao_f} ao_changed={ao_c}"
        )

    # Recompute Ante 5 Boss share, CIs, and paired tests
    gate2_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        per_k = []
        for k in ("s1", "s2", "s3"):
            c5 = sum(5 in boss_clears[r][k][s] for s in deals)
            w = sum(int(row["won"]) for row in data[r][k]["rows"])
            top_b = st.fmean(max(boss_clears[r][k][s], default=0) for s in deals)
            bl = st.fmean(len({(b["ante"], b["slot"]) for b in data[r][k]["blinds"] if b["outcome"] == "beaten" and 1 <= b["ante"] <= 8}) for _ in [0])
            # per-game distinct blinds
            bl_by_s = defaultdict(set)
            for b in data[r][k]["blinds"]:
                if b["outcome"] == "beaten" and 1 <= b["ante"] <= 8:
                    bl_by_s[b["seed"]].add((b["ante"], b["slot"]))
            mean_bl = st.fmean(len(bl_by_s[s]) for s in deals)
            lo_w, hi_w = wilson(c5, 200)
            per_k.append(c5 / 200)
            gate2_rows.append({
                "recipe": r, "copy": k, "games": 200, "a5_boss_beaten": c5,
                "a5_boss_rate": round(c5 / 200, 4), "wilson95_lo": round(lo_w, 4), "wilson95_hi": round(hi_w, 4),
                "wins": w, "mean_top_boss_ante": round(top_b, 4), "mean_blinds_distinct": round(mean_bl, 4),
            })
        tot5 = sum(sum(5 in boss_clears[r][k][s] for s in deals) for k in ("s1", "s2", "s3"))
        totw = sum(sum(int(row["won"]) for row in data[r][k]["rows"]) for k in ("s1", "s2", "s3"))
        lo_w, hi_w = wilson(tot5, 600)
        # Deal-clustered bootstrap 95% CI (4000 resamples of the 200 deals)
        by_deal = {s: sum(5 in boss_clears[r][k][s] for k in ("s1", "s2", "s3")) for s in deals}
        rng = random.Random(20261217)
        boot = sorted(sum(by_deal[rng.choice(deals)] for _ in deals) / 600.0 for _ in range(4000))
        ci_b = (boot[100], boot[3899])
        sd_k = st.stdev(per_k)
        top_all = st.fmean(max(boss_clears[r][k][s], default=0) for k in ("s1", "s2", "s3") for s in deals)
        gate2_rows.append({
            "recipe": r, "copy": "pooled", "games": 600, "a5_boss_beaten": tot5,
            "a5_boss_rate": round(tot5 / 600, 4), "wilson95_lo": round(lo_w, 4), "wilson95_hi": round(hi_w, 4),
            "wins": totw, "mean_top_boss_ante": round(top_all, 4), "mean_blinds_distinct": "",
        })
        print(
            f"\n  {r:5s} Ante 5 Boss beaten: {tot5}/600 = {tot5/600:.2%} "
            f"(Wilson95 [{lo_w:.1%}, {hi_w:.1%}], deal-clustered boot95 [{ci_b[0]:.1%}, {ci_b[1]:.1%}])"
        )
        print(
            f"        copies: s1={per_k[0]:.1%} ({int(per_k[0]*200)}/200) / "
            f"s2={per_k[1]:.1%} ({int(per_k[1]*200)}/200) / "
            f"s3={per_k[2]:.1%} ({int(per_k[2]*200)}/200) | copy SD={sd_k:.3f} | "
            f"topBoss={top_all:.3f} | wins={totw}/600"
        )

    # Paired Ante 5 Boss comparisons: v3_1L vs v3.1 and vs A2
    print("\n  Paired Ante 5 Boss comparisons (exact same 200 deals x 3 twins):")
    for ref in ("v3.1", "A2"):
        diffs = []
        b_tot = c_tot = 0
        for k in ("s1", "s2", "s3"):
            b = sum((5 in boss_clears["v3_1L"][k][s]) and (5 not in boss_clears[ref][k][s]) for s in deals)
            c = sum((5 not in boss_clears["v3_1L"][k][s]) and (5 in boss_clears[ref][k][s]) for s in deals)
            b_tot += b
            c_tot += c
            d = (b - c) / 200.0
            diffs.append(d)
            print(f"    v3_1L vs {ref:4s} {k}: diff={d:+.1%} (L_only={b}, {ref}_only={c}, sign_p={sign_test_p(b,c):.3g})")
        diff_deal = {
            s: sum((5 in boss_clears["v3_1L"][k][s]) - (5 in boss_clears[ref][k][s]) for k in ("s1", "s2", "s3"))
            for s in deals
        }
        rng = random.Random(20261217)
        boot = sorted(sum(diff_deal[rng.choice(deals)] for _ in deals) / 600.0 for _ in range(4000))
        pooled_d = sum(diff_deal.values()) / 600.0
        m, sd = st.fmean(diffs), st.stdev(diffs)
        se = sd / math.sqrt(3)
        print(
            f"    v3_1L vs {ref:4s} POOLED: diff={pooled_d:+.2%} "
            f"(L_only={b_tot}, {ref}_only={c_tot}, sign_p={sign_test_p(b_tot, c_tot):.3g}, "
            f"deal-boot95=[{boot[100]:+.1%}, {boot[3899]:+.1%}], "
            f"twin paired-t={m/se:+.2f} CI=[{m-T_2DF*se:+.1%}, {m+T_2DF*se:+.1%}])"
        )

    with open(OUT / "gate_bar2_recomputed.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(gate2_rows[0].keys()))
        w.writeheader()
        w.writerows(gate2_rows)

    # ------------------------------------------------------------------ 2. Ante 1-8 Boss Curve
    print("\n" + "=" * 96)
    print("2. ANTE 1-8 BOSS CLEAR RATES & LOSS RATE PER BOSS PLAYED (600 GAMES POOLED)")
    print("=" * 96)
    ante_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        clears = []
        loss_rates = []
        for a in range(1, 9):
            c = sum(a in boss_clears[r][k][s] for k in ("s1", "s2", "s3") for s in deals)
            played = sum(1 for k in ("s1", "s2", "s3") for b in data[r][k]["blinds"] if b["boss"] and b["ante"] == a)
            lost = sum(1 for k in ("s1", "s2", "s3") for b in data[r][k]["blinds"] if b["boss"] and b["ante"] == a and b["outcome"] != "beaten")
            clears.append(c / 600.0)
            loss_rates.append(lost / played if played else float("nan"))
            ante_rows.append({
                "recipe": r, "ante": a, "boss_beaten_count": c, "boss_beaten_rate": round(c / 600.0, 4),
                "boss_played": played, "boss_lost": lost, "loss_rate_per_played": round(lost / played, 4) if played else "",
            })
        print(f"  {r:5s} Boss beaten%: " + "  ".join(f"A{a}:{clears[a-1]*100:5.1f}%" for a in range(1, 9)))
        print(f"  {r:5s} Loss/played%: " + "  ".join(f"A{a}:{loss_rates[a-1]*100:5.1f}%" for a in range(1, 9)))
    with open(OUT / "eval_boss_by_ante.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ante_rows[0].keys()))
        w.writeheader()
        w.writerows(ante_rows)

    # ------------------------------------------------------------------ 3. Per-Copy Habits (Shop, Sells, Skips, Board)
    print("\n" + "=" * 96)
    print("3. PER-COPY HABITS: SHOP SELLS VS MID-BLIND SELLS, SKIPS & TAG ENTROPY, REROLLS, BOARDS")
    print("=" * 96)
    habit_rows = []
    for r in ("v3_1L", "v3.1", "A2"):
        for k in ("s1", "s2", "s3"):
            j = data[r][k]
            n_games = len(j["rows"])
            all_visits = [v for row in j["rows"] for v in row["visits"]]
            v46 = [v for v in all_visits if 4 <= v["ante"] <= 6]

            # Shop events vs hand_events (strictly separated!)
            shop_sells_all = sum(1 for e in j["events"] if e["action"] == "SellJoker")
            shop_sells_46 = sum(1 for e in j["events"] if e["action"] == "SellJoker" and 4 <= e["ante"] <= 6)
            midblind_sells_all = sum(1 for e in j["hand_events"] if e["action"] == "SellJoker")
            midblind_sells_46 = sum(1 for e in j["hand_events"] if e["action"] == "SellJoker" and 4 <= e["ante"] <= 6)

            shop_buys_46 = sum(v["joker_buys"] for v in v46)
            rerolls_all = sum(v["rerolls"] for v in all_visits)
            rerolls_46 = sum(v["rerolls"] for v in v46)
            v60 = [v for v in v46 if v["dollars_in"] >= 60]
            rr_60 = st.fmean(v["rerolls"] for v in v60) if v60 else float("nan")

            # Skips & tag entropy
            skips_all = [sk for m in j["mech"] for sk in m["skips"]]
            skip_per_game = len(skips_all) / n_games
            tag_cnt = Counter(sk["tag"] for sk in skips_all)
            tag_ent = shannon_entropy(tag_cnt)
            late_skips_58 = sum(1 for sk in skips_all if sk["ante"] >= 5)
            ed_tags = {"tag_polychrome", "tag_holo", "tag_foil", "tag_negative"}
            ed_share = sum(tag_cnt[t] for t in ed_tags) / max(1, len(skips_all))

            # Final board at Ante 5+
            ge5 = [g for g in j["game_end"] if g["ante"] >= 5]
            xmult_poly = []
            editions_cnt = []
            n_jk_end = []
            for g in ge5:
                bd = json.loads(g["board"])
                n_jk_end.append(len(bd))
                xp = sum(1 for jk in bd if jk["key"] in XMULT_KEYS or jk.get("edition") == "polychrome")
                ed = sum(1 for jk in bd if jk.get("edition") not in (None, "", "base"))
                xmult_poly.append(xp)
                editions_cnt.append(ed)

            # Dollars median at Ante 5 shops
            d5 = [v["dollars_in"] for v in all_visits if v["ante"] == 5]
            med_d5 = st.median(d5) if d5 else float("nan")
            ao_chg = sum(1 for x in j["ao_log"] if x["changed"])

            a5_rate = sum(5 in boss_clears[r][k][s] for s in deals) / 200.0
            row = {
                "recipe": r, "copy": k, "a5_boss_rate": round(a5_rate, 3),
                "wins": sum(int(x["won"]) for x in j["rows"]),
                "visits_all": len(all_visits), "visits_a46": len(v46),
                "shop_sells_all": shop_sells_all, "shop_sells_a46": shop_sells_46,
                "shop_sells_per_v46": round(shop_sells_46 / max(1, len(v46)), 4),
                "midblind_sells_all": midblind_sells_all, "midblind_sells_a46": midblind_sells_46,
                "jbuys_per_v46": round(shop_buys_46 / max(1, len(v46)), 3),
                "rerolls_per_v46": round(rerolls_46 / max(1, len(v46)), 3),
                "rerolls_v46_cash60": round(rr_60, 3) if not math.isnan(rr_60) else "",
                "n_v46_cash60": len(v60),
                "skips_per_game": round(skip_per_game, 3),
                "late_skips_a58": late_skips_58,
                "tag_entropy": round(tag_ent, 3),
                "ed_tag_share": round(ed_share, 3),
                "n_games_a5plus": len(ge5),
                "xmult_poly_a5plus": round(st.fmean(xmult_poly), 3) if xmult_poly else "",
                "editions_a5plus": round(st.fmean(editions_cnt), 3) if editions_cnt else "",
                "med_cash_a5": med_d5,
                "ao_changed": ao_chg,
            }
            habit_rows.append(row)
            print(
                f"  {r:5s} {k}: A5={a5_rate:5.1%} | shopSells(A4-6)={shop_sells_46:3d}/{len(v46):3d} ({row['shop_sells_per_v46']:.3f}/v) "
                f"midBlindSells={midblind_sells_all:3d} | jBuy46={row['jbuys_per_v46']:.2f} rr46={row['rerolls_per_v46']:.2f} "
                f"rr$60+={rr_60:.2f}(n={len(v60):2d}) | skips={skip_per_game:.2f}/g (H={tag_ent:.2f}/3.18, edTag={ed_share:.0%}) | "
                f"xM+Poly={row['xmult_poly_a5plus']} ed={row['editions_a5plus']} AOchg={ao_chg}"
            )
        print("-" * 96)

    with open(OUT / "eval_copy_habits.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(habit_rows[0].keys()))
        w.writeheader()
        w.writerows(habit_rows)

    # Rerolls by cash bracket (pooled, Ante 4-6)
    print("\n  Rerolls & Joker buys per Ante 4-6 shop visit by entry cash (pooled):")
    buckets = [("$0-14", 0, 14), ("$15-24", 15, 24), ("$25-39", 25, 39), ("$40-59", 40, 59), ("$60+", 60, 9999)]
    for label, lo, hi in buckets:
        parts = []
        for r in ("v3_1L", "v3.1", "A2"):
            vs = [v for k in ("s1", "s2", "s3") for row in data[r][k]["rows"] for v in row["visits"]
                  if 4 <= v["ante"] <= 6 and lo <= v["dollars_in"] <= hi]
            rr = st.fmean(v["rerolls"] for v in vs) if vs else float("nan")
            jb = st.fmean(v["joker_buys"] for v in vs) if vs else float("nan")
            parts.append(f"{r:5s}: n={len(vs):4d} rr={rr:.2f} jb={jb:.2f}")
        print(f"    {label:<7}: " + " | ".join(parts))

    # Top skip tags (pooled)
    print("\n  Top 6 skip tags taken (pooled across 600 games):")
    for r in ("v3_1L", "v3.1", "A2"):
        cnt = Counter(sk["tag"] for k in ("s1", "s2", "s3") for m in data[r][k]["mech"] for sk in m["skips"])
        tot = sum(cnt.values())
        top6 = ", ".join(f"{t.replace('tag_','')}:{c}({c/max(1,tot):.0%})" for t, c in cnt.most_common(6))
        print(f"    {r:5s} (tot={tot:4d}, H={shannon_entropy(cnt):.2f}/3.18): {top6}")

    # ------------------------------------------------------------------ 4. Boss-Specific Hand Play
    print("\n" + "=" * 96)
    print("4. BOSS-SPECIFIC HAND PLAY (THE NEEDLE, THE SERPENT, TOP KILLERS) & ANTE 1 HAND PLAY")
    print("=" * 96)

    boss_rows = []
    for boss_key, label in [("bl_needle", "The Needle"), ("bl_serpent", "The Serpent"),
                            ("bl_wall", "The Wall"), ("bl_water", "The Water"),
                            ("bl_mouth", "The Mouth"), ("bl_eye", "The Eye"), ("bl_flint", "The Flint")]:
        parts = []
        for r in ("v3_1L", "v3.1", "A2"):
            bs = [b for k in ("s1", "s2", "s3") for b in data[r][k]["blinds"] if b["blind_key"] == boss_key]
            bs48 = [b for b in bs if b["ante"] >= 4]
            clr = sum(b["outcome"] == "beaten" for b in bs) / max(1, len(bs))
            clr48 = sum(b["outcome"] == "beaten" for b in bs48) / max(1, len(bs48))
            disc = st.fmean(b["discards_used"] for b in bs) if bs else float("nan")
            disc48 = st.fmean(b["discards_used"] for b in bs48) if bs48 else float("nan")
            deaths = [b for b in bs if b["outcome"] != "beaten"]
            unused_pct = sum(b["discards_left"] > 0 for b in deaths) / max(1, len(deaths))
            unused_mean = st.fmean(b["discards_left"] for b in deaths) if deaths else float("nan")
            parts.append(f"{r:5s}: n={len(bs):3d} clr={clr:5.1%} disc={disc:.2f} (A4+: n={len(bs48):2d} clr={clr48:5.1%} disc={disc48:.2f})")
            boss_rows.append({
                "boss": label, "boss_key": boss_key, "recipe": r,
                "n_all": len(bs), "clear_all": round(clr, 4), "disc_all": round(disc, 3),
                "n_a4plus": len(bs48), "clear_a4plus": round(clr48, 4), "disc_a4plus": round(disc48, 3),
                "deaths": len(deaths), "death_with_unused_disc_pct": round(unused_pct, 4),
                "death_mean_unused_disc": round(unused_mean, 3) if not math.isnan(unused_mean) else "",
            })
        print(f"  {label:<12}: " + " | ".join(parts))

    # Needle per-copy breakdown
    print("\n  The Needle per-copy breakdown (all antes / A4+):")
    for r in ("v3_1L", "v3.1", "A2"):
        parts = []
        for k in ("s1", "s2", "s3"):
            bs = [b for b in data[r][k]["blinds"] if b["blind_key"] == "bl_needle"]
            bs4 = [b for b in bs if b["ante"] >= 4]
            d_all = st.fmean(b["discards_used"] for b in bs) if bs else float("nan")
            d4 = st.fmean(b["discards_used"] for b in bs4) if bs4 else float("nan")
            deaths = [b for b in bs if b["outcome"] != "beaten"]
            un = sum(b["discards_left"] > 0 for b in deaths)
            parts.append(f"{k}: n={len(bs):2d} disc={d_all:.2f} (A4+ n={len(bs4):2d} disc={d4:.2f}, dieUnused={un}/{len(deaths)})")
        print(f"    {r:5s}: " + " | ".join(parts))

    # Ante 1 0-joker Small & Big clear rate + Ante 1 Small opening hand type
    print("\n  Ante 1 0-joker play & opening hand types (Ante 1 Small, hand_no==1):")
    for r in ("v3_1L", "v3.1", "A2"):
        s1_0 = [b for k in ("s1", "s2", "s3") for b in data[r][k]["blinds"] if b["ante"] == 1 and b["slot"] == "Small" and b["n_jokers_entry"] == 0]
        b1_0 = [b for k in ("s1", "s2", "s3") for b in data[r][k]["blinds"] if b["ante"] == 1 and b["slot"] == "Big" and b["n_jokers_entry"] == 0]
        h1 = [h["hand_type"] for k in ("s1", "s2", "s3") for h in data[r][k]["hands"] if h["ante"] == 1 and h["slot"] == "Small" and h["hand_no"] == 1]
        hc = Counter(h1)
        tot = max(1, len(h1))
        top_ht = ", ".join(f"{t}:{c/tot:.1%}" for t, c in hc.most_common(5))
        print(
            f"    {r:5s}: A1 Small 0-jk={sum(b['outcome']=='beaten' for b in s1_0)/max(1,len(s1_0)):.1%} (n={len(s1_0)}), "
            f"A1 Big 0-jk={sum(b['outcome']=='beaten' for b in b1_0)/max(1,len(b1_0)):.1%} (n={len(b1_0)}) | "
            f"Openers: {top_ht}"
        )

    # Anti-discard joker discipline (Banner, Green Joker, Mystic Summit)
    print("\n  Synergy joker discard discipline (Antes 2-8):")
    for jk in ("j_banner", "j_green_joker", "j_mystic_summit"):
        parts = []
        for r in ("v3_1L", "v3.1", "A2"):
            with_j, without_j = [], []
            for k in ("s1", "s2", "s3"):
                for b in data[r][k]["blinds"]:
                    if b["ante"] < 2:
                        continue
                    keys = {x["key"] for x in json.loads(b["entry_board"])}
                    (with_j if jk in keys else without_j).append(b["discards_used"])
            m_in = st.fmean(with_j) if with_j else float("nan")
            m_out = st.fmean(without_j) if without_j else float("nan")
            parts.append(f"{r:5s}: n={len(with_j):3d} disc={m_in:.2f} (base {m_out:.2f})")
        print(f"    {jk:<16}: " + " | ".join(parts))

    # Mechanics summary (pooled per game)
    print("\n  Mechanics per game (pooled across 600 games):")
    for r in ("v3_1L", "v3.1", "A2"):
        acts = Counter()
        packs = Counter()
        bu = Counter()
        for k in ("s1", "s2", "s3"):
            for m in data[r][k]["mech"]:
                acts.update(m["actions"])
                packs.update(m["packs"])
                bu.update(m["buy_use"])
        print(
            f"    {r:5s}: Boosters={acts['OpenBooster']/600:.2f} (Arc={packs['arcana']/600:.2f}, Buf={packs['buffoon']/600:.2f}, Cel={packs['celestial']/600:.2f}) | "
            f"PickPack={acts['PickPackCard']/600:.2f} | BuyUse(Pl={bu['Planet']/600:.2f}, Ta={bu['Tarot']/600:.2f}) | "
            f"Vouchers={acts['RedeemVoucher']/600:.2f} | Skip={acts['SkipBlind']/600:.2f}"
        )

    with open(OUT / "eval_boss_play.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(boss_rows[0].keys()))
        w.writeheader()
        w.writerows(boss_rows)


if __name__ == "__main__":
    main()
