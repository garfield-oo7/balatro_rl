"""Read-only: window means of TensorBoard scalars for shop02_s1/s2 and ft01_sK (shop C in loop)."""
import sys
sys.path.insert(0, "scripts")
from shop02_checks import scalars, window_mean

def wm(s, lo, hi):
    v = window_mean(s, lo, hi)
    return "   -  " if v is None else f"{v:6.3f}"

def report(run, windows, tags):
    s = scalars(run)
    print(f"\n== {run}  (tags: {len(s)})")
    hdr = "tag".ljust(32) + "".join(f"{lo//1000}-{hi//1000}k".rjust(12) for lo, hi in windows)
    print(hdr)
    for t in tags:
        if t not in s:
            print(t.ljust(32) + "  (missing)"); continue
        print(t.ljust(32) + "".join(wm(s[t], lo, hi).rjust(12) for lo, hi in windows))
    return s

tags = ["balatro/mean_rounds_beaten", "run/agent_steps", "balatro/mean_ante_reached", "balatro/max_ante_reached",
        "balatro/win_rate", "balatro/truncations", "balatro/dead_ends", "run/sells",
        "rollout/ep_rew_mean", "rollout/ep_len_mean",
        "train/approx_kl", "train/clip_fraction", "train/entropy_loss", "train/explained_variance",
        "train/value_loss", "train/policy_gradient_loss", "train/learning_rate",
        "actions/Reroll", "actions/BuyCard", "actions/SellJoker", "actions/OpenBooster", "actions/PickPackCard",
        "actions/SkipPack", "actions/UseConsumable", "actions/NextRound", "actions/PlayHand", "actions/Discard"]
w1 = [(0, 50_000), (20_000, 50_000), (200_000, 250_000), (450_000, 500_000), (700_000, 750_000), (950_000, 1_000_000),
      (0, 250_000), (250_000, 500_000), (500_000, 750_000), (750_000, 1_001_500)]
runs = sys.argv[1:] or ["runs/shop02_s1", "runs/shop02_s2", "runs/ft01_s1", "runs/ft01_s2", "runs/ft01_s3"]
for r in runs:
    try:
        s = report(r, w1, tags)
        if "balatro/mean_rounds_beaten" in s:
            print("n points mean_rounds_beaten:", len(s["balatro/mean_rounds_beaten"]), "last step:", s["balatro/mean_rounds_beaten"][-1][0])
    except Exception as e:
        print(r, "ERROR", e)
