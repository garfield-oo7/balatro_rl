"""Stage 0 (iv) PROTOTYPE: offline float check of the joker-parameter route. For Python count pc and Rust tally rc > pc,
is Rust's effect with extra' = extra*pc/rc bit-equal to Python's (Steel: 1 + extra'*rc vs 1 + extra*pc; Stone: extra'*rc
vs extra*pc)? Counts the misses, and whether a float neighbour of extra' fixes each."""
import math
def nudge(f, target, x0):
    lo = hi = x0
    for n in range(1, 65):
        lo = math.nextafter(lo, -math.inf); hi = math.nextafter(hi, math.inf)
        if f(hi) == target or f(lo) == target: return n
    return None
for kind, e in (("steel", 0.2), ("stone", 25)):
    tot = miss = fixed = 0; worst = 0.0; ex = []
    for pc in range(0, 61):
        for rc in range(pc + 1, pc + 15):
            f = (lambda x: 1.0 + x * rc) if kind == "steel" else (lambda x: x * rc)
            target = (1 + e * pc) if kind == "steel" else e * pc
            x0 = e * pc / rc; tot += 1
            if f(x0) != target:
                miss += 1; worst = max(worst, abs(f(x0) - target)); n = nudge(f, target, x0); fixed += n is not None
                if len(ex) < 5: ex.append((pc, rc, f(x0), target, n))
    print(f"{kind}: extra {e}, pc 0..60, rc pc+1..pc+14: {tot} pairs, naive misses {miss} (worst abs err {worst:.3g}), fixed by a float neighbour {fixed}; e.g. {ex}")
# The C3 diagonal: on an infeasible board the deck holds none of the category, and one Tarot adds at most one card of
# it (Chariot, Tower: one target; Death: one copy), so rc = pc + 1.
for kind, e in (("steel", 0.2), ("stone", 25)):
    rows = []
    for pc in range(0, 61):
        rc = pc + 1
        f = (lambda x, rc=rc: 1.0 + x * rc) if kind == "steel" else (lambda x, rc=rc: x * rc)
        target = (1 + e * pc) if kind == "steel" else e * pc
        x0 = e * pc / rc
        if f(x0) != target: rows.append((pc, rc, f(x0) - target, nudge(f, target, x0)))
    print(f"{kind} rc = pc + 1, pc 0..60: misses (pc, rc, err, ulps to a fixing neighbour or None): {rows}")
