"""Phase 2 facts probe 6: for the 8 roster rules (late window), the SET of (point kind, state shape) values that their
first qualifying anchors take, and whether every exposed game's first anchor is settled to one row and one cell.
Prints sets and booleans only, never a count, exposure or outcome.

    python anchor_shapes_probe.py WORKTREE PHASE1_OUT
"""
import gzip, json, sys
wt, out = sys.argv[1], sys.argv[2]
res = json.load(gzip.open(f"{wt}/notes/decisions/rust_port/round32/results/phase1_result_v2.json.gz"))
ROSTER = ("K1", "K2", "K4", "K5", "K7", "K9", "K11", "K12")
cache = {}
def rows(c, d):
    if (c, d) not in cache:
        rec = json.load(gzip.open(f"{out}/capture/records/shop13c_s{c}+ov2_{d}.json.gz"))
        cache[(c, d)] = {(r["step"], r["order"], r["kind"]): r for r in rec["decisions"]}
    return cache[(c, d)]
for t in res["table"]:
    if t["rule"] not in ROSTER:
        continue
    w = next(x for x in t["windows"] if x["window"] == "late")
    shapes, settled, unsettled = set(), True, False
    for g in w["games"]:
        if not g["anchors"]:
            continue
        if g["first"] is None or len(g["anchors"]) != 1 or not g["exists"]:
            unsettled = True
            continue
        r = rows(int(g["copy"]), int(g["deal"]))[tuple(g["first"])]
        shape = "shop" if r["phase"] == "shop" else ("pack_tag" if r["visit"] is None else "pack_shop")
        prop = (r.get("proposal") or {}).get("type") if r["kind"] == "a" else None
        shapes.add((r["kind"], shape, "exit_proposal" if prop == 6 else ("other" if r["kind"] == "a" else "-")))
    print(t["rule"], "every exposed game settled:", not unsettled, "anchor (kind, shape, proposal) set:", sorted(shapes))
