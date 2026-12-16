"""Gate for every replayed update: its logged approx_kl and clip_fraction against the training log row at ckpt + 16384
(SB3 prints an update's train/ values one rollout later). Usage: check_replays.py DATA_DIR > DATA_DIR/replay_check.csv"""
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kl_analysis"))
from parse_logs import series  # noqa: E402

D = Path(sys.argv[1])
rows = {}
print("run,seed,ckpt,replay_approx_kl,log_approx_kl,abs_diff,replay_clip,log_clip")
worst = 0.0
for p in sorted(glob.glob(str(D / "updates" / "up_*.json")) + sorted(glob.glob(str(D / "module_kl" / "mk_*.json")))):
    run, step, seed = re.search(r"(v31|a2)_(\d+)_s(\d)", p).groups()
    if (run, seed) not in rows:
        rows[(run, seed)] = {int(r["time/total_timesteps"]): r for r in series(run, int(seed))}
    u = json.load(open(p))["updates"]["1.0"]["logged"]
    r = rows[(run, seed)].get(int(step) + 16384)
    lk = r["train/approx_kl"] if r else float("nan")
    d = abs(u["approx_kl"] - lk)
    worst = max(worst, d)
    print(f"{run},{seed},{step},{u['approx_kl']:.8f},{lk:.8f},{d:.2e},{u['clip_fraction']:.4f},"
          f"{r['train/clip_fraction'] if r else float('nan'):.4f}")
print(f"# worst abs diff {worst:.2e}", file=sys.stderr)
