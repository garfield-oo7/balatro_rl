"""Round 32 Phase 0 archive joins (lever_decision.md item 6; brief phase0_brief_data.md D1-D7).

    phase0_joins.py [--archive-root DIR] [--r31-root DIR] [--lists-dir DIR] > phase0_joins.out

Reads only the Round 29 archive (through round30_check.world(), pinned to pairs.csv), the archive's checkpoint files
(per-game file binding and `seconds`), pairs.csv, and, for D4 and the hand-level reconciliation, the Round 31 records
under --r31-root. Writes lists/sample.tsv and lists/identity30.tsv (deterministic) and prints every number the note
uses as `KEY<TAB>VALUE` lines. No game is played.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import csv
import glob
import gzip
import hashlib
import io
import json
import statistics
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
import round30_check as rc  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

HERE = Path(__file__).resolve().parent
SALT = "round32-shop-records-v1"
N_DEALS, N_WORLD = 500, 3000
COPIES = (1, 2, 3)
SLOTS = ("Small", "Big", "Boss")
CELLS = [(a, s) for a in range(1, 9) for s in SLOTS]
A8B = (8, "Boss")
NAMED = [(5, "Big"), (5, "Boss"), (6, "Big"), (6, "Boss"), (7, "Big"), (7, "Boss"), (8, "Boss")]
FLOOR = 0.363029
INTEREST_CAP = 25
# Inherited rates (lever councils: Sol r2, Opus r2): Mac W=12, elapsed factor 1.08 (Round 31 pilot 1.0773);
# Linux W=8, worker-time ratio 2.70 (round29/facts/data_facts.md:220), elapsed factor 1.09.
MAC = dict(workers=12, factor=1.08)
LINUX = dict(workers=8, ratio=2.70, factor=1.09)
PLANET_HAND = {"c_pluto": "High Card", "c_mercury": "Pair", "c_uranus": "Two Pair", "c_venus": "Three of a Kind",
               "c_saturn": "Straight", "c_jupiter": "Flush", "c_earth": "Full House", "c_mars": "Four of a Kind",
               "c_neptune": "Straight Flush", "c_planet_x": "Five of a Kind", "c_ceres": "Flush House",
               "c_eris": "Flush Five"}
BLACK_HOLE = "c_black_hole"
FEATURES = ("network_buy", "network_reroll", "rr78_reroll_no_trade", "rr78_reroll_then_trade", "pack_open_and_pick",
            "real_ao_swap", "ante8_loss", "win", "source_played_treatment", "source_control_fill")


def out(key: str, value) -> None:
    if isinstance(value, float):
        value = f"{value:.6g}"
    print(f"{key}\t{value}")


def sha_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def deal_hash(d: int) -> str:
    return hashlib.sha256(f"{SALT}:{d}".encode("utf-8")).hexdigest()


def canon(x) -> str:
    return json.dumps(x, sort_keys=True)


def q(xs, ps=(0.1, 0.25, 0.5, 0.75, 0.9)) -> str:
    xs = sorted(xs)
    if not xs:
        return "n=0"
    return f"n={len(xs)} " + " ".join(f"p{int(p * 100)}={xs[min(len(xs) - 1, int(p * len(xs)))]}" for p in ps)


def p95(xs) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))]


def cell_name(c) -> str:
    return f"A{c[0]}_{c[1]}"


def pack_kind(key: str) -> str:
    return key.split("_")[1]                            # p_<kind>_<size>_<n>


# ------------------------------------------------------------------------------------------------ loading
def load(archive_root: Path):
    out29 = archive_root / "round29" / "out"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        W, prov = rc.world(out29)
    reads = [ln for ln in buf.getvalue().splitlines() if ln.startswith("read ")]
    out("load.world_outs_read", len(reads))
    out("load.world_outs_all_equal_readout", int(all(ln.endswith("= readout") for ln in reads)))
    out("load.world_games", len(W))
    out("load.world_played_treatment", sum(v == "played" for v in prov.values()))
    out("load.world_control_fill", sum(v == "fill" for v in prov.values()))
    pinned = {}
    for line in (archive_root / "round29" / "sha256.txt").read_text().splitlines():
        s, p = line.split(None, 1)
        pinned[p.strip()] = s
    where, secs, fsha, mism = {}, {}, {}, 0
    for f in sorted(glob.glob(str(out29 / "B??_*" / "ckpt" / "*.jsonl.gz"))):
        rel = str(Path(f).relative_to(out29))
        treat = Path(f).parent.parent.name.endswith("_treatment")
        k = int(Path(f).name.split("shop13c_s", 1)[1][0])
        fsha[rel] = sha_file(Path(f))
        if pinned.get("out/" + rel) != fsha[rel]:
            raise SystemExit(f"REFUSED {rel}: sha256 not the one archive/round29/sha256.txt pins")
        with gzip.open(f, "rt") as h:
            for line in h:
                j = json.loads(line)
                if "row" not in j:
                    continue
                key = (k, int(j["row"]["seed"]))
                if (prov[key] == "played") != treat:
                    continue
                if key in where:
                    raise SystemExit(f"REFUSED {key} in two checkpoint files")
                g = W[key]
                for s in ("row", "events", "blinds", "hands", "rr_log", "ao_log", "hand_events"):
                    mism += canon(j[s]) != canon(g[s])
                where[key], secs[key] = rel, float(j["seconds"])
    if set(where) != set(W):
        raise SystemExit("REFUSED the checkpoint files do not hold exactly the 3,000 world games")
    out("load.ckpt_files_bound", len(fsha))
    out("load.ckpt_files_sha256_match_archive_pins", len(fsha))
    out("load.ckpt_games_matched", len(where))
    out("load.ckpt_vs_world_stream_mismatches", mism)
    return W, prov, where, secs, fsha


# ------------------------------------------------------------------------------------------------ per-game facts
def game_facts(g: dict) -> dict:
    """One world game reduced to its visits (keyed to the next actual blind) and its counts, with integrity checks
    against the row's own counters."""
    row, blinds = g["row"], sorted(g["blinds"], key=lambda b: int(b["blind_no"]))
    won = int(row["won"])
    end = (int(blinds[-1]["ante"]), blinds[-1]["slot"])
    cells = [(int(b["ante"]), b["slot"]) for b in blinds]
    if cells != CELLS[:len(cells)]:
        raise SystemExit(f"REFUSED {row['seed']}: blinds skipped or out of order")
    segs, cur = [], []
    for e in g["events"]:
        cur.append(e)
        if e["action"] == "NextRound":
            segs.append(cur)
            cur = []
    nv = int(row["shop_visits"])
    if cur or len(segs) != nv or nv != len(blinds) - 1:  # a shop after every blind but the last (lost, or the win)
        raise SystemExit(f"REFUSED {row['seed']}: {len(segs)} NextRound segments, {nv} visits, {len(blinds)} blinds")
    dollars = [int(x) for x in row["dollars_at_shops"].split()]
    interest = [int(x) for x in row["interest"].split()]
    rr = collections.defaultdict(list)
    for r in g["rr_log"]:
        rr[int(r["visit"])].append(r)
    ao = {int(r["visit"]): r for r in g["ao_log"]}
    visits = []
    for i, seg in enumerate(segs, start=1):
        nb = blinds[i]                                   # the next actual blind (blind_no i + 1)
        a = int(nb["ante"])
        if int(row["visits"][i - 1]["ante"]) != a or dollars[i - 1] != int(row["visits"][i - 1]["dollars_in"]):
            raise SystemExit(f"REFUSED {row['seed']} visit {i}: ante or entry cash not the next blind's")
        ev = seg
        rrs = rr.get(i, [])
        evals = [r for r in rrs if r["kind"] == "eval"]
        if any(int(r["ante"]) != a for r in rrs) or (i in ao and int(ao[i]["ante"]) != a):
            raise SystemExit(f"REFUSED {row['seed']} visit {i}: rr_log or ao_log ante differs")
        head = next((r for r in evals if int(r["k"]) == 0), None)
        visits.append({"i": i, "ante": a, "slot": nb["slot"], "cell": (a, nb["slot"]), "entry": dollars[i - 1],
                       "interest": interest[i - 1], "events": ev, "exit_post_rr": int(seg[-1]["dollars"]),
                       "exit_pre_rr": None if head is None else int(head["dollars"]),
                       "min_cash": min(int(e["dollars"]) for e in ev),
                       "min_cash_network": min([int(e["dollars"]) for e in ev[:-1] if e["rule"] == ""] +
                                               [int(seg[-1]["dollars"]) if head is None else int(head["dollars"])]),
                       "rr_evals": evals, "rr_rerolls": [r for r in rrs if r["kind"] == "reroll"],
                       "rr_head": head, "ao": ao.get(i)})
    return {"won": won, "end": end, "blinds": blinds, "visits": visits, "row": row,
            "hand_events": g["hand_events"], "hands": g["hands"]}


