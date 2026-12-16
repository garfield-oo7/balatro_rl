"""Comprehensive per-copy and pooled behavioural comparison at 5M for Arm S (v3_1S)
against A2 (v3_0_short), plain v3.1 (v3_1), and Arm L (v3_1L).

Measures per copy and pooled:
  1. Shop sells per shop visit (STRICTLY shop phase only, not pack_opening or selecting_hand),
     plus pack_opening sells and mid-blind (selecting_hand) sells separately.
  2. Entry cash at Ante 4-6 shops (median, mean, IQR, and share >= $60).
  3. Rerolls per shop visit (all antes, Antes 4-6, and stratified by entry cash bracket).
  4. Joker buys per shop visit (BuyCard Joker, PickPackCard Joker, what jokers/editions/xMult).
  5. Other shop mechanics (boosters by type, BuyAndUse Planet/Tarot, UseConsumable, vouchers).
  6. Skip behaviour (skips/game, 0-skip share, late skips Antes 5-8, tag Shannon entropy, edition tag share).
  7. Hand play & Boss-specific behaviour (The Needle discards & deaths, The Serpent, top killer Bosses,
     Ante 1 Small/Big 0-joker clear & opening hand type, hand-play joker synergies).

Read-only on jobs/. Writes CSVs into the script's directory.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT_DIR = Path(__file__).resolve().parent
REPO = Path("/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0")
JOBS = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")

sys.path.insert(0, str(REPO / "scripts"))
import joker_order_rule as jor  # noqa: E402

ARMS = {
    "A2": (JOBS / "v3a2/run/eval/curves/v3_0_short_5013504_dev200/results.json", "v3_0_short_s"),
    "v3.1": (JOBS / "v31/run/eval/curves/v3_1_5013504_dev200/results.json", "v3_1_s"),
    "L": (JOBS / "v31t/run/eval/v3_1L_5M_dev200/results.json", "v3_1L_s"),
    "S": (JOBS / "v31t/run/eval/v3_1S_5M_dev200/results.json", "v3_1S_s"),
}

# Build xMult joker key set from joker_order_rule.VALUES + conditional xMult jokers
XMULT_KEYS = {k for k, (kind, _) in jor.VALUES.items() if kind in ("x", "both")} | {
    "j_blueprint", "j_brainstorm", "j_baseball", "j_photograph", "j_baron",
    "j_idol", "j_bloodstone", "j_ancient", "j_triboulet", "j_glass", "j_steel_joker",
}

EDITION_TAGS = {"tag_polychrome", "tag_holo", "tag_foil"}
WEAK_TAGS = {"tag_juggle", "tag_garbage", "tag_handy", "tag_standard", "tag_uncommon"}

CASH_BINS = [
    ("<$15", 0, 14),
    ("$15-29", 15, 29),
    ("$30-44", 30, 44),
    ("$45-59", 45, 59),
    ("$60+", 60, 10**9),
]

KILLER_BOSSES = ["bl_wall", "bl_needle", "bl_water", "bl_mouth", "bl_eye", "bl_flint", "bl_serpent"]


def is_xmult_joker(j: dict) -> bool:
    if j.get("edition") == "polychrome":
        return True
    if j.get("key") in XMULT_KEYS:
        return True
    ab = j.get("ability") or {}
    xm = ab.get("x_mult", 1)
    hxm = ab.get("h_x_mult", 0)
    try:
        if float(xm) > 1.0 or float(hxm) > 1.0:
            return True
    except (TypeError, ValueError):
        pass
    return False


def shannon_entropy_nats(counts: Counter) -> float:
    total = sum(counts.values())
    if total == 0:
        return 0.0
    ent = 0.0
    for c in counts.values():
        if c > 0:
            p = c / total
            ent -= p * math.log(p)
    return ent


def analyze_copy(entry: dict) -> dict:
    rows = entry["rows"]
    events = entry["events"]
    hand_events = entry["hand_events"]
    blinds = entry["blinds"]
    hands = entry["hands"]
    mech = entry["mech"]
    game_end = entry["game_end"]
    ao_log = entry["ao_log"]

    n_games = len(rows)

    # 1. Shop visits from rows[i]["visits"]
    visits_all = []
    visits_a46 = []
    visits_a5 = []
    visits_a68 = []
    for r in rows:
        for v in r["visits"]:
            visits_all.append(v)
            a = int(v["ante"])
            if 4 <= a <= 6:
                visits_a46.append(v)
            if a == 5:
                visits_a5.append(v)
            if 6 <= a <= 8:
                visits_a68.append(v)

    n_visits_all = len(visits_all)
    n_visits_a46 = len(visits_a46)
    n_visits_a5 = len(visits_a5)

    # Cross-check shop NextRound count
    n_next_round = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "NextRound")

    # 2. Shop sells (STRICTLY shop phase only), pack_opening sells, mid-blind sells
    shop_sells_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "SellJoker")
    shop_sells_a46 = sum(
        1 for e in events
        if e.get("phase") == "shop" and e.get("action") == "SellJoker" and 4 <= int(e.get("ante", 0)) <= 6
    )
    pack_sells_all = sum(1 for e in events if e.get("phase") == "pack_opening" and e.get("action") == "SellJoker")
    pack_sells_a46 = sum(
        1 for e in events
        if e.get("phase") == "pack_opening" and e.get("action") == "SellJoker" and 4 <= int(e.get("ante", 0)) <= 6
    )
    midblind_sells_all = sum(1 for e in hand_events if e.get("phase") == "selecting_hand" and e.get("action") == "SellJoker")
    midblind_sells_a46 = sum(
        1 for e in hand_events
        if e.get("phase") == "selecting_hand" and e.get("action") == "SellJoker" and 4 <= int(e.get("ante", 0)) <= 6
    )
    shop_sell_cons_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "SellConsumable")

    # 3. Entry cash at Ante 4-6 shops (and Ante 5, Ante 6-8)
    cash_a46 = [float(v["dollars_in"]) for v in visits_a46]
    cash_a5 = [float(v["dollars_in"]) for v in visits_a5]
    cash_a68 = [float(v["dollars_in"]) for v in visits_a68]
    cash_a46_med = float(np.median(cash_a46)) if cash_a46 else float("nan")
    cash_a46_mean = float(np.mean(cash_a46)) if cash_a46 else float("nan")
    cash_a46_q25 = float(np.quantile(cash_a46, 0.25)) if cash_a46 else float("nan")
    cash_a46_q75 = float(np.quantile(cash_a46, 0.75)) if cash_a46 else float("nan")
    cash_a46_ge60 = float(np.mean([c >= 60.0 for c in cash_a46])) if cash_a46 else float("nan")
    cash_a5_med = float(np.median(cash_a5)) if cash_a5 else float("nan")
    cash_a68_med = float(np.median(cash_a68)) if cash_a68 else float("nan")

    # 4. Rerolls (all, A4-6, and stratified by cash in A4-6 and all)
    rerolls_all = sum(int(v["rerolls"]) for v in visits_all)
    rerolls_a46 = sum(int(v["rerolls"]) for v in visits_a46)
    reroll_spend_a46 = sum(float(v["reroll_spend"]) for v in visits_a46)
    rerolls_by_cash_a46 = {}
    for label, lo, hi in CASH_BINS:
        sub = [v for v in visits_a46 if lo <= float(v["dollars_in"]) <= hi]
        rerolls_by_cash_a46[label] = (len(sub), sum(int(v["rerolls"]) for v in sub))

    # 5. Joker buys & picks (all and A4-6)
    jbuys_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "BuyCard" and e.get("set") == "Joker")
    jbuys_a46 = sum(
        1 for e in events
        if e.get("phase") == "shop" and e.get("action") == "BuyCard" and e.get("set") == "Joker" and 4 <= int(e.get("ante", 0)) <= 6
    )
    # Cross-check against visits[joker_buys]
    jbuys_visits_all = sum(int(v["joker_buys"]) for v in visits_all)
    jpicks_all = sum(1 for e in events if e.get("phase") == "pack_opening" and e.get("action") == "PickPackCard" and e.get("set") == "Joker")
    jpicks_a46 = sum(
        1 for e in events
        if e.get("phase") == "pack_opening" and e.get("action") == "PickPackCard" and e.get("set") == "Joker" and 4 <= int(e.get("ante", 0)) <= 6
    )
    joker_buy_keys = Counter(
        e["key"] for e in events if e.get("phase") == "shop" and e.get("action") == "BuyCard" and e.get("set") == "Joker"
    )
    xmult_bought = sum(c for k, c in joker_buy_keys.items() if k in XMULT_KEYS)

    # Other shop mechanics per game
    open_booster_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "OpenBooster")
    buy_use_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "BuyAndUse")
    vouchers_all = sum(1 for e in events if e.get("phase") == "shop" and e.get("action") == "RedeemVoucher")
    skip_pack_all = sum(1 for e in events if e.get("phase") == "pack_opening" and e.get("action") == "SkipPack")
    pick_pack_all = sum(1 for e in events if e.get("phase") == "pack_opening" and e.get("action") == "PickPackCard")
    buy_use_planet = sum(m.get("buy_use", {}).get("Planet", 0) for m in mech)
    buy_use_tarot = sum(m.get("buy_use", {}).get("Tarot", 0) for m in mech)
    packs_buffoon = sum(m.get("packs", {}).get("buffoon", 0) for m in mech)
    packs_celestial = sum(m.get("packs", {}).get("celestial", 0) for m in mech)
    packs_arcana = sum(m.get("packs", {}).get("arcana", 0) for m in mech)
    packs_standard = sum(m.get("packs", {}).get("standard", 0) for m in mech)
    packs_spectral = sum(m.get("packs", {}).get("spectral", 0) for m in mech)

    # 6. Final board quality (all games & Ante 5+ games)
    a5_boards = []
    all_editions = Counter()
    a5_xmult_counts = []
    a5_njokers = []
    a5_editions = Counter()
    for g in game_end:
        board = json.loads(g["board"])
        for j in board:
            ed = j.get("edition") or ""
            if ed:
                all_editions[ed] += 1
        if int(g["ante"]) >= 5:
            a5_boards.append(board)
            a5_njokers.append(len(board))
            a5_xmult_counts.append(sum(1 for j in board if is_xmult_joker(j)))
            for j in board:
                ed = j.get("edition") or ""
                if ed:
                    a5_editions[ed] += 1

    # 7. Skip behaviour
    skips_per_game_list = [len(m.get("skips", [])) for m in mech]
    total_skips = sum(skips_per_game_list)
    zero_skip_games = sum(1 for s in skips_per_game_list if s == 0)
    tag_counts = Counter()
    skips_by_ante_slot = Counter()
    late_skips = 0
    late_ed_skips = 0
    for m in mech:
        for sk in m.get("skips", []):
            tag_counts[sk["tag"]] += 1
            a = int(sk["ante"])
            skips_by_ante_slot[(a, sk["slot"])] += 1
            if a >= 5:
                late_skips += 1
                if sk["tag"] in EDITION_TAGS:
                    late_ed_skips += 1

    # Played non-boss blinds by ante/slot to get skip rates by ante
    played_by_ante_slot = Counter()
    for b in blinds:
        if not b.get("boss"):
            played_by_ante_slot[(int(b["ante"]), b["slot"])] += 1

    late_nonboss_played = sum(v for (a, _), v in played_by_ante_slot.items() if a >= 5)
    late_skip_rate = late_skips / (late_skips + late_nonboss_played) if (late_skips + late_nonboss_played) > 0 else 0.0
    a13_skips = sum(v for (a, _), v in skips_by_ante_slot.items() if 1 <= a <= 3)
    a13_played = sum(v for (a, _), v in played_by_ante_slot.items() if 1 <= a <= 3)
    a13_skip_rate = a13_skips / (a13_skips + a13_played) if (a13_skips + a13_played) > 0 else 0.0
    a4_skips = sum(v for (a, _), v in skips_by_ante_slot.items() if a == 4)
    a4_played = sum(v for (a, _), v in played_by_ante_slot.items() if a == 4)
    a4_skip_rate = a4_skips / (a4_skips + a4_played) if (a4_skips + a4_played) > 0 else 0.0

    tag_entropy = shannon_entropy_nats(tag_counts)
    ed_tag_share = sum(tag_counts[t] for t in EDITION_TAGS) / total_skips if total_skips > 0 else float("nan")
    weak_tag_share = sum(tag_counts[t] for t in WEAK_TAGS) / total_skips if total_skips > 0 else float("nan")

    # 8. Boss & Hand play diagnostics
    needle_all = [b for b in blinds if b.get("blind_key") == "bl_needle"]
    needle_a46 = [b for b in needle_all if 4 <= int(b["ante"]) <= 6]
    needle_deaths = [b for b in needle_all if b.get("outcome") != "beaten"]
    needle_deaths_unused = [b for b in needle_deaths if int(b.get("discards_left", 0)) > 0]

    serpent_all = [b for b in blinds if b.get("blind_key") == "bl_serpent"]
    serpent_a46 = [b for b in serpent_all if 4 <= int(b["ante"]) <= 6]

    boss_stats = {}
    for bk in KILLER_BOSSES:
        enc = [b for b in blinds if b.get("blind_key") == bk]
        enc_a47 = [b for b in enc if 4 <= int(b["ante"]) <= 7]
        deaths = [b for b in enc if b.get("outcome") != "beaten"]
        deaths_a47 = [b for b in enc_a47 if b.get("outcome") != "beaten"]
        boss_stats[bk] = {
            "enc": len(enc),
            "deaths": len(deaths),
            "enc_a47": len(enc_a47),
            "deaths_a47": len(deaths_a47),
            "discards_mean": float(np.mean([b["discards_used"] for b in enc])) if enc else float("nan"),
        }

    # Loss rate per Boss played by ante
    boss_loss_by_ante = {}
    for a in range(1, 8):
        enc = [b for b in blinds if b.get("boss") and int(b["ante"]) == a]
        deaths = [b for b in enc if b.get("outcome") != "beaten"]
        boss_loss_by_ante[a] = (len(deaths), len(enc))

    # Ante 1 Small & Big (0-joker) play + Ante 1 Small first hand type
    a1_small = [b for b in blinds if int(b["ante"]) == 1 and b["slot"] == "Small" and int(b["n_jokers_entry"]) == 0]
    a1_big = [b for b in blinds if int(b["ante"]) == 1 and b["slot"] == "Big" and int(b["n_jokers_entry"]) == 0]
    a1_small_first = [h for h in hands if int(h["blind_index"]) == 1 and int(h["hand_no"]) == 1]
    a1_first_types = Counter(h["hand_type"] for h in a1_small_first)

    # Hand-play joker synergies (Banner & Mystic Summit)
    banner_discards, nobanner_discards = [], []
    summit_discards = []
    for b in blinds:
        if int(b["ante"]) < 2:
            continue
        keys = {j["key"] for j in json.loads(b["entry_board"])} if b.get("entry_board") else set()
        if "j_banner" in keys:
            banner_discards.append(int(b["discards_used"]))
        else:
            nobanner_discards.append(int(b["discards_used"]))
        if "j_mystic_summit" in keys:
            summit_discards.append(int(b["discards_used"]))

    return {
        "n_games": n_games,
        "n_visits_all": n_visits_all,
        "n_next_round": n_next_round,
        "n_visits_a46": n_visits_a46,
        "n_visits_a5": n_visits_a5,
        "shop_sells_all": shop_sells_all,
        "shop_sells_per_visit_all": shop_sells_all / n_visits_all if n_visits_all else float("nan"),
        "shop_sells_a46": shop_sells_a46,
        "shop_sells_per_visit_a46": shop_sells_a46 / n_visits_a46 if n_visits_a46 else float("nan"),
        "pack_sells_all": pack_sells_all,
        "pack_sells_a46": pack_sells_a46,
        "midblind_sells_all": midblind_sells_all,
        "midblind_sells_a46": midblind_sells_a46,
        "shop_sell_cons_all": shop_sell_cons_all,
        "cash_a46_list": cash_a46,
        "cash_a46_med": cash_a46_med,
        "cash_a46_mean": cash_a46_mean,
        "cash_a46_q25": cash_a46_q25,
        "cash_a46_q75": cash_a46_q75,
        "cash_a46_ge60": cash_a46_ge60,
        "cash_a5_med": cash_a5_med,
        "cash_a68_med": cash_a68_med,
        "rerolls_all": rerolls_all,
        "rerolls_per_visit_all": rerolls_all / n_visits_all if n_visits_all else float("nan"),
        "rerolls_a46": rerolls_a46,
        "rerolls_per_visit_a46": rerolls_a46 / n_visits_a46 if n_visits_a46 else float("nan"),
        "reroll_spend_per_visit_a46": reroll_spend_a46 / n_visits_a46 if n_visits_a46 else float("nan"),
        "rerolls_by_cash_a46": rerolls_by_cash_a46,
        "jbuys_all": jbuys_all,
        "jbuys_visits_all": jbuys_visits_all,
        "jbuys_per_visit_all": jbuys_all / n_visits_all if n_visits_all else float("nan"),
        "jbuys_a46": jbuys_a46,
        "jbuys_per_visit_a46": jbuys_a46 / n_visits_a46 if n_visits_a46 else float("nan"),
        "jpicks_all": jpicks_all,
        "jpicks_per_visit_all": jpicks_all / n_visits_all if n_visits_all else float("nan"),
        "jpicks_a46": jpicks_a46,
        "jpicks_per_visit_a46": jpicks_a46 / n_visits_a46 if n_visits_a46 else float("nan"),
        "xmult_bought_share": xmult_bought / jbuys_all if jbuys_all else float("nan"),
        "joker_buy_keys": joker_buy_keys,
        "open_booster_per_game": open_booster_all / n_games,
        "buy_use_per_game": buy_use_all / n_games,
        "buy_use_planet_per_game": buy_use_planet / n_games,
        "buy_use_tarot_per_game": buy_use_tarot / n_games,
        "vouchers_per_game": vouchers_all / n_games,
        "packs_buffoon_per_game": packs_buffoon / n_games,
        "packs_celestial_per_game": packs_celestial / n_games,
        "packs_arcana_per_game": packs_arcana / n_games,
        "packs_standard_per_game": packs_standard / n_games,
        "packs_spectral_per_game": packs_spectral / n_games,
        "pick_pack_per_game": pick_pack_all / n_games,
        "skip_pack_per_game": skip_pack_all / n_games,
        "a5_games": len(a5_boards),
        "a5_njokers_mean": float(np.mean(a5_njokers)) if a5_njokers else float("nan"),
        "a5_xmult_mean": float(np.mean(a5_xmult_counts)) if a5_xmult_counts else float("nan"),
        "all_editions": all_editions,
        "a5_editions": a5_editions,
        "ao1_firings": len(ao_log),
        "ao1_changed": sum(int(x.get("changed", 0)) for x in ao_log),
        "skips_total": total_skips,
        "skips_per_game": total_skips / n_games,
        "zero_skip_share": zero_skip_games / n_games,
        "a13_skip_rate": a13_skip_rate,
        "a4_skip_rate": a4_skip_rate,
        "late_skips": late_skips,
        "late_skip_rate": late_skip_rate,
        "late_ed_skips": late_ed_skips,
        "tag_entropy": tag_entropy,
        "ed_tag_share": ed_tag_share,
        "weak_tag_share": weak_tag_share,
        "tag_counts": tag_counts,
        "needle_enc_all": len(needle_all),
        "needle_discards_all": float(np.mean([b["discards_used"] for b in needle_all])) if needle_all else float("nan"),
        "needle_death_rate_all": len(needle_deaths) / len(needle_all) if needle_all else float("nan"),
        "needle_enc_a46": len(needle_a46),
        "needle_discards_a46": float(np.mean([b["discards_used"] for b in needle_a46])) if needle_a46 else float("nan"),
        "needle_deaths_count": len(needle_deaths),
        "needle_deaths_unused_share": len(needle_deaths_unused) / len(needle_deaths) if needle_deaths else float("nan"),
        "needle_deaths_unused_mean": float(np.mean([b["discards_left"] for b in needle_deaths])) if needle_deaths else float("nan"),
        "serpent_enc_all": len(serpent_all),
        "serpent_discards_all": float(np.mean([b["discards_used"] for b in serpent_all])) if serpent_all else float("nan"),
        "serpent_death_rate_all": sum(1 for b in serpent_all if b.get("outcome") != "beaten") / len(serpent_all) if serpent_all else float("nan"),
        "serpent_enc_a46": len(serpent_a46),
        "serpent_discards_a46": float(np.mean([b["discards_used"] for b in serpent_a46])) if serpent_a46 else float("nan"),
        "boss_stats": boss_stats,
        "boss_loss_by_ante": boss_loss_by_ante,
        "a1_small_n": len(a1_small),
        "a1_small_clear": sum(1 for b in a1_small if b.get("outcome") == "beaten") / len(a1_small) if a1_small else float("nan"),
        "a1_big_n": len(a1_big),
        "a1_big_clear": sum(1 for b in a1_big if b.get("outcome") == "beaten") / len(a1_big) if a1_big else float("nan"),
        "a1_first_n": len(a1_small_first),
        "a1_first_twopair": a1_first_types["Two Pair"] / len(a1_small_first) if a1_small_first else float("nan"),
        "a1_first_flush": a1_first_types["Flush"] / len(a1_small_first) if a1_small_first else float("nan"),
        "banner_n": len(banner_discards),
        "banner_discards": float(np.mean(banner_discards)) if banner_discards else float("nan"),
        "nobanner_discards": float(np.mean(nobanner_discards)) if nobanner_discards else float("nan"),
        "summit_n": len(summit_discards),
        "summit_discards": float(np.mean(summit_discards)) if summit_discards else float("nan"),
    }


def main() -> None:
    results = {}
    for arm, (path, pref) in ARMS.items():
        raw = json.loads(path.read_text())
        results[arm] = {}
        for entry in raw["results"]:
            k = entry["agent"].replace(pref, "")
            results[arm][f"s{k}"] = analyze_copy(entry)

    # 1. Print and save Shop Behaviour table
    print("=== 1. SHOP BEHAVIOUR PER COPY & POOLED (5M, 200 DEALS/COPY) ===")
    shop_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        print(f"\n-- {arm} --")
        copies = [results[arm][f"s{k}"] for k in (1, 2, 3)]
        for k, c in zip((1, 2, 3), copies):
            print(
                f"  s{k}: visits={c['n_visits_all']}(A4-6:{c['n_visits_a46']}) | "
                f"shopSell/v={c['shop_sells_per_visit_all']:.4f} (A4-6:{c['shop_sells_per_visit_a46']:.4f}, n={c['shop_sells_all']}; pack={c['pack_sells_all']}, midB={c['midblind_sells_all']}) | "
                f"cashA4-6 med=${c['cash_a46_med']:.0f} mean=${c['cash_a46_mean']:.1f} >=$60:{c['cash_a46_ge60']:.1%} | "
                f"reroll/v={c['rerolls_per_visit_all']:.3f}(A4-6:{c['rerolls_per_visit_a46']:.3f}) | "
                f"jBuy/v={c['jbuys_per_visit_all']:.3f}(A4-6:{c['jbuys_per_visit_a46']:.3f}) jPick/v={c['jpicks_per_visit_all']:.3f}"
            )
            shop_rows.append({
                "arm": arm, "copy": f"s{k}",
                "visits_all": c["n_visits_all"], "visits_a46": c["n_visits_a46"],
                "shop_sells_all": c["shop_sells_all"], "shop_sells_per_visit_all": round(c["shop_sells_per_visit_all"], 5),
                "shop_sells_a46": c["shop_sells_a46"], "shop_sells_per_visit_a46": round(c["shop_sells_per_visit_a46"], 5),
                "pack_sells_all": c["pack_sells_all"], "midblind_sells_all": c["midblind_sells_all"],
                "cash_a46_med": round(c["cash_a46_med"], 2), "cash_a46_mean": round(c["cash_a46_mean"], 2),
                "cash_a46_ge60": round(c["cash_a46_ge60"], 4), "cash_a5_med": round(c["cash_a5_med"], 2),
                "rerolls_per_visit_all": round(c["rerolls_per_visit_all"], 4),
                "rerolls_per_visit_a46": round(c["rerolls_per_visit_a46"], 4),
                "reroll_spend_per_visit_a46": round(c["reroll_spend_per_visit_a46"], 3),
                "jbuys_per_visit_all": round(c["jbuys_per_visit_all"], 4),
                "jbuys_per_visit_a46": round(c["jbuys_per_visit_a46"], 4),
                "jpicks_per_visit_all": round(c["jpicks_per_visit_all"], 4),
                "xmult_bought_share": round(c["xmult_bought_share"], 4),
                "boosters_per_game": round(c["open_booster_per_game"], 3),
                "buy_use_planet_pg": round(c["buy_use_planet_per_game"], 3),
                "buy_use_tarot_pg": round(c["buy_use_tarot_per_game"], 3),
                "vouchers_pg": round(c["vouchers_per_game"], 3),
                "a5_xmult_mean": round(c["a5_xmult_mean"], 3),
                "a5_njokers_mean": round(c["a5_njokers_mean"], 3),
                "editions_total": sum(c["all_editions"].values()),
                "poly_total": c["all_editions"]["polychrome"],
                "holo_total": c["all_editions"]["holo"],
                "foil_total": c["all_editions"]["foil"],
                "neg_total": c["all_editions"]["negative"],
                "ao1_changed": c["ao1_changed"],
            })
        # Pooled
        v_all = sum(c["n_visits_all"] for c in copies)
        v_a46 = sum(c["n_visits_a46"] for c in copies)
        ss_all = sum(c["shop_sells_all"] for c in copies)
        ss_a46 = sum(c["shop_sells_a46"] for c in copies)
        ps_all = sum(c["pack_sells_all"] for c in copies)
        ms_all = sum(c["midblind_sells_all"] for c in copies)
        cash_pool = [x for c in copies for x in c["cash_a46_list"]]
        rr_all = sum(c["rerolls_all"] for c in copies)
        rr_a46 = sum(c["rerolls_a46"] for c in copies)
        jb_all = sum(c["jbuys_all"] for c in copies)
        jb_a46 = sum(c["jbuys_a46"] for c in copies)
        jp_all = sum(c["jpicks_all"] for c in copies)
        ed_pool = sum((c["all_editions"] for c in copies), Counter())
        a5_g = sum(c["a5_games"] for c in copies)
        a5_xm = sum(c["a5_xmult_mean"] * c["a5_games"] for c in copies) / a5_g if a5_g else float("nan")
        a5_nj = sum(c["a5_njokers_mean"] * c["a5_games"] for c in copies) / a5_g if a5_g else float("nan")
        print(
            f"  POOLED: visits={v_all}(A4-6:{v_a46}) | "
            f"shopSell/v={ss_all/v_all:.4f} (A4-6:{ss_a46/v_a46:.4f}, n={ss_all}; pack={ps_all}, midB={ms_all}) | "
            f"cashA4-6 med=${np.median(cash_pool):.0f} mean=${np.mean(cash_pool):.1f} >=$60:{np.mean([x>=60 for x in cash_pool]):.1%} | "
            f"reroll/v={rr_all/v_all:.3f}(A4-6:{rr_a46/v_a46:.3f}) | "
            f"jBuy/v={jb_all/v_all:.3f}(A4-6:{jb_a46/v_a46:.3f}) jPick/v={jp_all/v_all:.3f} | "
            f"A5+ xMult={a5_xm:.2f} ed={sum(ed_pool.values())} AO1chg={sum(c['ao1_changed'] for c in copies)}"
        )
        shop_rows.append({
            "arm": arm, "copy": "pooled",
            "visits_all": v_all, "visits_a46": v_a46,
            "shop_sells_all": ss_all, "shop_sells_per_visit_all": round(ss_all / v_all, 5),
            "shop_sells_a46": ss_a46, "shop_sells_per_visit_a46": round(ss_a46 / v_a46, 5),
            "pack_sells_all": ps_all, "midblind_sells_all": ms_all,
            "cash_a46_med": round(float(np.median(cash_pool)), 2), "cash_a46_mean": round(float(np.mean(cash_pool)), 2),
            "cash_a46_ge60": round(float(np.mean([x >= 60 for x in cash_pool])), 4), "cash_a5_med": "",
            "rerolls_per_visit_all": round(rr_all / v_all, 4),
            "rerolls_per_visit_a46": round(rr_a46 / v_a46, 4),
            "reroll_spend_per_visit_a46": round(sum(c["reroll_spend_per_visit_a46"] * c["n_visits_a46"] for c in copies) / v_a46, 3),
            "jbuys_per_visit_all": round(jb_all / v_all, 4),
            "jbuys_per_visit_a46": round(jb_a46 / v_a46, 4),
            "jpicks_per_visit_all": round(jp_all / v_all, 4),
            "xmult_bought_share": round(sum(c["xmult_bought_share"] * c["jbuys_all"] for c in copies) / jb_all, 4),
            "boosters_per_game": round(np.mean([c["open_booster_per_game"] for c in copies]), 3),
            "buy_use_planet_pg": round(np.mean([c["buy_use_planet_per_game"] for c in copies]), 3),
            "buy_use_tarot_pg": round(np.mean([c["buy_use_tarot_per_game"] for c in copies]), 3),
            "vouchers_pg": round(np.mean([c["vouchers_per_game"] for c in copies]), 3),
            "a5_xmult_mean": round(a5_xm, 3),
            "a5_njokers_mean": round(a5_nj, 3),
            "editions_total": sum(ed_pool.values()),
            "poly_total": ed_pool["polychrome"],
            "holo_total": ed_pool["holo"],
            "foil_total": ed_pool["foil"],
            "neg_total": ed_pool["negative"],
            "ao1_changed": sum(c["ao1_changed"] for c in copies),
        })
    with open(OUT_DIR / "shop_behavior_per_copy.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(shop_rows[0].keys()))
        w.writeheader()
        w.writerows(shop_rows)

    # 2. Rerolls by entry cash bracket at Antes 4-6
    print("\n=== 2. REROLLS PER SHOP VISIT BY ENTRY CASH (ANTES 4-6) ===")
    rc_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        copies = [results[arm][f"s{k}"] for k in (1, 2, 3)]
        parts = []
        for label, _, _ in CASH_BINS:
            nv = sum(c["rerolls_by_cash_a46"][label][0] for c in copies)
            nr = sum(c["rerolls_by_cash_a46"][label][1] for c in copies)
            rate = nr / nv if nv else float("nan")
            parts.append(f"{label}: {rate:.2f} (n={nv})")
            rc_rows.append({"arm": arm, "copy": "pooled", "cash_bin": label, "visits": nv, "rerolls": nr, "rerolls_per_visit": round(rate, 4) if nv else ""})
        print(f"  {arm:4s} POOLED: " + " | ".join(parts))
        for k, c in zip((1, 2, 3), copies):
            cparts = []
            for label, _, _ in CASH_BINS:
                nv, nr = c["rerolls_by_cash_a46"][label]
                rate = nr / nv if nv else float("nan")
                cparts.append(f"{label}:{rate:.2f}({nv})")
                rc_rows.append({"arm": arm, "copy": f"s{k}", "cash_bin": label, "visits": nv, "rerolls": nr, "rerolls_per_visit": round(rate, 4) if nv else ""})
            print(f"    s{k}: " + "  ".join(cparts))
    with open(OUT_DIR / "rerolls_by_cash.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rc_rows[0].keys()))
        w.writeheader()
        w.writerows(rc_rows)

    # 3. Skip behaviour
    print("\n=== 3. SKIP BEHAVIOUR PER COPY & POOLED (5M, 200 DEALS/COPY) ===")
    skip_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        print(f"\n-- {arm} --")
        copies = [results[arm][f"s{k}"] for k in (1, 2, 3)]
        for k, c in zip((1, 2, 3), copies):
            print(
                f"  s{k}: skips/g={c['skips_per_game']:.2f} (0-skip={c['zero_skip_share']:.1%}) | "
                f"A1-3 rate={c['a13_skip_rate']:.1%} A4={c['a4_skip_rate']:.1%} A5-8={c['late_skip_rate']:.1%} (n={c['late_skips']}) | "
                f"tagH={c['tag_entropy']:.2f}/3.18 edTag={c['ed_tag_share']:.1%} weakTag={c['weak_tag_share']:.1%}"
            )
            skip_rows.append({
                "arm": arm, "copy": f"s{k}",
                "skips_total": c["skips_total"], "skips_per_game": round(c["skips_per_game"], 3),
                "zero_skip_share": round(c["zero_skip_share"], 4),
                "a13_skip_rate": round(c["a13_skip_rate"], 4),
                "a4_skip_rate": round(c["a4_skip_rate"], 4),
                "late_skips": c["late_skips"], "late_skip_rate": round(c["late_skip_rate"], 4),
                "late_ed_skips": c["late_ed_skips"],
                "tag_entropy_nats": round(c["tag_entropy"], 4),
                "ed_tag_share": round(c["ed_tag_share"], 4) if not math.isnan(c["ed_tag_share"]) else "",
                "weak_tag_share": round(c["weak_tag_share"], 4) if not math.isnan(c["weak_tag_share"]) else "",
            })
        tc_pool = sum((c["tag_counts"] for c in copies), Counter())
        tot_sk = sum(c["skips_total"] for c in copies)
        print(
            f"  POOLED: skips/g={tot_sk/600:.2f} | tagH={shannon_entropy_nats(tc_pool):.2f}/3.18 "
            f"edTag={sum(tc_pool[t] for t in EDITION_TAGS)/tot_sk:.1%} weakTag={sum(tc_pool[t] for t in WEAK_TAGS)/tot_sk:.1%} | "
            f"top3 tags: {tc_pool.most_common(3)}"
        )
    with open(OUT_DIR / "skip_behavior_per_copy.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(skip_rows[0].keys()))
        w.writeheader()
        w.writerows(skip_rows)

    # 4. Boss & Hand-play diagnostics
    print("\n=== 4. HAND PLAY & BOSS-SPECIFIC BEHAVIOUR (5M, 200 DEALS/COPY) ===")
    boss_rows = []
    for arm in ("A2", "v3.1", "L", "S"):
        print(f"\n-- {arm} --")
        copies = [results[arm][f"s{k}"] for k in (1, 2, 3)]
        for k, c in zip((1, 2, 3), copies):
            print(
                f"  s{k}: Needle(n={c['needle_enc_all']},A4-6={c['needle_enc_a46']}): disc={c['needle_discards_all']:.2f}(A4-6:{c['needle_discards_a46']:.2f}) "
                f"death={c['needle_death_rate_all']:.1%} unusedD_on_death={c['needle_deaths_unused_share']:.0%}(mean={c['needle_deaths_unused_mean']:.2f}) | "
                f"Serpent(n={c['serpent_enc_all']}): disc={c['serpent_discards_all']:.2f} death={c['serpent_death_rate_all']:.1%} | "
                f"A1Sm={c['a1_small_clear']:.1%} A1Bg={c['a1_big_clear']:.1%} 1stHand TP={c['a1_first_twopair']:.1%}/Fl={c['a1_first_flush']:.1%} | "
                f"BannerD={c['banner_discards']:.2f}(vs {c['nobanner_discards']:.2f}) SummitD={c['summit_discards']:.2f}"
            )
            boss_rows.append({
                "arm": arm, "copy": f"s{k}",
                "needle_enc_all": c["needle_enc_all"], "needle_discards_all": round(c["needle_discards_all"], 3),
                "needle_enc_a46": c["needle_enc_a46"], "needle_discards_a46": round(c["needle_discards_a46"], 3) if not math.isnan(c["needle_discards_a46"]) else "",
                "needle_death_rate": round(c["needle_death_rate_all"], 4),
                "needle_deaths_unused_share": round(c["needle_deaths_unused_share"], 4) if not math.isnan(c["needle_deaths_unused_share"]) else "",
                "needle_deaths_unused_mean": round(c["needle_deaths_unused_mean"], 3) if not math.isnan(c["needle_deaths_unused_mean"]) else "",
                "serpent_enc_all": c["serpent_enc_all"], "serpent_discards_all": round(c["serpent_discards_all"], 3),
                "serpent_death_rate": round(c["serpent_death_rate_all"], 4),
                "a1_small_clear": round(c["a1_small_clear"], 4), "a1_big_clear": round(c["a1_big_clear"], 4),
                "a1_first_twopair": round(c["a1_first_twopair"], 4), "a1_first_flush": round(c["a1_first_flush"], 4),
                "banner_discards": round(c["banner_discards"], 3) if not math.isnan(c["banner_discards"]) else "",
                "nobanner_discards": round(c["nobanner_discards"], 3),
                "summit_discards": round(c["summit_discards"], 3) if not math.isnan(c["summit_discards"]) else "",
            })
        # Pooled Boss loss rates & Needle/Serpent pooled
        n_enc = sum(c["needle_enc_all"] for c in copies)
        n_disc = sum(c["needle_discards_all"] * c["needle_enc_all"] for c in copies) / n_enc if n_enc else float("nan")
        n_d = sum(c["needle_deaths_count"] for c in copies)
        n_enc46 = sum(c["needle_enc_a46"] for c in copies)
        n_disc46 = sum((c["needle_discards_a46"] if not math.isnan(c["needle_discards_a46"]) else 0) * c["needle_enc_a46"] for c in copies) / n_enc46 if n_enc46 else float("nan")
        s_enc = sum(c["serpent_enc_all"] for c in copies)
        s_disc = sum(c["serpent_discards_all"] * c["serpent_enc_all"] for c in copies) / s_enc if s_enc else float("nan")
        s_d = sum(c["boss_stats"]["bl_serpent"]["deaths"] for c in copies)
        boss_loss_str = " ".join(
            f"A{a}={sum(c['boss_loss_by_ante'][a][0] for c in copies)}/{sum(c['boss_loss_by_ante'][a][1] for c in copies)}({sum(c['boss_loss_by_ante'][a][0] for c in copies)/max(1,sum(c['boss_loss_by_ante'][a][1] for c in copies)):.0%})"
            for a in range(1, 7)
        )
        print(
            f"  POOLED: Needle(n={n_enc},A4-6={n_enc46}) disc={n_disc:.2f}(A4-6:{n_disc46:.2f}) death={n_d/n_enc:.1%} | "
            f"Serpent(n={s_enc}) disc={s_disc:.2f} death={s_d/s_enc:.1%} | BossLoss: {boss_loss_str}"
        )
    with open(OUT_DIR / "boss_and_hand_per_copy.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(boss_rows[0].keys()))
        w.writeheader()
        w.writerows(boss_rows)

    # 5. Top bought jokers per arm
    print("\n=== 5. TOP 10 BOUGHT JOKERS (POOLED, SHOP BUYCARD) ===")
    for arm in ("A2", "v3.1", "L", "S"):
        jk = sum((results[arm][f"s{k}"]["joker_buy_keys"] for k in (1, 2, 3)), Counter())
        print(f"  {arm:4s} (total={sum(jk.values())}): " + ", ".join(f"{k}:{v}" for k, v in jk.most_common(10)))


if __name__ == "__main__":
    main()
