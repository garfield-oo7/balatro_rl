"""Baseline vs prototypes on the same seeds: equality (rows, events, visits, best arrays) and timing."""
import json, sys
from pathlib import Path
D = Path(__file__).parent
sys.path.insert(0, str(D))
import capture, fastval

if __name__ == "__main__":
    n = int(sys.argv[1]); offset = int(sys.argv[2]); configs = sys.argv[3].split(",")
    seeds = range(offset, offset + n)
    base_path = D / f"baseline_{offset}_{n}.json"
    if base_path.exists():
        base = json.load(open(base_path)); base["boards"] = [tuple(b) for b in base["boards"]]
    else:
        base = capture.play(seeds); json.dump(base, open(base_path, "w"))
    print(capture.summary(base, "baseline"))
    for cfg in configs:                       # e.g. serial, pool2, pool4, pool4pf, pool8pf
        pf = cfg.endswith("pf"); h = int(cfg.rstrip("pf")[4:]) if cfg.startswith("pool") else 0
        fastval.FastValuation.pool = fastval.HandPool(h) if h else None
        out = capture.play(seeds, fastval.FastValuation, fastval.PrefetchController if pf else None)
        diffs = capture.same(base, out)
        print(capture.summary(out, cfg + (" prefetch" if pf else "")), "| IDENTICAL" if not diffs else "| DIFFERS: " + "; ".join(diffs))
        if h:
            fastval.FastValuation.pool.close()