def integrity(F: dict) -> collections.Counter:
    """Stream-derived counts against the row's own counters, per game."""
    bad = collections.Counter()
    for key, f in F.items():
        row, vs = f["row"], f["visits"]
        ev = [e for v in vs for e in v["events"]]
        n = collections.Counter((e["rule"], e["action"]) for e in ev)
        rr_ev = [r for v in vs for r in v["rr_evals"]]
        rr_rr = [r for v in vs for r in v["rr_rerolls"]]
        aos = [v["ao"] for v in vs if v["ao"] is not None]
        checks = {
            "rr_rerolls": (n[("RR", "Reroll")], len(rr_rr), int(row["rr_rerolls"])),
            "rr_swaps": (n[("RAO", "BuyCard")], n[("RAO", "SellJoker")],
                         sum(r["outcome"] == "swap" for r in rr_ev), int(row["rr_swaps"])),
            "rr_evaluations": (len(rr_ev), int(row["rr_evaluations"])),
            "rr_spend": (sum(int(e["cost"]) for e in ev if e["rule"] == "RR"), sum(int(r["price"]) for r in rr_rr),
                         int(row["rr_spend"])),
            "rr_steps": (n[("RR", "Reroll")] + n[("RAO", "BuyCard")] + n[("RAO", "SellJoker")], int(row["rr_steps"])),
            "ao_swaps": (sum(int(a["swaps"]) for a in aos), int(row["ao_swaps"])),
            "ao_firings": (len(aos), int(row["ao_firings"])),
            "ao_changing": (sum(int(a["changed"]) for a in aos), int(row["ao_changing_firings"])),
            "engine_steps": (int(row["agent_steps"]) + int(row["rr_steps"]) + int(row["ao_swaps"]),
                             int(row["engine_steps"])),
            "visit_net_rerolls": (tuple(sum(e["action"] == "Reroll" and e["rule"] == "" for e in v["events"])
                                        for v in vs), tuple(int(x["rerolls"]) for x in row["visits"])),
            "visit_net_reroll_spend": (tuple(sum(int(e["cost"]) for e in v["events"] if e["action"] == "Reroll"
                                                 and e["rule"] == "") for v in vs),
                                       tuple(int(x["reroll_spend"]) for x in row["visits"])),
            "visit_packs_opened": (tuple(sum(e["action"] == "OpenBooster" for e in v["events"]) for v in vs),
                                   tuple(int(x["packs_opened"]) for x in row["visits"])),
        }
        for name, vals in checks.items():
            bad[name] += len(set(vals)) != 1
    return bad


