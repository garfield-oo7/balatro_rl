"""Round 31 close-out: the pilot's per-pair data rows and the descriptive facts the write-up and the next lever council
quote, recomputed from the raw Stage P record instead of copied from the verdict seats' scratch scripts.

Inputs: the pilot out (read through its accepted ledger, `round31_dispatch.accepted`, hashes verified), the pinned
Round 29 LHF world on 980000-980999 (`round30_check.world`, the archived control of every pair) and the committed
checker readout `round31/facts/pilot_check.json`. Before writing anything the script re-derives the checker's copy
totals and the deal-level blinds difference from the rows and refuses on any difference.

Every number here is descriptive: the pilot replays spent deals, and only the frozen go rule decided (plan section 5).

    python scripts/round31_closeout.py --pilot ~/balatro_backup/from_mac/round31/out/pilot \
        --csv data/round31_ld_980000/pairs.csv --facts notes/decisions/rust_port/round31/closeout/closeout_facts.json
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import round30_check as r30  # noqa: E402
import round31_check as C  # noqa: E402
import round31_dispatch as D  # noqa: E402
import round31_lists as R  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "notes" / "decisions" / "rust_port" / "round31" / "facts" / "pilot_check.json"
DEALS = range(980000, 981000)
BINS = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0))
COLUMNS = ("copy", "deal", "kind", "cell", "trigger_blind_key", "world_blinds", "world_won", "ld_blinds", "ld_won",
           "blinds_diff", "win_diff", "ld_actions", "ld_discards", "saved", "first_u", "first_need", "first_u_route",
           "first_u_over_need", "a8_boss_ld_actions", "world_end_ante", "world_end_slot", "world_end_key",
           "ld_end_ante", "ld_end_slot", "ld_end_key")


def end_blind(g: dict) -> dict:
    return g["blinds"][-1]


def is_a8_boss(r: dict) -> bool:
    return int(r.get("ante", 0)) == 8 and str(r.get("blind_key", "")).startswith("bl_final")


def pair_row(key: tuple[int, int], g: dict, w: dict, v: dict) -> dict:
    act = C.acted(g)
    lds = [r for r in g.get("ld_log", []) if r.get("row") == "ld"]
    first = lds[0] if lds else None
    we, le = end_blind(w), end_blind(g)
    return {"copy": key[0], "deal": key[1], "kind": v["kind"],
            "cell": f"a{v['cell'][0]}_{v['cell'][1].lower()}" if v["kind"] == "trigger" else "",
            "trigger_blind_key": v["blind"]["blind_key"] if v["kind"] == "trigger" else "",
            "world_blinds": int(w["row"]["blinds"]), "world_won": int(w["row"]["won"]),
            "ld_blinds": int(g["row"]["blinds"]), "ld_won": int(g["row"]["won"]),
            "blinds_diff": int(g["row"]["blinds"]) - int(w["row"]["blinds"]),
            "win_diff": int(g["row"]["won"]) - int(w["row"]["won"]),
            "ld_actions": len(act), "ld_discards": sum(1 for r in act if C._i(r.get("exec_type"), -1) == C.DISCARD),
            "saved": int(C.save(key, g, {key: v})),
            "first_u": first["u"] if first else "", "first_need": first["need"] if first else "",
            "first_u_route": first["u_route"] if first else "",
            "first_u_over_need": round(first["u"] / first["need"], 6) if first else "",
            "a8_boss_ld_actions": sum(1 for r in act if is_a8_boss(r)),
            "world_end_ante": we["ante"], "world_end_slot": we["slot"], "world_end_key": we["blind_key"],
            "ld_end_ante": le["ante"], "ld_end_slot": le["slot"], "ld_end_key": le["blind_key"]}


def quartiles(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    q = statistics.quantiles(xs, n=4) if len(xs) > 1 else [xs[0]] * 3
    return {"n": len(xs), "q1": q[0], "median": q[1], "q3": q[2]}


def self_check(rows: list[dict], check: dict) -> list[str]:
    """The rows give the checker's copy totals and the deal-level blinds difference, or the script refuses."""
    bad = []
    by = check["readouts"]["by_group"]
    for k in (1, 2, 3):
        rs = [r for r in rows if r["copy"] == k]
        mine = {"games": len(rs), "saves": sum(r["saved"] for r in rs), "blinds_gained": sum(r["blinds_diff"] for r in rs),
                "wins_gained": sum(r["win_diff"] for r in rs), "ld_discards": sum(r["ld_discards"] for r in rs),
                "ld_actions": sum(r["ld_actions"] for r in rs),
                "games_with_ld": sum(1 for r in rs if r["ld_actions"]),
                "paired_losses": sum(1 for r in rs if r["blinds_diff"] < 0 or r["win_diff"] < 0)}
        for f, x in mine.items():
            if by[f"copy{k}"].get(f, 0) != x:
                bad.append(f"copy {k} {f}: rows {x}, checker {by[f'copy{k}'].get(f, 0)}")
    d = deal_blinds(rows)
    ref = check["readouts"]["deal_blinds"]
    if abs(d["mean"] - ref["mean"]) > 1e-12 or abs(d["sd"] - ref["sd"]) > 1e-12:
        bad.append(f"deal blinds {d} vs checker {ref}")
    return bad


