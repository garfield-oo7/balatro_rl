"""Phase 2 facts probe 9: Mac-measured RR78 cost from the accepted Phase 1 checkpoint rows (pooled over all 1,655
games; timing only): rr_seconds per firing, per R evaluation and per evaluation that reached R's estimator, and the
game's seconds per engine step.

    python rr_timing_probe.py PHASE1_OUT
"""
import glob, json, sys
tot = dict(games=0, rr_seconds=0.0, rr_firings=0, rr_evaluations=0, rr_current_attempts=0, seconds=0.0, steps=0)
for f in sorted(glob.glob(f"{sys.argv[1]}/ckpt/*.jsonl")):
    for line in open(f):
        g = json.loads(line)
        r = g["row"]
        tot["games"] += 1
        for k in ("rr_seconds", "rr_firings", "rr_evaluations", "rr_current_attempts"):
            tot[k] += float(r.get(k) or 0)
        tot["seconds"] += float(g.get("seconds") or r.get("seconds") or 0)
        tot["steps"] += len(g.get("trace") or [])
print(tot)
print("rr_seconds per firing %.3f, per evaluation %.3f, per estimator evaluation %.3f; game seconds per engine step %.4f"
      % (tot["rr_seconds"] / tot["rr_firings"], tot["rr_seconds"] / tot["rr_evaluations"],
         tot["rr_seconds"] / tot["rr_current_attempts"], tot["seconds"] / max(tot["steps"], 1)))