# ------------------------------------------------------------------------------------------------ D1
def build_sample(W, prov, where, fsha):
    pairs = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(rc.PAIRS_CSV))}
    deals = sorted({d for _, d in W}, key=deal_hash)
    rank = {d: i + 1 for i, d in enumerate(deals)}
    in500 = set(deals[:N_DEALS])
    end = {k: (int(p["world_end_ante"]), p["world_end_slot"]) for k, p in pairs.items()}
    arrival = {k for k, c in end.items() if c == A8B}
    sample = {k for k in W if k[1] in in500} | arrival
    arrivals = sorted(arrival, key=lambda k: (rank[k[1]], k[0]))
    rest = sorted((k for k in sample if k not in arrival), key=lambda k: (rank[k[1]], k[0]))
    order = arrivals + rest
    rows = []
    for i, k in enumerate(order, start=1):
        p = pairs[k]
        rows.append({"run_order": i, "copy": k[0], "deal": k[1], "hash_rank": rank[k[1]], "in_500": int(k[1] in in500),
                     "a8_boss_arrival": int(k in arrival),
                     "source": "played_treatment" if prov[k] == "played" else "control_fill",
                     "archive_file": where[k], "end_cell": cell_name(end[k]), "won": int(p["world_won"]),
                     "design_weight": 1 if k in arrival else 2, "archive_sha256": fsha[where[k]]})
    out("D1.world_deals", len(deals))
    out("D1.sample_games", len(order))
    out("D1.sample_deals", len({k[1] for k in order}))
    for c in COPIES:
        out(f"D1.sample_games_copy{c}", sum(k[0] == c for k in order))
    out("D1.a8_boss_arrivals", len(arrival))
    out("D1.a8_boss_arrivals_inside_500", sum(k[1] in in500 for k in arrival))
    out("D1.a8_boss_arrivals_extra_deals", len({k[1] for k in arrival if k[1] not in in500}))
    out("D1.a8_boss_arrivals_won", sum(int(pairs[k]["world_won"]) for k in arrival))
    out("D1.a8_boss_arrivals_lost", sum(1 - int(pairs[k]["world_won"]) for k in arrival))
    out("D1.games_on_500_deals", sum(k[1] in in500 for k in order))
    out("D1.non_arrival_games", len(rest))
    out("D1.design_weight_sum", sum(r["design_weight"] for r in rows))
    out("D1.sample_wins", sum(r["won"] for r in rows))
    out("D1.sample_played_treatment", sum(r["source"] == "played_treatment" for r in rows))
    out("D1.sample_control_fill", sum(r["source"] == "control_fill" for r in rows))
    out("D1.sample_archive_files", len({r["archive_file"] for r in rows}))
    for v in ("first_deal_in_hash_order", "500th_deal_in_hash_order"):
        out(f"D1.{v}", deals[0] if v.startswith("first") else deals[N_DEALS - 1])
    return rows, rank, in500


def write_tsv(path: Path, rows: list[dict]) -> str:
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f.getvalue().encode())
    return sha_file(path)


# ------------------------------------------------------------------------------------------------ D2
def cell_table(F, weight):
    loss, arr, clear, wins_after = (collections.Counter() for _ in range(4))
    for k, f in F.items():
        w = weight(k)
        if w == 0:
            continue
        for b in f["blinds"]:
            c = (int(b["ante"]), b["slot"])
            arr[c] += w
            if b["outcome"] == "beaten":
                clear[c] += w
                wins_after[c] += w * f["won"]
            else:
                loss[c] += w
    return loss, arr, clear, wins_after


def conversion(c, clear, wins_after) -> float:
    return 1.0 if c == A8B else 0.5 * wins_after[c] / clear[c]