def deal_blinds(rows: list[dict]) -> dict:
    by = defaultdict(int)
    for r in rows:
        by[r["deal"]] += r["blinds_diff"]
    xs = [by[d] / 3 for d in DEALS]
    return {"mean": statistics.fmean(xs), "sd": statistics.stdev(xs), "deals": len(xs)}


def go_sensitivities(rows: list[dict], check: dict) -> dict:
    """Two post-hoc readings of gate (a) the Opus verdict seat gave (not part of the frozen rule): the measured elapsed
    factor in place of the frozen 1.42, and the largest single deal gain removed. Same formula and inputs as
    round31/facts/go_rule.py (plan section 5)."""
    import math
    g = check["readouts"]["by_group"]
    scr_a = g["hidden_only"]["active_seconds"] + g["none"]["active_seconds"]
    c = 103.01 * scr_a / (g["hidden_only"]["archived_seconds"] + g["none"]["archived_seconds"])
    t = (sum(g[k]["active_seconds"] for k in ("copy1", "copy2", "copy3")) - scr_a) / sum(
        g[k]["games"] for k in g if k.startswith("a"))

    def H(d: dict, f: float) -> dict:
        N = math.ceil((2.8 * d["sd"] / d["mean"]) ** 2)
        return {"N": N, "H": 1.10 * (N / 1000) * (3000 * c + 1245 * t) * f / 43200, "mean": d["mean"], "sd": d["sd"]}
    big = max({r["deal"] for r in rows}, key=lambda d: sum(r["blinds_diff"] for r in rows if r["deal"] == d))
    return {"frozen_f_1.42": H(deal_blinds(rows), 1.42),
            "measured_f": {**H(deal_blinds(rows), check["readouts"]["elapsed_factor"]),
                           "f": check["readouts"]["elapsed_factor"]},
            "without_largest_deal": {**H(deal_blinds([r for r in rows if r["deal"] != big]), 1.42), "deal": big}}


