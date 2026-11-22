"""Round 30 Stage F, Track S: the bounded Ante 7-8 trace (facts_plan.md section 3, frozen sha256 a3a4c773...).

    round30_tracks.py load    [--raw DIR] --cache FILE     # read the 40 sha-bound Stage B outs, keep Ante 6-8 rows
    round30_tracks.py readout --cache FILE [--out FILE]    # the joined readout -> trackS.json "readout", "unknowns"
    round30_tracks.py candidates --cache FILE [--out FILE] # the declared candidates (trackS_candidates.md), rules 1-4

Records only: no game, no engine call. `load` reads the outs named in round29/stageB/progress.tsv under --raw (the
archive copy, same bytes), refuses unless each results file's sha256 equals the one readoutB.json binds for its chunk
(round29_record's binding), keeps per game only the fields this trace reads (blinds; Ante 6-8 boards, shops, RR and LH
rows; Ante 7-8 hands), and pickles them to --cache. It then checks every joined game against
data/round29_lhf_980000/pairs.csv. Two worlds, always named:

- control: the 3,000 LH2RR78AOa4 games;
- LHF: the played LHF2RR78AOa4 game where Round 29 played one (1,282), else the control game (the zero fill).

A shop visit v is the shop after blind v (no blind is skipped on this route, checked), so visit v precedes blind v + 1.
Its events are those between the (v-1)-th and v-th NextRound (the event stream has no step field; the count of
NextRound rows equals the count of visits, checked).
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import math
import pickle
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import round29_check as r29  # noqa: E402
import round29_record as rec  # noqa: E402

RAW = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts" / "trackS.json"
PAIRS = rec.DATA / "pairs.csv"
DEALS = range(980_000, 981_000)
COPIES = r29.COPIES
WORLDS = ("LHF", "control")
TRACE_BLINDS = {20: "A7 Big", 22: "A8 Small", 23: "A8 Big", 24: "A8 Boss"}
SHOP_ANTES = (6, 7)

BLIND_KEEP = ("blind_no", "ante", "slot", "blind_index", "blind_key", "target", "entry_step", "entry_dollars",
              "entry_hands_left", "entry_discards_left", "n_jokers_entry", "end_step", "outcome", "chips",
              "hands_played", "hands_left", "discards_used", "discards_left", "dollars_end", "n_jokers_end")
RR_KEEP = ("visit", "ante", "step", "blinds_done", "dollars", "n_jokers", "slots", "n_offers", "outcome", "passing", "a",
           "mean_old", "mean_new",
           "pairs_legal", "inel_class", "inel_reserve", "inel_unaffordable", "preflight_fail", "scorer_fail", "r",
           "lb", "sell_key", "buy_key", "cost", "firing_stop", "firing_rerolls", "firing_spend")
LH_KEEP = ("step", "ante", "blind_key", "need", "hands_left", "discards_left", "n_face_down", "best_value",
           "best_score", "changed", "lh_type", "net_type")


# ------------------------------------------------------------------------------------------------ load
def board_keys(s: str) -> list[str]:
    """`key/edition` per joker of a recorded board (blind_recorder's JSON), in order."""
    return [f"{j['key']}/{j['edition']}" if j.get("edition") else j["key"] for j in json.loads(s or "[]")]


def strip(game: dict, source: str) -> dict:
    """The fields this trace reads, from one round29_check game."""
    row = game["row"]
    visits = row["visits"]
    nexts = [i for i, e in enumerate(game["events"]) if e["action"] == "NextRound"]
    if len(nexts) != len(visits):
        raise SystemExit(f"REFUSED deal {row['seed']}: {len(nexts)} NextRound rows, {len(visits)} visits")
    blinds = sorted(game["blinds"], key=lambda b: int(b["blind_no"]))
    if [int(b["blind_no"]) for b in blinds] != [int(b["blind_index"]) for b in blinds]:
        raise SystemExit(f"REFUSED deal {row['seed']}: blind_no != blind_index (a skipped blind?)")
    out_blinds = []
    for b in blinds:
        x = {k: b.get(k) for k in BLIND_KEEP}
        if int(b["ante"]) >= 6:
            x["entry_keys"], x["end_keys"] = board_keys(b["entry_board"]), board_keys(b["end_board"])
        out_blinds.append(x)
    hands = collections.defaultdict(list)
    for h in game["hands"]:
        if int(h["blind_no"] or 0) >= 19:
            hands[int(h["blind_no"])].append({k: h[k] for k in ("hand_no", "null", "hand_type", "total", "debuffed")})
    vev, start = {}, 0
    for v, end in enumerate(nexts, start=1):
        if int(visits[v - 1]["ante"]) >= 6:
            evs = game["events"][start:end + 1]
            if any(int(e["ante"]) != int(visits[v - 1]["ante"]) for e in evs):
                raise SystemExit(f"REFUSED deal {row['seed']} visit {v}: an event with another ante")
            vev[v] = [{k: e[k] for k in ("phase", "action", "key", "set", "cost", "dollars", "rule")} for e in evs]
        start = end + 1
    return {
        "source": source, "won": int(row["won"]), "blinds_beaten": int(row["blinds"]), "dead_end": int(row["dead_end"]),
        "end_outcome": game["game_end"][0]["outcome"] if game["game_end"] else "",
        "lh_stepped_aside": row.get("lh_stepped_aside"), "blinds": out_blinds, "hands": dict(hands),
        "visits": [{"visit": i, **{k: v for k, v in x.items() if not (isinstance(v, float) and math.isnan(v))}}
                   for i, x in enumerate(visits, start=1)],
        "visit_events": vev,
        "rr_eval": [{k: r.get(k) for k in RR_KEEP} for r in game["rr_log"]
                    if r["kind"] == "eval" and int(r["ante"]) >= 6],
        "rr_rerolls": collections.Counter(int(r["visit"]) for r in game["rr_log"] if r["kind"] == "reroll"
                                          and int(r["ante"]) >= 6),
        "rr_track": [dict(t) for t in game.get("rr_track", []) if int(t["ante"]) >= 6],
        "ao": [{k: a[k] for k in ("visit", "ante", "changed", "swaps", "board_before", "board_after")}
               for a in game.get("ao_log", []) if int(a["ante"]) >= 6],
        "lh": [{k: x.get(k) for k in LH_KEEP} for x in game.get("lh_log", []) if int(x["ante"]) >= 7],
        "offers_rows": len(game.get("offers", [])),
    }


def load(raw: Path, cache: Path) -> None:
    R = rec.readout()
    rows = list(csv.DictReader(open(rec.PROGRESS), delimiter="\t"))
    if rec.sha(rec.PROGRESS) != R["inputs"]["chunks_tsv_sha256"]:
        raise SystemExit("REFUSED progress.tsv is not the chunks table the readout read")
    bound = {int(c["start"]): c for c in R["chunks"]}
    worlds = {"control": {}, "treat": {}}
    files = []
    for r in rows:
        b = bound[int(r["start"])]
        for arm, col, key, into in ((rec.CTRL, "control_out", "control_results_sha256", worlds["control"]),
                                    (rec.TREAT, "treatment_out", "treatment_results_sha256", worlds["treat"])):
            if r[col] == "-":
                if b[key]:
                    raise SystemExit(f"REFUSED chunk {r['chunk']}: no {arm} out, but the readout binds one")
                continue
            o = r29.read_out(str(raw / Path(r[col]).name))
            if o["sha256"] != b[key]:
                raise SystemExit(f"REFUSED {o['path']}: results sha256 {o['sha256']} != readout {b[key]}")
            got, dup = r29.games_of(r29.out_jobs([o]), arm)
            if dup or set(got) & set(into):
                raise SystemExit(f"REFUSED {o['path']}: a game seen twice")
            for k, g in got.items():
                into[k] = strip(g, "control" if arm == rec.CTRL else "played")
            files.append({"out": Path(r[col]).name, "results_sha256": o["sha256"], "games": len(got)})
            print(f"read {Path(r[col]).name}: {len(got)} games, sha256 {o['sha256'][:8]} = readout", flush=True)
            del o, got
    ctrl, treat = worlds["control"], worlds["treat"]
    if set(ctrl) != {(k, d) for k in COPIES for d in DEALS} or len(treat) != 1282:
        raise SystemExit(f"REFUSED {len(ctrl)} control games, {len(treat)} played LHF games (want 3,000 and 1,282)")
    games = {"control": ctrl, "LHF": {key: treat.get(key) or {**ctrl[key], "source": "control_fill"} for key in ctrl}}
    join_check(games)
    with gzip.open(cache, "wb") as f:
        pickle.dump({"games": games, "files": files, "readout_sha256": rec.READOUT_SHA,
                     "pairs_sha256": rec.sha(PAIRS)}, f)
    print(f"cached {cache}")


def join_check(games: dict) -> None:
    """Every joined game agrees with pairs.csv: blinds, won, where it ended, and the LHF world's source."""
    bad = 0
    for p in csv.DictReader(open(PAIRS)):
        key = (int(p["copy"]), int(p["deal"]))
        for w, side in (("control", "control"), ("LHF", "world")):
            g = games[w][key]
            last = g["blinds"][-1]
            got = (g["blinds_beaten"], g["won"], int(last["ante"]), last["slot"], last["blind_key"])
            want = (int(p[f"{side}_blinds"]), int(p[f"{side}_won"]), int(p[f"{side}_end_ante"]), p[f"{side}_end_slot"],
                    p[f"{side}_end_key"])
            bad += got != want
        src = games["LHF"][key]["source"]
        bad += (src == "control_fill") != (p["source"] == "control_fill")
    if bad:
        raise SystemExit(f"REFUSED join: {bad} mismatches against pairs.csv")
    print("join check: 3,000 x 2 worlds agree with pairs.csv (blinds, won, end ante/slot/key, source)")


# ------------------------------------------------------------------------------------------------ helpers
def dist(xs) -> dict:
    xs = sorted(float(x) for x in xs if x is not None and x != "")
    if not xs:
        return {"n": 0}
    q = statistics.quantiles(xs, n=4, method="inclusive") if len(xs) > 1 else [xs[0]] * 3
    return {"n": len(xs), "mean": round(statistics.fmean(xs), 4), "p25": round(q[0], 4), "median": round(q[1], 4),
            "p75": round(q[2], 4), "min": round(xs[0], 4), "max": round(xs[-1], 4)}


def blind_of(g: dict, idx: int) -> dict | None:
    return g["blinds"][idx - 1] if len(g["blinds"]) >= idx else None


def lost(b: dict) -> bool:
    return b["outcome"] != "beaten"


def hand_totals(g: dict, b: dict) -> list[float]:
    return [float(h["total"]) for h in g["hands"].get(int(b["blind_no"]), []) if not h["null"] and h["total"] != ""]


def shop_summary(g: dict, before_blind: int, antes=SHOP_ANTES) -> dict:
    """The shop visits with an ante label in `antes` that precede blind `before_blind` (visit v precedes v + 1)."""
    vs = [v for v in g["visits"] if v["visit"] < before_blind and int(v["ante"]) in antes]
    c = collections.Counter()
    for v in vs:
        for e in g["visit_events"].get(v["visit"], []):
            rule = e["rule"] or "net"
            a = e["action"]
            if a == "BuyCard":
                c[f"buy_{e['set'].lower()}_{rule}"] += 1
            elif a == "SellJoker":
                c[f"sell_{rule}"] += 1
            elif a == "Reroll":
                c[f"reroll_{rule}"] += 1
                c["reroll_spend"] += int(e["cost"] or 0)
            elif a == "PickPackCard":
                c[f"pick_{e['set'].lower()}"] += 1
            elif a == "UseConsumable":
                c[f"use_{e['set'].lower()}"] += 1
            elif a in ("OpenBooster", "SkipPack"):
                c[a] += 1
    ev = [r for r in g["rr_eval"] if int(r["visit"]) in {v["visit"] for v in vs}]
    for r in ev:
        c[f"rr_eval_{r['outcome']}"] += 1
    rs = [float(r["r"]) for r in ev if r["r"] not in ("", None)]
    return {"visits": len(vs), "dollars_in_last": int(vs[-1]["dollars_in"]) if vs else None,
            "counts": dict(c), "rr_evals": len(ev), "rr_best_r": max(rs) if rs else None}


def board_change(g: dict, b: dict, since_entry_of: int | None = None) -> dict | None:
    """Jokers added and removed by `key/edition` up to this blind's entry board: from the previous blind's end board
    (the one shop between them; an in-blind change before entry cannot happen), or, with `since_entry_of`, from that
    blind's entry board (every shop and blind in between, in-blind sales included)."""
    if since_entry_of is None:
        prev = blind_of(g, int(b["blind_no"]) - 1)
        before = prev.get("end_keys") if prev else None
    else:
        prev = blind_of(g, since_entry_of)
        before = prev.get("entry_keys") if prev else None
    if before is None:
        return None
    a, z = collections.Counter(before), collections.Counter(b["entry_keys"])
    return {"added": sum((z - a).values()), "removed": sum((a - z).values()),
            "reordered": int(sum((z - a).values()) == 0 and sum((a - z).values()) == 0 and before != b["entry_keys"])}


def change_counts(bc: list) -> dict:
    return {"known": sum(1 for x in bc if x is not None), "any_added": sum(1 for x in bc if x and x["added"]),
            "any_removed": sum(1 for x in bc if x and x["removed"]),
            "reorder_only": sum(1 for x in bc if x and x["reordered"]),
            "unchanged": sum(1 for x in bc if x is not None and not x["added"] and not x["removed"]
                             and not x["reordered"])}


def lh_last_hand(g: dict, b: dict) -> dict | None:
    """The first LH row of the blind's last hand (hands_left 1)."""
    rows = [x for x in g["lh"] if int(b["entry_step"]) <= int(x["step"]) <= int(b["end_step"])
            and int(x["hands_left"]) == 1]
    return min(rows, key=lambda x: int(x["step"])) if rows else None


def lh_first(g: dict, b: dict) -> dict | None:
    rows = [x for x in g["lh"] if int(b["entry_step"]) <= int(x["step"]) <= int(b["end_step"])]
    return min(rows, key=lambda x: int(x["step"])) if rows else None


# ------------------------------------------------------------------------------------------------ readout
def group_stats(items: list[tuple[dict, dict]]) -> dict:
    """items: (game, blind row) pairs; one group (a world, a blind, an outcome side)."""
    sh = [shop_summary(g, int(b["blind_no"])) for g, b in items]
    bc = [board_change(g, b) for g, b in items]
    lh = [lh_first(g, b) for g, b in items]
    agg = collections.Counter()
    for s in sh:
        agg.update(s["counts"])
    n = len(items)
    jok = collections.Counter(k.split("/")[0] for g, b in items for k in set(b.get("entry_keys", [])))
    return {
        "n": n,
        "entry_hands_left": dist(b["entry_hands_left"] for _, b in items),
        "entry_discards_left": dist(b["entry_discards_left"] for _, b in items),
        "entry_dollars": dist(b["entry_dollars"] for _, b in items),
        "n_jokers_entry": dist(b["n_jokers_entry"] for _, b in items),
        "hands_played": dist(b["hands_played"] for _, b in items),
        "discards_used": dist(b["discards_used"] for _, b in items),
        "chips_over_target": dist(float(b["chips"]) / float(b["target"]) for _, b in items),
        "max_hand_over_target": dist(max(hand_totals(g, b), default=0.0) / float(b["target"]) for g, b in items),
        "no_hand_rows": sum(1 for g, b in items if not hand_totals(g, b)),
        "chips_ge_80pct_target": sum(1 for _, b in items if float(b["chips"]) >= 0.8 * float(b["target"])),
        "ended_with_discards_left": sum(1 for _, b in items if int(b["discards_left"]) > 0),
        "ended_with_discards_left_last_hand_lh_zero": sum(
            1 for g, b in items if int(b["discards_left"]) > 0 and (x := lh_last_hand(g, b)) is not None
            and float(x["best_value"]) == 0),
        "ended_with_discards_left_no_last_hand_lh_row": sum(
            1 for g, b in items if int(b["discards_left"]) > 0 and lh_last_hand(g, b) is None),
        "ended_with_hands_left": sum(1 for _, b in items if int(b["hands_left"]) > 0),
        "entry_dollars_ge_50": sum(1 for _, b in items if int(b["entry_dollars"]) >= 50),
        "board_change": change_counts(bc),
        "board_change_since_ante6_small_entry": change_counts([board_change(g, b, since_entry_of=16)
                                                               for g, b in items]),
        "lh_first": {"rows": sum(1 for x in lh if x is not None),
                     "best_value": dist(float(x["best_value"]) for x in lh if x is not None
                                        and float(x["best_value"]) >= 0),
                     "best_value_zero": sum(1 for x in lh if x is not None and float(x["best_value"]) == 0),
                     "best_value_negative": sum(1 for x in lh if x is not None and float(x["best_value"]) < 0)},
        "shops_ante6_7": {"visits": dist(s["visits"] for s in sh),
                          "dollars_in_last": dist(s["dollars_in_last"] for s in sh),
                          "per_game_mean": {k: round(v / n, 4) for k, v in sorted(agg.items())} if n else {},
                          "games_with_rr_swap": sum(1 for s in sh if s["counts"].get("rr_eval_swap")),
                          "games_with_rr_eval": sum(1 for s in sh if s["rr_evals"]),
                          "rr_best_r": dist(s["rr_best_r"] for s in sh)},
        "jokers_entry_top": {k: round(v / n, 4) for k, v in sorted(jok.items(), key=lambda kv: (-kv[1], kv[0]))[:15]}
        if n else {},
    }


def blind_readout(games: dict, idx: int) -> dict:
    """One blind in one world: entrants, losses (by outcome), clears, per copy and pooled; w = wins / clears."""
    out = {"pooled": None, "copies": {}, "boss": {}}
    entr = [(key, g, blind_of(g, idx)) for key, g in sorted(games.items()) if blind_of(g, idx) is not None]
    for lab, sel in [("pooled", entr)] + [(str(k), [x for x in entr if x[0][0] == k]) for k in COPIES]:
        L = [x for x in sel if lost(x[2])]
        C = [x for x in sel if not lost(x[2])]
        wins_after = sum(1 for _, g, _ in C if g["won"])
        cell = {"entrants": len(sel), "losses": len(L), "clears": len(C),
                "loss_outcomes": dict(collections.Counter(b["outcome"] for _, _, b in L)),
                "wins_after_clear": wins_after, "w": round(wins_after / len(C), 6) if C else None,
                "loss_sources": dict(collections.Counter(g["source"] for _, g, _ in L))}
        if lab == "pooled":
            out["pooled"] = cell
            out["lost"] = group_stats([(g, b) for _, g, b in L])
            out["cleared"] = group_stats([(g, b) for _, g, b in C])
        else:
            out["copies"][lab] = cell
    if idx == 24:
        for key in sorted({b["blind_key"] for _, _, b in entr}):
            sel = [x for x in entr if x[2]["blind_key"] == key]
            L = [x for x in sel if lost(x[2])]
            out["boss"][key] = {"entrants": len(sel), "losses": len(L), "wins": len(sel) - len(L),
                                "chips_over_target_lost": dist(float(b["chips"]) / float(b["target"])
                                                               for _, _, b in L),
                                "max_hand_over_target_lost": dist(max(hand_totals(g, b), default=0.0)
                                                                  / float(b["target"]) for _, g, b in L),
                                "lh_rows": sum(1 for _, g, b in sel if lh_first(g, b) is not None),
                                "board_reorder_only": sum(1 for _, g, b in sel if (x := board_change(g, b))
                                                          and x["reordered"])}
    return out


def unknowns(games: dict) -> dict:
    """What the records cannot show, counted per world over all 3,000 games and over the traced entrants."""
    out = {}
    for w in WORLDS:
        G = games[w]
        ent = [(g, blind_of(g, i)) for g in G.values() for i in TRACE_BLINDS if blind_of(g, i) is not None]
        shops = [v for g in G.values() for v in g["visits"] if int(v["ante"]) in SHOP_ANTES]
        out[w] = {
            "games": len(G),
            "games_with_offer_rows": sum(1 for g in G.values() if g["offers_rows"]),
            "ante6_7_shop_visits": len(shops),
            "ante6_7_visits_without_offer_menu": sum(1 for g in G.values() if not g["offers_rows"] for v in g["visits"]
                                                     if int(v["ante"]) in SHOP_ANTES),
            "traced_entries": len(ent),
            "traced_entries_without_pre_action_snapshot": len(ent),
            "traced_entries_without_hand_rows": sum(1 for g, b in ent if not hand_totals(g, b)),
            "null_hand_rows": sum(1 for g, b in ent for h in g["hands"].get(int(b["blind_no"]), []) if h["null"]),
            "traced_entries_without_lh_row": sum(1 for g, b in ent if lh_first(g, b) is None),
        }
    out["fields_needed"] = {
        "offer menu": "the shop's offers at each visit (run_job --offer-log; the `offers` stream is empty and "
                      "offer_log False in every Stage B job)",
        "pre-action snapshot": "the full state before a shop or hand action (deck, hand, consumables, hand levels); "
                               "the recorder keeps boards at blind entry and end, money, hands and discards only",
        "deck and hand levels": "no stream records the deck composition or planet levels at a blind",
    }
    return out


def readout(cache: Path, out: Path) -> None:
    with gzip.open(cache, "rb") as f:
        C = pickle.load(f)
    games = C["games"]
    res = {"tool": "round30_tracks.py readout", "plan_sha256":
           rec.sha(ROOT / "notes/decisions/rust_port/round30/facts_plan.md"),
           "inputs": {"readoutB_sha256": C["readout_sha256"], "pairs_sha256": C["pairs_sha256"],
                      "outs": C["files"]},
           "reach": {}, "readout": {}, "unknowns": unknowns(games)}
    for w in WORLDS:
        G = games[w]
        res["reach"][w] = {"games": len(G), "wins": sum(g["won"] for g in G.values()),
                           "reached_ante": {a: sum(1 for g in G.values() if int(g["blinds"][-1]["ante"]) >= a)
                                            for a in (6, 7, 8)}}
        res["readout"][w] = {TRACE_BLINDS[i]: blind_readout(G, i) for i in TRACE_BLINDS}
    prev = json.loads(out.read_text()) if out.exists() else {}
    prev.update(res)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(prev, indent=1, sort_keys=False, default=str) + "\n")
    for w in WORLDS:
        for lab, r in res["readout"][w].items():
            p = r["pooled"]
            print(f"{w:7s} {lab:8s} entrants {p['entrants']:4d} losses {p['losses']:4d} clears {p['clears']:4d} "
                  f"w {p['w']}  copies " + " ".join(f"{c['losses']}/{c['entrants']}" for c in r["copies"].values()))
    print(f"wrote {out}")