def d2(F, wt):
    lossW, arrW, clearW, waW = cell_table(F, lambda k: 1)
    lossS, arrS, clearS, waS = cell_table(F, wt)
    conv = {c: conversion(c, clearW, waW) for c in CELLS if clearW[c]}
    convS = {c: conversion(c, clearS, waS) for c in CELLS if clearS[c]}
    out("D2.world_wins", sum(f["won"] for f in F.values()))
    tot = totS = totSs = 0.0
    for c in CELLS:
        if not lossW[c] and not lossS[c]:
            continue
        n = cell_name(c)
        frac = waW[c] / clearW[c] if clearW[c] else float("nan")
        ceil_w = 100 * lossW[c] / N_WORLD * conv[c]
        ceil_s = 100 * lossS[c] / N_WORLD * conv[c]
        ceil_ss = 100 * lossS[c] / N_WORLD * convS[c]
        tot, totS, totSs = tot + ceil_w, totS + ceil_s, totSs + ceil_ss
        out(f"D2.world.{n}", f"losses={lossW[c]} arrivals={arrW[c]} clears={clearW[c]} "
                             f"win_given_clear={frac:.4f} conversion={conv[c]:.4f} ceiling={ceil_w:.4f}")
        out(f"D2.sample_weighted.{n}", f"losses_w={lossS[c]} arrivals_w={arrS[c]} clears_w={clearS[c]} "
                                       f"ceiling_world_conv={ceil_s:.4f} conversion_sample={convS[c]:.4f} "
                                       f"ceiling_sample_conv={ceil_ss:.4f}")
    out("D2.world.sum_ceilings", f"{tot:.4f}")
    out("D2.sample_weighted.sum_ceilings_world_conv", f"{totS:.4f}")
    out("D2.sample_weighted.sum_ceilings_sample_conv", f"{totSs:.4f}")
    out("D2.floor_points", FLOOR)
    return conv


# ------------------------------------------------------------------------------------------------ D3
def d3(F, S, in500):
    """Shop decisions by next-blind ante and copy (raw counts over the 1,655 sample games), plus per-visit means over
    the 1,500 games of the 500 deals, split by game outcome."""
    T = collections.defaultdict(collections.Counter)  # (ante, copy) -> counter
    cash = collections.defaultdict(lambda: collections.defaultdict(list))
    for k in S:
        f = F[k]
        for v in f["visits"]:
            t = T[(v["ante"], k[0])]
            t["visits"] += 1
            t["interest_paid"] += v["interest"]
            cash[v["ante"]]["entry"].append(v["entry"])
            cash[v["ante"]]["exit_post_rr"].append(v["exit_post_rr"])
            if v["exit_pre_rr"] is not None:
                cash[v["ante"]]["exit_pre_rr"].append(v["exit_pre_rr"])
            last_pack = None
            for e in v["events"]:
                a, r, s = e["action"], e["rule"], e["set"]
                src = {"": "net", "RR": "rr78", "RAO": "rtrade"}[r]
                if a == "BuyCard":
                    t[f"buy.{src}.{s}"] += 1
                    t[f"buy.{src}.{s}.$"] += int(e["cost"])
                elif a == "OpenBooster":
                    last_pack = pack_kind(e["key"])
                    t[f"pack_open.{last_pack}"] += 1
                    t[f"pack_open.{last_pack}.$"] += int(e["cost"])
                elif a == "PickPackCard":
                    t[f"pack_pick.{last_pack}.{s}"] += 1
                elif a == "SkipPack":
                    t[f"pack_skip.{last_pack}"] += 1
                elif a == "UseConsumable":
                    t[f"use.{e['phase']}.{s}"] += 1
                    t[f"use_key.{e['phase']}.{s}.{e['key']}"] += 1
                elif a == "SellJoker":
                    t[f"sell.{src}.{e['phase']}"] += 1
                elif a == "Reroll":
                    t[f"reroll.{src}"] += 1
                    t[f"reroll.{src}.$"] += int(e["cost"])
                elif a == "RedeemVoucher":
                    t["voucher.redeem"] += 1
            for r in v["rr_evals"]:
                t["r_eval"] += 1
                t[f"r_eval.{r['outcome']}"] += 1
            if v["rr_head"] is not None:
                t["rr_firing"] += 1
                t["rr_firing.n_offers>=1"] += int(int(v["rr_head"]["n_offers"]) >= 1)
                t[f"rr_firing_stop.{v['rr_head']['firing_stop']}"] += 1
                t["rr_interest_cap_not_25"] += sum(int(r["interest_cap"]) != INTEREST_CAP for r in v["rr_rerolls"])
            if v["ao"] is not None:
                t["ao_firing"] += 1
                t["ao_swaps"] += int(v["ao"]["swaps"])
                t["ao_changed"] += int(v["ao"]["changed"])
        for e in f["hand_events"]:
            b = next(b for b in f["blinds"] if int(b["entry_step"]) <= int(e["step"]) < int(b["end_step"]))
            T[(int(b["ante"]), k[0])][f"hand_phase.{e['action']}"] += 1
    metrics = sorted({m for t in T.values() for m in t})
    for a in range(1, 9):
        for m in metrics:
            vals = [T[(a, c)][m] for c in COPIES]
            if any(vals):
                out(f"D3.ante{a}.{m}", f"total={sum(vals)} s1={vals[0]} s2={vals[1]} s3={vals[2]}")
    for a in range(1, 9):
        for name, xs in sorted(cash[a].items()):
            out(f"D3.ante{a}.cash.{name}", q(xs))
    # all-sample totals and stream sources
    tot = collections.Counter()
    for t in T.values():
        tot.update(t)
    for m in metrics:
        out(f"D3.total.{m}", tot[m])
    # per-visit means over the 1,500 games of the 500 deals, by game outcome (won / lost)
    grp = collections.defaultdict(collections.Counter)
    for k in S:
        if k[1] not in in500:
            continue
        f = F[k]
        o = "won" if f["won"] else "lost"
        for v in f["visits"]:
            if v["ante"] < 5:
                continue
            g = grp[(v["ante"], o)]
            g["visits"] += 1
            g["entry_cash"] += v["entry"]
            for e in v["events"]:
                if e["rule"] == "" and e["action"] in ("BuyCard", "OpenBooster", "Reroll", "UseConsumable"):
                    g[f"net.{e['action']}.{e['set'] or '-'}"] += 1
                if e["rule"] == "RR":
                    g["rr78.Reroll"] += 1
                if e["rule"] == "RAO" and e["action"] == "BuyCard":
                    g["rtrade"] += 1
    for (a, o), g in sorted(grp.items()):
        n = g["visits"]
        out(f"D3.per_visit_1500.ante{a}.{o}", " ".join(f"{m}={g[m] / n:.3f}" for m in sorted(g) if m != "visits")
            + f" visits={n}")


