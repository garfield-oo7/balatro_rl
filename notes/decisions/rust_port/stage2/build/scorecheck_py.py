"""Stage 2 step 6/7 support, 42404f6 side (py-42404f6, one core): the score check of the 2.1 golden walks, per step.

The 2.1 records (golden_py.py) hold each state but not the action the walk took next nor HandSummaryWrapper's score
check (`_pending_check` / `_record_check`, info["score/*"]). This script reruns the same walk (golden_py.golden_walk,
the copy of the frozen tests' loop: seeds 751001 + k, prefix GOLD, default_rng(2026), 200 steps, the frozen `inject`)
with HandSummaryWrapper.step wrapped so that it logs, per step, the action index and every info["score/*"] value. The
wrap only reads. Per record (seed, step): action, `score/last` (predicted, actual, reasons) when the step was checked,
the cumulative `env.score_check` counts after the step. Run 1's observation arrays (MODE_arrays_120.npz in the 2.1
data) are checked bit-equal to this run's, so this is the walk the 2.1 records come from.

Usage: scorecheck_py.py DATA_DIR OUT_DIR MODE      (DATA_DIR = the 2.1 data, holding MODE_arrays_120.npz)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden_py as G  # noqa: E402  (puts the frozen scripts and tests on sys.path)
import exporter as X  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
import pure_score  # noqa: E402


def main() -> None:
    data, out, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    assert mode in ("legacy", "honest") and pure_score.rng_mode() == "copy"
    out.mkdir(parents=True, exist_ok=True)
    arrays = np.load(data / f"{mode}_arrays_120.npz")
    keys = ("hand_summary", "menu") if mode == "legacy" else G.HONEST_KEYS
    last: dict = {}
    real_step = HandSummaryWrapper.step

    def step(self, action):
        o, r, te, tr, info = real_step(self, action)
        last.update(action=int(action), info={k: (list(v) if isinstance(v, tuple) else v)
                                              for k, v in info.items() if k.startswith("score/")})
        return o, r, te, tr, info

    rows, obs_rows = [], []

    def record(seed, t, env, obs):
        assert not X.forbidden(seed)
        rows.append({"seed": seed, "step": t, "action": last["action"], "info": last["info"],
                     "counts": dict(env.score_check)})
        obs_rows.append({k: np.array(obs[k], copy=True) for k in keys})

    card_module.reset_sort_id_counter()
    HandSummaryWrapper.step = step
    try:
        G.golden_walk(120, 200, record, env_factory=G.legacy_env if mode == "legacy" else G.honest_env,
                      seed_offset=G.GOLD_OFFSET)
    finally:
        HandSummaryWrapper.step = real_step
    n = len(rows)
    assert [r["seed"] for r in rows] == arrays["seed"][:n].tolist() and [r["step"] for r in rows] == arrays["step"][:n].tolist()
    for k in keys:
        assert np.stack([o[k] for o in obs_rows]).tobytes() == arrays[k][:n].tobytes(), k
    with X.gz_writer(str(out / f"scorecheck_{mode}.jsonl.gz")) as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    tot: dict = {}
    ends = {}
    for r in rows:
        ends[r["seed"]] = r["counts"]
    for c in ends.values():
        for k, v in c.items():
            tot[k] = tot.get(k, 0) + v
    summary = {"mode": mode, "steps": n, "checked_steps": sum("score/last" in r["info"] for r in rows), "totals": tot}
    print(json.dumps(summary), flush=True)
    json.dump(summary, open(out / f"scorecheck_{mode}_summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