# ------------------------------------------------------------------------------------------------ candidates
# The candidate list declared in trackS_candidates.md (committed before these counts). Plan section 3, rules 1-4.
N_GAMES = 3000
SD_PLAN, SD_SENS = 0.041, 0.073     # rule 4: the Round 29 deal-level spread, and the Round 27 sensitivity
MAX_DEALS = 1000
E_MIN = 0.3


def power_floor(sd: float) -> float:
    """The smallest E (points) with (2.8 sd / (E / 100))^2 <= 1,000."""
    return 100 * 2.8 * sd / math.sqrt(MAX_DEALS)


def deals_needed(e_points: float, sd: float) -> float:
    return (2.8 * sd / (e_points / 100)) ** 2


def first_eval(g: dict, pred) -> dict | None:
    """The first Ante 6-7 RR evaluation before the Ante 7 Big that satisfies pred (rows are in step order)."""
    for r in sorted(g["rr_eval"], key=lambda r: (int(r["step"]), int(r["visit"]))):
        if int(r["visit"]) < 20 and int(r["ante"]) in SHOP_ANTES and pred(r):
            return r
    return None


def s1(g: dict) -> str:
    """Planet on offer: unreadable wherever the game visited an Ante 6-7 shop before the Ante 7 Big."""
    if any(v["visit"] < 20 and int(v["ante"]) in SHOP_ANTES for v in g["visits"]):
        return "cannot_tell"
    return "no_trigger"


