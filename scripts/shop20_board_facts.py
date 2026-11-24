"""shop20 section 6: board-strength facts from existing records (no games played).

Usage:
    python -I scripts/shop20_board_facts.py --out notes/decisions/rust_port/shop20/board/out

Reads only recorded files (stdlib only; imports the frozen class tables of `joker_order_rule` and `owner_habits_rule`):
- data/shop19_fresh950000/shop_baseline/*+shopAO/  (24 copies x 1,000 AO games, deals 950000-950999)
- data/shop17_confirm910000/shop_baseline/shop13c_s{1,2,3}+ov2+shop{AO,LH2AO}/  (deals 910000-910299)
- notes/decisions/rust_port/shop20/facts/out/games/shop13c_s{1,2,3}_{AO,LH2AO}_{blinds,runs}.csv.gz  (933000-933149;
  no boards, no hands, no events)
Writes `board.txt` (every table with its source glob and row counts) to --out and prints ALLDONE.

Groups (from runs.csv `blinds` = blinds beaten): die5 = 12-14, die6 = 15-17, deep = 18+ (reached Ante 7). Games that
ended `dead_end` (runs.csv) are left out of every group and counted. Snapshots are the recorded `entry_board` (and
entry money / joker count) of the Ante A Small and Ante A Boss blind rows, selected by the `ante` and `slot` columns;
`end_board` is never used (grown values there carry the outcome).

Joker classes:
- AO-x / AO-plus / AO-both / copy: `joker_order_rule.VALUES` (the AO value table: main-stage Mult only).
- R15-x: `owner_habits_rule.XMULT` (Round 15 Q2, frozen: 19 xMult-at-purchase + 4 scaling-from-x1 keys).
- CHIPS / ECON / SCALING below: this script's own lists, written from the game's joker effects; not frozen anywhere.
Board S: `joker_order_rule.surrogate` on the recorded order, Ctx = (jokers, entry dollars, 52 playing cards, Tarots
used before the snapshot from events, the most-played hand count before the snapshot from hands.csv, 0 Steel cards).

Hand levels are not recorded in these files. The level here is a reconstruction (a lower bound): 1 + Planet level-ups
for that hand type placed by shop visit (shop UseConsumable Planet and pack PickPackCard Planet, which applies at once),
+ Black Hole picks, + hand-phase Planet uses from hand_events.csv in earlier antes. Not covered: Space Joker, Burnt
Joker, Blue Seal Planets used in the same ante, Orbital tags.
"""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import io
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raw_files as rf  # noqa: E402
from collections import Counter, defaultdict
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import joker_order_rule as jor  # noqa: E402
import owner_habits_rule as ohr  # noqa: E402

ROOT = os.path.dirname(HERE)
csv.field_size_limit(1 << 30)

SRC950 = "data/shop19_fresh950000/shop_baseline/*+shopAO"
SRC910 = "data/shop17_confirm910000/shop_baseline/shop13c_s?+ov2+shop{arm}"
SRC933 = "notes/decisions/rust_port/shop20/facts/out/games/shop13c_s?_{arm}_{kind}.csv.gz"

AO_X = {k for k, (c, _) in jor.VALUES.items() if c == "x"}
AO_PLUS = {k for k, (c, _) in jor.VALUES.items() if c == "plus"}
AO_BOTH = {k for k, (c, _) in jor.VALUES.items() if c == "both"}
R15_X = set(ohr.XMULT)
CHIPS = {"j_sly", "j_wily", "j_clever", "j_devious", "j_crafty", "j_banner", "j_scary_face", "j_odd_todd",
         "j_arrowhead", "j_runner", "j_square", "j_ice_cream", "j_blue_joker", "j_stone", "j_castle", "j_wee",
         "j_hiker", "j_bull", "j_stuntman", "j_walkie_talkie"}
ECON = {"j_golden", "j_credit_card", "j_delayed_grat", "j_egg", "j_business", "j_faceless", "j_todo_list",
        "j_cloud_9", "j_rocket", "j_gift", "j_reserved_parking", "j_mail", "j_to_the_moon", "j_satellite",
        "j_matador", "j_trading", "j_ticket", "j_rough_gem", "j_vagabond", "j_diet_cola", "j_chaos", "j_astronomer",
        "j_bootstraps"}
SCALING = {"j_ride_the_bus", "j_green_joker", "j_trousers", "j_runner", "j_square", "j_wee", "j_hiker",
           "j_constellation", "j_madness", "j_vampire", "j_hologram", "j_obelisk", "j_lucky_cat", "j_campfire",
           "j_throwback", "j_glass", "j_hit_the_road", "j_caino", "j_yorick", "j_ceremonial", "j_flash", "j_red_card",
           "j_castle", "j_fortune_teller", "j_supernova", "j_abstract", "j_erosion", "j_steel_joker"}
