"""Stage 1 step 7 PROTOTYPE: the proposed obs rule for column [21] (RR, G53) checked on every tape step.
Rule: in hand play and at a game over reached from hand play, while Rust's round_resets.temp_reroll_cost is set,
[21] = (0 if current_round.free_rerolls > 0 else round_resets.reroll_cost + current_round.reroll_cost_increase) / 10.
  python -I rr_rule_check.py TAPE_DIR [TAPE_DIR ...]      (py-rust023, 1 core; prints counts)"""
import glob
import os
import sys
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(WT / "tests"))
os.environ.setdefault("JRU_TAPES", sys.argv[1])
import numpy as np  # noqa: E402
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

n = {"steps": 0, "rule_applies": 0, "rule_ok": 0, "rule_bad": 0, "col21_differs_without_rule": 0}
for d in sys.argv[1:]:
    for path in sorted(glob.glob(os.path.join(d, "p1_*.jsonl.gz"))):
        rows = list(S.lines(path))
        head, steps = rows[0], [r for r in rows if "t" in r]
        env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
        obs, _ = env.reset(seed=head["seed"])
        for r in steps:
            n["steps"] += 1
            py21 = float(r["obs"]["global"][21])
            rs21 = float(np.asarray(obs["global"]).ravel()[21])
            st = env.unwrapped.live_game.to_dict()
            rr, cr = st["round_resets"], st["current_round"]
            if r["phase"] in ("selecting_hand", "game_over") and rr.get("temp_reroll_cost") is not None:
                n["rule_applies"] += 1
                want = (0 if cr.get("free_rerolls", 0) > 0 else rr["reroll_cost"] + cr.get("reroll_cost_increase", 0)) / 10
                n["rule_ok" if abs(want - py21) < 1e-6 else "rule_bad"] += 1
            elif abs(py21 - rs21) > 1e-6:
                n["col21_differs_without_rule"] += 1
            if r["action"] is None:
                break
            obs, *_ = env.step(r["action"])
print(n)
