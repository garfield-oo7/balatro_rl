"""shop01 stage 2 secondary readouts (notes/decisions/shop01_preregistration.md, "Readouts"), per seed K present:
  1  held-out agreement of the final clone with C, per label type and on the hard set (runs/shop01_sK/bc_log.json)
  2  DAgger check: held-out agreement on round-2 (student-state) games, final clone minus the round-0 clone (seed 1)
  3  own-shop decisions per game and rerolls per shop visit (scripted_shop arm A events and rows,
     runs/shop01_sK_panel/results.json) vs the + C row
  4  deaths by ante, own shop vs ft01_sK@1M + C (runs.csv of the recorded + C row)
  5  hand-play identity is gate G2 (scripts/shop01_gates.py); not repeated here
  6  dead ends in the own-shop panel; label-collection overflow (tables past the cap, actions taken past the cap)
  7  own-shop panel seconds per game
  8  fading-joker share (Popcorn + Ice Cream) of joker acquisitions (BuyCard + PickPackCard), own shop vs + C
Numbers follow the pre-registration's readout list.
--run shop01b (shop01b pre-registration, "Readouts") reads runs/shop01b_sK*, skips readout 2 (no DAgger round of its
own) and adds: 1 the full-slot sell AUC; 2b the shop01_sK head on the same held-out games (the same seed draws the same
held-out games from the same folders); 9 shop01b_sK own shop minus shop01_sK own shop, paired per panel seed.
Usage: .balatro/bin/python logs/shop01_readouts.py [--run shop01b] [--out data/shop01/readouts.txt]"""
import argparse
import collections
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "scripts")
REC = Path("data/jackdaw_42404f6/shop_baseline")
FADING = ("j_popcorn", "j_ice_cream")
ACTIONS = ("BuyCard", "OpenBooster", "PickPackCard", "SellJoker", "Reroll", "NextRound", "SkipPack", "UseConsumable")


def arm(results: Path, agent: str, name: str) -> dict:
    return next(r for r in json.loads(results.read_text())["results"] if r["agent"] == agent and r["arm"] == name)


def mix(events: list[dict], n: int) -> dict:
    c = collections.Counter(e["action"] for e in events)
    return {a: round(c[a] / n, 2) for a in ACTIONS}