DECAY = {"j_popcorn", "j_ice_cream", "j_gros_michel", "j_turtle_bean", "j_selzer", "j_ramen"}
PLANET = {"c_mercury": "Pair", "c_venus": "Three of a Kind", "c_earth": "Full House", "c_mars": "Four of a Kind",
          "c_jupiter": "Flush", "c_saturn": "Straight", "c_uranus": "Two Pair", "c_neptune": "Straight Flush",
          "c_pluto": "High Card", "c_planet_x": "Five of a Kind", "c_ceres": "Flush House", "c_eris": "Flush Five"}
GROUPS = ("die5", "die6", "deep")
ANTES = (4, 5, 6)


def group_of(blinds: int) -> str:
    if 12 <= blinds <= 14:
        return "die5"
    if 15 <= blinds <= 17:
        return "die6"
    if blinds >= 18:
        return "deep"
    return "early"


def opener(path: str):
    return rf.open_text(path, newline="")                 # plain or .csv.gz (data_csv_gz)


def rows(path: str):
    with opener(path) as fh:
        for r in csv.DictReader(fh):
            if r.get("seed") == "seed":          # repeated header lines (hand_events.csv)
                continue
            yield r


def blinds_path(d: str) -> str:
    return os.path.join(d, "blinds.csv")             # opener reads either form


def fnum(x) -> float:
    return float(Fraction(str(x)))


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = (len(xs) - 1) * p
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def med(xs):
    return q(xs, 0.5)


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


# ------------------------------------------------------------------------------------------------ one cell (copy)
def load_cell(d: str, with_detail: bool = True) -> dict:
    """Everything this note needs from one recorded cell directory."""
    runs = {int(r["seed"]): r for r in rows(os.path.join(d, "runs.csv"))}
    games = {}
    for s, r in runs.items():
        b = int(r["blinds"])
        excl = int(r.get("dead_end", 0) or 0) == 1
        games[s] = {"blinds": b, "won": int(r["won"]), "excluded": excl, "group": group_of(b),
                    "shop_visits": int(r.get("shop_visits", 0) or 0)}
    # hands
    hands = defaultdict(list)                       # (seed, blind_no) -> [(type, chips, mult, total)]
    for r in rows(os.path.join(d, "hands.csv")):
        if int(r["null"]):
            continue
        hands[(int(r["seed"]), int(r["blind_no"]))].append(
            (r["hand_type"], fnum(r["chips"]), fnum(r["mult"]), fnum(r["total"])))
    # events -> visits
    ev_by_seed = defaultdict(list)
    for r in rows(os.path.join(d, "events.csv")):
        ev_by_seed[int(r["seed"])].append(r)
    visit_info = {}                                 # seed -> list per visit (1-based index = list index + 1)
    vcheck = Counter()
    for s, evs in ev_by_seed.items():
        vis, cur = [], {"ante": None, "planets": Counter(), "black_hole": 0, "tarots": 0, "joker_buys": 0,
                        "joker_sells": 0, "rerolls": 0, "planet_buys": 0}
        for r in evs:
            act, key, st = r["action"], r["key"], r["set"]
            cur["ante"] = int(r["ante"])
            if act == "UseConsumable" and st == "Planet" or act == "PickPackCard" and st == "Planet":
                cur["planets"][PLANET.get(key, key)] += 1
            if act == "PickPackCard" and key == "c_black_hole":
                cur["black_hole"] += 1
            if act == "UseConsumable" and st == "Tarot":
                cur["tarots"] += 1
            if st == "Joker" and act in ("BuyCard", "PickPackCard"):
                cur["joker_buys"] += 1
            if act == "SellJoker":
                cur["joker_sells"] += 1
            if act == "Reroll":
                cur["rerolls"] += 1
            if act == "BuyCard" and st == "Planet":
                cur["planet_buys"] += 1
            if act == "NextRound":
                vis.append(cur)
                cur = {"ante": None, "planets": Counter(), "black_hole": 0, "tarots": 0, "joker_buys": 0,
                       "joker_sells": 0, "rerolls": 0, "planet_buys": 0}
        if cur["ante"] is not None:
            vcheck["trailing_events_after_last_NextRound"] += 1
        visit_info[s] = vis
    for s, g in games.items():
        n = len(visit_info.get(s, []))
        vcheck["games"] += 1
        vcheck["visits_eq_shop_visits" if n == g["shop_visits"] else "visits_ne_shop_visits"] += 1
    hand_uses = defaultdict(list)                   # seed -> [(ante, planet hand type)]
    hp = os.path.join(d, "hand_events.csv")
    if rf.exists(hp):
        for r in rows(hp):
            if r["action"] == "UseConsumable":
                if r["key"] in PLANET:
                    hand_uses[int(r["seed"])].append((int(r["ante"]), PLANET[r["key"]]))
                vcheck["hand_phase_use_" + (r["key"] if r["key"] in PLANET or r["key"] == "c_black_hole" else "other")] += 1
    # AO firings (validation of the visit index and of S)
    fir = {}
    for r in rows(os.path.join(d, "ao_firings.csv")):
        fir[(int(r["seed"]), int(r["visit"]))] = r          # the last firing of a visit wins
    for (s, v), r in fir.items():
        vis = visit_info.get(s, [])
        if v <= len(vis) and vis[v - 1]["ante"] is not None:
            vcheck["firing_ante_eq" if vis[v - 1]["ante"] == int(r["ante"]) else "firing_ante_ne"] += 1
        else:
            vcheck["firing_visit_missing"] += 1
    # blinds
    blinds = {}
    for r in rows(blinds_path(d)):
        s, bno = int(r["seed"]), int(r["blind_no"])
        rec = {k: r[k] for k in ("ante", "slot", "blind_key", "target", "entry_dollars", "entry_hands_left", "outcome",
                                 "chips", "hands_played", "n_jokers_entry")}
        rec["ante"], rec["target"] = int(rec["ante"]), fnum(rec["target"])
        rec["entry_dollars"], rec["n_jokers_entry"] = int(rec["entry_dollars"]), int(rec["n_jokers_entry"])
        rec["entry_hands_left"], rec["chips"] = int(rec["entry_hands_left"]), fnum(rec["chips"] or 0)
        if with_detail and rec["ante"] in (5, 6) and rec["slot"] in ("Small", "Boss"):
            rec["entry_board"] = json.loads(r["entry_board"])
        blinds[(s, bno)] = rec
    return {"dir": d, "games": games, "hands": hands, "visits": visit_info, "hand_uses": hand_uses, "fir": fir,
            "blinds": blinds, "vcheck": vcheck}


