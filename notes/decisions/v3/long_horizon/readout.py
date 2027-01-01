"""Frozen readout of the longer-horizon run (prereg.md): python3 readout.py JOB_DIR. Reads only."""
import csv
import importlib.util
import json
import pathlib
import statistics as st
import sys

spec = importlib.util.spec_from_file_location("half_lr_readout", pathlib.Path(__file__).resolve().parents[1] / "half_lr/readout.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
HOME, A = h.HOME, h.HOME / "archive"
OLD = {"v3_synergy_compact": (1, 2, 3), "v3_anneal_200m": (7, 8, 9)}
RUN, SEEDS = "v3_gamma995", (19, 20, 21, 22, 23, 24)
T = {7: 2.3646, 9: 2.2622}      # t, 97.5%


def compare(new, *old):
    """(mean of the new copies minus mean of all old ones, half width of the 95% t interval); spread taken within each recipe"""
    cells, flat = [*old, new], [x for o in old for x in o]
    df = sum(len(c) - 1 for c in cells)
    sd = (sum(st.variance(c) * (len(c) - 1) for c in cells) / df) ** .5
    return st.mean(new) - st.mean(flat), T[df] * sd * (1 / len(new) + 1 / len(flat)) ** .5


def main(job):
    job = pathlib.Path(job)
    rows = {r["copy"]: r for r in csv.DictReader(open(HOME / "data/jackdaw_1.3.0/v3_dev_eval.csv"))
            if r["train_steps"] == "200000000" and r["block"] == "V3_DEV" and r["copy"] != "pooled"}
    dev = {run: [int(rows[f"{run}_s{k}"]["wins"]) / 10 for k in ks] for run, ks in OLD.items()}
    tr = {run: [h.train_win(A / run / "logs" / f"{run}_s{k}.log") for k in ks] for run, ks in OLD.items()}
    late = {f"{run}_s{k}": (float(rows[f"{run}_s{k}"]["boss_beaten_a8"]) / float(rows[f"{run}_s{k}"]["boss_beaten_a6"]),
                            float(rows[f"{run}_s{k}"]["mean_blinds"])) for run, ks in OLD.items() for k in ks}
    copies = {}
    for p in sorted((job / "eval").glob(f"{RUN}_s*/summary.json")):
        part = json.loads(p.read_text())["copies"]
        assert not copies.keys() & part.keys(), f"a copy is scored twice: {p}"
        copies |= part
    assert sorted(copies) == [f"{RUN}_s{k}" for k in SEEDS] and all(c["games"] == 1000 for c in copies.values()), sorted(copies)
    new = [copies[f"{RUN}_s{k}"]["wins"] / 10 for k in SEEDS]
    new_tr = [h.train_win(job / "logs" / f"{RUN}_s{k}.log") for k in SEEDS]
    for n, c in copies.items():
        b = {str(k): v for k, v in c["ante_boss_beaten"].items()}
        late[n] = (b["8"] / b["6"], c["mean_blinds"])
    names = [f"{run}_s{k}" for run, ks in OLD.items() for k in ks] + [f"{RUN}_s{k}" for k in SEEDS]
    print("copy                      V3_DEV  training, last 10M   won Ante 8 of those past Ante 6   blinds played and beaten per game")
    for n, a, b in zip(names, [x for v in dev.values() for x in v] + new, [x for v in tr.values() for x in v] + new_tr):
        print(f"{n:24} {a:6.1f}% {b:10.2f}% {late[n][0]:20.1%} {late[n][1]:28.2f}")
    d, dh = compare(new, *dev.values())
    t, th = compare(new_tr, *tr.values())
    print(f"V3_DEV          new minus old {d:+.2f} points, 95% t interval {d - dh:+.2f} to {d + dh:+.2f} (bar +{h.DEV_BAR:.0f})")
    print(f"training, 190M+ new minus old {t:+.2f} points, 95% t interval {t - th:+.2f} to {t + th:+.2f} (bar +{h.TRAIN_BAR:.0f})")
    print("VERDICT", h.verdict(round(d, 6), round(t, 6)))
    for what, n, o in (("V3_DEV", new, dev), ("training", new_tr, tr)):
        x, xh = compare(n, o["v3_anneal_200m"])
        print(f"same recipe only (s7-s9), {what}: {x:+.2f} points, {x - xh:+.2f} to {x + xh:+.2f}")
    old_late = [late[n][0] for n in names[:6]]; new_late = [late[n][0] for n in names[6:]]
    print(f"won Ante 8 of those past Ante 6: old {st.mean(old_late):.1%}, new {st.mean(new_late):.1%}")
    h.profile(A / "v3_synergy_compact/eval/v3_synergy_compact_200m_dev", [f"v3_synergy_compact_s{k}" for k in (1, 2, 3)])
    h.profile(A / "v3_anneal_200m/eval/eval_v3_dev_200m", [f"v3_anneal_200m_s{k}" for k in (7, 8, 9)])
    for p in sorted((job / "eval").glob(f"{RUN}_s*/summary.json")):
        h.profile(p.parent, sorted(json.loads(p.read_text())["copies"]))


if __name__ == "__main__": main(sys.argv[1])
