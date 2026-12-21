"""Training-log readout at given steps for the sweep's batches and Run B.
usage: python3 curves.py STEP [STEP ...]   (one row per copy and step: the first SB3 block at or past STEP)
Copied from notes/decisions/v3/noao100m_metal_na/launchers/curves.py; paths changed."""
import re, sys
from pathlib import Path
H = Path("/Users/garfield007/personal_projects/balatro_rl/jobs")
L = H / "v3_act_jm_sweep/run/logs"
RUNS = {"runB": H / "v3noao100m_na_b1b2/run/logs/v3_noao100m_na_b1b2_s{k}.log",
        "jm_prefix": H / "v3jm100m/run/logs/v3_jm100m_s{k}.log"}
for line in open(H / "v3_act_jm_sweep/batches.tsv"):
    b = line.split("\t")[1]
    RUNS[b] = L / b / f"v3_actjm_{b}_s{{k}}.log"
KEYS = ["mean_ante_reached", "mean_rounds_beaten", "win_rate", "entropy_loss", "approx_kl", "clip_fraction",
        "value_loss", "explained_variance", "fps", "time_elapsed"]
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
            if b is not None:
                print(f"{name}_s{k} {int(float(b['total_timesteps']))} " + " ".join(b.get(x, "-") for x in KEYS))
