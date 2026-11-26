"""shop20 facts: does hand-play SEARCH have more to give above LH v2, or is BOARD STRENGTH the limiter? Analysis only;
plays nothing, trains nothing, never calls git. Run on the Mac (notes/decisions/rust_port/shop20/facts/facts.md).

    shop20_facts.py records --csv-root data/shop17_confirm910000/shop_baseline --results930 R.json --out-json J
    shop20_facts.py shadow  --dirs L/s1 L/s2 L/s3 --out-json J
    shop20_facts.py arms    --results R1.json R2.json ... --out-json J [--ref LH2AO] [--base AO]
    shop20_facts.py export  --results R1.json ... --out-dir D     (slim gzipped CSVs per cell, for git)

**records** (Part A1-A3, no games): the fixed shop13c finals (+ov2), arms AO and LH2AO, on block 910000-910299 (the
recorded CSVs) and block 930000-930149 (shop18's facts arms results.json). Per copy and pooled:
- A1: the first blind where the paired games' outcomes differ (by ante, slot, boss key; with the net blinds of those
  deals); clear rate per blind reached, Antes 5-8 by slot, and Boss clear rates by key.
- A2: lost blinds with >= 1 discard unused; shortfall chips / target and the per-hand factor (target / entry hands over
  the blind's mean hand score); in LH2AO's lost blinds from Ante 5, what LH did (searched, no discard left, stepped
  aside).
- A3: LH's seconds by decision class. A decision is `clear` (LH played and the hand recorded at step + 1 reached the
  need: the best play cleared, no search), `nodisc` (no discard left, no search) or `search`; checked against the
  seconds (a no-search decision under 0.05 s, a search over it). Seconds per game by ante, and the time of cheaper
  variants (Boss blinds only; searches only; the Ante 4 decisions LH would add, priced at Ante 5's per-decision cost).

**shadow** (A4): AOS shadow labels (lh_teacher.py record --arm AOS; shop13c_s1-s3 on 941000-943599): the network's
choice against LH's by ante and by the blind's fate (lost = the blind index `blinds + 1`, asserted from (ante, slot));
with and without tie / hopeless labels; the kind pairs where they differ; LH's best searched value (its own estimate of
the clear chance) at the first decision of lost and beaten blinds.

**arms** (Part B readout): any results.json files of rust_shop_panel.py; per arm against `--ref` and `--base`, paired by
deal on the deals both played (copies-mean per deal, 1.96 sd / sqrt(n)); clear rate per blind reached by ante and slot;
lost-blind shortfall; LH seconds per game; the draw check counters; the prefix identity (every blind row before the
arm's start ante equal to `--base`'s).

Refused: the panel 100000-100299 is never read.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import statistics as stx
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402

csv.field_size_limit(sys.maxsize)
SLOTS = ("Small", "Big", "Boss")
PANEL = range(100000, 100300)
NO_SEARCH_S = 0.05


class Refused(Exception):
    pass


def num(x):
    if isinstance(x, (int, float)):
        return x
    try:
        return int(x)
    except (TypeError, ValueError):
        return float(x)


def slot_of_key(key: str) -> str:
    return {"bl_small": "Small", "bl_big": "Big"}.get(key, "Boss")


def blind_index(ante: int, slot: str) -> int:
    return (int(ante) - 1) * 3 + SLOTS.index(slot) + 1


def q(xs, ps=(0.25, 0.5, 0.75)):
    xs = sorted(xs)
    if not xs:
        return [None] * len(ps)
    out = []
    for p in ps:
        i = p * (len(xs) - 1)
        lo, hi = math.floor(i), math.ceil(i)
        out.append(round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 4))
    return out


def hw(xs):
    return round(1.96 * stx.stdev(xs) / math.sqrt(len(xs)), 4) if len(xs) > 1 else None


# ------------------------------------------------------------------------------------------------ loading
BLIND_INT = ("seed", "blind_no", "ante", "target", "chips", "entry_hands_left", "entry_discards_left", "hands_played",
             "hands_left", "discards_used", "discards_left", "entry_step", "end_step")


def norm_blind(b: dict) -> dict:
    out = {k: num(b[k]) for k in BLIND_INT}
    out.update(slot=b["slot"], blind_key=b["blind_key"], outcome=b["outcome"])
    return out


def norm_hand(h: dict) -> dict:
    return {"seed": num(h["seed"]), "blind_no": num(h["blind_no"]), "ante": num(h["ante"]), "step": num(h["step"]),
            "total": num(h["total"])}


def norm_lh(r: dict) -> dict:
    out = {k: num(r[k]) for k in ("seed", "step", "k", "ante", "net_type", "lh_type", "changed", "need", "hands_left",
                                  "discards_left", "seeds", "seconds")}
    out["blind_key"] = r["blind_key"]
    for k in ("best_value", "best_score"):           # shop20 variant arms only
        out[k] = float(r[k]) if r.get(k) not in (None, "") else None
    return out


def make_games(rows, blinds, hands, lh):
    g = {}
    for r in rows:
        s = int(num(r["seed"]))
        if s in PANEL:
            raise Refused(f"panel deal {s}")
        g[s] = {"run": r, "blinds": [], "hands": [], "lh": []}
    for b in blinds:
        g[int(num(b["seed"]))]["blinds"].append(norm_blind(b))
    for h in hands:
        g[int(num(h["seed"]))]["hands"].append(norm_hand(h))
    for x in lh:
        g[int(num(x["seed"]))]["lh"].append(norm_lh(x))
    for v in g.values():
        v["blinds"].sort(key=lambda b: b["blind_no"])
        v["n"] = int(num(v["run"]["blinds"]))
        v["won"] = int(num(v["run"]["won"]))
    return g


def read_csv(p: Path):
    if not rf.exists(p):
        return []
    with rf.open_text(p, newline="") as f:
        return list(csv.DictReader(f))


def load_csv_cell(folder: Path):
    return make_games(read_csv(folder / "runs.csv"), read_csv(folder / "blinds.csv"), read_csv(folder / "hands.csv"),
                      read_csv(folder / "lh_decisions.csv"))


def load_results(paths):
    """{(copy, arm): games} from results.json files; copy = the agent's 'sK'."""
    cells, meta = {}, {}
    for p in paths:
        data = json.loads(Path(p).read_text())
        for r in data["results"]:
            copy = r["agent"].split("+")[0].rsplit("_", 1)[1]
            key = (copy, r["arm"])
            if key in cells:
                raise Refused(f"duplicate cell {key} ({p})")
            cells[key] = make_games(r["rows"], r["blinds"], r["hands"], r.get("lh_log") or [])
            meta[key] = {"file": str(p), "model_sha256": r["identity"]["model_sha256"], "lh": r["identity"].get("lh"),
                         "ao": r["identity"].get("ao"), "seconds": r.get("seconds")}   # the cell's summed game seconds
    return cells, meta


