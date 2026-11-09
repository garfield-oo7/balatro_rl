"""Generate numpy test vectors for nprng.rs (numpy default_rng / PCG64 / Generator.choice / zlib.crc32).

Usage: python gen_nprng_vectors.py OUT.json   (run with numpy 2.5.4; the file records numpy.__version__)."""
import hashlib
import json
import sys
import zlib

import numpy as np


def st(rng):
    s = rng.bit_generator.state
    return {"state": hex(s["state"]["state"]), "inc": hex(s["state"]["inc"]),
            "has_uint32": int(s["has_uint32"]), "uinteger": int(s["uinteger"])}


SEEDS = [0, 1, 7, 12345, 100000, 785001, 2**31 + 7, 2714800363, 3735928559, 4000000000, 2**32 - 1, 2**32,
         2**63 + 11, 2**64 + 5, 2**127 + 3]
CALLS = [(44, 3), (9, 5), (381, 218), (2, 2), (10, 1), (5, 5), (700, 640), (41, 2), (452, 400), (1585, 218),
         (1, 1), (3, 0), (9999, 500), (10000, 640), (20000, 100), (20000, 500), (12000, 12000), (6, 6)]

out = {"numpy": np.__version__, "seeds": []}
for seed in SEEDS:
    ss = np.random.SeedSequence(seed)
    rec = {"seed": str(seed), "generate_state_u32x8": [int(x) for x in ss.generate_state(8, np.uint32)],
           "init": st(np.random.default_rng(seed))}
    rng = np.random.default_rng(seed)
    rec["raw5"] = [hex(int(x)) for x in rng.bit_generator.random_raw(5)]
    rng = np.random.default_rng(seed)
    seq = []
    for n, k in CALLS:
        r = rng.choice(n, size=k, replace=False)
        item = {"n": n, "k": k, "after": st(rng)}
        if k > 700:  # large outputs by hash: sha256 of the little-endian int64 bytes
            item["sha256"] = hashlib.sha256(np.asarray(r, dtype="<i8").tobytes()).hexdigest()
        else:
            item["out"] = [int(x) for x in r]
        seq.append(item)
    rec["choices"] = seq
    rng = np.random.default_rng(seed)
    ints = []
    for b in [1, 2, 3, 10, 2**31, 2**32 - 1, 2**32]:
        ints.append({"high": b, "v": int(rng.integers(0, b)), "after": st(rng)})
    rec["integers"] = ints
    out["seeds"].append(rec)

# state round trip with a pending high half
rng = np.random.default_rng(99)
rng.choice(9, size=5, replace=False)
s = rng.bit_generator.state
r2 = np.random.default_rng(1)
r2.bit_generator.state = s
out["roundtrip"] = {"set": st(rng), "next": [int(x) for x in r2.choice(44, size=7, replace=False)], "after": st(r2)}

key = repr(([(14, 'Spades', 'Default Base'), (13, 'Hearts', 'Glass Card'), (10, 'Clubs', 'Default Base')],
            41, 285, 2, 3))
c = zlib.crc32(key.encode())
out["crc32"] = [{"text": key, "crc": c,
                 "choice41_2": [int(x) for x in np.random.default_rng(c).choice(41, size=2, replace=False)]},
                {"text": "", "crc": zlib.crc32(b"")}, {"text": "123456789", "crc": zlib.crc32(b"123456789")}]
json.dump(out, open(sys.argv[1], "w"), indent=0)
print("ok", np.__version__)
