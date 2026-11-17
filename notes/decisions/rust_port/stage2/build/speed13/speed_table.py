"""Stage 2 step 13: the speed table from bench_speed2.py rows (any Python).
Usage: speed_table.py LINUX.jsonl MAC.jsonl [COST_DIR_LINUX COST_DIR_MAC]
Per (kind, engine, machine): median of the 3 repeats and the range, episodes, trajectory hashes; the 0.2.3 / 42404f6
ratio. From the cost files: per function, calls, median and p90 ms per call, and on Rust the split by the board's
deterministic flag (a call at step index i is made for the state after step i, labelled det[i + 1]); the 42404f6
calls are split by the same labels when the trajectory hash equals Rust's (same states, same call order)."""
import json
import os
import statistics
import sys

import numpy as np


def rows(p):
    return [json.loads(x) for x in open(p) if x.startswith("{")]


def table(rs):
    out = {}
    for r in rs:
        if r.get("cost"):
            continue
        eng = "0.2.3" if r["engine"].startswith("jackdaw 0.2") else "42404f6"
        out.setdefault((r["kind"], eng), []).append(r)
    res = {}
    for (k, e), xs in out.items():
        v = [x["steps_per_s"] for x in xs]
        res[f"{k}|{e}"] = {"n": len(v), "median": statistics.median(v), "min": min(v), "max": max(v),
                           "episodes": sorted({x["episodes"] for x in xs}), "traj": sorted({x["traj"] for x in xs}),
                           "hand_play_steps": sorted({x["hand_play_steps"] for x in xs}),
                           "truncated": sum(x["truncated"] for x in xs), "dead_ends": sum(x["dead_ends"] for x in xs)}
    for k in ("run07", "run10", "legacy"):
        a, b = res.get(f"{k}|0.2.3"), res.get(f"{k}|42404f6")
        if a and b:
            res[f"{k}|ratio_rs_over_py"] = round(a["median"] / b["median"], 3)
    return res


def cost(d):
    out = {}
    for kind in ("run07", "run10", "legacy"):
        pr, pp = os.path.join(d, f"cost_rs_{kind}.json"), os.path.join(d, f"cost_py_{kind}.json")
        if not (os.path.exists(pr) and os.path.exists(pp)):
            continue
        R, P = json.load(open(pr)), json.load(open(pp))
        det = {int(k): v for k, v in R["det"].items()}
        same = R["row"]["traj"] == P["row"]["traj"]
        for eng, D in (("0.2.3", R), ("42404f6", P)):
            for fn in ("score_bounds", "compute_discard_menu", "score_structural"):
                xs = [(i, s) for n, i, s in D["calls"] if n == fn]
                if not xs:
                    continue
                ent = {"calls": len(xs), "median_ms": round(1000 * float(np.median([s for _, s in xs])), 3),
                       "p90_ms": round(1000 * float(np.percentile([s for _, s in xs], 90)), 3)}
                if same:
                    for lab, want in (("deterministic", True), ("random", False)):
                        ys = [s for i, s in xs if det.get(i + 1) is want]
                        if ys:
                            ent[lab] = {"calls": len(ys), "median_ms": round(1000 * float(np.median(ys)), 3),
                                        "p90_ms": round(1000 * float(np.percentile(ys, 90)), 3)}
                out[f"{kind}|{fn}|{eng}"] = ent
        out[f"{kind}|same_trajectory"] = same
        out[f"{kind}|steps_per_s_cost_run"] = {"0.2.3": R["row"]["steps_per_s"], "42404f6": P["row"]["steps_per_s"]}
    return out


if __name__ == "__main__":
    res = {"linux": table(rows(sys.argv[1])), "mac": table(rows(sys.argv[2]))}
    if len(sys.argv) > 4:
        res["cost_linux"] = cost(sys.argv[3])
        res["cost_mac"] = cost(sys.argv[4])
    print(json.dumps(res, indent=1))
