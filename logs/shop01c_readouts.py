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


def sell_rate(res: dict) -> float:
    return sum(e["action"] == "SellJoker" and e["phase"] == "shop" for e in res["events"]) / len(res["rows"])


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

    lines.append("4. Blinds per extra own-shop sell, per arm and seed: (arm minus shop01b, mean and 95% CI of the primary rows) /")
    lines.append("   (arm's minus shop01b_sK's shop-phase SellJoker per game, arm A events); the CI is the numerator's, carried through")
    off = offline(ROOT / "logs/shop01c/facts_rule_scope.log")
    rhs_ci = {}
    for k in (1, 2, 3):
        base_res = arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "A")
        base_sells = sell_rate(base_res) if base_res else None
        for arm in ARMS:
            own, base, res = blinds.get(f"{arm}_s{k}"), blinds.get(f"shop01b_s{k}"), arm_of(panel, f"{arm}_s{k}", "A")
            if not own or not base or res is None or base_sells is None:
                lines.append(f"  s{k} {arm}: rows missing")
                continue
            d = np.array([own[s] - base[s] for s in sorted(base)])
            m, h = float(d.mean()), 1.96 * float(d.std(ddof=1)) / np.sqrt(len(d))
            rhs_ci[(k, arm)] = (m, h)
            ds = sell_rate(res) - base_sells
            slope = (f"{m / ds:+.2f} blinds per extra sell (CI {(m - h) / ds:+.2f} to {(m + h) / ds:+.2f})" if ds > 0
                     else "no extra sells: slope undefined")
            lines.append(f"  s{k} {arm}: d_blinds {m:+.3f} +/- {h:.3f}; extra sells {ds:+.3f}/game -> {slope}")
    lines.append("4b. Pooled over copies (added after the freeze at the trail review; NOT pre-registered): copies-mean d_blinds /")
    lines.append("    mean extra sells per game over the three copies, with the numerator's CI")
    for arm in ARMS:
        if all(blinds.get(f"{arm}_s{k}") for k in (1, 2, 3)) and all(arm_of(panel, f"{arm}_s{k}", "A") for k in (1, 2, 3)):
            d = np.mean([[blinds[f"{arm}_s{k}"][s] - blinds[f"shop01b_s{k}"][s] for s in sorted(blinds[f"shop01b_s{k}"])] for k in (1, 2, 3)], 0)
            m, h = float(d.mean()), 1.96 * float(d.std(ddof=1)) / np.sqrt(len(d))
            ds = np.mean([sell_rate(arm_of(panel, f"{arm}_s{k}", "A")) - sell_rate(arm_of(ROOT / f"runs/shop01b_s{k}_panel/results.json", f"shop01b_s{k}", "A")) for k in (1, 2, 3)])
            lines.append(f"  {arm}: d_blinds {m:+.3f} +/- {h:.3f}; extra sells {ds:+.3f}/game -> {m / ds:+.2f} blinds per extra sell (CI {(m - h) / ds:+.2f} to {(m + h) / ds:+.2f})")
    lines.append("   Appendix (review change 1): the 2x2 solve d_blinds = t x d_true + f x d_false over the two arms (offline")
    lines.append("   extra true / false sells per held-out game over argmax), evaluated at every corner of the two arms' CIs:")
    lines.append("   the range shows why it cannot price a false sell at 300 seeds")
    for k in (1, 2, 3):
        if (k, ARMS[0]) not in rhs_ci or (k, ARMS[1]) not in rhs_ci:
            continue
        t0, f0 = off[(k, "argmax")]
        A = np.array([[off[(k, RULE[a])][0] - t0, off[(k, RULE[a])][1] - f0] for a in ARMS])
        sols = np.array([np.linalg.solve(A, np.array([rhs_ci[(k, ARMS[0])][0] + i * rhs_ci[(k, ARMS[0])][1],
                                                       rhs_ci[(k, ARMS[1])][0] + j * rhs_ci[(k, ARMS[1])][1]]))
                         for i in (-1, 1) for j in (-1, 1)])
        lines.append(f"  s{k}: condition number {np.linalg.cond(A):.1f}; t from {sols[:, 0].min():+.1f} to {sols[:, 0].max():+.1f}, "
                     f"f from {sols[:, 1].min():+.1f} to {sols[:, 1].max():+.1f} blinds per sell")

    lines.append("5. Learning curve (BC s1, half the training games, same held-out games)")
    lc, full = ROOT / "runs/shop01c_lc_s1/bc_log.json", ROOT / "runs/shop01b_s1/bc_log.json"
    if lc.exists():
        L, F = json.loads(lc.read_text()), json.loads(full.read_text())
        lines.append(f"  held-out seeds identical: {L['heldout_seeds'] == F['heldout_seeds']}; validation identical: {L['val_seeds'] == F['val_seeds']}; "
                     f"training decisions {L['train_decisions']} vs {F['train_decisions']} ({L['train_games_dropped']} games dropped)")
        for key in ("BuyCard", "SellJoker", "Reroll", "NextRound"):     # chosen epoch (validation NLL), for reference
            x, y = L["final_heldout"]["by_type"].get(key, {}), F["final_heldout"]["by_type"].get(key, {})
            lines.append(f"  {key}: half {x.get('accuracy')} vs full {y.get('accuracy')} (n {y.get('n')})")
        for key in ("accuracy", "nll"):
            lines.append(f"  overall {key}: half {L['final_heldout'][key]} vs full {F['final_heldout'][key]}")
        def last20(log, key):
            return [e["heldout"]["by_type"].get(key, {}).get("accuracy") for e in log["epochs"][-20:]]
        for key in ("BuyCard", "SellJoker"):
            x, y = last20(L, key), last20(F, key)
            lines.append(f"  {key} mean of the last 20 epochs (review change 2; the statistic): half {np.mean(x):.4f} "
                         f"(sd {np.std(x, ddof=1):.4f}, epochs {len(L['epochs'])}) vs full {np.mean(y):.4f} (sd {np.std(y, ddof=1):.4f}, "
                         f"epochs {len(F['epochs'])}); difference {np.mean(x) - np.mean(y):+.4f}")
        lines.append(f"  hard: half {L['final_heldout']['hard']['accuracy']} vs full {F['final_heldout']['hard']['accuracy']}; "
                     f"full-slot sell AUC half {L['final_heldout']['full_slot']['auc']} vs full {F['final_heldout']['full_slot']['auc']}; "
                     f"best epoch {L['best_epoch']} vs {F['best_epoch']}")
    else:
        lines.append("  not run")

    lines.append("6. shop02 steps/s smoke (logs/shop01c_smoke.log: SB3 fps per rollout)")
    smoke = ROOT / "logs/shop01c_smoke.log"
    fps = [int(x) for x in re.findall(r"fps\s+\|\s+(\d+)", smoke.read_text())] if smoke.exists() else []
    lines.append(f"  fps by rollout {fps}; last {fps[-1] if fps else None}" if fps else "  not run")

    lines.append("7. Determinism (review suggestion 4): the panel's arm A rows on the seeds played in the pre-freeze tooling check")
    for name, agent in (("shop01c_s1_8seeds.json", "shop01c_s1"), ("shop01c3_s1_20seeds.json", "shop01c3_s1")):
        early = arm_of(ROOT / "logs/shop01c/tooling_check" / name, agent, "A")
        res = arm_of(panel, agent, "A")
        if early and res:
            now = {r["seed"]: r for r in res["rows"]}
            same = sum(all(str(now[r["seed"]][f]) == str(r[f]) for f in ("blinds", "steps", "jokers_at_end", "sell_rule_changed"))
                       for r in early["rows"])
            lines.append(f"  {agent}: {same} of {len(early['rows'])} rows identical")
        else:
            lines.append(f"  {agent}: not run")

    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