# ------------------------------------------------------------------------------------------------ A1
def first_diff(ga: dict, gb: dict):
    """(blind row of b at the first blind index where the outcomes differ, a's outcome) or None (same games' fate)."""
    ba = {b["blind_no"]: b for b in ga["blinds"]}
    bb = {b["blind_no"]: b for b in gb["blinds"]}
    for i in range(1, 25):
        x, y = ba.get(i), bb.get(i)
        if x is None and y is None:
            return None
        if x is None or y is None or x["outcome"] != y["outcome"]:
            return (y or x), (x["outcome"] if x else None), (y["outcome"] if y else None), (x or {}).get("blind_key")
    return None


def a1(cells, copies, arm_a="AO", arm_b="LH2AO"):
    out = {}
    pooled_where = collections.Counter()
    pooled_net = collections.Counter()
    pooled_dir = collections.Counter()
    boss_key_diff = 0
    for c in copies:
        A, B = cells[(c, arm_a)], cells[(c, arm_b)]
        assert set(A) == set(B), f"{c}: deals differ"
        where, net, dirc = collections.Counter(), collections.Counter(), collections.Counter()
        for s in sorted(A):
            fd = first_diff(A[s], B[s])
            d = B[s]["n"] - A[s]["n"]
            if fd is None:
                assert d == 0
                where["none"] += 1
                continue
            row, oa, ob, key_a = fd
            k = (row["ante"], row["slot"], row["blind_key"] if row["slot"] == "Boss" else "")
            boss_key_diff += int(key_a is not None and key_a != row["blind_key"])
            where[k] += 1
            net[k] += d
            dirc[(k, "LH later" if ob == "beaten" else "LH earlier")] += 1
        out[c] = {"where": where, "net": net, "dir": dirc}
        pooled_where.update(where)
        pooled_net.update(net)
        pooled_dir.update(dirc)
    # clear rate per blind reached
    clear = {}
    for arm in (arm_a, arm_b):
        for scope in list(copies) + ["pooled"]:
            cs = copies if scope == "pooled" else [scope]
            t = collections.Counter()
            for c in cs:
                for g in cells[(c, arm)].values():
                    for b in g["blinds"]:
                        if b["outcome"] not in ("beaten", "lost"):
                            continue
                        k = (b["ante"], b["slot"])
                        t[(k, "reached")] += 1
                        t[(k, "beaten")] += int(b["outcome"] == "beaten")
                        if b["slot"] == "Boss" and b["ante"] >= 5:
                            t[(("boss", b["blind_key"]), "reached")] += 1
                            t[(("boss", b["blind_key"]), "beaten")] += int(b["outcome"] == "beaten")
            clear[(arm, scope)] = t
    return {"per_copy": out, "where": pooled_where, "net": pooled_net, "dir": pooled_dir, "clear": clear,
            "boss_key_mismatch": boss_key_diff}


def mean_blinds(cells, copies, arm):
    return {c: round(stx.mean(g["n"] for g in cells[(c, arm)].values()), 4) for c in copies}


def paired(cells, copies, arm, ref, deals=None):
    """copies-mean per deal of arm - ref, on the deals every copy of both played (or `deals`)."""
    common = set.intersection(*[set(cells[(c, arm)]) & set(cells[(c, ref)]) for c in copies])
    if deals is not None:
        common &= set(deals)
    common = sorted(common)
    per_copy = {c: round(stx.mean(cells[(c, arm)][s]["n"] - cells[(c, ref)][s]["n"] for s in common), 4) for c in copies}
    xs = [stx.mean(cells[(c, arm)][s]["n"] - cells[(c, ref)][s]["n"] for c in copies) for s in common]
    return {"n_deals": len(common), "deals": f"{common[0]}-{common[-1]}" if common else "", "D": round(stx.mean(xs), 4),
            "hw95": hw(xs), "per_copy": per_copy}


# ------------------------------------------------------------------------------------------------ A2 / A3
def lost_blinds(g):
    return [b for b in g["blinds"] if b["outcome"] == "lost"]


