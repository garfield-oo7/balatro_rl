"""Frozen readout of the half-rate run (prereg.md): python3 readout.py JOB_DIR. Reads only."""
import csv, json, pathlib, statistics as st, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "low_rate_tail"))
from readout import HOME, profile  # noqa: E402  (the tail's per-game profile, unchanged)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from watch import curve  # noqa: E402

T8 = 2.3060   # t, 97.5%, 8 degrees of freedom: 12 copies less 4 cells (old or new, two recipes)
DEV_BAR, TRAIN_BAR = 4.0, 3.0
OLD = {"compact": ("v3_synergy_compact", (1, 2, 3)), "anneal": ("v3_anneal_200m", (7, 8, 9))}
NEW = {"compact": ("v3_halflr_compact", (13, 14, 15)), "anneal": ("v3_halflr_anneal", (16, 17, 18))}


def verdict(dev, train):
    hit = (dev >= DEV_BAR) + (train >= TRAIN_BAR)
    return ("FAILED at this size: neither bar met", "UNCLEAR: one of two bars met", "WORKS: both bars met")[hit]


def train_win(log):
    rows, _ = curve(log)
    end = rows[-1][0]                                # a stopped copy is read over its own last 10M steps
    return 100 * st.mean(x for s, x in rows if s > (190e6 if end > 199e6 else end - 10e6))


def compare(old, new):
    """old, new: {recipe: [three values]}. (difference of six-copy means, half width of the 95% t interval)"""
    cells = [*old.values(), *new.values()]
    sd = (sum(st.variance(c) for c in cells) / 4) ** .5
    flat = lambda d: [x for v in d.values() for x in v]
    return st.mean(flat(new)) - st.mean(flat(old)), T8 * sd * (1 / 6 + 1 / 6) ** .5


def main(job):
    wins = {r["copy"]: int(r["wins"]) for r in csv.DictReader(open(HOME / "data/jackdaw_1.3.0/v3_dev_eval.csv"))
            if r["train_steps"] == "200000000" and r["block"] == "V3_DEV" and r["copy"] != "pooled"}
    dev, tr = {"old": {}, "new": {}}, {"old": {}, "new": {}}
    for r in OLD:
        run, seeds = OLD[r]
        dev["old"][r] = [wins[f"{run}_s{k}"] / 10 for k in seeds]
        tr["old"][r] = [train_win(HOME / "archive" / run / "logs" / f"{run}_s{k}.log") for k in seeds]
        run, seeds = NEW[r]
        copies = {}                                  # <run>_dev, plus <run>_dev_stopped if a copy was stopped
        for p in sorted(pathlib.Path(job, "eval").glob(f"{run}_dev*/summary.json")): copies |= json.loads(p.read_text())["copies"]
        assert sorted(copies) == [f"{run}_s{k}" for k in seeds] and all(c["games"] == 1000 for c in copies.values())
        dev["new"][r] = [copies[f"{run}_s{k}"]["wins"] / 10 for k in seeds]
        tr["new"][r] = [train_win(pathlib.Path(job, "logs", f"{run}_s{k}.log")) for k in seeds]
    for side, runs in (("old", OLD), ("new", NEW)):
        for r, (run, seeds) in runs.items():
            for k, a, b in zip(seeds, dev[side][r], tr[side][r]): print(f"{side} {run}_s{k:<3} V3_DEV {a:5.1f}%   training, last 10M {b:5.2f}%")
    d, dh = compare(dev["old"], dev["new"]); t, th = compare(tr["old"], tr["new"])
    print(f"V3_DEV          new minus old {d:+.2f} points, 95% t interval {d - dh:+.2f} to {d + dh:+.2f} (bar +{DEV_BAR:.0f})")
    print(f"training, 190M+ new minus old {t:+.2f} points, 95% t interval {t - th:+.2f} to {t + th:+.2f} (bar +{TRAIN_BAR:.0f})")
    print("VERDICT", verdict(round(d, 6), round(t, 6)))
    for r in OLD: print(f"{r}: V3_DEV {st.mean(dev['new'][r]) - st.mean(dev['old'][r]):+.2f}, training {st.mean(tr['new'][r]) - st.mean(tr['old'][r]):+.2f}")
    a = HOME / "archive"
    profile(a / "v3_synergy_compact/eval/v3_synergy_compact_200m_dev", [f"v3_synergy_compact_s{k}" for k in (1, 2, 3)])
    profile(a / "v3_anneal_200m/eval/eval_v3_dev_200m", [f"v3_anneal_200m_s{k}" for k in (7, 8, 9)])
    for run, seeds in NEW.values(): profile(pathlib.Path(job, "eval", f"{run}_dev"), [f"{run}_s{k}" for k in seeds])


if __name__ == "__main__": main(sys.argv[1])
