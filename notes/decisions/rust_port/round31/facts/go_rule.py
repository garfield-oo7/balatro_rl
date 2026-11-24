"""Round 31 go rule (round31_plan.md v3 section 5) from the pilot check's readouts.

Usage: python notes/decisions/rust_port/round31/facts/go_rule.py [pilot_check.json]
"""
import json
import math
import sys
from pathlib import Path

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("pilot_check.json")
d = json.loads(path.read_text())["readouts"]
g = d["by_group"]
D, s = d["deal_blinds"]["mean"], d["deal_blinds"]["sd"]
scr_a = g["hidden_only"]["active_seconds"] + g["none"]["active_seconds"]
scr_r = g["hidden_only"]["archived_seconds"] + g["none"]["archived_seconds"]
r_c = scr_a / scr_r
c = 103.01 * r_c
tot = sum(g[k]["active_seconds"] for k in ("copy1", "copy2", "copy3"))
ntrig = sum(g[k]["games"] for k in g if k.startswith("a"))
t = (tot - scr_a) / ntrig
f, n = 1.42, 1245


def H(D, s, t):
    N = math.ceil((2.8 * s / D) ** 2)
    return N, 1.10 * (N / 1000) * (3000 * c + n * t) * f / 43200


print(f"Delta={D:.6f} s={s:.6f} r_c={r_c:.4f} c={c:.2f} trigger games={ntrig} t={t:.2f}")
for name, (a, b, cc) in {"base": (D, s, t), "Delta x0.75": (D * 0.75, s, t), "s x1.25": (D, s * 1.25, t),
                         "t x1.25": (D, s, t * 1.25)}.items():
    N, h = H(a, b, cc)
    print(f"{name}: N={N} H={h:.2f} h  pass={h <= 16 and N <= 3000}")
wins = {k: g[k]["wins_gained"] for k in ("copy1", "copy2", "copy3")}
print("wins gained by copy", wins, "net wins", sum(wins.values()), "(b) needs >= 9")
