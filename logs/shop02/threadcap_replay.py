"""shop02 Q7 (owner round 2): do panel rows stay identical with torch capped at 1 thread per worker?
Replays shop01b_s1 on panel seeds 100000-100019 (already played and disclosed in shop01c, rows in per_seed.csv) through
(a) reevaluate.evaluate_row (the plain-row path) and (b) scripted_shop arms A and C (via the CLI, no --record), with
--worker-threads 1, and compares every game's blinds to the recorded rows. Writes nothing to data/.
Usage: .balatro/bin/python logs/shop02/threadcap_replay.py"""
import csv, json, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, "scripts")
from machine import cap_torch_threads
import reevaluate as rv

N, OFF, AG = 20, 100_000, "shop01b_s1"
rec = {}
for r in csv.DictReader(open("data/jackdaw_42404f6/per_seed.csv")):
    if r["mode"] == "greedy" and r["agent"] in (AG, AG + "+shopC") and OFF <= int(r["seed"]) < OFF + N:
        rec.setdefault(r["agent"], {})[int(r["seed"])] = int(r["blinds"])
row = next(r for r in rv.ROWS if r[0] == AG and r[2] == "greedy")
t = time.time()
with ProcessPoolExecutor(2, initializer=cap_torch_threads, initargs=(1,)) as pool:   # 2 seed halves, one thread each
    import torch  # noqa: F401
    def half(lo): return pool.submit(rv.evaluate_row, row, 10, OFF + lo)
    a, b = half(0).result(), half(10).result()
plain = a[2]["blinds"] + b[2]["blinds"]
ok_plain = plain == [rec[AG][OFF + i] for i in range(N)]
print(f"plain rows (reevaluate.evaluate_row, 1 thread): {'IDENTICAL' if ok_plain else 'DIFFERS'} {plain} ({time.time() - t:.0f} s)")
out = Path("logs/shop02/threadcap_scripted")
t = time.time()
r = subprocess.run([sys.executable, "scripts/scripted_shop.py", "--run", "shop01b", "--models", AG, "--arms", "A", "C", "--seeds", str(N),
                    "--workers", "2", "--worker-threads", "1", "--out", str(out)], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-800:])
res = json.load(open(out / "results.json"))["results"]
ok = {}
for x in res:
    got = [g["blinds"] for g in x["rows"]]
    key = AG if x["arm"] == "A" else AG + "+shopC"
    exp = [rec[key][OFF + i] for i in range(N)]
    ok[x["arm"]] = got == exp
    print(f"arm {x['arm']} vs {key}: {'IDENTICAL' if got == exp else 'DIFFERS'} got {got} exp {exp}")
print(f"scripted_shop ({time.time() - t:.0f} s)")
print("VERDICT", "PASS: cap rows identical" if ok_plain and all(ok.values()) and len(ok) == 2 else "FAIL")
