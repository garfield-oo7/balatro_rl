"""Checks for the longer-horizon run (prereg.md). Exit 0 = same.

    python check.py log NEW_LOG PARENT_LOG            every logged value but the clock equals the parent's, row by row
    python check.py manifest RUN_DIR PARENT_RUN_DIR   the recipe equals the parent's but for gamma
    python check.py wins EVAL_DIR WINS...             each copy of the panel, in name order, wins exactly this many games
"""
import importlib.util
import json
import pathlib
import sys

spec = importlib.util.spec_from_file_location("half_lr_check", pathlib.Path(__file__).resolve().parents[1] / "half_lr/check.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
G = 0.995
# Recovery files every 122 updates (about 1M steps) instead of every 50M. They only change what is written to disk: the copier-facts control
# trained with them and printed the parent's log again, every value equal.
c.FREE = c.FREE | {"v3.ckpt_every_steps", "v3.ckpt_first_update"}
c.RATE = {"args.gamma": G, "v3.norm_reward.gamma": G, "effective.v3.gamma": G, "effective.v3.norm_reward": [False, True, 10.0, G],
          "args.ckpt_updates": 122, "v3.ckpt_updates": 122}


def wins(folder, *want):
    got = {k: v["wins"] for k, v in sorted(json.loads(pathlib.Path(folder, "summary.json").read_text())["copies"].items())}
    print("wins", got, "want", want)
    return list(got.values()) == [int(w) for w in want]


if __name__ == "__main__":
    sys.exit(not {"log": c.log, "manifest": c.manifest, "wins": wins}[sys.argv[1]](*sys.argv[2:]))
