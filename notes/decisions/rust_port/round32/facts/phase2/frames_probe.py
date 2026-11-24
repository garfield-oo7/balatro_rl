"""Phase 2 facts probe 3: which reading of plan 6.5's loss and clear units reproduces the frozen roster's frame
counts (phase2_roster.md) from phase1_result_v2.json.gz and sample.tsv. Prints only match booleans per reading, never
a count, exposure or outcome.

    python frames_probe.py WORKTREE
"""
import csv, gzip, json, sys
wt = sys.argv[1]
R = f"{wt}/notes/decisions/rust_port/round32"
res = json.load(gzip.open(f"{R}/results/phase1_result_v2.json.gz"))
lab = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(f"{R}/lists/sample.tsv"), delimiter="\t")}
ROSTER = {"K1": (112, 308, 23), "K2": (493, 1774, 102), "K4": (435, 1482, 91), "K5": (479, 1831, 101),
          "K7": (496, 1792, 104), "K9": (136, 400, 41), "K11": (468, 1948, 104), "K12": (26, 52, 3)}
CELLS = ("Small", "Big", "Boss")
A8B = 23
def ci(name):
    a, c = name.split("_"); return (int(a[1:]) - 1) * 3 + CELLS.index(c)
def hz(i): return i, min(3 * (i // 3 + 2) - 1, A8B)
def term(l): return A8B if l["won"] == "1" or not l["end_cell"] else ci(l["end_cell"])

READ = {
    "settled_first":   lambda g: g["exists"] and g["first"] is not None and len(g["anchors"]) == 1,
    "certain_any":     lambda g: g["exists"] and bool(g["anchors"]),
    "possible_any":    lambda g: bool(g["anchors"]),
}
TARGETS = {
    "min_anchor":   lambda g: [min(g["anchors"])],
    "each_anchor":  lambda g: sorted(g["anchors"]),
}
for t in res["table"]:
    rule = t["rule"]
    if rule not in ROSTER:
        continue
    w = next(x for x in t["windows"] if x["window"] == "late")
    out = []
    for rn, keep in READ.items():
        for tn, anc in TARGETS.items():
            loss = clear = reserve = 0
            for g in w["games"]:
                if g.get("blocked") or not keep(g):
                    continue
                l = lab[(int(g["copy"]), int(g["deal"]))]
                T, won = term(l), l["won"] == "1"
                reach = set()
                for f in anc(g):
                    lo, hi = hz(f)
                    reach |= set(range(lo, hi + 1))
                if not won and T in reach:
                    loss += 1
                cl = [c for c in reach if c < T or (won and c == A8B)]
                clear += len(cl)
                reserve += int(won and A8B in reach)
            want = ROSTER[rule]
            out.append(f"{rn}/{tn}: loss {loss == want[0]} clear {clear == want[1]} reserve {reserve == want[2]}")
    print(rule, " | ".join(out))

# Slot columns under Sol r2's stated method (equal shares in rule-id order, remainders in rule-id order, unused slots
# redistributed until the budget or the frame is used; the winner reserve first within the clear quota), and the
# weight inputs. Booleans only.
SLOTS = {"K1": (82, 79, 23, 56), "K2": (82, 79, 79, 0), "K4": (82, 78, 78, 0), "K5": (82, 78, 78, 0),
         "K7": (82, 78, 78, 0), "K9": (82, 78, 41, 37), "K11": (82, 78, 78, 0), "K12": (26, 52, 3, 49)}
order = sorted(ROSTER, key=lambda r: int(r[1:]))
def quotas(frames, cap):
    q = {r: 0 for r in order}
    left = cap
    while left > 0:
        open_ = [r for r in order if q[r] < frames[r]]
        if not open_:
            break
        share, rem = divmod(left, len(open_))
        for i, r in enumerate(open_):
            q[r] += min(share + (i < rem), frames[r] - q[r])
        left = cap - sum(q.values())
        if share == 0 and rem == 0:
            break
    return q
ql = quotas({r: ROSTER[r][0] for r in order}, 600)
qc = quotas({r: ROSTER[r][1] for r in order}, 600)
for r in order:
    m = min(ROSTER[r][2], qc[r])
    print(r, "slots match:", (ql[r], qc[r], m, qc[r] - m) == SLOTS[r])
for t in res["rules"]:
    pass
print("prefix k == 500 and non-arrival weight 2.0 for every roster rule:",
      all(res["rules"][r]["prefix"]["k"] == 500 and res["rules"][r]["prefix"]["non_arrival_weight"] == 2.0 for r in ROSTER))
print("sample.tsv design_weight is 1 for arrivals and 2 otherwise:",
      all((r["a8_boss_arrival"] == "1") == (float(r["design_weight"]) == 1.0) and float(r["design_weight"]) in (1.0, 2.0)
          for r in lab.values()))

# Sol r2's stratum-level statement: K1 and K9 have 15 ordinary clear strata (copy x target cell, the winner reserve
# excluded). Boolean only.
for t in res["table"]:
    if t["rule"] not in ("K1", "K9"):
        continue
    w = next(x for x in t["windows"] if x["window"] == "late")
    strata = set()
    for g in w["games"]:
        if not g["anchors"]:
            continue
        l = lab[(int(g["copy"]), int(g["deal"]))]
        T, won = term(l), l["won"] == "1"
        lo, hi = hz(min(g["anchors"]))
        for cell in range(lo, hi + 1):
            if cell < T:
                strata.add((int(g["copy"]), cell))
    print(t["rule"], "15 ordinary clear strata:", len(strata) == 15)