def hand_factor(g, b):
    hs = [h["total"] for h in g["hands"] if h["blind_no"] == b["blind_no"]]
    if not hs or not b["entry_hands_left"] or stx.mean(hs) <= 0:
        return None
    return b["target"] / b["entry_hands_left"] / stx.mean(hs)


def classify(g):
    """LH decisions of one game with class clear / nodisc / search (module doc) and the blind they belong to."""
    by_step = {h["step"]: h for h in g["hands"]}
    blinds = g["blinds"]
    out = []
    for x in g["lh"]:
        b = next((b for b in blinds if b["entry_step"] <= x["step"] <= b["end_step"]), None)
        h = by_step.get(x["step"] + 1)
        if x["discards_left"] == 0:
            cls = "nodisc"
        elif x["lh_type"] == 0 and h is not None and h["total"] >= x["need"]:
            cls = "clear"
        else:
            cls = "search"
        out.append({**x, "cls": cls, "blind": b, "hand_missing": int(x["lh_type"] == 0 and h is None)})
    return out


def a2_a3(cells, copies, arms=("AO", "LH2AO")):
    res = {}
    for arm in arms:
        for scope in list(copies) + ["pooled"]:
            cs = copies if scope == "pooled" else [scope]
            lost, unused, short, fac, lost5, unused5, short5, fac5 = 0, 0, [], [], 0, 0, [], []
            needle = 0
            for c in cs:
                for g in cells[(c, arm)].values():
                    for b in lost_blinds(g):
                        lost += 1
                        unused += int(b["discards_left"] >= 1)
                        needle += int(b["blind_key"] == "bl_needle")
                        short.append(b["chips"] / b["target"])
                        f = hand_factor(g, b)
                        if f is not None:
                            fac.append(f)
                        if b["ante"] >= 5:
                            lost5 += 1
                            unused5 += int(b["discards_left"] >= 1)
                            short5.append(b["chips"] / b["target"])
                            if f is not None:
                                fac5.append(f)
            res[(arm, scope)] = {"lost": lost, "unused>=1": unused, "share": round(unused / max(1, lost), 4),
                                 "needle_losses": needle,
                                 "shortfall_q": q(short), "factor_q": q(fac), "lost_a5": lost5, "unused_a5": unused5,
                                 "share_a5": round(unused5 / max(1, lost5), 4), "shortfall_a5_q": q(short5),
                                 "factor_a5_q": q(fac5),
                                 "shortfall_bins": bins(short, (0.5, 0.75, 0.9, 1.0))}
    # LH in its lost blinds, and time
    lhres = {}
    for scope in list(copies) + ["pooled"]:
        cs = copies if scope == "pooled" else [scope]
        cat = collections.Counter()
        t = collections.Counter()
        cnt = collections.Counter()
        check = collections.Counter()
        per_ante_s = collections.Counter()
        games = 0
        boss_s, clear_changed, clear_n = 0.0, 0, 0
        unused_play = collections.Counter()
        for c in cs:
            for g in cells[(c, "LH2AO")].values():
                games += 1
                dec = classify(g)
                for x in dec:
                    t[x["cls"]] += x["seconds"]
                    cnt[x["cls"]] += 1
                    per_ante_s[x["ante"]] += x["seconds"]
                    check[(x["cls"], "fast" if x["seconds"] < NO_SEARCH_S else "slow")] += 1
                    check["hand_missing"] += x["hand_missing"]
                    check["no_blind"] += int(x["blind"] is None)
                    if x["blind"] is not None and x["blind"]["slot"] == "Boss":
                        boss_s += x["seconds"]
                    if x["cls"] == "clear":
                        clear_n += 1
                        clear_changed += x["changed"]
                for b in lost_blinds(g):
                    if b["ante"] < 5:
                        continue
                    mine = [x for x in dec if x["blind"] is b]
                    acts = b["hands_played"] + b["discards_used"]
                    aside = acts - len(mine)
                    ns = sum(x["cls"] == "search" for x in mine)
                    if not mine:
                        k = "LH stepped aside at every decision"
                    elif ns:
                        k = "LH searched at least once"
                    else:
                        k = "LH acted, never searched (no discard left)"
                    cat[k] += 1
                    cat["decisions_aside_total"] += max(0, aside)
                    if b["discards_left"] >= 1 and mine:
                        unused_play["lost, discard unused, LH acted"] += 1
                        last_search = [x for x in mine if x["cls"] == "search"]
                        unused_play["  of them: LH's last searched choice was a play"] += int(bool(last_search) and last_search[-1]["lh_type"] == 0)
        tot = sum(t.values())
        lhres[scope] = {"lost_blinds_a5": cat, "unused": unused_play, "seconds": {k: round(v, 1) for k, v in t.items()},
                        "decisions": cnt, "seconds_share": {k: round(v / tot, 4) for k, v in t.items()} if tot else {},
                        "seconds_per_game": round(tot / games, 2), "games": games,
                        "seconds_per_game_by_ante": {a: round(v / games, 2) for a, v in sorted(per_ante_s.items())},
                        "per_decision_s": {k: round(t[k] / cnt[k], 3) for k in cnt},
                        "classifier_check": check, "boss_share_s": round(boss_s / tot, 4) if tot else None,
                        "clear_decisions": clear_n, "clear_changed": clear_changed}
    # Ante 4 decisions LH would add (from the AO games' Ante 4 blinds), priced at Ante 5's per-decision seconds
    price = {}
    for scope in list(copies) + ["pooled"]:
        cs = copies if scope == "pooled" else [scope]
        a4 = sum(b["hands_played"] + b["discards_used"] for c in cs for g in cells[(c, "AO")].values()
                 for b in g["blinds"] if b["ante"] == 4)
        a5 = [x for c in cs for g in cells[(c, "LH2AO")].values() for x in g["lh"] if x["ante"] == 5]
        games = sum(len(cells[(c, "AO")]) for c in cs)
        s5 = stx.mean(x["seconds"] for x in a5) if a5 else 0
        price[scope] = {"ante4_decisions_per_game": round(a4 / games, 2), "ante5_s_per_decision": round(s5, 3),
                        "est_added_s_per_game": round(a4 / games * s5, 1)}
    return res, lhres, price