def snapshot(cell: dict, seed: int, bno: int) -> dict:
    """Board features at the entry of blind `bno` of game `seed`."""
    b = cell["blinds"][(seed, bno)]
    board = b["entry_board"]
    vis = cell["visits"].get(seed, [])[: bno - 1]           # shop visits before this blind
    played = Counter()
    for k in range(1, bno):
        for h in cell["hands"].get((seed, k), []):
            played[h[0]] += 1
    tarots = sum(v["tarots"] for v in vis)
    ctx = jor.Ctx(n_jokers=len(board), dollars=b["entry_dollars"], n_playing=52, tarots=tarots,
                  max_played=max(played.values()) if played else 0)
    order = [jor.classify({"center": c["key"], "edition": c.get("edition") or "", "sort_id": i,
                           "ability": c.get("ability") or {}, "stickers": c.get("stickers") or {}}, ctx)
             for i, c in enumerate(board)]
    keys = [c["key"] for c in board]
    eds = Counter((c.get("edition") or "") for c in board)
    levels = Counter()
    bh = 0
    for v in vis:
        levels.update(v["planets"])
        bh += v["black_hole"]
    for a, ht in cell["hand_uses"].get(seed, []):
        if a < b["ante"]:
            levels[ht] += 1
    main = played.most_common(1)[0][0] if played else ""
    return {
        "nj": len(board), "dollars": b["entry_dollars"], "keys": keys,
        "ao_x": sum(k in AO_X for k in keys), "ao_plus": sum(k in AO_PLUS or k in AO_BOTH for k in keys),
        "r15_x": sum(k in R15_X for k in keys), "any_x": sum(k in AO_X or k in R15_X or k in AO_BOTH for k in keys),
        "x_gt1": sum(1 for j in order if j.kind in ("x", "both") and j.x > 1), "poly": eds["polychrome"],
        "holo": eds["holo"], "foil": eds["foil"],
        "chips": sum(k in CHIPS for k in keys), "econ": sum(k in ECON for k in keys),
        "scaling": sum(k in SCALING for k in keys), "decay": sum(k in DECAY for k in keys),
        "copy": sum(k in jor.COPIERS for k in keys), "neutral": sum(1 for j in order if not j.kind),
        "S": float(jor.surrogate(order)), "unreadable": sum(j.unreadable for j in order),
        "main": main, "main_level": 1 + levels[main] + bh if main else 0, "levelups": sum(levels.values()) + bh,
        "planet_buys": sum(v["planet_buys"] for v in vis), "joker_buys": sum(v["joker_buys"] for v in vis),
        "joker_sells": sum(v["joker_sells"] for v in vis), "rerolls": sum(v["rerolls"] for v in vis),
        "has_space_or_burnt": int(any(k in ("j_space", "j_burnt") for k in keys)),
    }


def index_blinds(cell: dict) -> dict:
    idx = {}
    for (s, bno), b in cell["blinds"].items():
        idx[(s, b["ante"], b["slot"])] = bno
    return idx


# ------------------------------------------------------------------------------------------------ output helpers
class Out:
    def __init__(self):
        self.lines, self.data = [], {}

    def p(self, *a):
        self.lines.append(" ".join(str(x) for x in a))

    def h(self, t):
        self.p("")
        self.p("=" * 8, t)


