"""Replay gapw01_s2 + shop C on one panel seed and print the Ante 8 boss and the end."""
import sys
from pathlib import Path
wt = Path(sys.argv[1]); seed = int(sys.argv[2])
sys.path.insert(0, str(wt / "scripts"))
import scripted_shop as ss
from evaluate import make_env
from reevaluate import jackdaw_commit
from sb3_contrib import MaskablePPO
model = MaskablePPO.load("/home/lostcase/personal_projects/balatro_rl/runs/gapw01_s2/final.zip", device="cpu")
env = make_env(honest_menu=True, **ss.recipe_flags("gapw01_s2"))
bosses = set()
orig = env.step
def step(a):
    raw = env.raw_state
    rr = raw.get("round_resets", {}) or {}
    b = (rr.get("blind_choices") or {}).get("Boss")
    if int(rr.get("ante", 0) or 0) == 8: bosses.add(str(b))
    return orig(a)
env.step = step
row = ss.play_seed(env, model, ss.ShopController("C", ss.Thresholds()), seed)
print(jackdaw_commit(), "blinds", row["blinds"], "won", row["won"], "ante8 boss", bosses, "jokers", row["jokers_at_end"])
