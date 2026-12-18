"""The No-AO baseline's readout against A2 (hypothesis.md "How it is read"), from the job copy after the panel gate:

    cd jobs/v3noao/run && .venvs/py-v3noao/bin/python notes/decisions/v3/noao_baseline/paired_noao.py \\
        eval/v3_noao_30M_dev v3_noao_s --runs runs/jackdaw_1.3.0 --ref A2_EVAL A2_PREFIX > eval/v3_noao_readout.json

A2's folder and copy prefix are arguments (night_plan.md "After night 2" has the full command). Copy sK of both
recipes trained on the same deal stream and played the same 1,000 V3_DEV deals, so games pair by deal and copies by
training seed. Prints JSON:
- `paired`: `ablation_a2/paired.py`'s `compare(ref, base)` with each recipe's own arm (the baseline V3, A2 V3AO1):
  per training seed the wins and the deals only one of the pair won, with an exact sign test; pooled, the signed
  win-rate difference (baseline minus A2) with a deal-clustered 95% bootstrap interval. That interval covers the deal
  sample for these six models only, not new training seeds;
- `seed_differences`: the three paired training-seed differences in points, their mean, sd and a t interval on 2
  degrees of freedom (the interval for the recipe on new training seeds: wide with 3 copies);
- `copies`: the baseline's wins per copy, the copy mean and sd, the collapse floor and the outlier flag
  (hypothesis.md "Usable as the reference");
- `training_deals` (with --runs): per copy, deals.jsonl rows, distinct deal IDs and IDs started more than once (a
  resume restarts the 8 envs' deals), and whether the first 8 rows are TRAIN<K>x<i>_0 resets.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
from collections import Counter
from pathlib import Path

COLLAPSE = 33          # wins of 1,000: half of v3.0's weakest copy (65), A2's historical collapse floor
OUTLIER = 63           # wins of 1,000: half of A2's weakest copy (126)
T2_975 = 4.302653      # Student t, 2 degrees of freedom, 97.5th percentile


def paired_module():
    spec = importlib.util.spec_from_file_location("paired", Path(__file__).resolve().parents[1] / "ablation_a2/paired.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def seed_differences(base: dict, ref: dict) -> dict:
    """base, ref: {K: wins of 1,000}. Differences base - ref in points, their mean, sd and t interval (df 2)."""
    d = {K: (base[K] - ref[K]) / 10 for K in sorted(base)}
    m, sd = statistics.fmean(d.values()), statistics.stdev(d.values())
    h = T2_975 * sd / math.sqrt(len(d))
    return {"points": {f"s{K}": round(v, 1) for K, v in d.items()}, "mean": round(m, 2), "sd": round(sd, 2),
            "t95_df2": [round(m - h, 1), round(m + h, 1)]}


def copy_flags(wins: dict) -> dict:
    """The baseline's copies: collapse below COLLAPSE wins; outlier (owner review) below OUTLIER or below half the
    other two copies' mean."""
    out = {}
    for K, w in sorted(wins.items()):
        others = statistics.fmean(v for k, v in wins.items() if k != K)
        out[f"s{K}"] = {"wins": w, "collapse": w < COLLAPSE, "outlier": w < OUTLIER or w < others / 2}
    rates = [w / 10 for w in wins.values()]
    return {"per_copy": out, "mean_points": round(statistics.fmean(rates), 2), "sd_points": round(statistics.stdev(rates), 2)}


def training_deals(run: Path, K: int) -> dict:
    rows = [json.loads(x) for x in (run / "deals.jsonl").read_text().splitlines()]
    c = Counter(r["deal"] for r in rows)
    first = [(r["env"], r["deal"], r["event"]) for r in rows[:8]]
    return {"rows": len(rows), "distinct": len(c), "repeated_ids": sum(v > 1 for v in c.values()),
            "first_8_resets_ok": first == [(i, f"TRAIN{K}x{i}_0", "reset") for i in range(8)]}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("base", nargs=2, metavar=("EVAL", "PREFIX"), help="the baseline's evaluation and copy prefix")
    p.add_argument("--base-arm", default="V3")
    p.add_argument("--ref", nargs=2, required=True, metavar=("EVAL", "PREFIX"), help="A2's evaluation and copy prefix")
    p.add_argument("--ref-arm", default="V3AO1")
    p.add_argument("--runs", type=Path, help="the baseline's run root (runs/jackdaw_1.3.0) for the training deals")
    a = p.parse_args()
    pm = paired_module()
    base, ref = pm.load(*a.base, arm=a.base_arm), pm.load(*a.ref, arm=a.ref_arm)
    wins = {n: {K: sum(map(pm.won, g[K].values())) for K in (1, 2, 3)} for n, g in (("base", base), ("ref", ref))}
    out = {"paired": pm.compare(ref, base), "seed_differences": seed_differences(wins["base"], wins["ref"]),
           "copies": copy_flags(wins["base"]), "ref_copies": copy_flags(wins["ref"])}
    if a.runs:
        out["training_deals"] = {f"s{K}": training_deals(a.runs / f"{a.base[1]}{K}", K) for K in (1, 2, 3)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