def fmt(x, nd=3):
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


FEATS = ("nj", "dollars", "ao_x", "r15_x", "any_x", "x_gt1", "poly", "holo", "foil", "ao_plus", "chips", "econ",
         "scaling", "decay", "copy", "neutral", "S", "main_level", "levelups", "planet_buys", "joker_buys",
         "joker_sells", "rerolls")
SHARES = (("any xMult key (AO-x | R15-x | both)", lambda f: f["any_x"] >= 1),
          ("AO-x key held", lambda f: f["ao_x"] >= 1), ("R15-x key held", lambda f: f["r15_x"] >= 1),
          ("an xMult joker with stored x > 1 (AO table)", lambda f: f["x_gt1"] >= 1),
          ("x>1 joker or polychrome", lambda f: f["x_gt1"] + f["poly"] >= 1),
          ("5+ jokers", lambda f: f["nj"] >= 5), ("<= 3 jokers", lambda f: f["nj"] <= 3),
          ("main hand level 1 (reconstructed)", lambda f: f["main_level"] == 1),
          ("no Planet bought or picked before", lambda f: f["levelups"] == 0),
          ("free slot (<5 jokers) and $>=10", lambda f: f["nj"] < 5 and f["dollars"] >= 10),
          ("holds a decaying joker", lambda f: f["decay"] >= 1), ("holds an econ joker", lambda f: f["econ"] >= 1),
          ("Space Joker or Burnt Joker held (level source not counted)", lambda f: f["has_space_or_burnt"] == 1))


def feat_table(o: Out, title: str, by_group: dict, groups=GROUPS):
    o.p(title)
    o.p("  n:", "  ".join(f"{g}={len(by_group.get(g, []))}" for g in groups))
    o.p(f"  {'feature':<44}" + "".join(f"{g:>12}" for g in groups) + "   (mean; S and dollars also median)")
    for ft in FEATS:
        vals = [mean([f[ft] for f in by_group.get(g, [])]) for g in groups]
        extra = ""
        if ft in ("S", "dollars", "nj"):
            extra = "   median " + " / ".join(fmt(med([f[ft] for f in by_group.get(g, [])]), 1) for g in groups)
        o.p(f"  {ft:<44}" + "".join(f"{fmt(v):>12}" for v in vals) + extra)
    for name, pred in SHARES:
        vals = []
        for g in groups:
            fs = by_group.get(g, [])
            vals.append(f"{sum(1 for f in fs if pred(f))}/{len(fs)}={sum(1 for f in fs if pred(f)) / max(1, len(fs)):.3f}")
        o.p(f"  share {name:<38}" + "".join(f"{v:>20}" for v in vals))


def key_table(o: Out, by_group: dict, a: str, b: str, min_n: int = 150, top: int = 18):
    na, nb = len(by_group[a]), len(by_group[b])
    ca, cb = Counter(), Counter()
    for f in by_group[a]:
        ca.update(set(f["keys"]))
    for f in by_group[b]:
        cb.update(set(f["keys"]))
    res = []
    for k in set(ca) | set(cb):
        if ca[k] + cb[k] < min_n:
            continue
        sa, sb = ca[k] / na, cb[k] / nb
        cls = ("AO-x" if k in AO_X else "AO-plus" if k in AO_PLUS else "AO-both" if k in AO_BOTH else "copy" if k in jor.COPIERS else "") + \
              ("/R15-x" if k in R15_X else "") + ("/chips" if k in CHIPS else "") + ("/econ" if k in ECON else "") + \
              ("/scaling" if k in SCALING else "") + ("/decay" if k in DECAY else "")
        res.append((sb / sa if sa else float("inf"), k, ca[k], cb[k], sa, sb, cls.strip("/")))
    res.sort()
    o.p(f"  boards holding the key: {a} n={na} vs {b} n={nb}; keys with >= {min_n} holders; ratio = share {b} / share {a}")
    o.p("  most over-represented in", b)
    for r in res[::-1][:top]:
        o.p(f"    {r[1]:<22} {a} {r[2]:>5} ({r[4]:.3f})  {b} {r[3]:>5} ({r[5]:.3f})  ratio {r[0]:.2f}  [{r[6]}]")
    o.p("  most under-represented in", b)
    for r in res[:top]:
        o.p(f"    {r[1]:<22} {a} {r[2]:>5} ({r[4]:.3f})  {b} {r[3]:>5} ({r[5]:.3f})  ratio {r[0]:.2f}  [{r[6]}]")


