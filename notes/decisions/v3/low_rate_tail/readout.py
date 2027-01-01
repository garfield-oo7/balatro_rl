"""Readouts of the low-rate tail (prereg.md): `python3 readout.py offers EVAL_DIR` or `python3 readout.py tail JOB_DIR`."""
import collections, csv, gzip, json, pathlib, statistics as st, sys

HOME = pathlib.Path("/Users/garfield007/personal_projects/balatro_rl")
# The audit's list: every joker in the 1.3.0 table whose effect multiplies, plus the two that copy a neighbour.
XMULT = {"j_" + k for k in """stencil loyalty_card steel_joker blackboard constellation cavendish card_sharp madness vampire
hologram baron obelisk photograph ramen acrobat campfire throwback bloodstone glass flower_pot seeing_double duo trio family
order tribe ancient lucky_cat baseball hit_the_road drivers_license idol triboulet caino yorick blueprint brainstorm""".split()}
T5 = 2.5706  # t, 97.5%, 5 degrees of freedom


def multiplies(key, edition): return key in XMULT or (key.startswith("j_") and edition == "polychrome")


def games(folder):
    """(copy, game) for every game of an evaluation folder, running or finalized."""
    for p in sorted(pathlib.Path(folder, "ckpt").glob("*.jsonl*")):
        with (gzip.open if p.suffix == ".gz" else open)(p, "rt") as f:
            for line in f: yield p.name.split("_V3")[0], json.loads(line)


def share(c): return f"{c['taken']:>6}/{c['afford']:<6} {c['taken'] / max(c['afford'], 1):6.1%}   seen {c['seen']}"


def offers(folder):
    tab, n = collections.defaultdict(collections.Counter), collections.Counter()
    early = collections.Counter()  # per game: what Antes 1-5 offered
    for copy, g in games(folder):
        n[copy] += 1
        won, got = g["row"]["won"], collections.Counter()
        for o in g["offers"]:
            for c in o["cards"]:
                if c["set"] != "Joker": continue
                m = multiplies(c["key"], c["edition"])
                slot = "free slot" if o["jokers"] < o["joker_slots"] else "slots full"
                keys = [f"ante {o['ante']} {'multiplying' if m else 'other'}"]
                if o["ante"] <= 5:
                    w = "multiplying" if m else "other"
                    keys += [f"A1-5 {w}", f"A1-5 {w}, {slot}", f"A1-5 {w}, {o['phase']}", f"A1-5 {w}, {copy}"]
                    if m:
                        keys.append(f"A1-5 joker {c['key'] if c['key'] in XMULT else 'polychrome, other joker'}")
                        got["seen"] += 1; got["afford"] += c["affordable"]; got["taken"] += c["taken"]
                for k in keys:
                    tab[k]["seen"] += 1; tab[k]["afford"] += c["affordable"]; tab[k]["taken"] += c["taken"]
                    tab[k]["odd"] += c["taken"] and not c["affordable"]
        for k in ("seen", "afford", "taken"):
            early[k, min(got[k], 4), "n"] += 1; early[k, min(got[k], 4), "won"] += won
    print("games", dict(n), "| taken but not affordable:", sum(t["odd"] for t in tab.values()))
    for k in sorted(tab): print(f"{k:55}", share(tab[k]))
    for k in ("seen", "afford", "taken"):
        print(f"multiplying jokers {k} in A1-5, per game:", *(f"{i}{'+' if i == 4 else ''}: {early[k, i, 'n']} games, "
              f"{early[k, i, 'won'] / max(early[k, i, 'n'], 1):.0%} won;" for i in range(5)))


def profile(folder, want):
    c = {k: collections.Counter() for k in want}
    for copy, g in games(folder):
        if copy not in c: continue
        t = c[copy]; t["n"] += 1; t["won"] += g["row"]["won"]
        a = g["mech"][0]["actions"]
        t["skips"] += a.get("SkipBlind", 0); t["sales"] += a.get("SellJoker", 0); t["moves"] += g["mech"][0]["move_moves"]
        for b in g["blinds"]:
            if b["blind_key"] == "bl_final_vessel": t["vessel"] += 1; t["vessel_lost"] += b["outcome"] != "beaten"
            if b["ante"] == 5 and b["boss"]:
                t["a5"] += 1; t["a5_x"] += sum(multiplies(j["key"], j["edition"]) for j in json.loads(b["entry_board"]))
    for k, t in c.items():
        print(f"{k:26} games {t['n']} won {t['won']} | Vessel lost {t['vessel_lost']}/{t['vessel']} = "
              f"{t['vessel_lost'] / max(t['vessel'], 1):.1%} | multiplying at A5 boss {t['a5_x'] / max(t['a5'], 1):.2f} | "
              f"skips {t['skips'] / t['n']:.2f} sales {t['sales'] / t['n']:.2f} moves {t['moves'] / t['n']:.2f}")


def tail(job):
    old = {r["copy"]: int(r["wins"]) for r in csv.DictReader(open(HOME / "data/jackdaw_1.3.0/v3_dev_eval.csv"))
           if r["recipe"] in ("v3-synergy-compact-200m", "v3-anneal-200m") and r["train_steps"] == "200000000" and r["block"] == "V3_DEV"}
    gains = {}
    for group, parent, seeds in (("s1-3", "v3_synergy_compact", (1, 2, 3)), ("s7-9", "v3_anneal_200m", (7, 8, 9))):
        d = pathlib.Path(job, "eval", f"v3_tail250_{group}_dev")
        copies = json.loads((d / "summary.json").read_text())["copies"]
        for k in seeds:
            new = copies[f"v3_tail250_s{k}"]
            assert new["games"] == 1000
            gains[k] = (new["wins"] - old[f"{parent}_s{k}"]) / 10
            print(f"s{k}: {old[f'{parent}_s{k}'] / 10:.1f}% -> {new['wins'] / 10:.1f}%  gain {gains[k]:+.1f}")
    v = list(gains.values()); m = st.mean(v); half = T5 * st.stdev(v) / 6 ** .5
    verdict = "under 2: plateau" if m < 2 else "helps" if m - half > 0 else "unclear"
    print(f"mean gain {m:+.2f} points, 95% t interval {m - half:+.2f} to {m + half:+.2f} -> {verdict}")
    print(f"s1-3 {st.mean(v[:3]):+.2f}, s7-9 {st.mean(v[3:]):+.2f}")
    a = HOME / "archive"
    profile(a / "v3_synergy_compact/eval/v3_synergy_compact_200m_dev", [f"v3_synergy_compact_s{k}" for k in (1, 2, 3)])
    profile(pathlib.Path(job, "eval/v3_tail250_s1-3_dev"), [f"v3_tail250_s{k}" for k in (1, 2, 3)])
    profile(a / "v3_anneal_200m/eval/eval_v3_dev_200m", [f"v3_anneal_200m_s{k}" for k in (7, 8, 9)])
    profile(pathlib.Path(job, "eval/v3_tail250_s7-9_dev"), [f"v3_tail250_s{k}" for k in (7, 8, 9)])


if __name__ == "__main__":
    {"offers": offers, "tail": tail}[sys.argv[1]](sys.argv[2])
