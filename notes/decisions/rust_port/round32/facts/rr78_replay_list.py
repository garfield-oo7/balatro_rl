"""Round 32: freeze the 20 RR78 replay anchors (plan section 6.2) from the Round 29 archive, before capture.

Rule: walk sample.tsv in run order and each game's RR78 firings in visit order; take the first 15 firings, then the
first 5 firings ending in a trade (firing_stop == 'swap') not already taken; then, for every stop reason that occurs in
the sample but not in the 20, replace the last non-trade firing of the first 15 (from the end backward) with the first
firing of that reason. Deterministic; prints the list as TSV.

    python rr78_replay_list.py [--archive-root DIR] SAMPLE_TSV > rr78_replay20.tsv
"""
import argparse, csv, gzip, json, sys
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("--archive-root", default="/home/lostcase/personal_projects/balatro_rl/archive")
ap.add_argument("sample")
a = ap.parse_args()
rows = list(csv.DictReader(open(a.sample), delimiter="\t"))
by_file = defaultdict(set)
for r in rows:
    by_file[r["archive_file"]].add(int(r["deal"]))
games = {}
for f, deals in by_file.items():
    for line in gzip.open(f"{a.archive_root}/round29/out/{f}"):
        g = json.loads(line)
        deal = int(g["row"]["seed"])
        if deal in deals:
            games[(f, deal)] = g
firings = []
for r in rows:
    g = games[(r["archive_file"], int(r["deal"]))]
    for e in g["rr_log"]:
        if e["kind"] == "eval" and int(e["k"]) == 0:
            n_rr = sum(1 for x in g["rr_log"] if x["kind"] == "reroll" and x["visit"] == e["visit"])
            firings.append(dict(run_order=int(r["run_order"]), copy=r["copy"], deal=r["deal"], visit=e["visit"],
                                step=e["step"], ante=e["ante"], firing_stop=e["firing_stop"], rerolls=n_rr,
                                archive_file=r["archive_file"], archive_sha256=r["archive_sha256"]))
key = lambda x: (x["run_order"], int(x["visit"]))
firings.sort(key=key)
chosen = [dict(f, chosen_for="first15") for f in firings[:15]]
taken = {key(f) for f in chosen}
for f in firings:
    if sum(c["chosen_for"] == "trade" for c in chosen) == 5:
        break
    if f["firing_stop"] == "swap" and key(f) not in taken:
        chosen.append(dict(f, chosen_for="trade")); taken.add(key(f))
reasons = sorted({f["firing_stop"] for f in firings})
for reason in reasons:
    if any(c["firing_stop"] == reason for c in chosen):
        continue
    first = next(f for f in firings if f["firing_stop"] == reason)
    idx = max(i for i, c in enumerate(chosen) if c["chosen_for"] == "first15" and c["firing_stop"] != "swap"
              and sum(x["firing_stop"] == c["firing_stop"] for x in chosen) > 1)
    print(f"# substitution: {reason} replaces run_order {chosen[idx]['run_order']} visit {chosen[idx]['visit']}",
          file=sys.stderr)
    chosen[idx] = dict(first, chosen_for=f"reason:{reason}")
chosen.sort(key=key)
cols = ["run_order", "copy", "deal", "visit", "step", "ante", "firing_stop", "rerolls", "chosen_for", "archive_file",
        "archive_sha256"]
print("\t".join(cols))
for c in chosen:
    print("\t".join(str(c[k]) for k in cols))
print(f"# firings in sample: {len(firings)}; stop reasons: {reasons}", file=sys.stderr)
