"""shop06 facts step: descriptive readouts of the shop head's late-game buying, from recorded CSVs only (no replay,
no model, no engine call). Usage:

    python notes/decisions/rust_port/shop06/facts/board_facts.py > notes/decisions/rust_port/shop06/facts/board_facts.txt

Inputs: data/jackdaw_0.2.3/shop_baseline/<agent>+<arm>/{runs,events,hand_events,offers,visits}.csv and jackdaw's
engine/data/centers.json (joker rarity). Board reconstruction: start with no jokers; a BuyCard or PickPackCard of a
Joker adds its key; a SellJoker removes one copy of its key; a NextRound ends a visit. The board "before blind b" is the
board after b visits (visit k is the shop after blind k-1). Jokers the engine creates or destroys by itself (Riff-Raff,
Judgement, Gros Michel going extinct, Madness, Ceremonial Dagger, ...) are not seen, so the reconstruction is checked
against runs.csv jokers_at_end and the mismatch rate is printed.

Joker tags are this script's labels, not the engine's: XMULT = jokers whose effect multiplies mult (fixed or growing);
COPY = Blueprint, Brainstorm. Rarity from centers.json (1 common, 2 uncommon, 3 rare, 4 legendary).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
BASE = ROOT / "data/jackdaw_0.2.3/shop_baseline"
CENTERS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/home/lostcase/personal_projects/balatro_rl/.balatro/lib/python3.13/site-packages/jackdaw/engine/data/centers.json")
J = {k: v for k, v in json.load(open(CENTERS)).items() if k.startswith("j_")}
RAR = {k: int(v["rarity"]) for k, v in J.items()}
XMULT = {"j_loyalty_card", "j_steel_joker", "j_cavendish", "j_card_sharp", "j_madness", "j_vampire", "j_hologram",
         "j_baron", "j_obelisk", "j_photograph", "j_lucky_cat", "j_ancient", "j_ramen", "j_campfire", "j_acrobat",
         "j_throwback", "j_bloodstone", "j_glass", "j_flower_pot", "j_idol", "j_seeing_double", "j_hit_the_road",
         "j_duo", "j_trio", "j_family", "j_order", "j_tribe", "j_drivers_license", "j_constellation", "j_blackboard",
         "j_stencil", "j_caino", "j_triboulet", "j_yorick", "j_baseball"}
COPY = {"j_blueprint", "j_brainstorm"}
ECON = {"j_credit_card", "j_delayed_grat", "j_business", "j_egg", "j_faceless", "j_todo_list", "j_cloud_9",
        "j_rocket", "j_gift", "j_reserved_parking", "j_mail", "j_to_the_moon", "j_golden", "j_trading", "j_ticket",
        "j_rough_gem", "j_matador", "j_satellite", "j_8_ball", "j_superposition", "j_hallucination", "j_vagabond",
        "j_cartomancer", "j_chaos"}
COPIES = (1, 2, 3)
# jokers the engine destroys on its own (food that runs out, Gros Michel's 1 in 6): never logged by the recorder
FOOD = ["j_gros_michel", "j_popcorn", "j_ice_cream", "j_ramen", "j_selzer", "j_turtle_bean", "j_cavendish"]
SLOTS = 5
INFERRED = Counter()


def tag(k: str) -> str:
    return "xmult" if k in XMULT else "copy" if k in COPY else "econ" if k in ECON else "other"


def rd(path: Path) -> list[dict]:
    return list(csv.DictReader(open(path))) if path.exists() else []


def load(agent: str):
    d = BASE / agent
    runs = {int(r["seed"]): r for r in rd(d / "runs.csv")}
    ev = defaultdict(list)
    for r in rd(d / "events.csv"):
        ev[int(r["seed"])].append(r)
    hev = defaultdict(list)
    for r in rd(d / "hand_events.csv"):
        hev[int(r["seed"])].append(r)
    return runs, ev, hev


def boards(events: list[dict], hand_events: list[dict]):
    """Board (list of keys) before each blind b = 0..; plus per-visit (ante, acquired keys, sold keys)."""
    cur: list[str] = []
    out = [list(cur)]
    visits = []
    acq, sold, ante = [], [], None
    hand_by_ante = defaultdict(list)
    for h in hand_events:
        if h["action"] == "SellJoker":
            hand_by_ante[int(h["ante"])].append(h["key"])
    for r in events:
        ante = int(r["ante"])
        a, k, s = r["action"], r["key"], r["set"]
        if a in ("BuyCard", "PickPackCard") and s == "Joker":
            if len(cur) >= SLOTS:                     # a full board cannot take a joker: an unlogged food joker died
                gone = next((f for f in FOOD if f in cur), None)
                if gone is not None:
                    cur.remove(gone)
                    INFERRED[gone] += 1
                else:
                    INFERRED["(over 5, no food joker held: Negative edition or engine-made joker)"] += 1
            cur.append(k)
            acq.append(k)
        elif a == "SellJoker" and k in cur:
            cur.remove(k)
            sold.append(k)
        elif a == "NextRound":
            for k in hand_by_ante.pop(ante, []):     # hand-phase sales: applied at the end of the ante's first visit
                if k in cur:
                    cur.remove(k)
            out.append(list(cur))
            visits.append((ante, acq, sold, list(cur)))
            acq, sold = [], []
    return out, visits


def feats(b: list[str]) -> dict:
    return {"n": len(b), "xm": sum(k in XMULT for k in b), "cp": sum(k in COPY for k in b),
            "rare": sum(RAR.get(k, 1) >= 3 for k in b), "unc": sum(RAR.get(k, 1) == 2 for k in b),
            "econ": sum(k in ECON for k in b)}


def p(*a):
    print(*a)


def section(t):
    p("\n" + "=" * 100 + "\n" + t + "\n" + "=" * 100)


def pct(a, b):
    return f"{a / b:.3f}" if b else "  -  "


# ---------------------------------------------------------------- F1: reconstruction check and end boards
section("F1. Board reconstruction check (events -> board at game end vs runs.csv jokers_at_end)")
DATA = {}
for arm in ("ownshop", "shopAM", "shopAR"):
    for c in COPIES:
        ag = f"shop04c_s{c}+{arm}"
        DATA[ag] = load(ag)
for c in COPIES:
    for arm in ("ownshop", "shopC"):
        ag = f"shop03_s{c}+{arm}"
        DATA[ag] = load(ag)
for ag, (runs, ev, hev) in DATA.items():
    exact = ms = 0
    why = Counter()
    for s, r in runs.items():
        bl, _ = boards(ev[s], hev[s])
        end = Counter(r["jokers_at_end"].split())
        got = Counter(bl[-1])
        if got == end:
            exact += 1
        else:
            ms += 1
            extra, miss = got - end, end - got
            why["only food jokers extra" if extra and not miss and all(k in FOOD for k in extra) else
                "extra non-food" if extra and not miss else "missing (engine-made)" if miss and not extra else "both"] += 1
    p(f"{ag:24s} games {len(runs)}  exact {exact}  mismatch {ms} ({pct(ms, len(runs))})  {dict(why)}")
p(f"Food removals inferred over all games and arms (a full board took a new joker): {dict(INFERRED)}")
p("A mismatch is a joker the engine created or destroyed (or a hand-phase sale's timing); readouts below use the "
  "reconstruction and say so.")

# ---------------------------------------------------------------- F2: board before Ante 5-7 blinds vs outcome
section("F2. Board before each blind vs whether the blind was beaten (arm A = own shop; shop04c and shop03 finals)")
p("Blind b (0-based): Ante = b//3 + 1, kind = Small/Big/Boss. Board = reconstruction after b visits. Pooled over copies.")
p("Rows: Ante 4-7 Boss blinds, split by the number of xMult(+copy) jokers held; columns: reached, beaten, share.")
for fam, arm in (("shop04c", "ownshop"), ("shop03", "ownshop"), ("shop03", "shopC"), ("shop04c", "shopAM")):
    p(f"\n-- {fam} {arm}")
    for ante in (4, 5, 6, 7):
        b = 3 * (ante - 1) + 2
        cnt = defaultdict(lambda: [0, 0])
        cntn = defaultdict(lambda: [0, 0])
        for c in COPIES:
            runs, ev, hev = DATA[f"{fam}_s{c}+{arm}"]
            for s, r in runs.items():
                B = int(r["blinds"])
                if B < b:
                    continue
                bl, _ = boards(ev[s], hev[s])
                if b >= len(bl):
                    continue
                f = feats(bl[b])
                x = min(f["xm"] + f["cp"], 3)
                cnt[x][0] += 1
                cnt[x][1] += B > b
                cntn[f["n"]][0] += 1
                cntn[f["n"]][1] += B > b
        row = "  ".join(f"x{k}{'+' if k == 3 else ' '}: {v[1]:4d}/{v[0]:4d} {pct(v[1], v[0])}" for k, v in sorted(cnt.items()))
        rown = "  ".join(f"n{k}: {v[1]}/{v[0]} {pct(v[1], v[0])}" for k, v in sorted(cntn.items()))
        p(f"  Ante {ante} Boss  by xMult+copy count  {row}")
        p(f"  Ante {ante} Boss  by joker count       {rown}")

# ---------------------------------------------------------------- F3: board composition at the Ante 5 Boss by arm
section("F3. Board at the Ante 5 Small blind and Ante 5 Boss (mean per game that reached it), by arm, pooled copies")
for fam, arms in (("shop04c", ("ownshop", "shopAM", "shopAR")), ("shop03", ("ownshop", "shopC"))):
    for arm in arms:
        for b, name in ((12, "A5 Small"), (14, "A5 Boss"), (17, "A6 Boss")):
            agg = Counter()
            n = 0
            for c in COPIES:
                runs, ev, hev = DATA[f"{fam}_s{c}+{arm}"]
                for s, r in runs.items():
                    if int(r["blinds"]) < b:
                        continue
                    bl, _ = boards(ev[s], hev[s])
                    if b >= len(bl):
                        continue
                    agg.update(feats(bl[b]))
                    n += 1
            p(f"{fam:8s} {arm:8s} {name:8s} games {n:4d}  jokers {agg['n'] / n:.2f}  xMult {agg['xm'] / n:.2f}  "
              f"copy {agg['cp'] / n:.2f}  rare+ {agg['rare'] / n:.2f}  uncommon {agg['unc'] / n:.2f}  econ {agg['econ'] / n:.2f}")

# ---------------------------------------------------------------- F4: paired AM vs A: what the extra spending bought
section("F4. Paired by deal (shop04c, AM vs A): board before the Ante 5 and Ante 6 Boss, games where both arms reached it")
for b, name in ((14, "A5 Boss"), (17, "A6 Boss")):
    for c in COPIES:
        A = DATA[f"shop04c_s{c}+ownshop"]
        M = DATA[f"shop04c_s{c}+shopAM"]
        d = Counter()
        n = 0
        for s in A[0]:
            if int(A[0][s]["blinds"]) < b or int(M[0][s]["blinds"]) < b:
                continue
            ba = boards(A[1][s], A[2][s])[0]
            bm = boards(M[1][s], M[2][s])[0]
            if b >= len(ba) or b >= len(bm):
                continue
            fa, fm = feats(ba[b]), feats(bm[b])
            for k in fa:
                d[k] += fm[k] - fa[k]
            d["same"] += sorted(ba[b]) == sorted(bm[b])
            n += 1
        p(f"  {name} s{c}: both reached {n}; AM minus A per game: jokers {d['n'] / n:+.2f}  xMult {d['xm'] / n:+.2f}  "
          f"copy {d['cp'] / n:+.2f}  rare+ {d['rare'] / n:+.2f}  uncommon {d['unc'] / n:+.2f}  econ {d['econ'] / n:+.2f}; "
          f"identical board {d['same']} ({pct(d['same'], n)})")

# ---------------------------------------------------------------- F5: offers shown vs bought, Antes 4-7
section("F5. Joker offers shown vs bought in Ante 4-7 shops (offers.csv; one offer = one sort_id; arm A and AM)")
p("'affordable' = cost <= the visit's money at entry (visits.csv dollars_in; an approximation: money changes inside a "
  "visit). 'slot free' = reconstructed board held < 5 jokers at the visit's start. bought = a 'bought' row with that sort_id.")
for arm in ("ownshop", "shopAM"):
    tot = defaultdict(lambda: [0, 0])
    for c in COPIES:
        ag = f"shop04c_s{c}+{arm}"
        vis = defaultdict(list)
        for r in rd(BASE / ag / "visits.csv"):
            vis[int(r["seed"])].append(r)
        runs, ev, hev = DATA[ag]
        shown = {}
        bought = set()
        for r in rd(BASE / ag / "offers.csv"):
            if r["set"] != "Joker":
                continue
            key = (int(r["seed"]), int(r["sort_id"]))
            if r["area"] == "bought":
                bought.add(key)
            elif r["area"] == "shop_cards" and key not in shown:
                shown[key] = (int(r["visit"]), r["key"], int(r["cost"]), r["edition"])
        start_board = {}
        for s in runs:
            bl, _ = boards(ev[s], hev[s])
            start_board[s] = bl
        for (s, sid), (v, k, cost, ed) in shown.items():
            vr = vis[s][v - 1] if v - 1 < len(vis[s]) else None
            if vr is None:
                continue
            ante = int(vr["ante"])
            if not 4 <= ante <= 7:
                continue
            money = int(vr["dollars_in"])
            free = len(start_board[s][v - 1]) < 5 if v - 1 < len(start_board[s]) else None
            aff = cost <= money
            got = (s, sid) in bought
            r_ = RAR.get(k, 1)
            for g in (f"rarity {min(r_, 3)}{'+' if r_ >= 3 else ''}", f"tag {tag(k)}",
                      f"rarity {min(r_, 3)}{'+' if r_ >= 3 else ''} & {'slot free' if free else 'board full'}",
                      f"tag {tag(k)} & {'slot free' if free else 'board full'}",
                      f"edition {ed or 'none'}"):
                if not aff:
                    continue
                tot[g][0] += 1
                tot[g][1] += got
    p(f"\n-- shop04c {arm}: affordable joker offers in Ante 4-7 shops, pooled copies: shown, bought, share")
    for g in sorted(tot):
        p(f"  {g:38s} {tot[g][0]:6d} {tot[g][1]:6d} {pct(tot[g][1], tot[g][0])}")

# ---------------------------------------------------------------- F6: what is bought and sold, Antes 4-7, by key
section("F6. Ante 4-7 joker acquisitions and sales by key (shop04c arm A pooled): top 25 bought, with sold count")
for arm in ("ownshop", "shopAM"):
    acq, sold = Counter(), Counter()
    for c in COPIES:
        runs, ev, hev = DATA[f"shop04c_s{c}+{arm}"]
        for s in runs:
            _, vs = boards(ev[s], hev[s])
            for ante, a, sl, _b in vs:
                if 4 <= ante <= 7:
                    acq.update(a)
                    sold.update(sl)
    p(f"\n-- {arm}: acquisitions {sum(acq.values())}, sales {sum(sold.values())}; by tag acquired "
      f"{dict(Counter(tag(k) for k in acq.elements()))}; by rarity acquired {dict(sorted(Counter(min(RAR.get(k, 1), 3) for k in acq.elements()).items()))}")
    p("  " + ", ".join(f"{k[2:]} {v}/{sold[k]}" for k, v in acq.most_common(25)))

# ---------------------------------------------------------------- F7: boards of wins and of Ante 5-6 losses (end boards)
section("F7. End boards (runs.csv jokers_at_end): wins vs games ending in Ante 5-6 (shop04c A, AM, AR; shop03 A, C)")
for fam, arm in (("shop04c", "ownshop"), ("shop04c", "shopAM"), ("shop04c", "shopAR"), ("shop03", "ownshop"), ("shop03", "shopC")):
    groups = defaultdict(list)
    for c in COPIES:
        runs, _, _ = DATA[f"{fam}_s{c}+{arm}"]
        for s, r in runs.items():
            B = int(r["blinds"])
            g = "win" if B >= 24 else "A5-6 end" if 12 <= B <= 17 else "A7-8 end" if B >= 18 else "A1-4 end"
            groups[g].append((c, s, r["jokers_at_end"].split()))
    for g in ("win", "A7-8 end", "A5-6 end"):
        L = groups[g]
        if not L:
            continue
        f = Counter()
        for _, _, b in L:
            f.update(feats(b))
        n = len(L)
        p(f"{fam} {arm:8s} {g:9s} games {n:4d}: jokers {f['n'] / n:.2f} xMult {f['xm'] / n:.2f} copy {f['cp'] / n:.2f} "
          f"rare+ {f['rare'] / n:.2f} uncommon {f['unc'] / n:.2f} econ {f['econ'] / n:.2f}")
        if g == "win":
            for c, s, b in L:
                p(f"     s{c} deal {s}: {' '.join(k[2:] for k in b)}")

# ---------------------------------------------------------------- F8: churn in arm A (unforced): round trips
section("F8. Unforced churn (arm A): joker sales in Ante 4-7 shops, and round trips (sold in the visit it was acquired)")
for fam in ("shop04c", "shop03"):
    for c in COPIES:
        runs, ev, hev = DATA[f"{fam}_s{c}+ownshop"]
        sales = rt = acqn = 0
        for s in runs:
            _, vs = boards(ev[s], hev[s])
            for ante, a, sl, _b in vs:
                if 4 <= ante <= 7:
                    acqn += len(a)
                    sales += len(sl)
                    pool = list(a)
                    for k in sl:
                        if k in pool:
                            rt += 1
                            pool.remove(k)
        p(f"  {fam}_s{c} ownshop: Ante 4-7 joker acquisitions {acqn}, sales {sales}, round trips {rt} ({pct(rt, sales)} of sales)")
p("AM for comparison: step1_sales_review.txt (591 of 3,324 rule-bound sales were round trips, 18%).")


# ---------------------------------------------------------------- F9: buy rate per strong key, Antes 4-7, arm A
def offers_a47(ag: str):
    """Affordable joker offers at Ante 4-7 shops: list of (seed, visit, ante, key, cost, edition, bought, board_full)."""
    vis = defaultdict(list)
    for r in rd(BASE / ag / "visits.csv"):
        vis[int(r["seed"])].append(r)
    runs, ev, hev = DATA[ag]
    shown, bought = {}, set()
    for r in rd(BASE / ag / "offers.csv"):
        if r["set"] != "Joker":
            continue
        key = (int(r["seed"]), int(r["sort_id"]))
        if r["area"] == "bought":
            bought.add(key)
        elif r["area"] == "shop_cards" and key not in shown:
            shown[key] = (int(r["visit"]), r["key"], int(r["cost"]), r["edition"])
    bl = {s: boards(ev[s], hev[s])[0] for s in runs}
    out = []
    for (s, sid), (v, k, cost, ed) in shown.items():
        if v - 1 >= len(vis[s]):
            continue
        vr = vis[s][v - 1]
        ante = int(vr["ante"])
        if 4 <= ante <= 7 and cost <= int(vr["dollars_in"]):
            full = len(bl[s][v - 1]) >= SLOTS if v - 1 < len(bl[s]) else None
            out.append((s, v, ante, k, cost, ed, (s, sid) in bought, full))
    return out


section("F9. Buy rate of affordable Ante 4-7 offers by key, xMult / copy / rare keys (shop04c arm A, pooled copies)")
per = defaultdict(lambda: [0, 0])
for c in COPIES:
    for (s, v, ante, k, cost, ed, got, full) in offers_a47(f"shop04c_s{c}+ownshop"):
        per[k][0] += 1
        per[k][1] += got
strong = [k for k in per if k in XMULT or k in COPY or RAR.get(k, 1) >= 3]
p("key (rarity, tag): shown, bought, share")
for k in sorted(strong, key=lambda k: -per[k][0]):
    p(f"  {k[2:]:18s} r{RAR.get(k, 1)} {tag(k):5s} {per[k][0]:4d} {per[k][1]:4d} {pct(per[k][1], per[k][0])}")
p("most-bought commons for contrast: " + ", ".join(f"{k[2:]} {per[k][1]}/{per[k][0]}" for k in
  sorted([k for k in per if k not in strong], key=lambda k: -per[k][1])[:12]))

# ---------------------------------------------------------------- F10: wins by deal across agents and arms
section("F10. Which deals are won (all recorded arms of shop03 / shop04c finals): wins concentrate on few deals?")
wins = defaultdict(list)
for ag, (runs, _, _) in DATA.items():
    for s, r in runs.items():
        if int(r["blinds"]) >= 24:
            wins[s].append(ag)
p(f"won deals: {len(wins)}; wins: {sum(len(v) for v in wins.values())} across {len(DATA)} agent-arm rows of 300 deals")
for s, v in sorted(wins.items(), key=lambda kv: -len(kv[1])):
    p(f"  {s}: {len(v)}  {' '.join(sorted(v))}")

# ---------------------------------------------------------------- F11: games dying at Ante 5-6: strong offers passed up
section("F11. shop04c arm A games that end at Ante 5-6: affordable xMult/copy/rare joker offers seen at Ante 4+ and bought")
for c in COPIES:
    ag = f"shop04c_s{c}+ownshop"
    runs = DATA[ag][0]
    dead = {s for s, r in runs.items() if 12 <= int(r["blinds"]) <= 17}
    seen = defaultdict(int)
    took = defaultdict(int)
    for (s, v, ante, k, cost, ed, got, full) in offers_a47(ag):
        if s in dead and (k in XMULT or k in COPY or RAR.get(k, 1) >= 3):
            seen[s] += 1
            took[s] += got
    n0 = sum(1 for s in dead if seen[s] == 0)
    n_none = sum(1 for s in dead if seen[s] > 0 and took[s] == 0)
    p(f"  s{c}: {len(dead)} games end at Ante 5-6; saw no affordable strong offer {n0}; saw >= 1 and bought none {n_none}; "
      f"bought >= 1 {len(dead) - n0 - n_none}; strong offers seen per game {sum(seen.values()) / len(dead):.2f}")


# ---------------------------------------------------------------- F12: hand-type focus proxy: Planet cards used
section("F12. Hand-type focus proxy: Planet cards used (events UseConsumable, set Planet), shop04c arm A pooled, all antes")
PLANET = {"c_pluto": "High Card", "c_mercury": "Pair", "c_uranus": "Two Pair", "c_venus": "Three of a Kind",
          "c_saturn": "Straight", "c_jupiter": "Flush", "c_earth": "Full House", "c_mars": "Four of a Kind",
          "c_neptune": "Straight Flush", "c_planet_x": "Five of a Kind", "c_ceres": "Flush House", "c_eris": "Flush Five"}
pc = Counter()
for c in COPIES:
    for s, evs in DATA[f"shop04c_s{c}+ownshop"][1].items():
        for r in evs:
            if r["action"] == "UseConsumable" and r["key"] in PLANET:
                pc[PLANET[r["key"]]] += 1
tot_pc = sum(pc.values())
p(f"planets used {tot_pc}: " + ", ".join(f"{h} {n} ({n / tot_pc:.0%})" for h, n in pc.most_common()))
p("A proxy only: a Planet is used when offered (shop or pack), so this mixes preference with what was shown. Black Hole "
  "and Celestial-pack picks that are used in the pack are not in events as UseConsumable.")

# ---------------------------------------------------------------- F13: full-board visits with a strong offer
section("F13. Ante 4-7 visits at a full board (5+ jokers) with an affordable xMult/copy/rare offer: what the shop head did")
p("Per visit: 'took it' = sold a joker and bought a strong offer shown in the visit; 'swapped other' = sold and bought "
  "another joker; 'sold only' = sold, bought no joker; 'no sale' = left without selling a joker. shop04c, pooled copies.")
for arm in ("ownshop", "shopAM", "shopAR"):
    out = Counter()
    for c in COPIES:
        ag = f"shop04c_s{c}+{arm}"
        runs, ev, hev = DATA[ag]
        strong_by_visit = defaultdict(set)
        full_by_visit = {}
        for (s, v, ante, k, cost, ed, got, full) in offers_a47(ag):
            if full and (k in XMULT or k in COPY or RAR.get(k, 1) >= 3):
                strong_by_visit[(s, v)].add(k)
        for s in runs:
            v = 1
            acts = defaultdict(list)
            for r in ev[s]:
                acts[v].append(r)
                if r["action"] == "NextRound":
                    v += 1
            for (ss, vv), keys in strong_by_visit.items():
                if ss != s:
                    continue
                a = acts[vv]
                sold = any(r["action"] == "SellJoker" for r in a)
                buys = [r["key"] for r in a if r["action"] in ("BuyCard", "PickPackCard") and r["set"] == "Joker"]
                if not sold:
                    out["no sale"] += 1
                elif any(k in keys for k in buys):
                    out["took it"] += 1
                elif buys:
                    out["swapped other"] += 1
                else:
                    out["sold only"] += 1
    n = sum(out.values())
    p(f"  {arm:8s} visits {n}: " + ", ".join(f"{k} {out[k]} ({pct(out[k], n)})" for k in ("took it", "swapped other", "sold only", "no sale")))

# ---------------------------------------------------------------- F14: same deal, won vs lost (shop04c lines)
section("F14. Same deal, won by some shop04c rows and lost by others: Ante 4-7 joker moves per row")
for deal in (100236, 100279, 100230, 100231, 100060):
    p(f"\n-- deal {deal}")
    for c in COPIES:
        for arm in ("ownshop", "shopAM", "shopAR"):
            runs, ev, hev = DATA[f"shop04c_s{c}+{arm}"]
            r = runs[deal]
            _, vs = boards(ev[deal], hev[deal])
            moves = []
            for ante, a, sl, b in vs:
                if 4 <= ante <= 7 and (a or sl):
                    moves.append(f"A{ante}:" + (" +" + " +".join(k[2:] for k in a) if a else "") + (" -" + " -".join(k[2:] for k in sl) if sl else ""))
            p(f"  s{c} {arm:8s} blinds {int(r['blinds']):2d}{' WIN' if int(r['blinds']) >= 24 else '    '} end [{' '.join(k[2:] for k in r['jokers_at_end'].split())}]")
            p(f"      {'; '.join(moves) if moves else '(no Ante 4-7 joker moves)'}")
