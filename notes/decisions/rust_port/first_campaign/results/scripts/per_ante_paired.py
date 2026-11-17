"""Per-ante clears paired by game seed (preregistration secondary 3): per training copy K, panel seeds where arm X cleared
Ante A (blinds >= 3A) and base Y did not, and the reverse, for A = 4, 5, 7. Run from the repo root."""
import csv
rows = list(csv.DictReader(open("data/jackdaw_0.2.3/per_seed.csv")))
def get(a): return {int(r["seed"]): int(float(r["blinds"])) for r in rows if r["agent"] == a and r["mode"] == "greedy"}
pairs = [("shop03_s{}", "shop02_s{}"), ("shop03_s{}", "shop02x_s{}"), ("shop03_s{}", "ft01_s{}@1M+shopC")]
print("Per-ante clears paired by game seed, data/jackdaw_0.2.3/per_seed.csv (greedy; X only / Y only = seeds one cleared and the other did not)")
for x, y in pairs:
    print(f"== {x.format('K')} vs {y.format('K')}")
    for k in (1, 2, 3):
        a, b = get(x.format(k)), get(y.format(k)); assert set(a) == set(b) and len(a) == 300
        cells = []
        for A in (4, 5, 7):
            xo = sum(a[s] >= 3*A and b[s] < 3*A for s in a); yo = sum(b[s] >= 3*A and a[s] < 3*A for s in a)
            cells.append(f"A{A} {xo:>3} / {yo:<3}")
        wins_x = {s for s in a if a[s] == 24}; wins_y = {s for s in b if b[s] == 24}
        print(f"  s{k}: " + "   ".join(cells) + f"   wins {len(wins_x)} / {len(wins_y)} (shared {len(wins_x & wins_y)})")