# ------------------------------------------------------------------------------------------------ D4
def d4(W, r31: Path):
    out("D4.r29.offers_stream_nonempty_games", sum(bool(g.get("offers")) for g in W.values()))
    out("D4.r29.streams", " ".join(sorted(k for k in next(iter(W.values())) if k not in ("row", "file", "arm",
                                                                                         "identity"))))
    ev = [e for g in W.values() for v in g["rr_log"] for e in [v] if v["kind"] == "eval"]
    out("D4.r29.rr_eval_rows", len(ev))
    out("D4.r29.rr_eval_rows_with_buy_key", sum(bool(r["buy_key"]) for r in ev))
    out("D4.r29.rr_eval_antes", " ".join(f"{a}:{n}" for a, n in sorted(collections.Counter(int(r["ante"]) for r in ev)
                                                                      .items())))
    out("D4.r29.event_columns", " ".join(sorted({c for g in W.values() for e in g["events"] for c in e})))
    caps = sorted(glob.glob(str(r31 / "shadow" / "captures" / "*" / "*.json.gz")))
    phases, nonempty, keys = collections.Counter(), collections.Counter(), collections.Counter()
    for p in caps:
        d = json.load(gzip.open(p))
        phases[d["d"]["phase"]] += 1
        keys[" ".join(sorted(d))] += 1
        for area in ("shop_jokers", "shop_booster", "shop_vouchers", "pack_cards"):
            nonempty[area] += bool(d["d"]["areas"].get(area))
    out("D4.r31.shadow_captures", len(caps))
    out("D4.r31.capture_phases", " ".join(f"{k}:{v}" for k, v in sorted(phases.items())))
    out("D4.r31.capture_nonempty_shop_areas", " ".join(f"{a}:{nonempty[a]}" for a in
                                                       ("shop_jokers", "shop_booster", "shop_vouchers", "pack_cards")))
    out("D4.r31.capture_top_keys", " | ".join(sorted(keys)))
    for run in ("smoke", "pilot", "shadow"):
        n_off = n_games = 0
        trace = 0
        streams = set()
        for p in sorted(glob.glob(str(r31 / run / "ckpt" / "*.jsonl"))):
            for line in open(p):
                j = json.loads(line)
                if "row" not in j:
                    continue
                n_games += 1
                n_off += bool(j.get("offers"))
                trace += "trace" in j
                streams |= set(j)
        out(f"D4.r31.{run}.ckpt_games", n_games)
        out(f"D4.r31.{run}.offers_nonempty", n_off)
        out(f"D4.r31.{run}.games_with_trace", trace)
        out(f"D4.r31.{run}.streams", " ".join(sorted(streams - {"row", "identity", "thresholds"})))
        res = r31 / run / "panel" / "results.json.gz"
        if res.exists():
            doc = json.load(gzip.open(res))
            jobs = doc.get("results", [])
            out(f"D4.r31.{run}.results_jobs_with_offers", sum(bool(j.get("offers")) for j in jobs))


def hand_level_check(r31: Path):
    """Does a PickPackCard of a Planet count as a use (and level the hand)? Test against the Round 31 shadow captures:
    (1) event-derived planet uses before the capture step against the engine's own consumeable_usage.by_key, with and
    without pack picks; (2) event-derived hand levels against hands.*.level, the residuals attributed to The Arm
    (lowers a level) or a level-changing joker on the board (Space Joker, Burnt Joker)."""
    games = {}
    for p in sorted(glob.glob(str(r31 / "shadow" / "ckpt" / "*.jsonl"))):
        k = int(Path(p).name.split("shop13c_s", 1)[1][0])
        for line in open(p):
            j = json.loads(line)
            if "row" in j:
                games[(k, int(j["row"]["seed"]))] = j
    res = collections.Counter()
    for p in sorted(glob.glob(str(r31 / "shadow" / "captures" / "*" / "*.json.gz"))):
        k = int(Path(p).parent.name.split("shop13c_s", 1)[1][0])
        d = json.load(gzip.open(p))
        g = games.get((k, int(d["deal"])))
        if g is None:
            res["capture_without_game"] += 1
            continue
        step, D = int(d["step"]), d["d"]
        lv = {h: int(v["level"]) for h, v in D["hands"].items()}
        usage = {x: n for x, n in D["consumeable_usage"]["by_key"].items() if x in PLANET_HAND or x == BLACK_HOLE}
        jokers = {j.get("center") for j in D["areas"]["jokers"]}
        arm = int(D["sets"]["bosses_used"].get("bl_arm", 0)) > 0
        res["captures"] += 1
        res["captures_with_level_above_1"] += any(x > 1 for x in lv.values())
        for model in ("with_pack_picks", "without_pack_picks"):
            used = collections.Counter()
            for e in g["events"] + g["hand_events"]:
                if int(e["step"]) < step and (e["key"] in PLANET_HAND or e["key"] == BLACK_HOLE) and \
                        (e["action"] == "UseConsumable" or (e["action"] == "PickPackCard" and model == "with_pack_picks")):
                    used[e["key"]] += 1
            res[f"usage_equal.{model}"] += dict(used) == usage
            pred = collections.Counter()
            for x, n in used.items():
                for h in (lv if x == BLACK_HOLE else [PLANET_HAND[x]]):
                    pred[h] += n
            ok = all(lv[h] == 1 + pred[h] for h in lv)
            res[f"levels_equal.{model}"] += ok
            if model == "with_pack_picks" and not ok:
                why = "arm" if arm else "space_or_burnt_joker" if jokers & {"j_space", "j_burnt"} else "unexplained"
                res[f"levels_differ.with_pack_picks.{why}"] += 1
    for k_, v in sorted(res.items()):
        out(f"D6.levels_check.{k_}", v)


