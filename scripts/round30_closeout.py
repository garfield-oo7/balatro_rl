"""Round 30 close-out facts: the descriptive numbers the write-up and the Round 31 lever council quote, recomputed
from the raw Stage A record instead of copied from the verdict seats' scratch scripts.

Inputs: the Stage A treatment results (LHF2RR78DCAOa4 on the 533 purchase-qualified pairs of 980000-980999), the
pinned Round 29 world (`data/round29_lhf_980000/pairs.csv`, the control side of every pair), the frozen F1 voucher
list for 980000-980999 and the checker's readout `round30/stageA/stageA.json` (cited, not recomputed, for W_A).

Every number here is descriptive and post hoc (plan 7.4: only H_A decides). Blinds are capped at 23, as in H_A.

    python scripts/round30_closeout.py --treatment jobs/round30/from_mac/out/stageA_treatment/results.json.gz \
        --out notes/decisions/rust_port/round30/closeout/closeout_facts.json
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boss_list  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
R30 = ROOT / "notes" / "decisions" / "rust_port" / "round30"
LISTED = ("bl_final_vessel", "bl_final_acorn", "bl_final_heart")
SHOWDOWN = sorted(k for k, (_, sd) in boss_list.BOSSES.items() if sd)
CAP = 23


def reroll_replica(deal: int) -> tuple[str, str]:
    """(Ante 8 boss, replacement) by the replica: the eight list draws, then a ninth 'boss' draw among the showdown
    bosses with the least use (get_new_boss as reroll_boss calls it; the shown boss has been used once)."""
    seed = str(int(deal))
    hashed = boss_list.pseudohash(seed)
    first8 = boss_list.replica(deal)
    used = Counter(first8)
    state = None
    for _ in range(9):
        state = boss_list.advance(boss_list.pseudohash("boss" + seed) if state is None else state)
    lo = min(used[k] for k in SHOWDOWN)
    elig = sorted(k for k in SHOWDOWN if used[k] <= lo)
    return first8[7], elig[boss_list.tw223_random_n((state + hashed) / 2, len(elig)) - 1]


def load_treatment(path: Path) -> dict:
    d = json.load(gzip.open(path))
    out = {}
    for blk in d["results"]:
        copy = int(blk["agent"].split("_s")[1][0])
        for row in blk["rows"]:
            out[(copy, int(row["seed"]))] = row
    return out


def ending_ante(blinds: int) -> int:
    return min(blinds, CAP) // 3 + 1


def split(rows: list[dict], key) -> dict:
    agg = defaultdict(list)
    for g in rows:
        agg[key(g)].append(g["d"])
    return {str(k): {"games": len(v), "blinds": sum(v), "per_game": round(sum(v) / len(v), 3),
                     "lost_games": sum(x < 0 for x in v), "gained_games": sum(x > 0 for x in v)}
            for k, v in sorted(agg.items())}


def cash_band(c: int) -> str:
    return "a <45" if c < 45 else "b 45-59" if c < 60 else "c 60-89" if c < 90 else "d 90+"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--treatment", type=Path, required=True)
    ap.add_argument("--world", type=Path, default=ROOT / "data" / "round29_lhf_980000" / "pairs.csv")
    ap.add_argument("--vouchers", type=Path, default=R30 / "facts" / "voucher_list_980000_980999.tsv")
    ap.add_argument("--readout", type=Path, default=R30 / "stageA" / "stageA.json")
    ap.add_argument("--blocks", nargs="+", default=["980000-980999", "983000-985999"],
                    help="deal blocks for the replica's replacement distribution")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    T = load_treatment(a.treatment)
    W = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(a.world))}
    M = json.load(open(a.readout))["measures"]

    games = []
    for key, t in sorted(T.items()):
        c, dc = W[key], t["dc"]
        visit = t["visits"][int(dc["buy_visit"]) - 1]
        games.append({"copy": key[0], "deal": key[1], "buy_ante": int(dc["buy_ante"]),
                      "cash_in": int(visit["dollars_in"]), "tb": int(t["blinds"]), "cb": int(c["world_blinds"]),
                      "d": min(int(t["blinds"]), CAP) - min(int(c["world_blinds"]), CAP),
                      "dw": int(t["won"]) - int(c["world_won"]), "rerolled": bool(dc.get("rerolled")),
                      "orig": dc.get("boss_original"), "sel": dc.get("boss_selected"),
                      "returned": dc.get("boss_returned")})
    total = sum(g["d"] for g in games)
    h_check = total / 3000

    lost_by_end, gained_by_end = Counter(), Counter()
    for g in games:
        if g["d"] < 0:
            lost_by_end[ending_ante(g["tb"])] += -g["d"]
        elif g["d"] > 0:
            gained_by_end[ending_ante(g["cb"])] += g["d"]

    # Late-only rule (descriptive): rerolls a DC rule that buys only at Ante 7-8 could keep.
    offers = defaultdict(set)
    for r in csv.DictReader(open(a.vouchers), delimiter="\t"):
        if r["engine"] == "v_directors_cut":
            offers[int(r["deal"])].add(int(r["ante"]))
    rer = [g for g in games if g["rerolled"]]
    late_buy = [g for g in rer if g["buy_ante"] >= 7]
    early_late_offer = [g for g in rer if g["buy_ante"] < 7 and any(x >= 7 for x in offers[g["deal"]])]

    # Replacement draws: by distinct deal, engine against the replica.
    by_deal = {}
    mismatch = []
    for g in rer:
        orig_r, repl_r = reroll_replica(g["deal"])
        if g["orig"] != orig_r or g["returned"] != repl_r or g["sel"] != g["returned"]:
            mismatch.append({"copy": g["copy"], "deal": g["deal"], "engine": [g["orig"], g["returned"]],
                             "replica": [orig_r, repl_r]})
        prev = by_deal.setdefault(g["deal"], g["returned"])
        if prev != g["returned"]:
            mismatch.append({"deal": g["deal"], "copies_disagree": [prev, g["returned"]]})
    draws = Counter(by_deal.values())
    listed_draws = sum(v for k, v in draws.items() if k in LISTED)

    replica_blocks = {}
    for spec in a.blocks:
        lo, hi = (int(x) for x in spec.split("-"))
        block = Counter()
        for deal in range(lo, hi + 1):
            orig, repl = reroll_replica(deal)
            if orig in LISTED:
                block[(orig, repl)] += 1
        n = sum(block.values())
        listed = sum(v for (o, r), v in block.items() if r in LISTED)
        replica_blocks[spec] = {"deals_with_listed_ante8": n, "listed_replacements": listed,
                                "share": round(listed / n, 4) if n else None,
                                "by_original": {o: dict(sorted(Counter({r: v for (oo, r), v in block.items()
                                                                        if oo == o}).items())) for o in LISTED}}

    # Honesty condition 4: arrivals and wins at the Ante 8 Boss by arm, reroll status and final boss (stageA.json).
    bb = M["W_A"]["by_boss"]
    final = defaultdict(lambda: {"arrivals": 0, "wins": 0})
    for k, v in bb.items():
        arm, status, orig, sel = k.split("|")
        for kk in ((arm, status, sel), (arm, "all", sel)):
            final[kk]["arrivals"] += v["arrivals"]
            final[kk]["wins"] += v["wins"]
    listed_orig = defaultdict(lambda: {"arrivals": 0, "wins": 0})
    for k, v in bb.items():
        arm, status, orig, sel = k.split("|")
        if orig in LISTED:
            for kk in ((arm, status), (arm, "all")):
                listed_orig[kk]["arrivals"] += v["arrivals"]
                listed_orig[kk]["wins"] += v["wins"]
    control_wins = sum(int(r["world_won"]) for r in W.values())
    gl = M["W_A"]["per_copy"]
    treat_wins = control_wins + sum(v["gained"] - v["lost"] for v in gl.values())

    out = {
        "inputs": {"treatment": str(a.treatment), "world": str(a.world.relative_to(ROOT)),
                   "vouchers": str(a.vouchers.relative_to(ROOT)), "readout": str(a.readout.relative_to(ROOT))},
        "buyers": len(games), "pre_boss_blinds_total": total, "H_A_check": round(h_check, 6),
        "H_A_readout": M["H_A"]["mean"],
        "by_buy_ante": split(games, lambda g: g["buy_ante"]),
        "by_cash_at_buy_visit": split(games, lambda g: cash_band(g["cash_in"])),
        "by_copy": split(games, lambda g: g["copy"]),
        "blinds_lost_by_treatment_end_ante": dict(sorted(lost_by_end.items())),
        "blinds_gained_by_control_end_ante": dict(sorted(gained_by_end.items())),
        "rerolls": {"games": len(rer), "deals": len(by_deal), "pre_boss_blinds": sum(g["d"] for g in rer),
                    "min_blinds": min(g["tb"] for g in rer),
                    "by_buy_ante": dict(sorted(Counter(g["buy_ante"] for g in rer).items())),
                    "late_only_kept_upper": len(late_buy) + len(early_late_offer),
                    "late_buy": len(late_buy), "early_buy_with_late_offer": len(early_late_offer)},
        "replacement_by_deal": dict(sorted(draws.items())), "replacement_listed_deals": listed_draws,
        "engine_vs_replica_mismatches": mismatch,
        "replica_blocks": replica_blocks,
        "honesty4_by_final_boss": {"|".join(k): v for k, v in sorted(final.items())},
        "listed_original_arrivals": {"|".join(k): v for k, v in sorted(listed_orig.items())},
        "wins_3000": {"control": control_wins, "treatment": treat_wins},
        "gains_losses": M["W_A"]["gains_losses"],
        "ante8_entry_cash": M["purchase_cost"]["ante8_entry_cash"],
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    ok = abs(h_check - M["H_A"]["mean"]) < 1e-12 and not mismatch
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