# ------------------------------------------------------------------------------------------------ main analysis
def analyse_board_cells(o: Out, cells: list, label: str, src: str, per_copy: bool, deal_luck: bool):
    o.h(f"{label}: source {src}")
    o.p(f"cells: {len(cells)}; games per cell: " + " ".join(str(len(c['games'])) for c in cells))
    vc = Counter()
    for c in cells:
        vc.update(c["vcheck"])
    o.p("visit index checks (events NextRound count vs runs.csv shop_visits; ao_firings ante vs the visit's event ante):",
        dict(sorted(vc.items())))
    gc = Counter()
    for c in cells:
        for g in c["games"].values():
            gc["excluded_dead_end" if g["excluded"] else g["group"]] += 1
    o.p("games by group (blinds beaten: die5 12-14, die6 15-17, deep 18+):", dict(sorted(gc.items())))
    # S validation: entry board of blind v+1 vs AO s_after at visit v (same keys only)
    sv = Counter()
    sdiff = []
    for c in cells:
        for (s, v), r in c["fir"].items():
            bno = v + 1
            b = c["blinds"].get((s, bno))
            if not b or "entry_board" not in b:
                continue
            keys = " ".join(x["key"] for x in b["entry_board"])
            if keys != " ".join(x.split("/")[0] for x in r["board_after"].split()):   # board_after: key/edition
                sv["keys_differ"] += 1
                continue
            f = snapshot(c, s, bno)
            d = f["S"] - fnum(r["s_after"])
            sv["S_equal" if abs(d) < 1e-9 else "S_differ"] += 1
            if abs(d) >= 1e-9:
                sdiff.append((abs(d), " ".join(sorted(set(f["keys"]) & {"j_abstract", "j_erosion", "j_steel_joker",
                                                                          "j_supernova", "j_bootstraps",
                                                                          "j_fortune_teller"}))))
    o.p("board S check (entry board of blind v+1 vs ao_firings s_after at visit v, Ante 5-6 Small/Boss rows):",
        dict(sv), "; differing rows holding a ctx-dependent key:",
        sum(1 for d, k in sdiff if k), "of", len(sdiff))
    # snapshots
    snaps = {}       # (ante, slot) -> group -> [feat]
    snaps_cell = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for c in cells:
        idx = index_blinds(c)
        for s, g in c["games"].items():
            if g["excluded"] or g["group"] == "early":
                continue
            for ante in (5, 6):
                for slot in ("Small", "Boss"):
                    bno = idx.get((s, ante, slot))
                    if bno is None or "entry_board" not in c["blinds"][(s, bno)]:
                        continue
                    if ante == 6 and g["group"] == "die5":
                        continue
                    f = snapshot(c, s, bno)
                    f["seed"], f["cell"] = s, os.path.basename(c["dir"])
                    snaps.setdefault((ante, slot), defaultdict(list))[g["group"]].append(f)
                    snaps_cell[(ante, slot)][f["cell"]][g["group"]].append(f)
    for (ante, slot) in ((5, "Small"), (5, "Boss"), (6, "Small"), (6, "Boss")):
        bg = snaps[(ante, slot)]
        groups = GROUPS if ante == 5 else ("die6", "deep")
        o.h(f"{label} Q1 board at entry of Ante {ante} {slot} (entry_board, entry_dollars)")
        feat_table(o, f"groups by how far the game went; {label}", bg, groups)
        o.h(f"{label} Q1 keys at Ante {ante} {slot}: die{ante} vs deep")
        key_table(o, bg, f"die{ante}", "deep", min_n=150 if len(cells) > 6 else 40)
    # hand types at ante A
    for ante in (5, 6):
        o.h(f"{label} Q1 hand types played in Ante {ante} blinds (hands.csv, null=0 rows)")
        for gname in ("die5", "die6", "deep") if ante == 5 else ("die6", "deep"):
            types = defaultdict(list)
            for c in cells:
                for (s, bno), hs in c["hands"].items():
                    g = c["games"].get(s)
                    if not g or g["excluded"] or g["group"] != gname or c["blinds"].get((s, bno), {}).get("ante") != ante:
                        continue
                    for h in hs:
                        types[h[0]].append(h)
            n = sum(len(v) for v in types.values())
            o.p(f"  {gname}: {n} hands")
            for t, hs in sorted(types.items(), key=lambda kv: -len(kv[1]))[:8]:
                o.p(f"    {t:<16} share {len(hs) / n:.3f}  median chips {med([h[1] for h in hs]):.0f}  "
                    f"mult {med([h[2] for h in hs]):.1f}  total {med([h[3] for h in hs]):.0f}")
    # main hand type and its level
    o.h(f"{label} Q2 main hand type (most played before the snapshot) and its reconstructed level, Ante 5 Small entry")
    bg = snaps[(5, "Small")]
    for gname in GROUPS:
        fs = bg[gname]
        mains = Counter(f["main"] for f in fs)
        lv = Counter(min(f["main_level"], 5) for f in fs)
        o.p(f"  {gname} n={len(fs)} main: " + ", ".join(f"{k} {v / len(fs):.3f}" for k, v in mains.most_common(5)))
        o.p(f"    main level (5 = 5+): " + ", ".join(f"L{k} {v / len(fs):.3f}" for k, v in sorted(lv.items())) +
            f"; mean {mean([f['main_level'] for f in fs]):.2f}; level-ups total mean {mean([f['levelups'] for f in fs]):.2f}")
        for mt in ("Pair", "Two Pair", "High Card"):
            sub = [f for f in fs if f["main"] == mt]
            if sub:
                o.p(f"    main={mt:<10} n={len(sub):>5} mean level {mean([f['main_level'] for f in sub]):.2f}  "
                    f"level 1 share {sum(f['main_level'] == 1 for f in sub) / len(sub):.3f}")
    # per copy
    if per_copy:
        for (ante, slot) in ((5, "Small"), (6, "Small")):
            o.h(f"{label} per copy, Ante {ante} {slot} entry: die{ante} vs deep (sign count over copies)")
            metrics = (("share any xMult key", lambda fs: mean([f["any_x"] >= 1 for f in fs])),
                       ("share x>1 or poly", lambda fs: mean([f["x_gt1"] + f["poly"] >= 1 for f in fs])),
                       ("mean jokers", lambda fs: mean([f["nj"] for f in fs])),
                       ("median dollars", lambda fs: med([f["dollars"] for f in fs])),
                       ("median S", lambda fs: med([f["S"] for f in fs])),
                       ("mean main level", lambda fs: mean([f["main_level"] for f in fs])),
                       ("share econ joker", lambda fs: mean([f["econ"] >= 1 for f in fs])),
                       ("mean chips jokers", lambda fs: mean([f["chips"] for f in fs])))
            o.p("  " + f"{'cell':<26}{'n die/deep':>12}" + "".join(f"{m[0][:18]:>22}" for m in metrics))
            signs = Counter()
            for cell, bgc in sorted(snaps_cell[(ante, slot)].items()):
                a, b = bgc[f"die{ante}"], bgc["deep"]
                if not a or not b:
                    continue
                cols = []
                for name, fn in metrics:
                    va, vb = fn(a), fn(b)
                    signs[(name, "deep>die" if vb > va else "deep<die" if vb < va else "equal")] += 1
                    cols.append(f"{va:.2f}->{vb:.2f}")
                o.p(f"  {cell:<26}{len(a):>5}/{len(b):<6}" + "".join(f"{c_:>22}" for c_ in cols))
            o.p("  sign counts:", {f"{k[0]}: {k[1]}": v for k, v in sorted(signs.items())})
    # deal luck and within-deal contrast
    if deal_luck:
        o.h(f"{label} deal luck: per deal, how many of the {len(cells)} copies reach Ante 7+")
        deep_by_deal = Counter()
        seeds = set()
        for c in cells:
            for s, g in c["games"].items():
                seeds.add(s)
                deep_by_deal[s] += g["group"] == "deep"
        hist = Counter(deep_by_deal[s] for s in seeds)
        o.p("  copies deep per deal -> deals:", dict(sorted(hist.items())))
        tot_deep = sum(deep_by_deal.values())
        for thr in (1, 6, 12, 18):
            sh = sum(v for v in deep_by_deal.values() if v >= thr) / tot_deep
            o.p(f"  share of deep games on deals where >= {thr} copies go deep: {sh:.3f}")
        o.p(f"  deals with 0 deep copies: {hist[0]}; deep games total {tot_deep}")
        # within deal: Ante 5 Small, deep copies vs die5 copies on the same deal
        bg = snaps[(5, "Small")]
        by_deal = defaultdict(lambda: defaultdict(list))
        for gname in ("die5", "deep"):
            for f in bg[gname]:
                by_deal[f["seed"]][gname].append(f)
        o.h(f"{label} within-deal contrast at Ante 5 Small entry (deals with >= 1 deep and >= 1 die5 copy)")
        for name, fn in (("any xMult key", lambda f: float(f["any_x"] >= 1)),
                         ("x>1 or poly", lambda f: float(f["x_gt1"] + f["poly"] >= 1)),
                         ("jokers", lambda f: float(f["nj"])), ("dollars", lambda f: float(f["dollars"])),
                         ("S", lambda f: f["S"]), ("main level", lambda f: float(f["main_level"])),
                         ("level-ups", lambda f: float(f["levelups"])), ("econ jokers", lambda f: float(f["econ"])),
                         ("chips jokers", lambda f: float(f["chips"])), ("AO-plus jokers", lambda f: float(f["ao_plus"]))):
            diffs = [mean([fn(f) for f in v["deep"]]) - mean([fn(f) for f in v["die5"]])
                     for v in by_deal.values() if v["deep"] and v["die5"]]
            sd = statistics.pstdev(diffs) if len(diffs) > 1 else float("nan")
            pooled = mean([fn(f) for f in bg["deep"]]) - mean([fn(f) for f in bg["die5"]])
            o.p(f"  {name:<16} deals {len(diffs)}  mean within-deal diff (deep - die5) {mean(diffs):+.3f} "
                f"(+/- {1.96 * sd / max(1, len(diffs)) ** 0.5:.3f})  pooled diff {pooled:+.3f}")
    return snaps