def facts(rows: list[dict], games: dict, W: dict, cls: dict) -> dict:
    trig = [r for r in rows if r["kind"] == "trigger"]
    saves = [r for r in trig if r["saved"]]
    by_cell = defaultdict(lambda: {"saves": 0, "blinds": 0})
    for r in saves:
        by_cell[r["cell"]]["saves"] += 1
        by_cell[r["cell"]]["blinds"] += r["blinds_diff"]
    a8 = [r for r in trig if r["cell"] == "a8_boss"]
    a8_tried = [r for r in rows if r["a8_boss_ld_actions"] > 0]
    after_save = []                                   # blinds LD cleared after its first save, beyond the trigger blind
    for r in saves:
        g = games[(r["copy"], r["deal"])]
        tb = int(cls[(r["copy"], r["deal"])]["blind"]["blind_no"])
        for x in C.acted(g):
            b = C.blind_at(g, int(x["step"]))
            if b and int(b["blind_no"]) > tb and b.get("outcome") == "beaten":
                after_save.append({"copy": r["copy"], "deal": r["deal"], "blind_no": b["blind_no"], "ante": b["ante"],
                                   "slot": b["slot"]})
    after_save = [dict(t) for t in {tuple(sorted(a.items())) for a in after_save}]
    ratio = {"a8_boss_triggers": quartiles([r["first_u_over_need"] for r in a8 if r["first_u"] != ""]),
             "saved_games": quartiles([r["first_u_over_need"] for r in saves]),
             "all_triggers": quartiles([r["first_u_over_need"] for r in trig if r["first_u"] != ""])}
    bins = []
    for lo, hi in BINS:
        rs = [r for r in trig if r["first_u"] != "" and lo <= r["first_u_over_need"] < hi
              or (hi == 1.0 and r["first_u"] != "" and r["first_u_over_need"] >= 1.0)]
        bins.append({"lo": lo, "hi": hi, "games": len(rs), "saves": sum(r["saved"] for r in rs)})
    act = [x for g in games.values() for x in C.acted(g)]
    # The world's scoring gap: chips scored over the target in the blind that ended each lost world game (Antes 5-8).
    gap = defaultdict(list)
    ends = Counter()
    for key, w in W.items():
        b = end_blind(w)
        if int(w["row"]["won"]):
            ends["won"] += 1
            continue
        cell = f"a{b['ante']}_{str(b['slot']).lower()}"
        ends[cell] += 1
        if int(b["ante"]) >= 5 and b.get("target"):
            gap[cell].append(float(b["chips"]) / float(b["target"]))
    world_gap = {c: {**quartiles(xs), "below_half": sum(x < 0.5 for x in xs), "at_least_0.8": sum(x >= 0.8 for x in xs)}
                 for c, xs in sorted(gap.items())}
    return {
        "pairs": len(rows), "trigger_games": len(trig), "games_with_ld": sum(1 for r in rows if r["ld_actions"]),
        "ld_actions": sum(r["ld_actions"] for r in rows), "ld_discards": sum(r["ld_discards"] for r in rows),
        "saves": len(saves), "save_deals": len({r["deal"] for r in saves}),
        "blinds_gained": sum(r["blinds_diff"] for r in rows), "wins_gained": sum(r["win_diff"] for r in rows),
        "paired_losses": sum(1 for r in rows if r["blinds_diff"] < 0 or r["win_diff"] < 0),
        "by_copy": {f"copy{k}": {"saves": sum(r["saved"] for r in rows if r["copy"] == k),
                                 "blinds_gained": sum(r["blinds_diff"] for r in rows if r["copy"] == k),
                                 "wins_gained": sum(r["win_diff"] for r in rows if r["copy"] == k)} for k in (1, 2, 3)},
        "saves_by_cell": dict(sorted(by_cell.items())),
        "save_deal_sums": sorted(sum(r["blinds_diff"] for r in rows if r["deal"] == d) for d in {r["deal"] for r in saves}),
        "largest_deal": max(({"deal": d, "blinds": sum(r["blinds_diff"] for r in rows if r["deal"] == d)}
                             for d in {r["deal"] for r in saves}), key=lambda x: x["blinds"]),
        "clears_after_a_save": sorted(after_save, key=lambda a: (a["copy"], a["deal"])),
        "deal_blinds": deal_blinds(rows),
        "a8_boss": {"trigger_games": len(a8), "trigger_deals": len({r["deal"] for r in a8}),
                    "saved": sum(r["saved"] for r in a8), "games_with_ld_there": len(a8_tried),
                    "ld_actions_there": sum(r["a8_boss_ld_actions"] for r in rows),
                    "deal_level_cp_upper_95": 1 - 0.025 ** (1 / len({r["deal"] for r in a8}))},
        "u_over_need_first_ld_row": ratio, "save_rate_by_first_u_over_need": bins,
        "route_of_executed_actions": dict(Counter(x.get("u_route") for x in act)),
        "world_end_cells": dict(sorted(ends.items())), "world_gap_chips_over_target_ante5_8": world_gap,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--pilot", required=True, type=Path, help="the pilot out (any machine's copy)")
    ap.add_argument("--csv", required=True, type=Path)
    ap.add_argument("--facts", required=True, type=Path)
    a = ap.parse_args(argv)
    games, failed = D.accepted(a.pilot)
    if failed:
        raise SystemExit(f"{a.pilot}: {len(failed)} failed records; the close-out reads a complete pilot only")
    W, _ = r30.world()
    cls = R.classify(W)
    rows = [pair_row(k, games[k], W[k], cls[k]) for k in sorted(games)]
    check = json.loads(CHECK.read_text())
    if bad := self_check(rows, check):
        raise SystemExit("rows disagree with pilot_check.json: " + "; ".join(bad))
    a.csv.parent.mkdir(parents=True, exist_ok=True)
    with open(a.csv, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)
    out = facts(rows, games, W, cls)
    out["go_rule_post_hoc"] = go_sensitivities(rows, check)
    a.facts.parent.mkdir(parents=True, exist_ok=True)
    a.facts.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: out[k] for k in ("pairs", "saves", "blinds_gained", "wins_gained", "deal_blinds")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
