"""shop02 secondary readouts (notes/decisions/shop02_preregistration.md "Secondary readouts"), from the arm A panels
(runs/shop02_sK_panel/results.json; shop01b's arm A and arm C in runs/shop01b_sK_panel/results.json), the greedy rows in
data/jackdaw_42404f6/per_seed.csv, the drift readouts (data/shop02/drift_sK_STEP.json), the checks log
(logs/shop02/checks.jsonl) and the training TensorBoard logs (runs/shop02_sK/tb).
Usage: .balatro/bin/python logs/shop02/readouts.py [--out data/shop02/readouts.txt]"""
import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from shop02_checks import scalars, window_mean  # noqa: E402

SHOP_ACTIONS = ("SellJoker", "BuyCard", "Reroll", "OpenBooster", "PickPackCard", "UseConsumable")
STEPS = (250_000, 500_000, 750_000, 1_000_000)


def arm_of(results: Path, agent: str, arm: str):
    if not results.exists():
        return None
    return next((r for r in json.loads(results.read_text())["results"] if r["agent"] == agent and r["arm"] == arm), None)


def per_game(res) -> str:
    n = len(res["rows"])
    c = collections.Counter(e["action"] for e in res["events"] if e["phase"] in ("shop", "pack_opening"))
    return " ".join(f"{a} {c[a] / n:.2f}" for a in SHOP_ACTIONS)


def deaths(res) -> list[int]:
    c = collections.Counter(int(x["ante"]) for x in res["rows"] if not x["won"])
    return [c[a] for a in range(1, 9)]


