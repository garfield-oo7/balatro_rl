"""Read-only: per-50k series for shop02_s1 to look for jumps (exploit discovery) and steps per blind."""
import sys
sys.path.insert(0, "scripts")
from shop02_checks import scalars, window_mean
run = sys.argv[1] if len(sys.argv) > 1 else "runs/shop02_s1"
s = scalars(run)
tags = ["balatro/mean_rounds_beaten", "run/agent_steps", "balatro/mean_ante_reached", "balatro/win_rate",
        "train/entropy_loss", "train/explained_variance", "train/value_loss", "train/approx_kl",
        "actions/Reroll", "actions/BuyCard", "actions/SellJoker", "actions/UseConsumable", "actions/OpenBooster", "actions/Discard"]
last = s["balatro/mean_rounds_beaten"][-1][0]
print("window".ljust(12) + "".join(t.split("/")[1][:11].rjust(12) for t in tags) + "  steps/blind")
for lo in range(0, last, 50_000):
    hi = min(lo + 50_000, last + 1)
    vals = [window_mean(s[t], lo, hi) for t in tags]
    spb = vals[1] / vals[0] if vals[0] else float("nan")
    print(f"{lo//1000:>4}-{hi//1000:<4}k   " + "".join(f"{v:12.4f}" if v is not None else "        -   " for v in vals) + f"  {spb:8.3f}")
