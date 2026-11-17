"""PROTOTYPE, Stage 0 item (ii): 42404f6's own pseudohash for the seed strings rs_side.hashes() checks.
    ~/.cache/jdvenvs/py-42404f6/bin/python -I notes/decisions/rust_port/stage0/ii/py_hash.py  (writes out/py_hash.json)"""
import json
from pathlib import Path
from jackdaw.engine.rng import pseudohash
seeds = [f"NOPEEK{n}" for n in list(range(0, 1000)) + list(range(700000, 700100))] + \
        [f"SEQ{k}" for k in (0, 1, 700001000, 700001001)] + ["S0II_1", "S0II_2", "S0II_3", "700001", "MUTATED_LIVE"]
(Path(__file__).resolve().parent / "out" / "py_hash.json").write_text(json.dumps({s: float.hex(pseudohash(s)) for s in seeds}))