def s2_qualifies(r: dict) -> bool:
    return r["outcome"] == "no_pass" and r["r"] not in ("", None) and float(r["r"]) >= 0.05 and int(r["a"]) >= 25


def s2(g: dict) -> str:
    if first_eval(g, s2_qualifies) is not None:
        return "trigger"
    if first_eval(g, lambda r: int(r["preflight_fail"] or 0) or int(r["scorer_fail"] or 0)) is not None:
        return "cannot_tell"
    return "no_trigger"


def s3(g: dict) -> str:
    b = blind_of(g, 20)
    if b is None:
        return "no_trigger"
    x = lh_first(g, b)
    if x is None or float(x["best_value"]) < 0:
        return "cannot_tell"
    return "trigger" if float(x["best_value"]) < 0.5 else "no_trigger"


def s4(g: dict) -> str:
    b = blind_of(g, 24)
    return "trigger" if b is not None and b["blind_key"] == "bl_final_acorn" else "no_trigger"


CANDIDATES = {
    "S1": {"blind": 20, "classify": s1, "basis": None},
    "S2": {"blind": 20, "classify": s2, "basis": "s2_contrast"},
    "S3": {"blind": 20, "classify": s3, "basis": None},
    "S4": {"blind": 24, "classify": s4, "basis": "s4_contrast"},
}


