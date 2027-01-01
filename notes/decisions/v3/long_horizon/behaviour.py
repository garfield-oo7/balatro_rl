"""Old against new copies, per game: is it real play? Usage: python3 behaviour.py HOME. Looked at after the verdict (prereg.md, "Also reported")."""
import collections, importlib.util, pathlib, statistics as st, sys
from concurrent.futures import ProcessPoolExecutor
here = pathlib.Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("tail_readout", here.parents[1] / "low_rate_tail/readout.py")
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
A = pathlib.Path(sys.argv[1]) / "archive"
SRC = {"old": [A / "v3_synergy_compact/eval/v3_synergy_compact_200m_dev", A / "v3_anneal_200m/eval/eval_v3_dev_200m"],
       "new": [A / "v3_long_horizon/eval/v3_gamma995_s19-21_dev", A / "v3_long_horizon/eval/v3_gamma995_s22-24_dev"]}
WANT = {"v3_synergy_compact": "v3_synergy_compact_s", "v3_anneal_200m": "v3_anneal_200m_s", "v3_long_horizon": "v3_gamma995_s"}


def one(a):
    side, folder = a
    c, skips, ante = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for name, g in t.games(folder):
        if not name.startswith(WANT[folder.parents[1].name]): continue      # the s7-s9 panel also holds s1-s3
        r, m, k = g["row"], g["mech"][0], c[name]
        k["games"] += 1; k["won"] += bool(r["won"])
        for key in ("steps", "dead_end", "masked_taken"): k[key] += int(r[key])        # a missing field must fail, not read as zero
        for key in ("truncated", "forced_exits", "move_cap_hits", "hand_move_moves"): k[key] += int(m[key])
        for act, n in m["actions"].items(): k["act " + act] += n
        for b in g["blinds"]:
            z = ante[b["ante"]]; z["met"] += 1; z["lost"] += b["outcome"] != "beaten"
    return side, dict(c), dict(ante), sorted(g["row"])[:60]


if __name__ == "__main__":
    tot = {s: (collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)) for s in SRC}
    with ProcessPoolExecutor(4) as e:
        for side, c, ante, keys in e.map(one, [(s, f) for s, fs in SRC.items() for f in fs]):
            for n, x in c.items(): tot[side][0][n].update(x)
            for n, x in ante.items(): tot[side][1][n].update(x)
    assert all(x["games"] == 1000 for s in tot.values() for x in s[0].values()) and all(len(s[0]) == 6 for s in tot.values())
    acts = sorted({k for s in tot.values() for x in s[0].values() for k in x if k != "games"})
    print(f"{'per game':32}{'old':>10}{'new':>10}   range of new copies")
    for k in acts:
        v = {s: [x[k] / x["games"] for x in tot[s][0].values()] for s in tot}
        if max(map(max, v.values())) >= .005: print(f"{k:32}{st.mean(v['old']):10.3f}{st.mean(v['new']):10.3f}   {min(v['new']):.3f} to {max(v['new']):.3f}")
        else: print(f"{k:32} under 0.005 on both sides")
    for a in range(1, 9): print(f"ante {a}: fights per game old {tot['old'][1][a]['met'] / 6000:.2f} new {tot['new'][1][a]['met'] / 6000:.2f}; lost old {tot['old'][1][a]['lost']} new {tot['new'][1][a]['lost']}")