# ------------------------------------------------------------------------------------------------ D5
def d5(F, S):
    c, per_type = collections.Counter(), collections.Counter()
    for k in S:
        for v in F[k]["visits"]:
            for e in v["events"]:
                c[(e["phase"], e["action"], e["rule"] or "network")] += 1
                per_type[e["action"]] += 1
            if v["ao"] is not None:
                c[("shop", "SwapJokersLeft_or_Right", "AO_ao_log")] += int(v["ao"]["swaps"])
        for e in F[k]["hand_events"]:
            c[(e["phase"], e["action"], "hand_events")] += 1
    for (ph, a, r), n in sorted(c.items()):
        out(f"D5.taken.{ph}.{a}.{r}", n)
    ao = c[("shop", "SwapJokersLeft_or_Right", "AO_ao_log")]
    for t in ActionType:
        extra = f" ao_log_swaps_direction_not_recorded={ao}" if t.name.startswith("SwapJokers") else ""
        out(f"D5.action_type.{int(t):02d}.{t.name}", f"shop_and_pack_events={per_type[t.name]}{extra}")


# ------------------------------------------------------------------------------------------------ D6
def first_visit(f, A, cond=lambda v: True):
    return next((v for v in f["visits"] if v["ante"] >= A and cond(v)), None)


def d6(F, S, wt, conv):
    families = {
        "generic_any_shop": lambda v: True,
        "economy_cash_below_cap_any_recorded_step": lambda v: v["min_cash"] < INTEREST_CAP,
        "economy_cash_below_cap_network_decision": lambda v: v["min_cash_network"] < INTEREST_CAP,
        "economy_cash_below_cap_at_entry": lambda v: v["entry"] < INTEREST_CAP,
        "rr_exit_joker_offer_seen": lambda v: v["rr_head"] is not None and int(v["rr_head"]["n_offers"]) >= 1,
    }
    vs = [v for k in S for v in F[k]["visits"]]
    out("D6.economy.visits_below_cap_any_recorded_step", sum(v["min_cash"] < INTEREST_CAP for v in vs))
    out("D6.economy.visits_below_cap_network_decision", sum(v["min_cash_network"] < INTEREST_CAP for v in vs))
    out("D6.economy.visits_below_cap_only_at_scripted_or_post_rr_rows",
        sum(v["min_cash"] < INTEREST_CAP <= v["min_cash_network"] for v in vs))
    for label, weight, keys in (("sample_weighted", wt, S), ("world", lambda k: 1, list(F))):
        for fam, cond in families.items():
            if label == "world" and fam != "generic_any_shop":
                continue
            for A in range(1, 9):
                N_all, N_h = collections.Counter(), collections.Counter()
                for k in keys:
                    f = F[k]
                    if f["won"]:
                        continue
                    v = first_visit(f, A, cond)
                    if v is None:
                        continue
                    N_all[f["end"]] += weight(k)
                    if f["end"][0] <= v["ante"] + 1:
                        N_h[f["end"]] += weight(k)
                e_all = sum(100 * n / N_WORLD * conv[c] for c, n in N_all.items())
                e_h = sum(100 * n / N_WORLD * conv[c] for c, n in N_h.items())
                out(f"D6.{label}.{fam}.A{A}", f"E_max_all_later={e_all:.4f} E_max_horizon={e_h:.4f} "
                                              f"losing_games_w={sum(N_all.values())} "
                                              f"pass_all_later={int(e_all >= FLOOR)} pass_horizon={int(e_h >= FLOOR)}")
                if label == "sample_weighted" and fam == "generic_any_shop":
                    out(f"D6.{label}.{fam}.A{A}.by_cell", " ".join(f"{cell_name(c)}:{N_all[c]}"
                                                                    for c in CELLS if N_all[c]))
    # descriptive context (outcome-conditioned) at the named cells, sample games, unweighted
    for c in NAMED:
        ks = [k for k in S if not F[k]["won"] and F[k]["end"] == c]
        last = [F[k]["visits"][-1] for k in ks]
        out(f"D6.context.{cell_name(c)}.games", len(ks))
        out(f"D6.context.{cell_name(c)}.last_shop_entry_cash", q([v["entry"] for v in last]))
        out(f"D6.context.{cell_name(c)}.last_shop_exit_cash_post_rr", q([v["exit_post_rr"] for v in last]))
        out(f"D6.context.{cell_name(c)}.last_shop_entry_below_cap", sum(v["entry"] < INTEREST_CAP for v in last))
        lev = top_known = 0
        for k in ks:
            f = F[k]
            lb = f["blinds"][-1]
            hs = [h for h in f["hands"] if int(h["blind_no"]) == int(lb["blind_no"]) and not h["null"]]
            if not hs:
                continue
            top_known += 1
            top = collections.Counter(h["hand_type"] for h in hs).most_common(1)[0][0]
            n = 0
            for v in f["visits"]:
                for e in v["events"]:
                    if e["action"] in ("UseConsumable", "PickPackCard") and \
                            (PLANET_HAND.get(e["key"]) == top or e["key"] == BLACK_HOLE):
                        n += 1
            for e in f["hand_events"]:
                if e["action"] == "UseConsumable" and int(e["step"]) < int(lb["entry_step"]) and \
                        (PLANET_HAND.get(e["key"]) == top or e["key"] == BLACK_HOLE):
                    n += 1
            lev += n > 0
        out(f"D6.context.{cell_name(c)}.top_hand_known", top_known)
        out(f"D6.context.{cell_name(c)}.top_hand_levelled_by_planet", lev)


