"""Python-int reference vectors for `pyint.rs` (W2, Sol build review r1 finding 6): `int(x)` of floats, `a / b` of
ints and `float(a)` of ints, with results or the exception Python raises, plus the score consumers' arithmetic on
huge values (`min(3.0, s / need)` stored to float32, `hits / draws`, the score check's `low <= actual <= high`).

Ints are written as decimal strings and floats as `repr` strings (JSON numbers would lose both). An exception is
`{"err": [type name, message]}`. Deterministic (fixed random seed). Run with the project venv's CPython 3.13:

    python native/tools/gen_w2_pyint.py native/crates/balatro_native/tests/data/pyint_w2.json
"""
from __future__ import annotations

import json
import math
import random
import sys

import numpy as np

rnd = random.Random(20261110)
MAXF = sys.float_info.max


def res(f):
    try:
        v = f()
    except (ValueError, OverflowError, ZeroDivisionError) as e:
        return {"err": [type(e).__name__, str(e)]}
    if isinstance(v, float):
        return {"ok": repr(v)}
    return {"ok": str(v)}


# ---- int(x) of floats
floats = [0.0, -0.0, 0.5, -0.5, 1.0, -2.7, 5e-324, -5e-324, 2.2250738585072014e-308, 1e-300, 123456.789,
          MAXF, -MAXF, 1.7e308, -1.7e308, 1e300, 1e20, -1e20, math.nan, math.inf, -math.inf]
for k in (52, 53, 54, 62, 63, 64, 65, 126, 127, 128, 129, 200, 500, 1000, 1023):
    for x in (2.0 ** k, -(2.0 ** k)):
        floats += [x, math.nextafter(x, 0.0), math.nextafter(x, math.inf), math.nextafter(x, -math.inf)]
for _ in range(200):
    floats.append(rnd.uniform(-1, 1) * 10.0 ** rnd.uniform(-5, 308.2))
int_from_f64 = [[repr(x), res(lambda x=x: int(x))] for x in floats]

# ---- a / b of ints
pairs: list[tuple[int, int]] = [(1, 3), (300, 285), (-7, 2), (0, -5), (0, 5), (5, 0), (0, 0), (-5, 0),
                                (2 ** 53, 1), (2 ** 53 + 1, 1), (2 ** 53 + 3, 1), (3 * 2 ** 53 + 1, 3),
                                (2 ** 54 + 2, 1), (2 ** 54 + 6, 1), (2 ** 54 + 2, -1), (-(2 ** 54 + 6), 1),
                                (2 ** 1024 - 2 ** 970, 1), (2 ** 1024 - 2 ** 970 - 1, 1), (2 ** 1024 - 2 ** 971, 1),
                                (2 ** 1024, 2), (2 ** 1025, 2), (2 ** 1100, 3), (2 ** 1100, 2 ** 76),
                                (1, 2 ** 1074), (1, 2 ** 1075), (3, 2 ** 1075), (5, 2 ** 1075), (1, 2 ** 1076),
                                (3, 2 ** 1076), (2 ** 53 - 1, 2 ** 1075), (2 ** 53 - 1, 2 ** 1076), (2 ** 52 + 1, 2 ** 1075),
                                (1, 2 ** 1100), (-1, 2 ** 1100), (7, 3 * 2 ** 1074), (2 ** 60 + 1, 2 ** 1130),
                                (1, int(MAXF)), (300, int(MAXF)), (2, int(1e308)), (1, int(1.7e308)),
                                (int(MAXF), 1), (int(MAXF), int(MAXF)), (int(MAXF), int(1e300)), (int(1e300), 7),
                                (int(1.7e308), 450), (-int(1.7e308), 450), (2 ** 127, 1), (2 ** 127 - 1, 3),
                                (2 ** 63, 2 ** 63 - 1), (-(2 ** 127), 2 ** 127 - 1), (2 ** 127 + 1, 2 ** 127)]
