"""Stored unit size at D = 32 (both banks), gzipped, traces on draws 0-3 only: Round 24 development anchors only."""
import gzip, json, sys, time
sys.path[:0] = ["tests", "scripts"]
import test_round32_p2_stage2a as cases
import round32_p2_arms as arms, round32_p2_dispatch as dispatch
out = {}
for rule in ("K2", "K4"):
    pub, desc = cases._rule_case(rule, 0)
    moved = cases._late(pub, "Big", 7)
    for name, p, d in ((f"{rule} anchor 0 as captured", pub, desc),
                       (f"{rule} anchor 0 moved to the Ante 7 Big", moved, dict(desc, cells=cases._horizon(moved)))):
        t0 = time.monotonic()
        worker = {"token": d["token"], "pairs": {b: [arms.play_pair(p, d, b, i) for i in range(32)] for b in "AB"}}
        unit = {"unit": "probe", "rule": rule, "copy": 1, "deal": 1, "hash": "0" * 64, "units": [], "descriptor": d}
        stored = dispatch._unit_doc(unit, worker, 32)
        full = json.dumps(worker, sort_keys=True, separators=(",", ":")).encode()
        kept = json.dumps(stored, sort_keys=True, separators=(",", ":")).encode()
        blinds = sum(len([s for s in pr["control"]["trace"] if s["action"] == "SelectBlind"]) for pr in worker["pairs"]["A"]) / 32
        out[name] = {"full_raw": len(full), "full_gzip": len(gzip.compress(full, mtime=0)),
                     "stored_raw": len(kept), "stored_gzip": len(gzip.compress(kept, mtime=0)),
                     "blinds_per_control_arm": blinds, "ok_pairs": sum(pr["status"] == "ok" for b in "AB" for pr in worker["pairs"][b]),
                     "seconds": round(time.monotonic() - t0, 1)}
        print(name, out[name], flush=True)
json.dump(out, open("jobs/round32_p2_stage2a_r1_fix/size_probe.json", "w"), indent=1)
