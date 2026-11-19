"""Summary of probes.jsonl (and probes_norecord.jsonl for the sensitivity line).
Usage: python3 -I summarize.py > summary.out"""
import json, math, statistics as stt
from collections import defaultdict

COPY = {"j_blueprint": "BP", "j_brainstorm": "BS"}


def acq(m, k):
    d = m["p_buy_direct"].get(str(k), 0.0)
    return d + sum(a["p_sell_j"] * a["p_buy"].get(str(k), 0.0) for a in m["after"].values())


def rows(path):
    out = []
    for line in open(path):
        r = json.loads(line)
        if r["kind"] != "target":
            continue
        full = len(r["held"]) >= r["slots"]
        for o in r["offers"]:
            if not (o["aff"] and o["key"].startswith("j_")):
                continue
            for name, m in r["m"].items():
                af = m["after"]
                jbest = max(af, key=lambda j: af[j]["p_sell_j"]) if af else None
                cond = [a["p_buy"].get(str(o["k"]), 0.0) for a in af.values()]
                gap = (af[jbest]["lp_buy"].get(str(o["k"]), -math.inf) - af[jbest]["lp_best"]) if jbest else None
                out.append(dict(copy=r["copy"], model=name, deal=r["deal"], ante=r["ante"], key=o["key"],
                                cls=COPY.get(o["key"], "other"), full=full, p_acq=acq(m, o["k"]),
                                p_direct=m["p_buy_direct"].get(str(o["k"])), p_next=m["p_next"], p_reroll=m["p_reroll"],
                                p_sell=m["p_sell"], cond_mean=stt.mean(cond) if cond else None,
                                cond_max=max(cond) if cond else None,
                                cond_best=af[jbest]["p_buy"].get(str(o["k"])) if jbest else None, gap=gap,
                                best_after=af[jbest]["best_type"] if jbest else None))
    return out


def dist(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return "n 0"
    return (f"n {n:3d} median {stt.median(xs):.2e} mean {stt.mean(xs):.2e} max {max(xs):.2e} "
            f">1% {sum(x > 0.01 for x in xs)} >0.1% {sum(x > 0.001 for x in xs)}")


R = rows("probes.jsonl")
parents = [r for r in R if r["model"].startswith("shop13c")]
print("== P(acquire) = P(buy now) + sum_j P(sell j) P(buy | sold j), own model at its own exits")
for cls in ("BP", "BS", "other"):
    print(f"{cls} pooled      ", dist([r["p_acq"] for r in parents if r["cls"] == cls]))
    for c in (1, 2, 3):
        print(f"{cls} copy {c}      ", dist([r["p_acq"] for r in parents if r["cls"] == cls and r["copy"] == c]))
print("\n== exit-state probabilities at copy-joker exits (one row per exit and copy joker)")
for cls in ("BP", "BS"):
    s = [r for r in parents if r["cls"] == cls]
    print(f"{cls}: full boards {sum(r['full'] for r in s)}/{len(s)}; P(next) median {stt.median(r['p_next'] for r in s):.3f}; "
          f"P(reroll) median {stt.median(r['p_reroll'] for r in s):.3f} max {max(r['p_reroll'] for r in s):.3f}; "
          f"total P(sell) median {stt.median(r['p_sell'] for r in s):.2e} max {max(r['p_sell'] for r in s):.2e}")
    fr = [r for r in s if not r["full"]]
    for r in fr:
        print(f"   free slot: copy {r['copy']} deal {r['deal']} {r['key']} P(buy now) {r['p_direct']:.2e} P(next) {r['p_next']:.3f}")
print("\n== P(buy offer | after a sale) (a slot just freed): per state, mean over legal sales / after the most likely sale")
for cls in ("BP", "BS", "other"):
    s = [r for r in parents if r["cls"] == cls and r["cond_mean"] is not None]
    print(f"{cls} mean-over-sales ", dist([r["cond_mean"] for r in s]))
    print(f"{cls} after top sale  ", dist([r["cond_best"] for r in s]))
    g = [r["gap"] for r in s if r["gap"] is not None and r["gap"] > -math.inf]
    if g:
        print(f"{cls} log-prob gap buy vs best action after top sale: median {stt.median(g):.2f} min(closest) {max(g):.2f} "
              f"max {min(g):.2f} nats")
    print(f"{cls} best action type after top sale: {dict(sorted(__import__('collections').Counter(r['best_after'] for r in s).items()))}")
print("\n== same exits read by a +1M continuation (shop19 F) vs its parent; log10 P(buy | after top sale), paired")
for c, nm in ((1, "shop19fa_s1"), (3, "shop19fb_s3")):
    par = {(r["deal"], r["key"]): r for r in R if r["model"] == f"shop13c_s{c}"}
    ch = {(r["deal"], r["key"]): r for r in R if r["model"] == nm}
    for cls in ("BP", "BS", "other"):
        d = [math.log10(ch[k]["cond_best"]) - math.log10(par[k]["cond_best"]) for k in par
             if par[k]["cls"] == cls and k in ch and par[k]["cond_best"] and ch[k]["cond_best"]]
        a = [ch[k]["p_acq"] for k in ch if ch[k]["cls"] == cls]
        if d:
            print(f"{nm} vs shop13c_s{c} {cls}: n {len(d)} median shift {stt.median(d):+.2f} log10 (range {min(d):+.2f}..{max(d):+.2f}); "
                  f"child P(acquire) {dist(a)}")
print("\n== sensitivity: record left out (probes_norecord.jsonl)")
N = rows("probes_norecord.jsonl")
for cls in ("BP", "BS"):
    print(f"{cls} no record ", dist([r["p_acq"] for r in N if r["cls"] == cls]))
