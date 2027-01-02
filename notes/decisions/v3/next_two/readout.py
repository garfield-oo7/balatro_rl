"""Frozen readout of the two runs (prereg.md): python3 readout.py JOB_DIR v3_gamma997|v3_gamma995_cf. Reads only.

Six new copies against v3_gamma995 s19 to s24: the same recipe but for one change, the same 1,000 deals. Copies are not paired."""
import collections
import importlib.util
import json
import pathlib
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).resolve().parents[1] / path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


cf, half = load("cf_readout", "copier_facts/readout.py"), load("half_lr_readout", "half_lr/readout.py")
OLD_JOB = cf.A / "v3_long_horizon"
OLD, SEEDS = ("v3_gamma995", range(19, 25)), {"v3_gamma997": range(25, 31), "v3_gamma995_cf": range(31, 37)}
T10 = 2.2281                     # t, 97.5%, 10 degrees of freedom: twelve copies less two means
DEV_BAR, TRAIN_BAR = 3.0, 2.0
HAND = ("hand_move_moves", "hand_move_play_order_changed", "hand_move_held_order_changed", "hand_move_score_improved_plays")


def one(a):
    """One copy's 1,000 games: wins, copiers, hand moves and the habits the last run changed."""
    job, run, k = a
    name = f"{run}_s{k}"
    at = [d for d in sorted((job / "eval").iterdir()) if any((d / "ckpt").glob(f"{name}_V3*")) and "conf1" not in d.name]
    assert len(at) == 1, f"{name} is scored in {len(at)} panels"
    c = collections.Counter(cf.measure(at[0], name))
    for n, g in cf.games(at[0]):
        if n != name: continue
        m = g["mech"][0]
        for h in HAND: c[h] += m[h]
        for act, key in (("NextRound", "shops"), ("OpenBooster", "packs"), ("SellJoker", "joker sales")): c[key] += m["actions"].get(act, 0)
        beaten = collections.Counter(b["ante"] for b in g["blinds"] if b["boss"] and b["outcome"] == "beaten")
        c["past 6"] += beaten[6] > 0
        for b in g["blinds"]:
            if b["blind_key"] == "bl_final_vessel": c["vessel"] += 1; c["vessel lost"] += b["outcome"] != "beaten"
    summary = json.loads((at[0] / "summary.json").read_text())["copies"][name]
    assert c["games"] == summary["games"] == 1000 and c["won"] == summary["wins"], f"{name}: the games and the summary disagree"
    c["train"] = half.train_win(job / "logs" / f"{name}.log")
    return name, dict(c), at[0].name.endswith("_stopped")


def compare(new, old):
    sd = ((st.variance(new) + st.variance(old)) / 2) ** .5
    d, h = st.mean(new) - st.mean(old), T10 * sd * (1 / 6 + 1 / 6) ** .5
    return tuple(round(x, 9) for x in (d, d - h, d + h))


def verdict(dev, train):
    if dev >= DEV_BAR and train >= TRAIN_BAR: return "BETTER: both bars met"
    if dev <= -DEV_BAR and train <= -TRAIN_BAR: return "WORSE: both bars met the other way"
    if dev >= DEV_BAR or train >= TRAIN_BAR: return "UNCLEAR: one of two bars met"
    return "NO GAIN this test can see"


def main(job, run):
    jobs = [(OLD_JOB, OLD[0], k) for k in OLD[1]] + [(pathlib.Path(job), run, k) for k in SEEDS[run]]
    with ProcessPoolExecutor(6) as e: rows = list(e.map(one, jobs))
    pct = {"dev": lambda c: c["won"] / 10, "train": lambda c: c["train"],
           "copiers taken": lambda c: 100 * c["taken"] / c["seen"] if c["seen"] else None, "held copiers copying nothing": lambda c: 100 * c["idle"] / c["held"] if c["held"] else None,
           "won Ante 8 of those past Ante 6": lambda c: 100 * c["won"] / c["past 6"] if c["past 6"] else None}
    print("copy | V3_DEV | training, last 10M | won of those past Ante 6 | copiers taken | held copiers copying nothing | Vessel lost | hand moves: made, "
          "changed the play, changed the held cards, raised the score")
    for n, c, stopped in rows:
        print(f"{n}{' STOPPED BY RULE' if stopped else ''} | {pct['dev'](c):.1f}% | {c['train']:.2f}% | {c['won']}/{c['past 6']} | {c['taken']}/{c['seen']} |"
              f" {c['idle']}/{c['held']} | {c['vessel lost']}/{c['vessel']} | " + ", ".join(str(c[h]) for h in HAND))
    old, new = [c for _, c, _ in rows[:6]], [c for _, c, _ in rows[6:]]
    res = {}
    for m, f in pct.items():
        a, b = [f(c) for c in new], [f(c) for c in old]
        if None in a + b: print(f"{m}: a copy has none to count, no comparison"); continue
        res[m] = compare(a, b)
        print(f"{m}: old {st.mean(b):.2f}%, new {st.mean(a):.2f}%, change {res[m][0]:+.2f} points, 95% t interval {res[m][1]:+.2f} to {res[m][2]:+.2f}")
    print("VERDICT", run, verdict(res["dev"][0], res["train"][0]), f"(bars {DEV_BAR:+.0f} on V3_DEV, {TRAIN_BAR:+.0f} on training)")
    if run == "v3_gamma995_cf":
        print("takes more copiers:", "copiers taken" in res and res["copiers taken"][1] > 0, "| fewer held copiers idle:",
              "held copiers copying nothing" in res and res["held copiers copying nothing"][2] < 0)
    print("53% gate on V3_DEV:", "REACHED, tell the owner, start nothing" if st.mean(c["won"] for c in new) >= 530 else "not reached")
    for k in ("skips", "shops", "packs", "joker sales", "moves"): print(f"{k} per game: old {st.mean(c[k] for c in old) / 1000:.2f}, new {st.mean(c[k] for c in new) / 1000:.2f}; "
                                                         f"new copies {' '.join(format(c[k] / 1000, '.2f') for c in new)}")


if __name__ == "__main__": main(*sys.argv[1:])
