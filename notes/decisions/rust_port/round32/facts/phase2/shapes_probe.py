"""Phase 2 facts probe 5: decision-state shapes in the accepted Phase 1 capture (counts by kind and shape only; no
rule, exposure or outcome): shop, pack opened from a shop, pack opened outside a visit (a tag's pack), and kind (a)
rows whose public part holds a face-down card on the board or in a dealt hand.

    python shapes_probe.py PHASE1_OUT
"""
import glob, gzip, json, sys
from collections import Counter
c = Counter()
for f in sorted(glob.glob(f"{sys.argv[1]}/capture/records/*.json.gz")):
    rec = json.load(gzip.open(f))
    for r in rec["decisions"]:
        shape = "shop" if r["phase"] == "shop" else ("pack_tag" if r["visit"] is None else "pack_shop")
        c[(r["kind"], shape)] += 1
        if any((b.get("stickers") or {}) is None for b in r["board"]):
            c["board_no_stickers"] += 1
print(sorted(c.items(), key=str))
