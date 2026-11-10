"""Secondaries 6-8 of the shop03 pre-registration from the arm A event folders (own shop) in data/jackdaw_0.2.3/shop_baseline:
shop03_sK+ownshop against shop02_sK+ownshop (plan step 5). Run from the repo root: python3 <this file>.
6 board dumps: groups (seed, ante, boss) with 2+ SellJoker in selecting_hand; 'ends with none' only at game end (runs.csv
  n_jokers_at_end), because the events do not record the joker count after each blind (frozen text flags this gap).
7 Spectral guard: every Spectral key in events.csv / hand_events.csv; Ectoplasm used 2+ times in a game; Ankh uses.
8 monitoring: own-shop events per game from runs.csv / visits.csv."""
import csv, collections
SPECTRAL = {"c_familiar", "c_grim", "c_incantation", "c_talisman", "c_aura", "c_wraith", "c_sigil", "c_ouija", "c_ectoplasm",
            "c_immolate", "c_ankh", "c_deja_vu", "c_hex", "c_trance", "c_medium", "c_cryptid", "c_soul", "c_black_hole"}
B = "data/jackdaw_0.2.3/shop_baseline/{}+ownshop/{}"
def rows(a, f): return list(csv.DictReader(open(B.format(a, f))))
for arm in ("shop02", "shop03"):
    print(f"== {arm} own shop (arm A), 3 copies x 300 panel games")
    for k in (1, 2, 3):
        a = f"{arm}_s{k}"; he, ev, ru, vi = rows(a, "hand_events.csv"), rows(a, "events.csv"), rows(a, "runs.csv"), rows(a, "visits.csv")
        sells = collections.Counter((r["seed"], r["ante"], r["boss"]) for r in he if r["action"] == "SellJoker" and r["phase"] == "selecting_hand")
        dumps = [g for g, n in sells.items() if n >= 2]
        none_end = sum(int(r["n_jokers_at_end"]) == 0 for r in ru)
        dump_games_none = sum(1 for g in {d[0] for d in dumps} if next(int(r["n_jokers_at_end"]) for r in ru if r["seed"] == g) == 0)
        spec = collections.Counter(f'{r["action"]} {r["key"]}' for r in ev + he if r["key"] in SPECTRAL)
        ecto = collections.Counter(r["seed"] for r in he if r["action"] == "UseConsumable" and r["key"] == "c_ectoplasm")
        n = len(ru)
        def per(col): return sum(float(r[col]) for r in vi) / n
        print(f"  s{k}: hand-phase joker sells {sum(sells.values())} in {len(sells)} blinds; blinds with 2+ sells {len(dumps)} "
              f"(games among them ending with 0 jokers: {dump_games_none}); games ending with 0 jokers {none_end}/{n}")
        print(f"      Spectral events {dict(spec) or 'none'}; games with Ectoplasm used 2+ times {sum(v >= 2 for v in ecto.values())}")
        print(f"      per game: shop visits {len(vi)/n:.2f}, joker buys {per('joker_buys'):.2f}, pack picks {per('pack_picks'):.2f}, "
              f"packs opened {per('packs_opened'):.2f}, rerolls {per('rerolls'):.2f}, swaps {per('swaps'):.2f}, "
              f"hand decisions {sum(int(r['hand_decisions']) for r in ru)/n:.1f}, jokers at end {sum(int(r['n_jokers_at_end']) for r in ru)/n:.2f}")
