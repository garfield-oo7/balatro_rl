"""Two checks for the half-rate run (prereg.md). Exit 0 = same.

    python check.py log NEW_LOG PARENT_LOG            every logged value but the clock equals the parent's, row by row
    python check.py manifest RUN_DIR PARENT_RUN_DIR   the recipe equals the parent's but for the learning rate
"""
import json, pathlib, re, sys

CLOCK = {"fps", "steps_per_second", "steps_per_second_window", "time_elapsed"}
# Not the recipe: names, seed, budget, crash recoveries (the trainer itself refuses a resume with other flags), and code ids. v3_policy and v3_train changed after the compact copies (the sell
# floor was added); the log check is what shows that the compact recipe still trains the same.
FREE = {"recoveries", "args.run_name", "args.seed", "args.timesteps", "git_commit", "engine.repo_commit",
        "v3.module_sha256.v3_policy", "v3.module_sha256.v3_train"}
RATE = {"args.lr": 1.5e-4, "v3.schedules.lr": 1.5e-4, "effective.v3.learning_rate": 1.5e-4}
# Flags the older parent left at their defaults and this launcher spells out.
DEFAULTS = {"args.trunk_width": 128, "args.head_width": 64, "args.log_interval": 10, "v3.trunk_width": 128,
            "v3.head_width": 64, "effective.v3.head_width": 64}


def rows(path):
    out = []
    for block in pathlib.Path(path).read_text(errors="replace").split("total_env_steps")[:-1]:
        out.append([kv for kv in re.findall(r"^\|[ ]+(\w+)[ ]+\|[ ]+(\S+)", block, re.M) if kv[0] not in CLOCK])
    return out


def flat(d, pre=""):
    out = {}
    for k, v in d.items(): out.update(flat(v, f"{pre}{k}.") if isinstance(v, dict) else {pre + k: v})
    return out


def log(new, old):
    a, b = rows(new), rows(old)
    n = len(a)
    bad = [i for i in range(n) if i >= len(b) or a[i] != b[i]]
    print(f"log: {n} tables compared, {sum(map(len, a))} values, {len(bad)} tables differ")
    if bad: print("first difference:", bad[0], [(x, y) for x, y in zip(a[bad[0]], b[bad[0]]) if x != y][:5])
    return n >= 10 and not bad


def manifest(new, old):
    a, b = (flat(json.loads(pathlib.Path(p, "manifest.json").read_text())) for p in (new, old))
    bad = [f"{k}: {a[k]!r}, want {v}" for k, v in RATE.items() if a[k] != v]
    for k in sorted((a.keys() | b.keys()) - FREE - RATE.keys()):
        x, y = a.get(k), b.get(k, DEFAULTS.get(k))
        if x != y: bad.append(f"{k}: {x!r}, parent {y!r}")
    print(f"manifest {pathlib.Path(new).name}: {len(a)} settings, {len(bad)} unexpected", *bad, sep="\n  ")
    return not bad


if __name__ == "__main__":
    sys.exit(not {"log": log, "manifest": manifest}[sys.argv[1]](*sys.argv[2:]))