# ------------------------------------------------------------------------------------------------ D6b
def features(f, prov_k) -> set:
    ev = [e for v in f["visits"] for e in v["events"]]
    got = set()
    if any(e["action"] == "BuyCard" and e["rule"] == "" for e in ev):
        got.add("network_buy")
    if any(e["action"] == "Reroll" and e["rule"] == "" for e in ev):
        got.add("network_reroll")
    for v in f["visits"]:
        h = v["rr_head"]
        if h is None:
            continue
        if int(h["firing_rerolls"]) > 0 and int(h["firing_swap_k"]) == -1:
            got.add("rr78_reroll_no_trade")
        if int(h["firing_swap_k"]) >= 1:
            got.add("rr78_reroll_then_trade")
    if any(e["action"] == "OpenBooster" for e in ev) and any(e["action"] == "PickPackCard" for e in ev):
        got.add("pack_open_and_pick")
    if any(v["ao"] is not None and int(v["ao"]["changed"]) for v in f["visits"]):
        got.add("real_ao_swap")
    if f["end"][0] == 8 and not f["won"]:
        got.add("ante8_loss")
    if f["won"]:
        got.add("win")
    got.add("source_played_treatment" if prov_k == "played" else "source_control_fill")
    return got


def d6b(F, S, prov, rank, sample_rows):
    walk = sorted(S, key=lambda k: (rank[k[1]], k[0]))
    feats = {k: features(F[k], prov[k]) for k in walk}
    chosen, why = [], {}
    for feat in FEATURES:
        k = next((k for k in walk if feat in feats[k]), None)
        out(f"D6b.first.{feat}", "none" if k is None else f"copy={k[0]} deal={k[1]} walk={walk.index(k) + 1}")
        if k is None:
            continue
        if k not in why:
            chosen.append(k)
            why[k] = []
        why[k].append(feat)
    for k in walk:
        if len(chosen) >= 30:
            break
        if k not in why:
            chosen.append(k)
            why[k] = ["fill"]
    by = {(r["copy"], r["deal"]): r for r in sample_rows}
    rows = []
    for k in sorted(chosen, key=lambda k: (rank[k[1]], k[0])):
        r = by[k]
        rows.append({"walk_index": walk.index(k) + 1, "copy": k[0], "deal": k[1], "hash_rank": rank[k[1]],
                     "chosen_for": ",".join(why[k]), "features": ",".join(x for x in FEATURES if x in feats[k]),
                     "source": r["source"], "end_cell": r["end_cell"], "won": r["won"], "run_order": r["run_order"],
                     "archive_file": r["archive_file"], "archive_sha256": r["archive_sha256"]})
    out("D6b.pairs", len(rows))
    out("D6b.required_features_covered", sum(any(x in feats[k] for k in chosen) for x in FEATURES))
    out("D6b.deals", len({k[1] for k in chosen}))
    out("D6b.max_walk_index", max(r["walk_index"] for r in rows))
    for x in FEATURES:
        out(f"D6b.games_covering.{x}", sum(x in feats[k] for k in chosen))
    out("D6b.sample_games_with_feature", " ".join(f"{x}:{sum(x in feats[k] for k in walk)}" for x in FEATURES))
    return rows


# ------------------------------------------------------------------------------------------------ D6c
def d6c(F, S):
    per = collections.defaultdict(list)
    for k in S:
        f = F[k]
        ev = [e for v in f["visits"] for e in v["events"]]
        per["shop_visits"].append(len(f["visits"]))
        per["network_shop_decisions"].append(sum(e["rule"] == "" and e["phase"] == "shop" for e in ev))
        per["pack_decisions"].append(sum(e["phase"] == "pack_opening" for e in ev))
        per["rr78_helper_steps"].append(sum(e["rule"] in ("RR", "RAO") for e in ev))
        per["rr78_rerolls"].append(sum(e["rule"] == "RR" for e in ev))
        per["r_trade_checks"].append(sum(len(v["rr_evals"]) for v in f["visits"]))
        per["rr_firings"].append(sum(v["rr_head"] is not None for v in f["visits"]))
        per["ao_steps"].append(sum(int(v["ao"]["swaps"]) for v in f["visits"] if v["ao"] is not None))
        per["ao_firings"].append(sum(v["ao"] is not None for v in f["visits"]))
        per["all_shop_and_pack_decisions"].append(len(ev) + per["ao_steps"][-1])
    for m, xs in per.items():
        out(f"D6c.{m}", f"mean={statistics.mean(xs):.2f} p95={p95(xs)} max={max(xs)} total={sum(xs)} games={len(xs)}")