def clear_rate(items) -> dict:
    items = list(items)
    c = sum(1 for b in items if not lost(b))
    return {"n": len(items), "clears": c, "rate": round(c / len(items), 6) if items else None}


def s2_contrast(G: dict) -> dict:
    """Ante 7 Big clear rate: games whose first Ante 6-7 RR swap had r in [0.15, 0.30), against S2 trigger games with
    no Ante 6-7 RR swap before the Ante 7 Big (entrants only)."""
    band, base = [], []
    for g in G.values():
        b = blind_of(g, 20)
        if b is None:
            continue
        sw = first_eval(g, lambda r: r["outcome"] == "swap")
        if sw is not None and 0.15 <= float(sw["r"]) < 0.30:
            band.append(b)
        elif sw is None and s2(g) == "trigger":
            base.append(b)
    A, B = clear_rate(band), clear_rate(base)
    d = A["rate"] - B["rate"] if A["n"] and B["n"] else None
    return {"swap_band_0.15_0.30": A, "trigger_no_swap": B, "d": round(d, 6) if d is not None else None}


def s4_contrast(G: dict) -> dict:
    """Ante 8 Acorn fights with at least one LH decision row against those with none."""
    with_lh, without = [], []
    for g in G.values():
        b = blind_of(g, 24)
        if b is not None and b["blind_key"] == "bl_final_acorn":
            (with_lh if lh_first(g, b) is not None else without).append(b)
    return {"lh_rows": clear_rate(with_lh), "no_lh_rows": clear_rate(without)}


