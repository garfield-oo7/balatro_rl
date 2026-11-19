"""Summarise spread.jsonl: per reader, over its lineage's Blueprint / Brainstorm exits, the median log10 of
P(buy | slot freed by that reader's own top sale) and of P(acquire); then the shift from the parent and the spread."""
import json, math, statistics as st, collections
rows = [json.loads(l) for l in open("spread.jsonl")]
def vals(m, k):
    acq = m["p_buy_direct"].get(k, 0.0) + sum(a["p_sell_j"] * a["p_buy"].get(k, 0.0) for a in m["after"].values())
    cond = max(m["after"].values(), key=lambda a: a["p_sell_j"])["p_buy"].get(k, 0.0) if m["after"] else m["p_buy_direct"].get(k, 0.0)
    return acq, cond
lg = lambda p: math.log10(max(p, 1e-12))
out = collections.defaultdict(lambda: collections.defaultdict(list))
for d in rows:
    for o in d["offers"]:
        if o["key"] in ("j_blueprint", "j_brainstorm") and o["aff"]:
            for name, m in d["m"].items():
                a, c = vals(m, str(o["k"]))
                out[(o["key"], d["copy"])][name].append((lg(a), lg(c)))
for key in ("j_blueprint", "j_brainstorm"):
    print(key, "| reader: n, median log10 P(buy|slot free), median log10 P(acquire), shift of the first from the parent")
    shifts = {"f": [], "r": []}
    for c in (1, 2, 3):
        g = out[(key, c)]
        par = st.median(x[1] for x in g[f"shop13c_s{c}"])
        for name in sorted(g):
            mc = st.median(x[1] for x in g[name]); ma = st.median(x[0] for x in g[name])
            print(f"  {name:13s} n {len(g[name]):2d}  {mc:6.2f}  {ma:6.2f}  {mc - par:+.2f}")
            if name.startswith("shop19"):
                shifts[name[6]].append((c, mc - par, mc))
    for grp in ("f", "r"):
        s = [x[1] for x in shifts[grp]]
        cells = {c: [x[2] for x in shifts[grp] if x[0] == c] for c in (1, 2, 3)}
        ss = sum(sum((v - st.mean(vs)) ** 2 for v in vs) for vs in cells.values())
        print(f"  {grp.upper()} copies: shift from parent mean {st.mean(s):+.2f} sd {st.stdev(s):.2f} (min {min(s):+.2f}, max {max(s):+.2f}); "
              f"pooled within-lineage sd of the level {math.sqrt(ss / 6):.2f} log10 units")
