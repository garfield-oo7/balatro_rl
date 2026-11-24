"""Phase 2 follow-up probe 11 (G9): pooled over every Phase 1 record, whether current_round.reroll_cost_increase is
derivable from the public part. Without a free reroll: increase == reroll_cost - base (temp_reroll_cost when set).
With a free reroll: how many records have increase 0 (derivable as 0) or > 0, and how many of those are the first
decision row of their shop visit. Counts of records and games only.

    python reroll_increase_probe.py WORKTREE PHASE1_OUT
"""
import glob, gzip, json, sys
from collections import Counter
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
out = sys.argv[2]
c, games = Counter(), Counter()
for f in sorted(glob.glob(f"{out}/capture/public/*.json.gz")):
    pub = json.load(gzip.open(f))
    hid = json.load(gzip.open(f.replace("/public/", "/hidden/")))
    rec = json.load(gzip.open(f.replace("/public/", "/records/")))
    first_of_visit, seen_v = set(), set()
    for r in sorted(rec["decisions"], key=lambda r: r["row"]):
        if r["phase"] == "shop" and r["visit"] not in seen_v:
            seen_v.add(r["visit"])
            first_of_visit.add(r["public_ref"])
    hit = set()
    for i in range(len(pub["records"])):
        p, h = rc.record_state(pub, hid, i)
        t = h["tree"]
        inc = int(t["current_round"]["reroll_cost_increase"])
        rr = t["round_resets"]
        base = rr["temp_reroll_cost"] if rr.get("temp_reroll_cost") is not None else rr["reroll_cost"]
        free = int(p.get("current_round/free_rerolls") or 0)
        if free == 0:
            c["no_free"] += 1
            c["no_free_derivable"] += int(p["current_round/reroll_cost"]) - int(base) == inc
        else:
            k = "free_inc0" if inc == 0 else "free_inc_pos"
            k += "_entry" if i in first_of_visit else "_midvisit"
            c[k] += 1
            hit.add(k)
    for k in hit:
        games[k] += 1
print({k: (v, games.get(k, "")) for k, v in sorted(c.items())})
