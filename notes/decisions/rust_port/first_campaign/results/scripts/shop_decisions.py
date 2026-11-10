"""Shop-head decisions per game (preregistration secondary 8), arm A own shop: every row of events.csv is one shop or pack
action the model chose (scripts/rust_scripted_shop.py records each shop-phase and pack-phase action); counted per game
(300 panel games per copy), overall and by phase. Run from the repo root."""
import csv, collections
for arm in ("shop02", "shop03"):
    for k in (1, 2, 3):
        ev = list(csv.DictReader(open(f"data/jackdaw_0.2.3/shop_baseline/{arm}_s{k}+ownshop/events.csv")))
        ph = collections.Counter(r["phase"] for r in ev)
        act = collections.Counter(r["action"] for r in ev)
        print(f"{arm}_s{k}: {len(ev)/300:.2f} decisions per game; by phase " + ", ".join(f"{p} {n/300:.2f}" for p, n in sorted(ph.items()))
              + "; by action " + ", ".join(f"{a} {n/300:.2f}" for a, n in act.most_common()))