def bins(xs, edges):
    out, lo = collections.OrderedDict(), 0.0
    for e in edges:
        out[f"<{e}"] = sum(1 for x in xs if lo <= x < e)
        lo = e
    out[f">={edges[-1]}"] = sum(1 for x in xs if x >= edges[-1])
    return out


# ------------------------------------------------------------------------------------------------ A4
def shadow(dirs):
    rows = collections.Counter()
    vals = {"lost": [], "beaten": []}
    first_kind = collections.Counter()
    any_lost = []
    pairs = collections.Counter()
    mism = 0
    per_copy = {}
    games = 0
    for d in dirs:
        d = Path(d)
        rec = json.loads((d / "recording.json").read_text())
        if rec.get("arm") != "AOS":
            raise Refused(f"{d}: arm {rec.get('arm')}, not AOS")
        pc = collections.Counter()
        for p in sorted(d.glob("9*.json")):
            g = json.loads(p.read_text())
            if int(g["deal"]) in PANEL:
                raise Refused("panel deal")
            games += 1
            n = int(g["blinds"])
            dec = g["decisions"]
            lost_idx = n + 1 if n < 24 else None
            if lost_idx is not None and dec:
                last = dec[-1]
                li = blind_index(last["ante"], slot_of_key(last["blind_key"]))
                mism += int(li != lost_idx and last["ante"] >= 5 and lost_idx >= 13)
            seen = set()
            bmax = {}
            for m in dec:
                bi = blind_index(m["ante"], slot_of_key(m["blind_key"]))
                fate = "lost" if bi == lost_idx else "beaten"
                kind = m["label_kind"]
                if kind == "aside":
                    rows[("aside", m["ante"], fate)] += 1
                    continue
                dis = int(m["a_lh"] != m["a_net"])
                kdis = int(m["lh_type"] != m["net_type"])
                for scope in ("all", "no tie/hopeless") if kind not in ("tie", "hopeless") else ("all",):
                    for key in ((scope, "ante", m["ante"]), (scope, "fate", fate), (scope, "total"),
                                (scope, "ante x fate", m["ante"], fate)):
                        rows[key + ("n",)] += 1
                        rows[key + ("dis",)] += dis
                        rows[key + ("kdis",)] += kdis
                    pc[(scope, "n")] += 1
                    pc[(scope, "dis")] += dis
                    pc[(scope, "kdis")] += kdis
                rows[("kind", kind, fate)] += 1
                if dis:
                    tn = "play" if m["net_type"] == 0 else "discard"
                    tl = "play" if m["lh_type"] == 0 else "discard"
                    pairs[(f"net {tn} / LH {tl}", kind)] += 1
                if bi not in seen and m["ante"] >= 5:
                    seen.add(bi)
                    if m["options"]:
                        vals[fate].append(max(o[2] for o in m["options"]))
                    else:          # forced, no search: the best play clears, or no discard is left (no estimate)
                        first_kind[(fate, "forced: best play clears" if m["best"][1] >= m["need"]
                                    else "forced: no discard left, no estimate")] += 1
                if m["ante"] >= 5:          # the blind's best moment by LH's reading: max searched value, 1 if forced-clear
                    v = max(o[2] for o in m["options"]) if m["options"] else (1.0 if m["best"][1] >= m["need"] else -1.0)
                    bmax[bi] = max(bmax.get(bi, -1.0), v)
            if lost_idx is not None and lost_idx in bmax:
                any_lost.append(bmax[lost_idx])
        per_copy[d.name] = {k: v for k, v in pc.items()}
    out = {"games": games, "lost_index_mismatch": mism, "pairs": pairs, "rows": rows, "first_kind": first_kind,
           "first_value": {f: {"n": len(v), "q": q(v), "bins": vbins(v)} for f, v in vals.items()},
           "lost_blind_max": {"n": len(any_lost), "no estimate (-1)": sum(1 for x in any_lost if x < 0),
                              "bins": vbins([x for x in any_lost if x >= 0])}}
    return out


def vbins(v):
    """Searched values: exactly 0, (0, 0.1), [0.1, 0.25), [0.25, 0.5), [0.5, 0.75), [0.75, 1), exactly 1."""
    edges = [(0.0, 0.0, "=0"), (1e-12, 0.1, "(0,0.1)"), (0.1, 0.25, "[0.1,0.25)"), (0.25, 0.5, "[0.25,0.5)"),
             (0.5, 0.75, "[0.5,0.75)"), (0.75, 1.0 - 1e-12, "[0.75,1)")]
    out = collections.OrderedDict()
    for lo, hi, name in edges:
        out[name] = sum(1 for x in v if (x == 0.0 if name == "=0" else lo <= x < hi))
    out["=1"] = sum(1 for x in v if x >= 1.0 - 1e-12)
    return out


# ------------------------------------------------------------------------------------------------ Part B
def from_ante(meta_lh):
    return int((meta_lh or {}).get("from_ante", 99))


