"""Stage 1 step 7 PROTOTYPE: tests/test_rs_p1_replay.py's replay() (its table, masks, generator, reward, flags, run/*,
21/22 and idle checks, and the observation until the first game-state divergence) over a tape directory.
  python -I replay_checks.py TAPE_DIR OUT.json        (py-rust023, 1 core)"""
import collections
import glob
import json
import os
import sys
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(WT / "tests"))
os.environ["JRU_TAPES"] = sys.argv[1]
import test_rs_p1_replay as P  # noqa: E402

res = [P.replay(p) for p in sorted(glob.glob(os.path.join(sys.argv[1], "p1_*.jsonl.gz")))]
agg = {"tapes": len(res), "steps": sum(r["steps"] for r in res),
       "first_table_diffs": [{"tape": r["tape"], **r["first_table_diff"]} for r in res if r["first_table_diff"]],
       "mismatch": dict(sum((collections.Counter(r["mismatch"]) for r in res), collections.Counter())),
       "obs_steps_differ_before_divergence": sum(r["obs_steps_differ"] for r in res),
       "obs_after_divergence": sum(r["obs_after_divergence"] for r in res),
       "first_state_divergences": sum(1 for r in res if r["first_state_divergence"]),
       "not_ported": sum(r["not_ported"] for r in res),
       "examples": [dict(tape=r["tape"], **e) for r in res for e in r["examples"]][:20]}
json.dump({"agg": agg, "runs": res}, open(sys.argv[2], "w"), indent=1, default=str)
print(json.dumps(agg, default=str)[:1500])