KEY_DEAL_KEYS = ("j_cavendish", "j_stuntman", "j_bull", "j_bootstraps", "j_trousers", "j_green_joker", "j_banner",
                 "j_card_sharp", "j_duo", "j_ramen", "j_abstract", "j_selzer", "j_devious", "j_onyx_agate",
                 "j_brainstorm", "j_even_steven", "j_crazy", "j_popcorn", "j_ice_cream", "j_mad", "j_odd_todd",
                 "j_hanging_chad", "j_smiley")


def key_deals(o: Out, snaps: dict, label: str):
    """Appendix: per key at Ante 5 Small entry (die5 + die6 + deep boards), distinct deals, and the deep rate of holders
    vs non-holders on the same deal (deals where the key is on >= 1 board and missing from >= 1 board)."""
    o.h(f"{label} APPENDIX keys at Ante 5 Small entry: distinct deals, and the deep rate of holders vs non-holders "
        f"on the same deal (all three groups; deep = reached Ante 7)")
    allf = [f for g in GROUPS for f in snaps[(5, "Small")][g]]
    deep_of = {}
    for g in GROUPS:
        for f in snaps[(5, "Small")][g]:
            deep_of[id(f)] = g == "deep"
    by_deal = defaultdict(list)
    for f in allf:
        by_deal[f["seed"]].append(f)
    o.p(f"  boards {len(allf)} on {len(by_deal)} deals")
    for k in KEY_DEAL_KEYS:
        hold = [f for f in allf if k in f["keys"]]
        deals = {f["seed"] for f in hold}
        dd = {f["seed"] for f in hold if deep_of[id(f)]}
        diffs = []
        for s, fs in by_deal.items():
            h = [deep_of[id(f)] for f in fs if k in f["keys"]]
            n = [deep_of[id(f)] for f in fs if k not in f["keys"]]
            if h and n:
                diffs.append(mean(h) - mean(n))
        sd = statistics.pstdev(diffs) if len(diffs) > 1 else float("nan")
        pooled = mean([deep_of[id(f)] for f in hold]) - mean([deep_of[id(f)] for f in allf if k not in f["keys"]])
        o.p(f"  {k:<18} boards {len(hold):>5} deals {len(deals):>4} (deals with a deep holder {len(dd):>4}); "
            f"deep rate holders - non-holders: pooled {pooled:+.3f}, same deal {mean(diffs):+.3f} "
            f"(+/- {1.96 * sd / max(1, len(diffs)) ** 0.5:.3f}, {len(diffs)} deals)")


