"""Summarise count_py.py output: per shop visit and per hand decision. Usage: summarize.py FILE.json"""
import json, sys, statistics as st
from collections import defaultdict
d = json.load(open(sys.argv[1]))
print(sys.argv[1], d["player"], d["arm"], "seeds", d["seeds"], "games", len(d["rows"]), "wall", round(d["wall_s"], 1), "s")
print("  rows", [(r["seed"], r["blinds"], r["visits"]) for r in d["rows"]])
print("  counts", d["counts"])
shop = [x for x in d["decisions"] if x["kind"] == "shop"]
hand = [x for x in d["decisions"] if x["kind"] == "hand"]
nv = sum(r["visits"] for r in d["rows"])
if shop:
    tot = defaultdict(float)
    for x in shop:
        for k in ("scorer_builds", "totals", "seq_plays", "seq_previews", "s"): tot[k] += x[k]
    print(f"  shop: {len(shop)} decisions, {nv} visits; per visit: " + ", ".join(f"{k} {tot[k]/max(nv,1):.1f}" for k in tot))
    per = sorted(x["scorer_builds"] for x in shop)
    print(f"  shop decision builds: median {st.median(per)}, max {per[-1]}; seconds max {max(x['s'] for x in shop):.2f}")
if hand:
    srch = [x for x in hand if x["searched"]] or hand
    for name, xs in (("all hand decisions", hand), ("searched", [x for x in hand if x["searched"]])):
        if not xs: continue
        b = sorted(x["builds"] for x in xs); t = sorted(x["totals"] for x in xs); s = sorted(x["s"] for x in xs)
        print(f"  {name}: n {len(xs)}; builds mean {st.mean(b):.0f} median {st.median(b)} max {b[-1]}; totals mean {st.mean(t):.0f} max {t[-1]}; py s mean {st.mean(s):.3f} max {s[-1]:.2f}")
