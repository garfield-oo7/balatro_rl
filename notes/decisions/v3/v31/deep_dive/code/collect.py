"""Collect decisions from each final's own sampled play on AUDIT deals (hand_cap=32 env; A2 reads the derived obs).

usage: python collect.py KIND SEED STEPS   -> $AUDIT_SCRATCH/states_<KIND>_s<SEED>.npz (+ .tabs.pkl)
"""
import sys
import time

import common

kind, seed, steps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t0 = time.time()
m = common.load(kind, seed)
store, masks, names, tabs = common.collect(m, kind, steps, seed)
p = common.save_states(f"states_{kind}_s{seed}", store, masks, names, tabs)
print(p, len(masks), "decisions", len(tabs), "hand", round(time.time() - t0), "s")
