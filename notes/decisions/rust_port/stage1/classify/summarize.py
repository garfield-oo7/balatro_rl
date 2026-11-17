"""Stage 1 step 7 PROTOTYPE: tables from scan.py output (standard library only).
  python3 summarize.py out/scan_p1.json [out/scan_deep.json ...] > out/summary.md
Per scan file: the per-tape first-divergence table (labels from scan.attribute, the paths and values 42404f6 != Rust),
every later event label that is UNEXPLAINED or unclassified, the HIDDEN-path differences, counts by first-divergence
class, and the depth tables (step and ante of the first divergence; tape length and final ante)."""
import collections
import json
import sys


def short(v):
    return json.dumps(v)[:150].replace("|", "/")


def table(path):
    R = json.load(open(path))
    print(f"\n## {path}\n")
    print("| tape | t | phase | ante | after | first-divergence classes | paths (42404f6 != Rust, first values) | "
          "reconverged | last t |")
    print("|---|---:|---|---:|---|---|---|---|---:|")
    cnt = collections.Counter()
    for r in R:
        f = r["first_divergence"]
        if not f:
            continue
        paths = "; ".join(f"`{x[0]}` {short(x[1][:2])}" for v in f["classes"].values() for x in v[:2])
        rc = r.get("reconverged")
        print(f"| {r['tape'][3:-9]} | {f['t']} | {f['phase']} | {f['ante']} | {short(f['after_action'])} | "
              f"{', '.join(f['label'])} | {paths} | {rc['t'] if rc else '-'} | {r['last_t']} |")
        for lab in f["label"]:
            cnt[lab.split(" (")[0]] += 1
    print("\nCounts by first-divergence label (a tape with two labels counts in both):\n")
    for k, v in cnt.most_common():
        print(f"- {k}: {v}")
    print("\nLater events with a label that is not a named class (downstream or UNEXPLAINED):\n")
    seen = 0
    for r in R:
        for e in r["events"]:
            odd = [x for x in e["label"] if x.startswith(("UNEXPLAINED", "downstream"))]
            if odd:
                print(f"- {r['tape'][3:-9]} t={e['t']} {e['phase']}: {', '.join(e['label'])}")
                seen += 1
                break
    if not seen:
        print("- none")
    print("\nHIDDEN-path differences (blind_choices, blind_tags, bosses_used at blind select / hand play):\n")
    h = [(r["tape"], x) for r in R for x in r["hidden"]]
    for tape, x in h[:20]:
        print(f"- {tape[3:-9]} t={x['t']} {x['phase']}: {short(x['diff'])}")
    if not h:
        print("- none")
    print("\nDepth: first divergence (tapes with one) and tape end (all tapes)\n")
    print("| ante | first divergences | tapes ending in this ante |")
    print("|---:|---:|---:|")
    fa = collections.Counter(r["first_divergence"]["ante"] for r in R if r["first_divergence"])
    la = collections.Counter(r["last_ante"] for r in R)
    for a in sorted(set(fa) | set(la)):
        print(f"| {a} | {fa.get(a, 0)} | {la.get(a, 0)} |")
    ts = sorted(r["first_divergence"]["t"] for r in R if r["first_divergence"])
    ls = sorted(r["last_t"] for r in R)
    q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None  # noqa: E731
    print(f"\nFirst-divergence step: n={len(ts)}, min {ts[0] if ts else None}, median {q(ts, .5)}, "
          f"90% {q(ts, .9)}, max {ts[-1] if ts else None}. Tape length (last t): n={len(ls)}, median {q(ls, .5)}, "
          f"max {ls[-1]}; tapes without a divergence: {sum(1 for r in R if not r['first_divergence'])}.")
    bins = collections.Counter(min(t // 10, 6) for t in ts)
    print("\n| first-divergence step | tapes |\n|---|---:|")
    for b in range(7):
        print(f"| {b*10}-{b*10+9 if b < 6 else ''} | {bins.get(b, 0)} |")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        table(p)
