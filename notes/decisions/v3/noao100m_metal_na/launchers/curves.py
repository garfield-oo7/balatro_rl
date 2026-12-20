"""Training-log readout at given steps for the baseline and the NA arms.
usage: python3 curves.py STEP [STEP ...]   (prints one row per run copy and step: the first SB3 block at or past STEP)"""
import re, sys
from pathlib import Path
H = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
RUNS = {"base": H / "v3noao100m/run/logs/v3_noao100m_s{k}.log",
        "A": H / "v3noao100m_na_exact/run/logs/v3_noao100m_na_exact_s{k}.log",
        "B": H / "v3noao100m_na_b1b2/run/logs/v3_noao100m_na_b1b2_s{k}.log"}
KEYS = ["mean_ante_reached", "mean_rounds_beaten", "win_rate", "entropy_loss", "approx_kl", "clip_fraction",
        "value_loss", "explained_variance", "steps_per_second", "time_elapsed"]
ROW = re.compile(r"^\|\s+(\w+)\s+\|\s+([-+0-9.eE]+|nan|inf)\s+\|")

def blocks(path):
    cur = {}
    for line in open(path, errors="replace"):
        m = ROW.match(line)
        if m:
            cur[m.group(1)] = m.group(2)
            if m.group(1) == "total_timesteps":
                yield cur; cur = {}

def at(path, step):
    prev = None  # metrics rows precede total_timesteps within a block, so carry train/ rows from the same block
    for b in blocks(path):
        if float(b["total_timesteps"]) >= step:
            return b
    return None

steps = [int(float(s)) for s in sys.argv[1:]] or [10_000_000]
print("run step " + " ".join(KEYS))
for st in steps:
    for name, pat in RUNS.items():
        for k in (1, 2, 3):
            p = Path(str(pat).format(k=k))
            if not p.exists():
                continue
            b = at(p, st)
            if b is None:
                continue
            print(f"{name}_s{k} {int(float(b['total_timesteps']))} " + " ".join(b.get(x, "-") for x in KEYS))