def analyse_scaling(o: Out, cells: list, label: str):
    o.h(f"{label} Q3 per-hand score by ante, cohort = games that reached Ante 6 (blinds >= 15); die6 vs deep")
    for gname in ("die6", "deep"):
        per_ante = {a: [] for a in ANTES}
        best = {a: [] for a in ANTES}
        pooled = {a: [] for a in ANTES}
        targets = {a: defaultdict(list) for a in ANTES}
        factor = {a: [] for a in ANTES}
        frac = {a: [] for a in ANTES}
        for c in cells:
            for s, g in c["games"].items():
                if g["excluded"] or g["group"] != gname:
                    continue
                for a in ANTES:
                    tot, mx = [], []
                    for slot in ("Small", "Big", "Boss"):
                        bno = None
                        for k in range(3 * (a - 1) - 1, 3 * a + 3):
                            b = c["blinds"].get((s, k))
                            if b and b["ante"] == a and b["slot"] == slot:
                                bno = k
                                break
                        if bno is None:
                            continue
                        b = c["blinds"][(s, bno)]
                        hs = c["hands"].get((s, bno), [])
                        targets[a][slot].append(b["target"])
                        if hs:
                            tot.extend(h[3] for h in hs)
                            mx.append(max(h[3] for h in hs))
                            if slot == "Boss":
                                mh = mean([h[3] for h in hs])
                                if mh > 0 and b["entry_hands_left"] > 0:
                                    factor[a].append(b["target"] / b["entry_hands_left"] / mh)
                                frac[a].append(b["chips"] / b["target"])
                    if tot:
                        per_ante[a].append(med(tot))
                        best[a].append(med(mx))
                        pooled[a].extend(tot)
        o.p(f"  {gname}: games {len(per_ante[4])}")
        for a in ANTES:
            o.p(f"    Ante {a}: median of per-game median hand {med(per_ante[a]):.0f}; pooled median hand "
                f"{med(pooled[a]):.0f} (q25 {q(pooled[a], .25):.0f}, q75 {q(pooled[a], .75):.0f}); median best hand per "
                f"blind {med(best[a]):.0f}; median target Small/Big/Boss "
                f"{med(targets[a]['Small']):.0f}/{med(targets[a]['Big']):.0f}/{med(targets[a]['Boss']):.0f}; Boss "
                f"per-hand factor (target / entry hands / mean hand) median {med(factor[a]):.2f}; Boss chips/target "
                f"median {med(frac[a]):.2f}")
        g46 = med(per_ante[6]) / med(per_ante[4]) if per_ante[4] else float("nan")
        t46 = med(targets[6]["Small"]) / med(targets[4]["Small"]) if targets[4]["Small"] else float("nan")
        o.p(f"    growth Ante 4 -> 6: median hand x{g46:.2f}; Small target x{t46:.2f}")
    o.h(f"{label} Q3b per-hand score Ante 4 -> 5, cohort = games that reached Ante 5 (blinds >= 12): die5 / die6 / deep")
    for gname in GROUPS:
        per = {4: [], 5: []}
        for c in cells:
            for s, g in c["games"].items():
                if g["excluded"] or g["group"] != gname:
                    continue
                for a in (4, 5):
                    tot = []
                    for k in range(3 * (a - 1) + 1, 3 * a + 1):
                        b = c["blinds"].get((s, k))
                        if b and b["ante"] == a:
                            tot.extend(h[3] for h in c["hands"].get((s, k), []))
                    if tot:
                        per[a].append(med(tot))
        o.p(f"  {gname}: games {len(per[4])}; median per-game median hand Ante 4 {med(per[4]):.0f}, Ante 5 "
            f"{med(per[5]):.0f}; growth x{med(per[5]) / med(per[4]):.2f}")


