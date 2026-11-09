"""Reference data for piece A's Rust tests, from the patched jackdaw wheel (0.2.3+scoreapi.597d581):
G0 (state_hash of _core.Game.new("b_red", 1, str(s)) for s in 785001..785020, plus the unseeded-style seeds
"NOBS_1".."NOBS_3") and Python int/int true-division vectors for pyint.rs.

Usage: python gen_g0.py OUT.json"""
import json
import random
import sys

import jackdaw
from jackdaw import _core

g0 = [{"seed": str(s), "hash": _core.Game.new("b_red", 1, str(s)).state_hash()} for s in range(785001, 785021)]
g0 += [{"seed": f"NOBS_{k}", "hash": _core.Game.new("b_red", 1, f"NOBS_{k}").state_hash()} for k in (1, 2, 3)]

rnd = random.Random(785001)
div = []
for _ in range(400):
    a = rnd.choice([rnd.randrange(0, 2**53), rnd.randrange(0, 2**70), rnd.randrange(0, 2**200),
                    int(rnd.uniform(0, 1e30)), 2**53 + rnd.randrange(0, 64)])
    b = rnd.choice([rnd.randrange(1, 2**20), rnd.randrange(1, 2**60), rnd.randrange(1, 2**150), 3, 7])
    div.append([str(a), str(b), (a / b).hex()])
fl = [rnd.choice([rnd.uniform(-1e6, 1e6), rnd.uniform(0, 1e300), 1e20 + 0.5, -2.5]) for _ in range(50)]
ints = [[x.hex(), str(int(x))] for x in fl]
json.dump({"jackdaw": jackdaw.__version__ if hasattr(jackdaw, "__version__") else None, "g0": g0, "truediv": div,
           "int_from_f64": ints}, open(sys.argv[1], "w"), indent=0)
print("ok", len(g0))
