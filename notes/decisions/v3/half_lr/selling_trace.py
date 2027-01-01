"""When did each 200M copy learn to sell jokers? Reads sells_per_game from the training logs.

Usage: python3 notes/decisions/v3/half_lr/selling_trace.py HOME   (HOME holds archive/)
"""
import re
import sys
from pathlib import Path

A = Path(sys.argv[1]) / "archive"
ROW = re.compile(r"\|\s+(sells_per_game|total_timesteps)\s+\|\s+(\S+)")
MARKS = (2, 5, 10, 20, 30, 50, 100, 200)
LOGS = ([(f"old s{k}", A / f"v3_synergy_compact/logs/v3_synergy_compact_s{k}.log") for k in (1, 2, 3)]
        + [(f"old s{k}", A / f"v3_anneal_200m/logs/v3_anneal_200m_s{k}.log") for k in (7, 8, 9)]
        + [(f"new s{k}", A / f"v3_half_lr/logs/v3_halflr_compact_s{k}.log") for k in (13, 14, 15)]
        + [(f"new s{k}", A / f"v3_half_lr/logs/v3_halflr_anneal_s{k}.log") for k in (16, 17, 18)])


def rows(path: Path) -> list[tuple[float, float]]:
    out, sells = [], None
    for key, value in ROW.findall(path.read_text()):
        if key == "sells_per_game":
            sells = float(value)
        elif sells is not None:
            out.append((float(value) / 1e6, sells))
            sells = None
    return out


print("sales per training game, mean of the 1M steps before each mark; last column: first 1M block after 2M steps above 1 sale")
print("copy    " + "".join(f"{m:>7}M" for m in MARKS) + "   learned at")
for name, path in LOGS:
    r = rows(path)
    block = {m: [s for t, s in r if m - 1 < t <= m + 0.1] for m in range(1, 201)}
    mean = {m: sum(v) / len(v) for m, v in block.items() if v}
    first = next((m for m in sorted(mean) if m > 2 and mean[m] > 1), None)
    print(f"{name:8}" + "".join(f"{mean[m]:8.2f}" for m in MARKS) + f"   {f'{first}M' if first else 'never'}")