def candidate(G: dict, cid: str, spec: dict) -> dict:
    idx = spec["blind"]
    per, all_c = {}, collections.Counter()
    for k in COPIES:
        c = collections.Counter()
        for (kk, d), g in G.items():
            if kk != k:
                continue
            cls = spec["classify"](g)
            if cls == "trigger":
                b = blind_of(g, idx)
                cls = "trigger_ended_before_blind" if b is None else "trigger_lost" if lost(b) else "trigger_cleared"
                if cls == "trigger_cleared" and g["won"]:
                    c["trigger_cleared_won"] += 1
            c[cls] += 1
        per[str(k)] = dict(c)
        all_c.update(c)
    clears = sum(1 for g in G.values() if blind_of(g, idx) is not None and not lost(blind_of(g, idx)))
    wins = sum(1 for g in G.values() if blind_of(g, idx) is not None and not lost(blind_of(g, idx)) and g["won"])
    w = wins / clears
    L, C = all_c["trigger_lost"], all_c["trigger_cleared"]
    e_max = 100 * L * w / N_GAMES
    floor = max(E_MIN, power_floor(SD_PLAN))
    out = {
        "blind": TRACE_BLINDS[idx], "world": "LHF", "per_copy": per, "pooled": dict(all_c),
        "rule2_in_all_copies": all(per[str(k)].get("trigger_lost", 0) + per[str(k)].get("trigger_cleared", 0) > 0
                                   for k in COPIES),
        "rule2_countable": all_c["cannot_tell"] == 0 or (L + C) > 0,
        "w_blind": round(w, 6), "w_blind_basis": f"{wins} wins / {clears} clears of the {TRACE_BLINDS[idx]}",
        "w_trigger_clears": round(all_c["trigger_cleared_won"] / C, 6) if C else None,
        "arithmetic_not_E": {"E_max_fsave1_frisk0": round(e_max, 6),
                             "break_even_fsave": round(floor / e_max, 6) if e_max else None,
                             "floor_points": round(floor, 6)},
        "basis": globals()[spec["basis"]](G) if spec["basis"] else None,
    }
    return out