def arms_readout(paths, ref, base, matches=None):
    cells, meta = load_results(paths)
    copies = sorted({c for c, _ in cells})
    arms = sorted({a for _, a in cells})
    out = {"cells": {f"{c} {a}": {**meta[(c, a)], "games": len(cells[(c, a)])} for c, a in cells}}
    out["mean_blinds"] = {a: mean_blinds(cells, [c for c in copies if (c, a) in cells], a) for a in arms}
    out["wins"] = {a: {c: sum(g["won"] for g in cells[(c, a)].values()) for c in copies if (c, a) in cells} for a in arms}
    out["contrasts"] = {}
    for a in arms:
        cs = [c for c in copies if (c, a) in cells]
        for r in (ref, base):
            if a != r and all((c, r) in cells for c in cs):
                out["contrasts"][f"{a} - {r}"] = paired(cells, cs, a, r)
    # per blind clear and shortfall: each arm, with ref and base on the same deals (the arm's own deal set)
    out["per_blind"] = {}
    for a in arms:
        cs = [c for c in copies if (c, a) in cells]
        deals = set.intersection(*[set(cells[(c, a)]) for c in cs])
        out["per_blind"][a] = {"n_deals": len(deals), "deals": f"{min(deals)}-{max(deals)}",
                               **{x: blind_table(cells, cs, x, deals) for x in dict.fromkeys((a, ref, base))
                                  if all((c, x) in cells for c in cs)}}
    # LH time, cost per game, draw checks, prefix identity, LH's own readings in lost blinds
    out["lh"] = {}
    for (c, a), games in sorted(cells.items()):
        lh = [x for g in games.values() for x in g["lh"]]
        rowsum = collections.Counter()
        for g in games.values():
            for k, v in g["run"].items():
                if k.startswith("lh_") and k != "lh_log" and isinstance(v, (int, float)):
                    rowsum[k] += v
        cell_s = float(meta[(c, a)].get("seconds") or 0.0)   # worker-seconds summed over the cell's chunks
        out["lh"][f"{c} {a}"] = {"games": len(games), "decisions": len(lh),
                                 "lh_seconds_per_game": round(sum(x["seconds"] for x in lh) / max(1, len(games)), 2),
                                 "game_seconds_mean": round(cell_s / max(1, len(games)), 2),
                                 "game_seconds_total": round(cell_s, 1), "counters": dict(rowsum)}
        fa = from_ante(meta[(c, a)]["lh"])
        if a != base and (c, base) in cells and fa < 99:
            bad = 0
            for s, g in games.items():
                x = [(b["blind_no"], b["outcome"], b["chips"], b["end_step"]) for b in g["blinds"] if b["ante"] < fa]
                y = [(b["blind_no"], b["outcome"], b["chips"], b["end_step"]) for b in cells[(c, base)][s]["blinds"] if b["ante"] < fa]
                bad += int(x != y)
            out["lh"][f"{c} {a}"]["prefix_mismatch_vs_base"] = bad
            out["lh"][f"{c} {a}"]["from_ante"] = fa
    out["lost_readings"] = {}
    for a in arms:
        cs = [c for c in copies if (c, a) in cells]
        if not any(x.get("best_value") is not None for c in cs for g in cells[(c, a)].values() for x in g["lh"]):
            continue
        first, anyv = collections.Counter(), []
        for c in cs:
            for g in cells[(c, a)].values():
                dec = classify(g)
                for b in lost_blinds(g):
                    mine = [x for x in dec if x["blind"] is b]
                    if not mine:
                        first["no LH decision in the blind (stepped aside, or outside its antes)"] += 1
                        continue
                    x = mine[0]
                    if x["best_value"] >= 0:
                        first[f"first searched {vbin(x['best_value'])}"] += 1
                    else:
                        first["first forced: best play clears" if x["best_score"] >= x["need"] else "first forced: no discard left"] += 1
                    anyv.append(max((y["best_value"] if y["best_value"] >= 0 else (1.0 if y["best_score"] >= y["need"] else -1.0))
                                    for y in mine))
        out["lost_readings"][a] = {"first": first, "max_over_blind": {"n": len(anyv), "no estimate": sum(v < 0 for v in anyv),
                                                                      "bins": vbins([v for v in anyv if v >= 0])}}
    out["matches"] = {}
    for spec in matches or []:
        x, y, top = spec.split(":")
        bad, n = 0, 0
        for c in copies:
            if (c, x) not in cells or (c, y) not in cells:
                continue
            for s in set(cells[(c, x)]) & set(cells[(c, y)]):
                n += 1
                f = lambda g: [(b["blind_no"], b["outcome"], b["chips"], b["end_step"]) for b in g["blinds"] if b["ante"] <= int(top)]  # noqa: E731
                bad += int(f(cells[(c, x)][s]) != f(cells[(c, y)][s]))
        out["matches"][spec] = {"games": n, "mismatches": bad}
    return out


def vbin(v):
    return next(k for k, n in vbins([v]).items() if n)


