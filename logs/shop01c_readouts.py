"""shop01c secondary readouts (notes/decisions/shop01c_preregistration.md "Secondary readouts"), from the arm A panels
(runs/shop01c_panel/results.json; shop01b's in runs/shop01b_sK_panel/results.json, arm A own shop and arm C), the greedy
rows in data/jackdaw_42404f6/per_seed.csv, the held-out rule counts (logs/shop01c/facts_rule_scope.log), the
learning-curve BC (runs/shop01c_lc_s1/bc_log.json) and the shop02 smoke log (logs/shop01c_smoke.log).
Usage: .balatro/bin/python logs/shop01c_readouts.py [--out data/shop01c/readouts.txt]"""
import argparse
import collections
import csv
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("shop01c", "shop01c3")
RULE = {"shop01c": "mass>best_other", "shop01c3": "logit+ln3"}
ANTES = (1, 2, 3, 4, 5)


def arm_of(results: Path, agent: str, arm: str) -> dict | None:
    if not results.exists():
        return None
    for r in json.loads(results.read_text())["results"]:
        if r["agent"] == agent and r["arm"] == arm:
            return r
    return None


def sells(res: dict) -> str:
    n = len(res["rows"])
    by = collections.Counter(min(int(e["ante"]), 5) for e in res["events"] if e["action"] == "SellJoker" and e["phase"] == "shop")
    buys = sum(e["action"] == "BuyCard" for e in res["events"])
    return (f"SellJoker {sum(by.values()) / n:.2f}/game (Antes 1-5+: {' / '.join(str(by[a]) for a in ANTES)}); "
            f"BuyCard {buys / n:.2f}/game")


def deaths(res: dict) -> list[int]:
    c = collections.Counter(int(x["ante"]) for x in res["rows"] if not x["won"])
    return [c[a] for a in range(1, 9)]