# ------------------------------------------------------------------------------------------------ D7
def hours(s: float):
    mac = s * MAC["factor"] / MAC["workers"] / 3600
    lin = s * LINUX["ratio"] * LINUX["factor"] / LINUX["workers"] / 3600
    return mac, lin


def d7(F, S, secs, sample_rows, in500, rank):
    allk = list(F)
    out("D7.all.mean_seconds", f"{statistics.mean(secs[k] for k in allk):.2f}")
    out("D7.all.sum_seconds", f"{sum(secs[k] for k in allk):.1f}")
    out("D7.sample.mean_seconds", f"{statistics.mean(secs[k] for k in S):.2f}")
    out("D7.sample.sum_seconds", f"{sum(secs[k] for k in S):.1f}")
    for c in COPIES:
        for lab, ks in (("all", allk), ("sample", S)):
            xs = [secs[k] for k in ks if k[0] == c]
            out(f"D7.{lab}.copy{c}.mean_seconds", f"{statistics.mean(xs):.2f} n={len(xs)}")
    for a in range(1, 9):
        for lab, ks in (("all", allk), ("sample", S)):
            xs = [secs[k] for k in ks if F[k]["end"][0] == a]
            if xs:
                out(f"D7.{lab}.end_ante{a}.mean_seconds", f"{statistics.mean(xs):.2f} n={len(xs)}")
    xs = [secs[k] for k in S if F[k]["won"]]
    out("D7.sample.won.mean_seconds", f"{statistics.mean(xs):.2f} n={len(xs)}")
    marks = {}
    order = [(r["copy"], r["deal"]) for r in sample_rows]
    n_arr = sum(r["a8_boss_arrival"] for r in sample_rows)
    base = sum(secs[k] for k in order[:n_arr])
    marks["after_341_arrivals"] = (base, n_arr)
    # cumulative at the point the first k deals of the 500 (hash order) are complete
    by_deal = collections.defaultdict(float)
    for k in order[n_arr:]:
        by_deal[k[1]] += secs[k]
    deals500 = sorted(in500, key=lambda d: rank[d])
    run = base
    for j, d in enumerate(deals500, start=1):
        run += by_deal[d]
        if j in (100, 250, 400, 500):
            marks[f"after_{j}_deals"] = (run, None)
    mac, lin = hours(marks["after_341_arrivals"][0])
    out("D7.forecast.after_341_arrivals", f"worker_s={marks['after_341_arrivals'][0]:.0f} mac_h={mac:.2f} "
                                         f"linux_h={lin:.2f}")
    for j in (100, 250, 400, 500):
        s = marks[f"after_{j}_deals"][0]
        mac, lin = hours(s)
        out(f"D7.forecast.after_{j}_deals", f"worker_s={s:.0f} mac_h={mac:.2f} linux_h={lin:.2f}")
    mac, lin = hours(sum(secs[k] for k in allk))
    out("D7.forecast.all_3000", f"mac_h={mac:.2f} linux_h={lin:.2f}")
    out("D7.rates", f"mac=s*{MAC['factor']}/{MAC['workers']}/3600 linux=s*{LINUX['ratio']}*{LINUX['factor']}/"
                    f"{LINUX['workers']}/3600 (inherited from the lever councils)")


# ------------------------------------------------------------------------------------------------ main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive-root", default="/home/lostcase/personal_projects/balatro_rl/archive")
    ap.add_argument("--r31-root", default="/home/lostcase/balatro_backup/from_mac/round31/out")
    ap.add_argument("--lists-dir", default=str(HERE.parent / "lists"))
    a = ap.parse_args()
    W, prov, where, secs, fsha = load(Path(a.archive_root))
    F = {k: game_facts(g) for k, g in W.items()}
    for name, n in sorted(integrity(F).items()):
        out(f"load.integrity_mismatch_games.{name}", n)
    sample_rows, rank, in500 = build_sample(W, prov, where, fsha)
    S = [(r["copy"], r["deal"]) for r in sample_rows]
    wmap = {(r["copy"], r["deal"]): r["design_weight"] for r in sample_rows}
    wt = lambda k: wmap.get(k, 0)  # noqa: E731
    sample_sha = write_tsv(Path(a.lists_dir) / "sample.tsv", sample_rows)
    out("D1.sample_tsv_sha256", sample_sha)
    conv = d2(F, wt)
    d3(F, S, in500)
    d4(W, Path(a.r31_root))
    d5(F, S)
    d6(F, S, wt, conv)
    hand_level_check(Path(a.r31_root))
    id_rows = d6b(F, S, prov, rank, sample_rows)
    out("D6b.identity30_tsv_sha256", write_tsv(Path(a.lists_dir) / "identity30.tsv", id_rows))
    d6c(F, S)
    d7(F, S, secs, sample_rows, in500, rank)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