def blind_table(cells, cs, arm, deals):
    t = collections.Counter()
    short, soft, wins, blinds = [], [], 0, []
    for c in cs:
        for s in deals:
            g = cells[(c, arm)][s]
            wins += g["won"]
            blinds.append(g["n"])
            for b in g["blinds"]:
                if b["outcome"] not in ("beaten", "lost") or b["ante"] < 4:
                    continue
                k = f"{b['ante']} {b['slot']}"
                t[(k, "reached")] += 1
                t[(k, "beaten")] += int(b["outcome"] == "beaten")
                if b["ante"] >= 5:
                    t[("5-8", "reached")] += 1
                    t[("5-8", "beaten")] += int(b["outcome"] == "beaten")
                    soft.append(min(1.0, b["chips"] / b["target"]))
                if b["outcome"] == "lost":
                    short.append(b["chips"] / b["target"])
    return {"clear": {k: [t[(k, "beaten")], t[(k, "reached")], round(t[(k, "beaten")] / t[(k, "reached")], 4)]
                      for k in sorted({k for k, _ in t})},
            "lost_shortfall_q": q(short), "mean_capped_chips_over_target_a5": round(stx.mean(soft), 4) if soft else None,
            "mean_blinds": round(stx.mean(blinds), 4), "wins": wins, "games": len(blinds)}


# ------------------------------------------------------------------------------------------------ text reports
def rate(b, n):
    return f"{b}/{n} {b / n:.3f}" if n else "0/0 -"


def report_records(blocks) -> str:
    L = []
    copies = ("s1", "s2", "s3")
    for name, res in blocks.items():
        if name == "meta930":
            continue
        L.append(f"=== block {name}: shop13c_s1-s3+ov2, AO vs LH2AO ===")
        p = res["LH2AO - AO"]
        L.append(f"mean blinds AO {res['mean_blinds']['AO']}  LH2AO {res['mean_blinds']['LH2AO']}")
        L.append(f"LH2AO - AO D {p['D']:+.3f} +/- {p['hw95']:.3f} (n {p['n_deals']} deals; per copy {p['per_copy']}); "
                 f"wins AO {res['wins']['AO']} LH2AO {res['wins']['LH2AO']}")
        a = res["A1"]
        L.append(f"-- A1 first blind where the paired outcomes differ (900 pairs/block-copies pooled; boss key "
                 f"mismatches {a['boss_key_mismatch']}); net = sum of LH2AO - AO blinds over those deals")
        agg = collections.defaultdict(lambda: [0, 0, 0, 0])
        for k, n in a["where"].items():
            if k == "none":
                continue
            g = agg[(k[0], k[1])]
            g[0] += n
            g[1] += a["net"][k]
            g[2] += a["dir"][(k, "LH later")]
            g[3] += a["dir"][(k, "LH earlier")]
        L.append(f"   no difference: {a['where']['none']}")
        tot_net = sum(v[1] for v in agg.values())
        for (an, sl), (n, net, la, ea) in sorted(agg.items(), key=lambda kv: (kv[0][0], SLOTS.index(kv[0][1]))):
            L.append(f"   ante {an} {sl:5s}: first-diff deals {n:3d} (LH clears it {la}, LH loses it {ea}); net {net:+d} "
                     f"({net / max(1, tot_net):+.0%} of the total {tot_net:+d})")
        per_key = collections.defaultdict(lambda: [0, 0, 0, 0])
        for k, n in a["where"].items():
            if k != "none" and k[1] == "Boss":
                g = per_key[k[2]]
                g[0] += n
                g[1] += a["net"][k]
                g[2] += a["dir"][(k, "LH later")]
                g[3] += a["dir"][(k, "LH earlier")]
        L.append("   Boss first-diffs by key (all antes), sorted by net: " + "; ".join(
            f"{k[3:]} {v[0]} (+{v[2]}/-{v[3]}) net {v[1]:+d}" for k, v in sorted(per_key.items(), key=lambda kv: -kv[1][1])))
        L.append("-- A1 clear rate per blind reached (beaten / reached); survivor populations differ after Ante 5's first "
                 "LH decision; Ante 5 Small is the one blind with the same entry state in both arms")
        cl = a["clear"]
        for an in range(4, 9):
            for sl in SLOTS:
                k = (an, sl)
                ra = cl[("AO", "pooled")]
                rb = cl[("LH2AO", "pooled")]
                if not ra[(k, "reached")]:
                    continue
                pa = ra[(k, "beaten")] / ra[(k, "reached")]
                pb = rb[(k, "beaten")] / max(1, rb[(k, "reached")])
                pcs = " ".join(f"{c} {cl[('AO', c)][(k, 'beaten')] / max(1, cl[('AO', c)][(k, 'reached')]):.3f}/"
                               f"{cl[('LH2AO', c)][(k, 'beaten')] / max(1, cl[('LH2AO', c)][(k, 'reached')]):.3f}" for c in copies)
                L.append(f"   ante {an} {sl:5s} AO {rate(ra[(k, 'beaten')], ra[(k, 'reached')])}  LH2AO "
                         f"{rate(rb[(k, 'beaten')], rb[(k, 'reached')])}  diff {pb - pa:+.3f}   per copy AO/LH {pcs}")
        ra, rb = cl[("AO", "pooled")], cl[("LH2AO", "pooled")]
        keys = sorted({k[0][1] for k in ra if k[0][0] == "boss"}, key=lambda x: -ra[(("boss", x), "reached")])
        L.append("   Boss (Antes 5-8) clear rate by key, AO -> LH2AO (reached): " + "; ".join(
            f"{x[3:]} {ra[(('boss', x), 'beaten')] / ra[(('boss', x), 'reached')]:.2f}->"
            f"{rb[(('boss', x), 'beaten')] / max(1, rb[(('boss', x), 'reached')]):.2f} ({ra[(('boss', x), 'reached')]}/{rb[(('boss', x), 'reached')]})"
            for x in keys if ra[(("boss", x), "reached")] >= 15))
        L.append("-- A2 lost blinds")
        for arm in ("AO", "LH2AO"):
            for sc in list(copies) + ["pooled"]:
                r = res["A2"][(arm, sc)]
                L.append(f"   {arm:5s} {sc:6s} lost {r['lost']}: >=1 discard unused {r['unused>=1']} ({r['share']:.3f}); Needle "
                         f"{r['needle_losses']}; chips/target q25/50/75 {r['shortfall_q']}; per-hand factor q {r['factor_q']}; "
                         f"from Ante 5: lost {r['lost_a5']}, unused {r['unused_a5']} ({r['share_a5']:.3f}), chips/target q "
                         f"{r['shortfall_a5_q']}, factor q {r['factor_a5_q']}; bins {dict(r['shortfall_bins'])}")
        L.append("-- A2/A3 LH2AO: what LH did in its lost blinds from Ante 5, and its time")
        for sc in list(copies) + ["pooled"]:
            r = res["A2_A3_lh"][sc]
            L.append(f"   {sc}: lost blinds {dict(r['lost_blinds_a5'])}; {dict(r['unused'])}")
            L.append(f"      decisions {dict(r['decisions'])}; seconds {r['seconds']}; share {r['seconds_share']}; "
                     f"s/decision {r['per_decision_s']}")
            L.append(f"      s/game {r['seconds_per_game']} by ante {r['seconds_per_game_by_ante']}; Boss share of s "
                     f"{r['boss_share_s']}; clear decisions {r['clear_decisions']} (LH changed the network's choice "
                     f"{r['clear_changed']}); classifier check {dict(r['classifier_check'])}")
            pr = res["A3_price_ante4"][sc]
            L.append(f"      Ante 4 (AO games): {pr['ante4_decisions_per_game']} hand decisions/game x Ante 5's "
                     f"{pr['ante5_s_per_decision']} s = +{pr['est_added_s_per_game']} s/game")
    return "\n".join(L) + "\n"


