"""Stage 1 step 7 PROTOTYPE: which observation columns differ after a tape's first game-state divergence
(tests/test_rs_p1_replay.py counts these steps but does not gate or list them). py-rust023, 1 core.
  python -I obs_after.py TAPE_DIR OUT.json
Per tape with a differing step: per step t, phase and the differing columns (global[i] or the key)."""
import json
import os
import sys
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(WT / "tests"))
os.environ.setdefault("JRU_TAPES", sys.argv[1])
import test_rs_support as S  # noqa: E402
import test_rs_p1_replay as P  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import glob  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan  # noqa: E402

out = {}
for path in sorted(glob.glob(os.path.join(S.TAPES, "p1_*.jsonl.gz"))):
    rows = list(S.lines(path))
    head, steps = rows[0], [r for r in rows if "t" in r]
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    obs, info = env.reset(seed=head["seed"])
    diffs = []
    walk = {w["t"]: w for w in S.lines(os.path.join(S.TAPES, f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    for r in steps:
        d = P.obs_diff(r["obs"], obs)
        kinds = set()
        if r["t"] in walk:
            kinds = {scan.classify_key(k)[1] for k in scan.matched_diff(walk[r["t"]]["snap"],
                                                                      env.unwrapped.live_game.to_dict())}
        if d:
            # "agree": the states differ at most in conventions and unread fields (scan.CLASSES kinds conv/unread)
            diffs.append({"t": r["t"], "phase": r["phase"], "cols": d, "state_kinds": sorted(kinds),
                          "agree": kinds <= {"conv", "unread"}})
        if r["action"] is None:
            break
        obs, *_ = env.step(r["action"])
    if diffs:
        out[Path(path).name] = diffs
json.dump(out, open(sys.argv[2], "w"), indent=1)
for k, v in out.items():
    cols = sorted({c for d in v for c in d["cols"]})
    ag = [d for d in v if d["agree"]]
    print(k, len(v), "steps, first t", v[0]["t"], v[0]["phase"], "columns", cols[:12],
          "| at agreeing states:", [(d["t"], d["phase"], d["cols"], d["state_kinds"]) for d in ag][:5])
