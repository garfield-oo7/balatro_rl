"""+ C readout (preregistration secondary 1, descriptive): shop03_sK + C minus ft01_sK@1M + C, paired per panel seed,
copies-mean = per-panel-seed mean of the three differences, 95% CI = 1.96 sample sd / sqrt(300) (the shop01c_primary method).
Usage: python3 notes/decisions/rust_port/first_campaign/results/scripts/plusC_readout.py  (from the repo root)"""
import csv, math, statistics as st
rows = list(csv.DictReader(open("data/jackdaw_0.2.3/per_seed.csv")))
def get(a):
    d = {int(r["seed"]): float(r["blinds"]) for r in rows if r["agent"] == a and r["mode"] == "greedy"}
    assert len(d) == 300 and set(d) == set(range(100000, 100300)), a
    return d
print("+ C readout (descriptive, preregistration secondary 1): shop03_sK + C minus ft01_sK@1M + C, paired per panel seed, data/jackdaw_0.2.3/per_seed.csv")
per = []
for k in (1, 2, 3):
    a, b = get(f"shop03_s{k}+shopC"), get(f"ft01_s{k}@1M+shopC")
    d = [a[s] - b[s] for s in sorted(a)]
    m, h = st.mean(d), 1.96 * st.stdev(d) / math.sqrt(300)
    print(f"seed {k}: {st.mean(a.values()):.2f} vs {st.mean(b.values()):.2f}; d {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f}); "
          f"better {sum(x > 0 for x in d)} / worse {sum(x < 0 for x in d)} / same {sum(x == 0 for x in d)}")
    per.append(d)
cm = [st.mean(t) for t in zip(*per)]
m, h = st.mean(cm), 1.96 * st.stdev(cm) / math.sqrt(300)
print(f"copies-mean: {m:+.3f} +/- {h:.3f} (CI {m-h:+.3f} to {m+h:+.3f})")
