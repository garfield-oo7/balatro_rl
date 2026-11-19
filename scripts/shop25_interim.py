"""shop25 amendment A4: descriptive, non-binding interim look at Stage B (interim, not a test).

Usage: shop25_interim.py RESULTS.json[.gz] ...   (finished, spot-checked chunks only)
Prints the deal-paired P = LH2RRAOa4 - LH2RAOa4 (mean blinds; per deal the mean over the three copies of the arm
difference), its sd and a naive 95% interval (1.96 sd / sqrt(n), not corrected for repeated looks), per-copy means,
and the exposure counts (games with any RR reroll, games with an RR-only swap). Nothing may act on these numbers (A4).
"""
import gzip, json, math, sys
from collections import defaultdict

R, RR = "LH2RAOa4", "LH2RRAOa4"
blinds = defaultdict(dict)                  # (copy, deal) -> {arm: blinds}
expo = defaultdict(lambda: [0, 0, 0])       # copy -> [RR games, games rerolled, games with an RR-only swap]
for f in sys.argv[1:]:
    d = json.load(gzip.open(f) if f.endswith(".gz") else open(f))
    for res in d["results"]:
        for row in res["rows"]:
            key = (res["agent"], row["seed"])
            if res["arm"] in blinds[key]:
                sys.exit(f"duplicate game {key} {res['arm']} in {f}")
            blinds[key][res["arm"]] = row["blinds"]
            if res["arm"] == RR:
                e = expo[res["agent"]]
                e[0] += 1; e[1] += row.get("rr_rerolls", 0) > 0; e[2] += int(row.get("rr_swaps_rr", 0)) > 0
copies = sorted({c for c, _ in blinds})
deals = sorted({s for _, s in blinds})
missing = [(c, s) for c in copies for s in deals if set(blinds.get((c, s), {})) != {R, RR}]
if len(copies) != 3 or missing:
    sys.exit(f"incomplete: copies {copies}, missing {missing[:5]} ({len(missing)})")
diff = [sum(blinds[(c, s)][RR] - blinds[(c, s)][R] for c in copies) / 3 for s in deals]
n = len(diff); m = sum(diff) / n
sd = math.sqrt(sum((x - m) ** 2 for x in diff) / (n - 1)); hw = 1.96 * sd / math.sqrt(n)
print(f"INTERIM, NOT A TEST (A4; non-binding; no action may cite it). {n} of 1250 deals, {len(sys.argv) - 1} chunks; "
      f"deals {deals[0]}..{deals[-1]} (not contiguous across chunks)")
print(f"P = LH2RRAOa4 - LH2RAOa4 = {m:+.3f} blinds, sd {sd:.3f}, naive 95% interval {m - hw:+.3f} to {m + hw:+.3f}")
for c in copies:
    dc = [blinds[(c, s)][RR] - blinds[(c, s)][R] for s in deals]
    e = expo[c]
    print(f"  {c}: {sum(dc) / n:+.3f}; RR games {e[0]}, rerolled {e[1]}, with an RR-only swap {e[2]} "
          f"(final gate needs >= 125 of 1250)")
for arm in (R, RR):
    print(f"  mean blinds {arm}: {sum(blinds[(c, s)][arm] for c in copies for s in deals) / (3 * n):.3f}")