def analyse_933(o: Out):
    for arm in ("AO", "LH2AO"):
        bp = sorted(glob.glob(os.path.join(ROOT, SRC933.format(arm=arm, kind="blinds"))))
        rp = sorted(glob.glob(os.path.join(ROOT, SRC933.format(arm=arm, kind="runs"))))
        o.h(f"933000 {arm}: source {SRC933.format(arm=arm, kind='blinds|runs')} ({len(bp)} + {len(rp)} files; no boards)")
        by = {(5, "Small"): defaultdict(list), (6, "Small"): defaultdict(list), (5, "Boss"): defaultdict(list),
              (6, "Boss"): defaultdict(list)}
        gc = Counter()
        for b_, r_ in zip(bp, rp):
            games = {}
            for r in rows(r_):
                g = group_of(int(r["blinds"]))
                if int(r.get("dead_end", 0) or 0):
                    g = "excluded"
                games[int(r["seed"])] = g
                gc[g] += 1
            for r in rows(b_):
                key = (int(r["ante"]), r["slot"])
                g = games.get(int(r["seed"]))
                if key in by and g in GROUPS:
                    by[key][g].append((int(r["n_jokers_entry"]), int(r["entry_dollars"])))
        o.p("  games by group:", dict(sorted(gc.items())))
        for key, bg in by.items():
            o.p(f"  Ante {key[0]} {key[1]} entry: " + "; ".join(
                f"{g} n={len(v)} mean jokers {mean([x[0] for x in v]):.2f} share 5+ {mean([x[0] >= 5 for x in v]):.3f} "
                f"median $ {med([x[1] for x in v]):.0f}" for g, v in bg.items() if v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    o = Out()
    o.p("shop20 board facts (scripts/shop20_board_facts.py). Class tables: AO-x", len(AO_X), "keys, AO-plus",
        len(AO_PLUS), ", AO-both", len(AO_BOTH), ", R15-x", len(R15_X), ", own CHIPS", len(CHIPS), "ECON", len(ECON),
        "SCALING", len(SCALING), "DECAY", len(DECAY))
    o.p("R15-x not in AO-x:", sorted(R15_X - AO_X), "; AO-x not in R15-x:", sorted(AO_X - R15_X))
    dirs = sorted(glob.glob(os.path.join(ROOT, SRC950)))
    cells = [load_cell(d) for d in dirs]
    snaps950 = analyse_board_cells(o, cells, "950000 (24 copies, AO)", SRC950, per_copy=True, deal_luck=True)
    analyse_scaling(o, cells, "950000 (24 copies, AO)")
    del cells
    for arm in ("AO", "LH2AO"):
        src = SRC910.format(arm=arm)
        cells = [load_cell(d) for d in sorted(glob.glob(os.path.join(ROOT, src)))]
        analyse_board_cells(o, cells, f"910000 shop13c {arm}", src, per_copy=True, deal_luck=False)
        analyse_scaling(o, cells, f"910000 shop13c {arm}")
        del cells
    analyse_933(o)
    key_deals(o, snaps950, "950000 (24 copies, AO)")      # appended last so earlier line numbers stay put
    with open(os.path.join(args.out, "board.txt"), "w") as fh:
        fh.write("\n".join(o.lines) + "\n")
    print("ALLDONE")


if __name__ == "__main__":
    main()