# exact ties of the 53-bit rounding with an operand above 2^53: a = b * q, q a tie at 54 bits
for b in (3, 7, 11, 2 ** 60 + 1, 10 ** 30 + 7, int(1e300)):
    for q in (2 ** 54 + 2, 2 ** 54 + 6, 2 ** 80 + 2 ** 27, 2 ** 80 + 3 * 2 ** 27):
        pairs += [(b * q, b), (b * q + 1, b), (b * q - 1, b), (-b * q, b)]
# random magnitudes, including subnormal and overflowing quotients
for _ in range(400):
    a = rnd.getrandbits(rnd.randint(1, 1100)) * rnd.choice((1, -1))
    b = rnd.getrandbits(rnd.randint(1, 1100)) or 1
    pairs.append((a, b))
for _ in range(100):
    b = rnd.getrandbits(rnd.randint(1020, 1100)) | 1
    pairs.append((rnd.getrandbits(rnd.randint(1, 60)), b))     # subnormal / zero results
for _ in range(100):
    a = rnd.getrandbits(rnd.randint(55, 1024))
    b = rnd.getrandbits(rnd.randint(1, 54)) or 1
    pairs.append((a, b))
truediv = [[str(a), str(b), res(lambda a=a, b=b: a / b)] for a, b in pairs]

# ---- float(a) of ints
ints = [0, 1, -1, 2 ** 53 + 1, 2 ** 54 + 2, 2 ** 54 + 6, 2 ** 63, 2 ** 64 + 1, 2 ** 127, -(2 ** 127), 2 ** 127 - 1,
        2 ** 1023, 2 ** 1024 - 2 ** 970, 2 ** 1024 - 2 ** 970 - 1, -(2 ** 1024 - 2 ** 970), 2 ** 1024, 2 ** 5000,
        int(MAXF), int(1.7e308)]
for _ in range(200):
    ints.append(rnd.getrandbits(rnd.randint(1, 1030)) * rnd.choice((1, -1)))
for k in (64, 100, 200, 1000):     # exact ties and near ties above 64 bits
    base = 2 ** k + 2 ** (k - 53)
    ints += [base, base + 1, base - 1, base + 2 ** (k - 52)]
to_f64 = [[str(a), res(lambda a=a: float(a))] for a in ints]

# ---- the score consumers' arithmetic on huge values (the exact Python expressions)
cons = []
needs = [1, 450, 2 ** 53 + 1, 2 ** 63, 2 ** 127, int(1e200), int(1.5e300), int(MAXF)]
scores = [0, 1, 300, 2 ** 53 - 1, 2 ** 53 + 1, 2 ** 64, 2 ** 127 + 5, int(1e200), int(1.4e300), int(1.5e300),
          int(1.7e308), int(MAXF)]
for need in needs:
    for s in scores:
        menu = res(lambda s=s, need=need: float(np.float32(min(3.0, s / need))))
        cons.append({"kind": "menu", "s": str(s), "need": str(need), "want": menu, "clears": s >= need})
for low, high, actual in [(1, 2, 1), (int(1e300), int(1.7e308), int(1.6e308)), (int(1e300), int(1.7e308), int(MAXF)),
                          (2 ** 127, 2 ** 127, 2 ** 127), (2 ** 127 - 1, 2 ** 127 - 1, 2 ** 127)]:
    cons.append({"kind": "check", "low": str(low), "high": str(high), "actual": str(actual),
                 "match": bool(low <= actual <= high)})
for hits, draws in [(0, 6), (1, 6), (5, 6), (6, 6)]:
    cons.append({"kind": "hits", "hits": hits, "draws": draws, "want": repr(float(np.float32(hits / draws)))})

json.dump({"python": sys.version, "numpy": np.__version__, "int_from_f64": int_from_f64, "truediv": truediv,
           "to_f64": to_f64, "consumers": cons}, open(sys.argv[1], "w"), indent=0)
print("int_from_f64", len(int_from_f64), "truediv", len(truediv), "to_f64", len(to_f64), "consumers", len(cons))