def report_shadow(out) -> str:
    r = out["rows"]
    L = [f"=== A4 AOS shadow labels: {out['games']} games; lost-blind index mismatches {out['lost_index_mismatch']}"]
    for scope in ("all", "no tie/hopeless"):
        n, dis, kd = r[(scope, "total", "n")], r[(scope, "total", "dis")], r[(scope, "total", "kdis")]
        L.append(f"-- {scope}: decisions {n}, LH's action differs {rate(dis, n)}, kind differs {rate(kd, n)}")
        for an in range(5, 9):
            for fate in ("beaten", "lost"):
                k = (scope, "ante x fate", an, fate)
                if r[k + ("n",)]:
                    L.append(f"   ante {an} {fate:6s}: n {r[k + ('n',)]:5d}  action differs {rate(r[k + ('dis',)], r[k + ('n',)])}"
                             f"  kind differs {rate(r[k + ('kdis',)], r[k + ('n',)])}")
        for fate in ("beaten", "lost"):
            k = (scope, "fate", fate)
            L.append(f"   all antes {fate:6s}: n {r[k + ('n',)]}  action differs {rate(r[k + ('dis',)], r[k + ('n',)])}"
                     f"  kind differs {rate(r[k + ('kdis',)], r[k + ('n',)])}")
    kinds = sorted({k[1] for k in r if k[0] == "kind"})
    L.append("-- label kinds by fate: " + "; ".join(f"{kd} beaten {r[('kind', kd, 'beaten')]} lost {r[('kind', kd, 'lost')]}" for kd in kinds))
    asd = sum(v for k, v in r.items() if k[0] == "aside")
    L.append(f"-- stepped aside: {asd}")
    L.append("-- where they differ (network / LH kind, label kind): " + "; ".join(f"{k[0]} [{k[1]}] {v}" for k, v in sorted(out["pairs"].items())))
    L.append("-- first decision of each Ante 5+ blind (the network plays; values are LH's own depth-2 8-draw estimate "
             "of its clear chance)")
    for fate in ("lost", "beaten"):
        f = out["first_value"][fate]
        fk = {k[1]: v for k, v in out["first_kind"].items() if k[0] == fate}
        L.append(f"   {fate:6s}: {fk}; searched n {f['n']}, value q25/50/75 {f['q']}, bins {dict(f['bins'])}")
    m = out["lost_blind_max"]
    L.append(f"-- lost blinds, LH's highest reading at any decision of the blind (searched value, 1 if a best play "
             f"cleared): n {m['n']}, no estimate {m['no estimate (-1)']}, bins {dict(m['bins'])}")
    return "\n".join(L) + "\n"


