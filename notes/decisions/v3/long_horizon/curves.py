"""Training win rate at equal steps, and when each copy learned to sell. Usage: python3 curves.py HOME"""
import re, statistics as st, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
A = Path(sys.argv[1]) / "archive"
ROW = re.compile(r"\|\s+(sells_per_game|win_rate|total_timesteps)\s+\|\s+(\S+)")
LOGS = [(f"old s{k}", A / f"v3_synergy_compact/logs/v3_synergy_compact_s{k}.log") for k in (1, 2, 3)] + [(f"old s{k}", A / f"v3_anneal_200m/logs/v3_anneal_200m_s{k}.log") for k in (7, 8, 9)] \
    + [(f"new s{k}", A / f"v3_long_horizon/logs/v3_gamma995_s{k}.log") for k in range(19, 25)]
MARKS = (25, 50, 75, 100, 125, 150, 175, 200)


def read(a):
    name, path = a
    cur, rows = {}, []
    with open(path) as f:
        for line in f:
            if not (m := ROW.match(line)): continue
            cur[m[1]] = float(m[2])
            if m[1] == "total_timesteps": rows.append((cur[m[1]] / 1e6, cur.get("win_rate"), cur.get("sells_per_game"))); cur = {}
    win = [100 * st.mean(w for t, w, _ in rows if w is not None and m - 5 < t <= m + .1) for m in MARKS]
    block = {m: [s for t, _, s in rows if s is not None and m - 1 < t <= m] for m in range(3, 201)}
    return name, win, next((m for m, v in block.items() if v and st.mean(v) > 1), None)


if __name__ == "__main__":
    print("training win rate, mean of the 5M steps before each mark\ncopy    " + "".join(f"{m:>7}M" for m in MARKS) + "   learned to sell at")
    with ProcessPoolExecutor(6) as e: out = list(e.map(read, LOGS))
    for n, w, s in out: print(f"{n:8}" + "".join(f"{x:8.1f}" for x in w) + f"   {s}M")
    for side in ("old", "new"): print(f"{side} mean" + "".join(f"{st.mean(w[i] for n, w, _ in out if n.startswith(side)):8.1f}" for i in range(len(MARKS))))
