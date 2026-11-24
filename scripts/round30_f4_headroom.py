"""Round 30 Stage F, F4: DC headroom, the gate quantity (facts_plan.md section 2, F4, exact definition).

- World: the Round 29 Stage B LHF world on 980000-980999 (the played LHF game where Round 29 played one, else the
  control game; data/round29_lhf_980000/README.md). 3,000 games, all in the denominator. Read from
  archive/round29/out through round29_record.load (each results file's sha256 the one readoutB.json binds); every
  game's blinds and win are matched to pairs.csv.
- Purchase: the first shop visit, over the antes whose F1 voucher is Director's Cut, with `dollars_in` >= $35. A game
  with a missing visit or blind record counts as not buying (counted).
- Reroll: a buying game that reaches the Ante 8 Boss with a boss on the F3 list (Violet Vessel, Amber Acorn, Crimson
  Heart) and `entry_dollars` >= $20 at that blind.
- Loss rate of a boss: non-wins over arrivals at the Ante 8 Boss with that blind_key (a dead end or truncation is a
  loss). Value per reroll: the listed boss's loss rate minus the equal-weighted mean of the four other showdown
  bosses' loss rates.
- (a) in-sample loss rates (the same LHF world); (b) Round 27 LH2RR78AOa4 on 966000-966599 (the filled world in
  data/round27_rr78_966000), applied to the same rerolling games.
- Gate value = the smaller of (a) and (b): 100 x sum of value per reroll over rerolling games / 3,000, unrounded.
Descriptive: the $10-buy version (purchase at the first DC-ante visit with `dollars_in` >= $10, reroll rule unchanged).

    python scripts/round30_f4_headroom.py --list notes/decisions/rust_port/round30/facts/voucher_list_980000_980999.tsv
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
ARCHIVE = Path("~/personal_projects/balatro_rl/archive/round29/out").expanduser()
R27 = ROOT / "data" / "round27_rr78_966000" / "shop_baseline"
DC = "v_directors_cut"
SHOWDOWN = ("bl_final_acorn", "bl_final_bell", "bl_final_heart", "bl_final_leaf", "bl_final_vessel")
F3 = ("bl_final_vessel", "bl_final_acorn", "bl_final_heart")
BUY_AT, REROLL_AT = 35, 20
N_WORLD = 3000
COPIES = (1, 2, 3)


def ante8_boss(blinds: list[dict]) -> dict | None:
    xs = [b for b in blinds if int(b["ante"]) == 8 and b["slot"] == "Boss"]
    if len(xs) > 1:
        raise SystemExit(f"two Ante 8 Boss rows for deal {xs[0]['seed']}")
    return xs[0] if xs else None


def loss_rates(arrivals: dict[str, list[int]]) -> dict[str, dict]:
    """boss -> {arrivals, wins, loss}; arrivals[boss] is a list of won flags."""
    out = {}
    for b in SHOWDOWN:
        v = arrivals.get(b, [])
        if not v:
            raise SystemExit(f"no Ante 8 Boss arrival with {b}: the value per reroll is undefined (stop)")
        out[b] = {"arrivals": len(v), "wins": sum(v), "loss": 1 - sum(v) / len(v)}
    return out


def values(rates: dict[str, dict]) -> dict[str, float]:
    """Value per reroll of each listed boss: its loss rate minus the equal-weighted mean of the other four."""
    return {b: rates[b]["loss"] - sum(rates[o]["loss"] for o in SHOWDOWN if o != b) / 4 for b in F3}


def world() -> dict[tuple[int, int], dict]:
    import round29_record as rr
    R = rr.readout()
    ctrl, treat, _ = rr.load(ARCHIVE, R)
    W = {k: treat.get(k, c) for k, c in ctrl.items()}
    pairs = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(ROOT / "data" / "round29_lhf_980000" /
                                                                              "pairs.csv"))}
    if set(pairs) != set(W) or len(W) != N_WORLD:
        raise SystemExit("the LHF world keys are not pairs.csv's 3,000")
    for k, g in W.items():
        p = pairs[k]
        if (int(g["row"]["blinds"]), int(g["row"]["won"])) != (int(p["world_blinds"]), int(p["world_won"])) or \
                (p["source"] == "control_fill") != (k not in treat):
            raise SystemExit(f"{k}: the world game does not match pairs.csv")
    return W


def r27_arrivals() -> tuple[dict[str, list[int]], dict]:
    arr = collections.defaultdict(list)
    info = collections.Counter()
    for k in COPIES:
        d = R27 / f"shop13c_s{k}+ov2+shopLH2RR78AOa4"
        won = {int(r["seed"]): int(r["won"]) for r in csv.DictReader(rf.open_text(d / "runs.csv"))}
        src = {int(r["seed"]): r["source"] for r in csv.DictReader(rf.open_text(d / "fill.csv"))}
        if sorted(won) != list(range(966000, 966600)) or set(src) != set(won):
            raise SystemExit(f"{d}: not the 600 deals of 966000-966599")
        seen = set()
        with gzip.open(d / "blinds.csv.gz", "rt") as f:
            for b in csv.DictReader(f):
                if int(b["ante"]) == 8 and b["slot"] == "Boss":
                    s = int(b["seed"])
                    if s in seen:
                        raise SystemExit(f"{d}: two Ante 8 Boss rows for {s}")
                    seen.add(s)
                    if (b["outcome"] == "beaten") != bool(won[s]):
                        raise SystemExit(f"{d} {s}: Ante 8 Boss outcome {b['outcome']} vs won {won[s]}")
                    arr[b["blind_key"]].append(won[s])
                    info[f"arrivals_{src[s]}"] += 1
        info["games"] += len(won)
    return dict(arr), dict(info)


def scenario(W: dict, L: dict[tuple[int, int], str], buy_at: int) -> tuple[list[dict], collections.Counter]:
    """One record per game: purchase ante (or None), reroll flag and boss."""
    recs, miss = [], collections.Counter()
    for (k, d), g in sorted(W.items()):
        row = g["row"]
        visits = row.get("visits")
        blinds = g.get("blinds") or []
        dc_antes = {a for a in range(1, 9) if L[(d, a)] == DC}
        rec = {"copy": k, "deal": d, "dc_antes": sorted(dc_antes), "buy_ante": None, "buy_visit": None,
               "boss": None, "entry_dollars": None, "reroll": False, "won": int(row["won"])}
        if not isinstance(visits, list) or len(visits) != int(row["shop_visits"]) or not blinds or \
                any("ante" not in v or "dollars_in" not in v for v in visits):
            miss["missing_record"] += 1
            recs.append(rec)
            continue
        for i, v in enumerate(visits, 1):
            if int(v["ante"]) in dc_antes and int(v["dollars_in"]) >= buy_at:
                rec["buy_ante"], rec["buy_visit"] = int(v["ante"]), i
                break
        b8 = ante8_boss(blinds)
        if b8 is not None:
            rec["boss"], rec["entry_dollars"] = b8["blind_key"], int(b8["entry_dollars"])
        rec["reroll"] = rec["buy_ante"] is not None and rec["boss"] in F3 and rec["entry_dollars"] >= REROLL_AT
        recs.append(rec)
    return recs, miss


def summary(recs: list[dict], va: dict, vb: dict) -> dict:
    buy = [r for r in recs if r["buy_ante"] is not None]
    rr = [r for r in recs if r["reroll"]]
    sa = sum(va[r["boss"]] for r in rr)
    sb = sum(vb[r["boss"]] for r in rr)
    ga, gb = 100 * sa / N_WORLD, 100 * sb / N_WORLD
    return {
        "games": len(recs), "offered_any": sum(1 for r in recs if r["dc_antes"]),
        "purchase_qualified": len(buy), "buy_share": len(buy) / len(recs),
        "reroll_qualified": len(rr),
        "purchase_by_copy": {k: sum(1 for r in buy if r["copy"] == k) for k in COPIES},
        "purchase_by_ante": dict(sorted(collections.Counter(r["buy_ante"] for r in buy).items())),
        "purchase_by_copy_ante": {k: dict(sorted(collections.Counter(r["buy_ante"] for r in buy
                                                                     if r["copy"] == k).items())) for k in COPIES},
        "purchase_by_ante8_boss": dict(sorted(collections.Counter(r["boss"] or "no Ante 8 Boss"
                                                                  for r in buy).items())),
        "buyers_reaching_ante8_boss": sum(1 for r in buy if r["boss"] is not None),
        "buyers_at_listed_boss": sum(1 for r in buy if r["boss"] in F3),
        "buyers_at_listed_boss_below_20": sum(1 for r in buy if r["boss"] in F3 and r["entry_dollars"] < REROLL_AT),
        "reroll_by_copy": {k: sum(1 for r in rr if r["copy"] == k) for k in COPIES},
        "reroll_by_boss": {b: sum(1 for r in rr if r["boss"] == b) for b in F3},
        "reroll_by_copy_boss": {k: {b: sum(1 for r in rr if r["copy"] == k and r["boss"] == b) for b in F3}
                                for k in COPIES},
        "reroll_by_buy_ante": dict(sorted(collections.Counter(r["buy_ante"] for r in rr).items())),
        "reroll_baseline_wins": sum(r["won"] for r in rr),
        "sum_value_a": sa, "sum_value_b": sb, "gate_a_points": ga, "gate_b_points": gb, "gate_points": min(ga, gb)}


def bootstrap_a(recs: list[dict], n: int = 2000, seed: int = 20261123) -> dict:
    """Descriptive only (the gate is the point value): version (a) recomputed on deal-level resamples of the world
    (each resampled deal brings its three games; loss rates and rerolling games both re-estimated)."""
    import random
    by = collections.defaultdict(list)
    for r in recs:
        by[r["deal"]].append(r)
    deals = sorted(by)

    def gate(ds):
        arr = collections.defaultdict(list)
        rr = []
        for d in ds:
            for r in by[d]:
                if r["boss"] is not None:
                    arr[r["boss"]].append(r["won"])
                if r["reroll"]:
                    rr.append(r["boss"])
        if any(not arr[b] for b in SHOWDOWN):
            return None
        v = values({b: {"loss": 1 - sum(arr[b]) / len(arr[b])} for b in SHOWDOWN})
        return 100 * sum(v[b] for b in rr) / (len(COPIES) * len(ds))
    rng = random.Random(seed)
    g = sorted(x for x in (gate([rng.choice(deals) for _ in deals]) for _ in range(n)) if x is not None)
    return {"resamples": n, "valid": len(g), "seed": seed, "p2.5": g[int(0.025 * len(g))],
            "median": g[len(g) // 2], "p97.5": g[int(0.975 * len(g))], "share_below_0.3": sum(x < 0.3 for x in g) / len(g)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True, help="the F1 voucher list TSV of 980000-980999")
    a = ap.parse_args()
    L = {}
    with open(a.list) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["engine"] != r["replica"]:
                raise SystemExit(f"list disagreement at {r['deal']} Ante {r['ante']}")
            L[(int(r["deal"]), int(r["ante"]))] = r["engine"]
    W = world()
    arr_a = collections.defaultdict(list)
    for g in W.values():
        b8 = ante8_boss(g["blinds"])
        if b8 is not None:
            if (b8["outcome"] == "beaten") != bool(int(g["row"]["won"])):
                raise SystemExit(f"{b8['seed']}: Ante 8 Boss outcome vs won")
            arr_a[b8["blind_key"]].append(int(g["row"]["won"]))
    ra = loss_rates(arr_a)
    arr_b, info_b = r27_arrivals()
    rb = loss_rates(arr_b)
    va, vb = values(ra), values(rb)
    recs, miss = scenario(W, L, BUY_AT)
    main_s = summary(recs, va, vb)
    recs10, miss10 = scenario(W, L, 10)
    s10 = summary(recs10, va, vb)
    res = {"definition": {"buy_at_dollars_in": BUY_AT, "reroll_at_entry_dollars": REROLL_AT, "f3": list(F3),
                          "showdown": list(SHOWDOWN), "world_games": N_WORLD},
           "loss_rates_a_in_sample": ra, "loss_rates_b_round27": rb, "round27_info": info_b,
           "value_per_reroll_a": va, "value_per_reroll_b": vb,
           "missing_records": dict(miss), "main": main_s,
           "predicted_rerolls_per_copy": main_s["reroll_by_copy"],
           "gate_points": main_s["gate_points"], "gate_threshold": 0.3, "gate_pass": main_s["gate_points"] >= 0.3,
           "descriptive_bootstrap_a": bootstrap_a(recs),
           "descriptive_10_dollar_buy": {"missing_records": dict(miss10), **s10}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "f4.json").write_text(json.dumps(res, indent=1) + "\n")
    with open(OUT / "f4_games.tsv", "w") as f:
        cols = ["copy", "deal", "dc_antes", "buy_ante", "buy_visit", "boss", "entry_dollars", "reroll", "won"]
        f.write("\t".join(cols) + "\n")
        for r in recs:
            f.write("\t".join("" if r[c] is None else (" ".join(map(str, r[c])) if isinstance(r[c], list)
                                                        else str(int(r[c]) if isinstance(r[c], bool) else r[c]))
                              for c in cols) + "\n")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
