"""Draw the README's learning-curve chart from the committed result rows.

Usage: .venv/bin/python scripts/plot_readme_charts.py   (needs matplotlib; writes docs/img/learning_curves.png)
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "jackdaw_1.3.0"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
STEPS = (100, 150, 200)

# label, colour, summary file stem, horizontal offset of the copy dots (million steps)
CURVES = [
    ("SiLU + learned joker order,\nfaster entropy decay", "#257de0", "v3_ent100_jm200_s1-3", 1.2),
    ("SiLU + learned joker order", "#f47230", "v3_jmsilu200_jm_silu_s1-3", 0.0),
    ("tanh, no joker reordering", "#00b894", "v3_noao200m", -1.2),
]


def win_rates(stem, step):
    """(pooled win rate, [win rate of each trained copy]) in percent."""
    copies = json.loads((DATA / f"{stem}_{step}M_V3_DEV_summary.json").read_text())["copies"]
    copies = [c for name, c in copies.items() if name != "pooled"]
    pooled = 100 * sum(c["wins"] for c in copies) / sum(c["games"] for c in copies)
    return pooled, [100 * c["win_rate"] for c in copies]


def main():
    fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=200)
    fig.patch.set_facecolor("white")
    for label, colour, stem, dx in CURVES:
        points = [win_rates(stem, s) for s in STEPS]
        pooled = [p for p, _ in points]
        ax.plot(STEPS, pooled, color=colour, lw=2, zorder=3)
        ax.scatter(STEPS, pooled, s=46, color=colour, edgecolor="white", linewidth=1.5, zorder=4)
        for step, (_, copies) in zip(STEPS, points):
            ax.scatter([step + dx] * len(copies), copies, s=16, facecolor="none", edgecolor=colour, linewidth=1, zorder=2)
        ax.annotate(f"{pooled[-1]:.1f}%  {label}", (STEPS[-1], pooled[-1]), xytext=(14, 0), textcoords="offset points",
                    va="center", fontsize=9.5, color=INK)
    ax.set(xlim=(91, 204), ylim=(0, 50), xticks=STEPS, yticks=range(0, 51, 10))
    ax.set_xticklabels([f"{s}M steps" for s in STEPS])
    ax.set_yticklabels([f"{t}%" for t in range(0, 51, 10)])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, length=0, labelsize=9.5)
    fig.text(0.03, 0.95, "Win rate during training, three 200M-step recipes", fontsize=12.5, color=INK, weight="bold")
    fig.text(0.03, 0.90, "Filled: three trained copies pooled, 3,000 games. Open: each copy, 1,000 games. Same development "
             "deals throughout.", fontsize=9, color=MUTED)
    fig.subplots_adjust(left=0.07, right=0.68, top=0.85, bottom=0.09)
    out = ROOT / "docs" / "img" / "learning_curves.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor="white")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