def report_arms(out) -> str:
    L = ["=== Part B arms ==="]
    for a, v in out["mean_blinds"].items():
        L.append(f"   {a:12s} mean blinds {v}  wins {out['wins'][a]}")
    for k, c in out["contrasts"].items():
        L.append(f"   {k:22s} D {c['D']:+.3f} +/- {c['hw95']} on {c['n_deals']} deals ({c['deals']}); per copy {c['per_copy']}")
    for a, tab in out["per_blind"].items():
        L.append(f"-- {a}: per blind reached on its {tab['n_deals']} deals ({tab['deals']}), beside the reference arms")
        for x, t in tab.items():
            if not isinstance(t, dict):
                continue
            L.append(f"   {x:12s} games {t['games']} mean blinds {t['mean_blinds']} wins {t['wins']}; 5-8 clear "
                     f"{t['clear'].get('5-8')}; capped chips/target (Ante 5+) {t['mean_capped_chips_over_target_a5']}; "
                     f"lost chips/target q {t['lost_shortfall_q']}")
            L.append("                " + "; ".join(f"{k} {v[0]}/{v[1]} {v[2]:.3f}" for k, v in t["clear"].items() if k != "5-8"))
    L.append("-- LH time, cost and checks per cell")
    for k, v in out["lh"].items():
        L.append(f"   {k:16s} games {v['games']} decisions {v['decisions']} LH s/game {v['lh_seconds_per_game']} game s mean "
                 f"{v['game_seconds_mean']} (total {v['game_seconds_total']}) prefix mismatches "
                 f"{v.get('prefix_mismatch_vs_base', '-')} (from ante {v.get('from_ante', '-')}) draw checks "
                 f"{({x: v['counters'].get(x) for x in ('lh_draw_checked', 'lh_draw_back', 'lh_draw_front')})} "
                 f"stepped aside {v['counters'].get('lh_stepped_aside')} changed {v['counters'].get('lh_changed')}")
    for a, r in out.get("lost_readings", {}).items():
        L.append(f"-- {a} lost blinds, LH's own reading: first decision {dict(r['first'])}; highest over the blind "
                 f"{r['max_over_blind']['n']} (no estimate {r['max_over_blind']['no estimate']}) {dict(r['max_over_blind']['bins'])}")
    for k, v in out.get("matches", {}).items():
        L.append(f"-- match {k}: {v}")
    return "\n".join(L) + "\n"


def export(paths, out_dir):
    """Slim per-cell CSVs (gzip, no timestamps): blinds without the boards, the LH decision log, the run rows' scalars."""
    import gzip
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for p in paths:
        data = json.loads(Path(p).read_text())
        for r in data["results"]:
            stem = f"{r['agent'].split('+')[0]}_{r['arm']}"
            parts = {"blinds": [{k: v for k, v in b.items() if k not in ("entry_board", "end_board")} for b in r["blinds"]],
                     "lh": r.get("lh_log") or [],
                     "runs": [{k: v for k, v in x.items() if isinstance(v, (int, float, str)) and k != "lh_log"} for x in r["rows"]]}
            for name, rows in parts.items():
                if not rows:
                    continue
                f = out_dir / f"{stem}_{name}.csv.gz"
                cols = list(rows[0])
                with open(f, "wb") as fb, gzip.GzipFile(fileobj=fb, mode="wb", mtime=0, filename="") as gz:
                    import io
                    s = io.StringIO()
                    w = csv.DictWriter(s, cols, extrasaction="ignore")
                    w.writeheader()
                    w.writerows(rows)
                    gz.write(s.getvalue().encode())
                written.append(str(f))
    return written


# ------------------------------------------------------------------------------------------------ main
def jsonable(o):
    if isinstance(o, dict):
        return {(" | ".join(map(str, k)) if isinstance(k, tuple) else str(k)): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    return o


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("records")
    r.add_argument("--csv-root", required=True)
    r.add_argument("--results930", required=True)
    r.add_argument("--out-json", required=True)
    s = sub.add_parser("shadow")
    s.add_argument("--dirs", nargs="+", required=True)
    s.add_argument("--out-json", required=True)
    a = sub.add_parser("arms")
    a.add_argument("--results", nargs="+", required=True)
    a.add_argument("--out-json", required=True)
    a.add_argument("--ref", default="LH2AO")
    a.add_argument("--base", default="AO")
    a.add_argument("--match", nargs="*", default=[], help="ARM_X:ARM_Y:ANTE  blind rows up to ANTE equal per game")
    e = sub.add_parser("export")
    e.add_argument("--results", nargs="+", required=True)
    e.add_argument("--out-dir", required=True)
    args = p.parse_args(argv)
    if args.cmd == "export":
        for f in export(args.results, args.out_dir):
            print(f)
        return 0
    try:
        if args.cmd == "records":
            copies = ("s1", "s2", "s3")
            blocks = {}
            root = Path(args.csv_root)
            c910 = {(c, arm): load_csv_cell(root / f"shop13c_{c}+ov2+shop{arm}") for c in copies for arm in ("AO", "LH2AO")}
            c930, meta930 = load_results([args.results930])
            c930 = {k: v for k, v in c930.items() if k[1] in ("AO", "LH2AO")}
            for name, cells in (("910000-910299", c910), ("930000-930149", c930)):
                res = {"mean_blinds": {arm: mean_blinds(cells, copies, arm) for arm in ("AO", "LH2AO")},
                       "LH2AO - AO": paired(cells, copies, "LH2AO", "AO"),
                       "wins": {arm: {c: sum(g["won"] for g in cells[(c, arm)].values()) for c in copies} for arm in ("AO", "LH2AO")}}
                res["A1"] = a1(cells, copies)
                res["A2"], res["A2_A3_lh"], res["A3_price_ante4"] = a2_a3(cells, copies)
                blocks[name] = res
            blocks["meta930"] = {f"{k[0]} {k[1]}": v for k, v in meta930.items() if k[1] in ("AO", "LH2AO")}
            out = blocks
            text = report_records(blocks)
        elif args.cmd == "shadow":
            out = shadow(args.dirs)
            text = report_shadow(out)
        else:
            out = arms_readout(args.results, args.ref, args.base, args.match)
            text = report_arms(out)
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(jsonable(out), indent=1, sort_keys=True) + "\n")
    Path(args.out_json).with_suffix(".txt").write_text(text)
    print(f"wrote {args.out_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