def candidates(cache: Path, out: Path) -> None:
    with gzip.open(cache, "rb") as f:
        G = pickle.load(f)["games"]["LHF"]
    res = {"rule4": {"E_min": E_MIN, "sd_plan": SD_PLAN, "sd_sensitivity": SD_SENS, "max_deals": MAX_DEALS,
                     "floor_plan": round(power_floor(SD_PLAN), 6), "floor_sensitivity": round(power_floor(SD_SENS), 6)},
           "list": {cid: candidate(G, cid, spec) for cid, spec in CANDIDATES.items()}}
    prev = json.loads(out.read_text())
    prev["candidates"] = res
    out.write_text(json.dumps(prev, indent=1, default=str) + "\n")
    for cid, c in res["list"].items():
        print(cid, c["blind"], c["pooled"], "w", c["w_blind"], c["arithmetic_not_E"], "basis", c["basis"])
    print(f"wrote {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("load", "readout", "candidates"))
    ap.add_argument("--raw", type=Path, default=RAW)
    ap.add_argument("--cache", type=Path, required=True, help="a scratch pickle of the stripped games (never commit)")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    if a.cmd == "load":
        load(a.raw, a.cache)
    elif a.cmd == "readout":
        readout(a.cache, a.out)
    else:
        candidates(a.cache, a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