def ci(d):
    return float(d.mean()), 1.96 * float(d.std(ddof=1)) / math.sqrt(len(d))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=None)
    a = p.parse_args()
    L = []
    blinds = collections.defaultdict(dict)
    for row in csv.DictReader(open(ROOT / "data/jackdaw_42404f6/per_seed.csv")):
        if row["mode"] == "greedy":
            blinds[row["agent"]][int(row["seed"])] = float(row["blinds"])

    L.append("1. Own-shop decisions per game, shop and pack phases (arm A events); shop01b arm A and shop01b + C (arm C) beside")
    for k in (1, 2, 3):
        b = ROOT / f"runs/shop01b_s{k}_panel/results.json"
        for name, res in ((f"shop02_s{k}", arm_of(ROOT / f"runs/shop02_s{k}_panel/results.json", f"shop02_s{k}", "A")),
                          (f"shop01b_s{k}", arm_of(b, f"shop01b_s{k}", "A")), (f"shop01b_s{k} + C", arm_of(b, f"shop01b_s{k}", "C"))):
            L.append(f"  {name:>16}: {per_game(res)}" if res else f"  {name:>16}: not run")
        res = arm_of(ROOT / f"runs/shop02_s{k}_panel/results.json", f"shop02_s{k}", "A")
        if res:
            L.append(f"  {'':>16}  dead ends {sum(x['dead_end'] for x in res['rows'])}; masked taken {sum(x['masked_taken'] for x in res['rows'])}")

    L.append("2. Deaths by ante 1-8 (arm A rows; games not won)")
    for k in (1, 2, 3):
        b = ROOT / f"runs/shop01b_s{k}_panel/results.json"
        for name, res in ((f"shop02_s{k}", arm_of(ROOT / f"runs/shop02_s{k}_panel/results.json", f"shop02_s{k}", "A")),
                          (f"shop01b_s{k}", arm_of(b, f"shop01b_s{k}", "A")), (f"shop01b_s{k} + C", arm_of(b, f"shop01b_s{k}", "C"))):
            if res:
                L.append(f"  {name:>16}: {deaths(res)}")

    L.append("3. Drift readouts per checkpoint: held-out agreement with C's labels (597 games per seed), training curve (window 50k)")
    checks = [json.loads(x) for x in (ROOT / "logs/shop02/checks.jsonl").read_text().splitlines() if x.strip()] \
        if (ROOT / "logs/shop02/checks.jsonl").exists() else []
    for k in (1, 2, 3):
        f0 = json.loads((ROOT / f"runs/shop01b_s{k}/bc_log.json").read_text())["final_heldout"]
        L.append(f"  s{k} start (shop01b): acc {f0['accuracy']:.3f} nll {f0['nll']:.3f} hard {f0['hard']['accuracy']:.3f} "
                 f"BuyCard {f0['by_type'].get('BuyCard', {}).get('accuracy', 0):.3f} SellJoker {f0['by_type'].get('SellJoker', {}).get('accuracy', 0):.3f}")
        for st in STEPS:
            f = ROOT / f"data/shop02/drift_s{k}_{st}.json"
            stop = next((c for c in checks if c.get("check") == "stop" and c.get("run", "").endswith(f"shop02_s{k}") and c.get("step") == st), None)
            if not f.exists():
                continue
            d = json.loads(f.read_text())
            tr = (f"; training blinds {stop['blinds']:.2f} (ref {stop['blinds_ref']:.2f}), steps/game {stop['steps']:.1f}, "
                  f"KL (all samples) {stop['approx_kl_all_samples'] or 0:.4f}") if stop else ""
            L.append(f"  s{k} {st // 1000}k: acc {d['accuracy']:.3f} nll {d['nll']:.3f} hard {d['hard']['accuracy']:.3f} "
                     f"BuyCard {d['by_type'].get('BuyCard', {}).get('accuracy', 0):.3f} SellJoker {d['by_type'].get('SellJoker', {}).get('accuracy', 0):.3f} "
                     f"sell AUC {d['full_slot']['auc'] or 0:.3f}{tr}")

    L.append("4. Critic: train/explained_variance (window means), and training action shares at 50k and 1M")
    for k in (1, 2, 3):
        run = ROOT / f"runs/shop02_s{k}"
        if not (run / "tb").exists():
            continue
        s = scalars(str(run))
        ev = s.get("train/explained_variance", [])
        L.append(f"  s{k}: explained variance 0-50k {window_mean(ev, 0, 50_000) or float('nan'):.3f}, 200-250k "
                 f"{window_mean(ev, 200_000, 250_000) or float('nan'):.3f}, 950k-1M {window_mean(ev, 950_000, 1_000_000) or float('nan'):.3f}")
        for lo, hi in ((0, 50_000), (950_000, 1_000_000)):
            sh = {t: window_mean(s.get(f"actions/{t}", []), lo, hi) for t in SHOP_ACTIONS + ("NextRound",)}
            L.append(f"     shares {lo // 1000}-{hi // 1000}k: " + " ".join(f"{t} {v:.4f}" for t, v in sh.items() if v is not None))
        fps = s.get("time/steps_per_second", [])
        L.append(f"     steps/s (cumulative at the end) {fps[-1][1]:.0f}" if fps else "     steps/s: none")

    L.append("5. Sell-rule rows (secondary): shop02c / shop02c3 minus shop02, paired per panel seed")
    for arm in ("shop02c", "shop02c3"):
        diffs = []
        for k in (1, 2, 3):
            own, base = blinds.get(f"{arm}_s{k}"), blinds.get(f"shop02_s{k}")
            if not own or not base:
                L.append(f"  {arm}_s{k}: rows missing")
                continue
            d = np.array([own[s] - base[s] for s in sorted(base)])
            diffs.append(d)
            m, h = ci(d)
            L.append(f"  {arm}_s{k}: {np.mean(list(own.values())):.2f}; d {m:+.3f} +/- {h:.3f}")
        if len(diffs) == 3:
            m, h = ci(np.mean(diffs, 0))
            L.append(f"  {arm} copies-mean: {m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f})")

    L.append("6. Extension decision (training curves only): " + ((ROOT / "data/shop02/extend.json").read_text().strip()
                                                              if (ROOT / "data/shop02/extend.json").exists() else "not run"))
    text = "\n".join(L)
    print(text)
    if a.out:
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
