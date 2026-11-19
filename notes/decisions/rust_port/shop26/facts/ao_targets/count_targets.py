"""How often a copier board holds a copy target that AO's value table cannot see. Records only (python3, no games).
Engine compat flag: jackdaw-data generated.rs `blueprint_compat: true`. AO table: joker_order_rule.VALUES.
    python3 count_targets.py   (from the repository root)
"""
import re, csv, glob, sys, collections
sys.path.insert(0, "scripts")
import joker_order_rule as j
src = open("/home/lostcase/.cache/jdrust/src/crates/jackdaw-data/src/generated.rs").read()
compat = set(m.group(1) for m in re.finditer(r'key: "(j_[a-z0-9_]+)",(?:(?!key: ").){0,700}?blueprint_compat: true', src, re.S))
nt = compat - set(j.VALUES) - set(j.COPIERS)
print("engine blueprint_compat jokers:", len(compat), "| of them in AO's table:", len(compat & set(j.VALUES)),
      "| compat but outside the table:", len(nt))
print("outside the table:", " ".join(sorted(k[2:] for k in nt)))
for label, pat in (("shop13c finals, AO, 970000-970999", "data/shop19_aov970000/shop_baseline/shop13c_s?+ov2+shopAO/ao_firings.csv"),
                   ("9 shop19 F copies, AO, 950000-950999", "data/shop19_fresh950000/shop_baseline/shop19f?_s?+ov2+shopAO/ao_firings.csv")):
    tot = cop = has_nt = idle = idle_nt = 0
    games, g_nt, keys = set(), set(), collections.Counter()
    for f in glob.glob(pat):
        for r in csv.DictReader(open(f)):
            tot += 1
            board = [k.split("/")[0] for k in r["board_before"].split()]
            if not any(k in j.COPIERS for k in board):
                continue
            cop += 1; games.add((f, r["seed"]))
            ntk = [k for k in board if k in nt]
            if ntk:
                has_nt += 1; g_nt.add((f, r["seed"])); keys.update(set(ntk))
            if any(c.endswith("->-") for c in r["copies_after"].split()):
                idle += 1; idle_nt += bool(ntk)
    print(f"{label}: firings {tot}; with a copier {cop} in {len(games)} games; a compat joker outside the table on the board at "
          f"{has_nt} ({has_nt / max(1, cop):.0%}) in {len(g_nt)} games")
    print(f"  copier copies nothing after AO at {idle}; of those, a compat joker outside the table is on the board at {idle_nt} ({idle_nt / max(1, idle):.0%})")
    print("  most common:", keys.most_common(10))
