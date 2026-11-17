"""Stage 0 (iv) deck_value round 2 PROTOTYPE: float check of the joker-parameter route on the C3 diagonal rc = pc + 1, for
pc 0..N (default 500). Steel: Rust 1 + extra'*rc vs Python 1 + 0.2*pc. Stone: Rust extra'*rc vs Python 25*pc. Each pc is
"exact" (naive extra' = extra*pc/rc bit-equal), "nudge" (a float neighbour within 64 ulps is bit-equal) or "none".
Usage: float_check2.py [N]"""
import math, sys
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500
def nudge(f, target, x0):
    lo = hi = x0
    for n in range(1, 65):
        lo = math.nextafter(lo, -math.inf); hi = math.nextafter(hi, math.inf)
        if f(hi) == target or f(lo) == target: return n
    return None
for kind, e in (("steel", 0.2), ("stone", 25)):
    nud, none = [], []
    for pc in range(0, N + 1):
        rc = pc + 1
        f = (lambda x: 1.0 + x * rc) if kind == "steel" else (lambda x: x * rc)
        target = (1 + e * pc) if kind == "steel" else e * pc
        x0 = e * pc / rc
        if f(x0) == target: continue
        n = nudge(f, target, x0)
        (nud if n is not None else none).append((pc, f(x0) - target))
    print(f"{kind} pc 0..{N}: misses {len(nud) + len(none)}; first misses {[p for p, _ in sorted(nud + none)[:12]]}")
    print(f"  nudge-fixable {len(nud)}: {[p for p, _ in nud][:40]}")
    print(f"  unfixable {len(none)}: {[(p, f'{d:+.2g}') for p, d in none][:40]}")
    print(f"  Rust effect above Python on unfixable: {sum(d > 0 for _, d in none)}, below: {sum(d < 0 for _, d in none)}")