def offline(path: Path) -> dict:
    """{(k, rule): (true sells per held-out game, false sells per held-out game)} from facts_rule_scope.log."""
    out, k = {}, None
    for line in path.read_text().splitlines():
        m = re.match(r"shop01b_s(\d)", line)
        if m:
            k = int(m.group(1))
            continue
        m = re.match(r"\s*(\S+): full pos [\d.]+ \(\d+, ([\d.]+)/game\) \| full neg [\d.]+ \(\d+, ([\d.]+)/game\)", line)
        if m and k:
            out[(k, m.group(1))] = (float(m.group(2)), float(m.group(3)))
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=None)
    a = p.parse_args()
    lines = []
    blinds = collections.defaultdict(dict)
    for row in csv.DictReader(open(ROOT / "data/jackdaw_42404f6/per_seed.csv")):
        if row["mode"] == "greedy":
            blinds[row["agent"]][int(row["seed"])] = float(row["blinds"])
    panel = ROOT / "runs/shop01c_panel/results.json"

    lines.append("1-2. Own-shop decisions per game (arm A events) and greedy decisions the rule changed")
    for k in (1, 2, 3):
        base = arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "A")
        c = arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "C")
        lines.append(f"  s{k} shop01b: {sells(base)}" if base else f"  s{k} shop01b: no arm A")
        lines.append(f"  s{k} + C:     {sells(c)}" if c else f"  s{k} + C: no arm C")
        for arm in ARMS:
            res = arm_of(panel, f"{arm}_s{k}", "A")
            if res is None:
                lines.append(f"  s{k} {arm}: not run")
                continue
            ch = [x.get("sell_rule_changed", 0) for x in res["rows"]]
            lines.append(f"  s{k} {arm}: {sells(res)}; rule changed {np.mean(ch):.2f}/game ({sum(x > 0 for x in ch)} games); "
                         f"dead ends {sum(x['dead_end'] for x in res['rows'])}; masked taken {sum(x['masked_taken'] for x in res['rows'])}")

    lines.append("3. Deaths by ante 1-8 (arm A rows; games not won)")
    for k in (1, 2, 3):
        for name, res in ((f"shop01b_s{k}", arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "A")),
                          (f"shop01b_s{k} + C", arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "C")),
                          *[(f"{arm}_s{k}", arm_of(panel, f"{arm}_s{k}", "A")) for arm in ARMS]):
            if res:
                lines.append(f"  {name:>18}: {deaths(res)}")

    lines.append("4. Price of a false sell (MODELLED, low confidence): per seed, solve d_blinds(arm) = t * d_true(arm) + f * d_false(arm)")
    lines.append("   for the two arms, d_true / d_false = the rule's extra true / false sells per held-out game over argmax (offline,")
    lines.append("   C's states; own play visits other states), d_blinds = the arm's mean minus shop01b's (primary rows)")
    off = offline(ROOT / "logs/shop01c/facts_rule_scope.log")
    for k in (1, 2, 3):
        rows, rhs = [], []
        for arm in ARMS:
            own, base = blinds.get(f"{arm}_s{k}"), blinds.get(f"shop01b_s{k}")
            if not own or not base:
                break
            t0, f0 = off[(k, "argmax")]
            t1, f1 = off[(k, RULE[arm])]
            rows.append([t1 - t0, f1 - f0])
            rhs.append(np.mean([own[s] - base[s] for s in sorted(base)]))
        if len(rows) == 2:
            t, f = np.linalg.solve(np.array(rows), np.array(rhs))
            lines.append(f"  s{k}: d_true {rows[0][0]:.3f} / {rows[1][0]:.3f}, d_false {rows[0][1]:.3f} / {rows[1][1]:.3f}, "
                         f"d_blinds {rhs[0]:+.3f} / {rhs[1]:+.3f} -> {t:+.2f} blinds per true sell, {f:+.2f} per false sell")
        else:
            lines.append(f"  s{k}: rows missing")

    lines.append("5. Learning curve (BC s1, half the training games, same held-out games)")
    lc, full = ROOT / "runs/shop01c_lc_s1/bc_log.json", ROOT / "runs/shop01b_s1/bc_log.json"
    if lc.exists():
        L, F = json.loads(lc.read_text()), json.loads(full.read_text())
        lines.append(f"  held-out seeds identical: {L['heldout_seeds'] == F['heldout_seeds']}; validation identical: {L['val_seeds'] == F['val_seeds']}; "
                     f"training decisions {L['train_decisions']} vs {F['train_decisions']} ({L['train_games_dropped']} games dropped)")
        for key in ("BuyCard", "SellJoker", "Reroll", "NextRound"):
            x, y = L["final_heldout"]["by_type"].get(key, {}), F["final_heldout"]["by_type"].get(key, {})
            lines.append(f"  {key}: half {x.get('accuracy')} vs full {y.get('accuracy')} (n {y.get('n')})")
        for key in ("accuracy", "nll"):
            lines.append(f"  overall {key}: half {L['final_heldout'][key]} vs full {F['final_heldout'][key]}")
        lines.append(f"  hard: half {L['final_heldout']['hard']['accuracy']} vs full {F['final_heldout']['hard']['accuracy']}; "
                     f"full-slot sell AUC half {L['final_heldout']['full_slot']['auc']} vs full {F['final_heldout']['full_slot']['auc']}; "
                     f"best epoch {L['best_epoch']} vs {F['best_epoch']}")
    else:
        lines.append("  not run")

    lines.append("6. shop02 steps/s smoke (logs/shop01c_smoke.log: SB3 fps per rollout)")
    smoke = ROOT / "logs/shop01c_smoke.log"
    fps = [int(x) for x in re.findall(r"fps\s+\|\s+(\d+)", smoke.read_text())] if smoke.exists() else []
    lines.append(f"  fps by rollout {fps}; last {fps[-1] if fps else None}" if fps else "  not run")

    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