def fading(events: list[dict]) -> str:
    got = [e for e in events if e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker"]
    f = sum(e["key"] in FADING for e in got)
    return f"{f} of {len(got)} = {100 * f / max(len(got), 1):.1f}%"


def deaths(rows) -> list[int]:
    h = collections.Counter(int(r["ante"]) for r in rows if int(r["blinds"]) < 24)
    return [h[a] for a in range(1, 9)]


def dagger(lines: list[str]) -> None:
    """Readout 2: the r0 clone and the final seed-1 clone scored on the round-2 games held out from the final clone."""
    import train_bc
    from sb3_contrib import MaskablePPO
    fin, r0 = Path("runs/shop01_s1"), Path("runs/shop01_r0_s1")
    if not (fin / "bc_log.json").exists() or not (r0 / "final.zip").exists():
        return
    held = set(json.loads((fin / "bc_log.json").read_text())["heldout_seeds"])
    accs = {}
    for name, path in (("round-0 clone", r0), ("final clone", fin)):
        pol = MaskablePPO.load(str(path / "final.zip"), device="cpu").policy
        games = [g for s, g in train_bc.load_shop_games(["runs/shop01_labels_r2"], pol) if s in held]
        accs[name] = train_bc.evaluate_shop(pol, train_bc.stack(games)) if games else None
    if all(accs.values()):
        a0, a1 = accs["round-0 clone"], accs["final clone"]
        lines.append(f"2  round-2 held-out agreement ({a1['n']} decisions): round-0 clone {a0['accuracy']:.3f} (hard {a0['hard']['accuracy']:.3f}), "
                     f"final {a1['accuracy']:.3f} (hard {a1['hard']['accuracy']:.3f}); final minus round 0 {a1['accuracy'] - a0['accuracy']:+.3f}")


def same_heldout(lines: list[str], k: int, run: str) -> None:
    """Readout 2b: shop01_sK's head scored on run_sK's held-out games (bc_log heldout_seeds), with run_sK's own numbers."""
    import train_bc
    from sb3_contrib import MaskablePPO
    log = json.loads(Path(f"runs/{run}_s{k}/bc_log.json").read_text())
    old = Path(f"runs/shop01_s{k}")
    if not (old / "final.zip").exists():
        return
    held = set(log["heldout_seeds"])
    same = held == set(json.loads((old / "bc_log.json").read_text())["heldout_seeds"])
    pol = MaskablePPO.load(str(old / "final.zip"), device="cpu").policy
    games = [g for s, g in train_bc.load_shop_games(log["args"]["data"], pol) if s in held]
    e, h = train_bc.evaluate_shop(pol, train_bc.stack(games)), log["final_heldout"]
    sj = lambda x: x["by_type"].get("SellJoker", {}).get("accuracy", float("nan"))  # noqa: E731
    lines.append(f"   2b same held-out games ({e['n']} decisions; held-out sets identical: {same}): SellJoker shop01_s{k} {sj(e):.3f}, "
                 f"{run}_s{k} {sj(h):.3f}; full-slot AUC shop01_s{k} {e['full_slot']['auc']:.3f}, {run}_s{k} {h['full_slot']['auc']:.3f}")


def versus_shop01(lines: list[str], run: str) -> None:
    """Readout 9: run_sK own shop minus shop01_sK own shop, paired per panel seed (greedy rows, per_seed.csv)."""
    import math
    r = collections.defaultdict(dict)
    for row in csv.DictReader(open("data/jackdaw_42404f6/per_seed.csv")):
        if row["mode"] == "greedy":
            r[row["agent"]][int(row["seed"])] = float(row["blinds"])
    for k in (1, 2, 3):
        new, old = f"{run}_s{k}", f"shop01_s{k}"
        if new not in r or old not in r:
            continue
        seeds = sorted(r[old])
        d = np.array([r[new][s] - r[old][s] for s in seeds])
        h = 1.96 * d.std(ddof=1) / math.sqrt(len(d))
        lines.append(f"9  {new} minus {old} (own shop, paired, {len(d)} seeds): {d.mean():+.2f} +/- {h:.2f}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=None)
    p.add_argument("--run", default="shop01")
    a = p.parse_args()
    lines = []
    for k in (1, 2, 3):
        res, log = Path(f"runs/{a.run}_s{k}_panel/results.json"), Path(f"runs/{a.run}_s{k}/bc_log.json")
        if log.exists():
            h = json.loads(log.read_text())["final_heldout"]
            types = ", ".join(f"{t} {v['accuracy']:.3f} (n {v['n']})" for t, v in h["by_type"].items())
            fs = h.get("full_slot")
            auc = f"; full-slot sell AUC {fs['auc']:.3f} ({fs['swap_sell']} swap_sell of {fs['n']})" if fs and fs["auc"] is not None else ""
            lines.append(f"seed {k}: 1  held-out agreement {h['accuracy']:.3f}, hard set {h['hard']['accuracy']:.3f} (n {h['hard']['n']}); {types}{auc}")
            if a.run != "shop01":
                same_heldout(lines, k, a.run)
        if not res.exists():
            continue
        own = arm(res, f"{a.run}_s{k}", "A")
        n = len(own["rows"])
        base_rows = list(csv.DictReader(open(REC / f"ft01_s{k}@1M+shopC" / "runs.csv")))
        base_ev = list(csv.DictReader(open(REC / f"ft01_s{k}@1M+shopC" / "events.csv")))
        lines.append(f"   3  decisions per game, own {mix(own['events'], n)}")
        lines.append(f"      decisions per game, + C {mix(base_ev, len(base_rows))}")
        rpv = lambda ev, rows: sum(e["action"] == "Reroll" for e in ev) / max(1, sum(int(r["shop_visits"]) for r in rows))  # noqa: E731
        lines.append(f"      rerolls per shop visit own {rpv(own['events'], own['rows']):.2f}, + C {rpv(base_ev, base_rows):.2f}")
        d_own, d_c = deaths(own["rows"]), deaths(base_rows)
        lines.append(f"   4  deaths by ante 1-8 own {d_own}, + C {d_c}; Antes 1-4 within 15: "
                     f"{'yes' if all(abs(x - y) <= 15 for x, y in zip(d_own[:4], d_c[:4])) else 'no'}")
        lines.append(f"   6  dead ends {sum(r['dead_end'] for r in own['rows'])}; 7  {own['seconds'] / n:.2f} s per game")
        lines.append(f"   8  fading-joker share own {fading(own['events'])}, + C {fading(base_ev)}")
    if a.run != "shop01":
        versus_shop01(lines, a.run)
    for r in (0, 1, 2):
        rows = [json.loads(f.read_text()) for f in Path(f"runs/shop01_labels_r{r}").glob("game_*.json")]
        if rows:
            s = lambda key: sum(x.get(key, 0) for x in rows)  # noqa: E731
            lines.append(f"labels r{r}: {len(rows)} games, {s('decisions')} decisions, illegal labels {s('illegal_labels')}, "
                         f"student moves {s('student_moves')}, tables over the cap shop {s('shop_table_over_cap_shop')} / pack "
                         f"{s('shop_table_over_cap_pack_opening')}, label past the cap {s('label_over_cap')}, acted past the cap "
                         f"{s('acted_over_cap')}, dead ends {s('dead_end')}, blinds {np.mean([x['blinds'] for x in rows]):.2f}")
    if a.run == "shop01":
        dagger(lines)
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
