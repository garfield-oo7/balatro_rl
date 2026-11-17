"""Stage 0 (ix): per-visit board counts and costs, Python measured vs Rust estimated from measured primitives
(ix/rust_costs.txt: from_dict 2.0 ms, clone 9 us, preview 17 us; (v) refill 29 us per hand). Stage 2 hands are costed
as one re-edit load (2.0 ms) + previews on clones + one real play (assumed 0.1 ms), plus one load per round end.
Usage: cost_table.py visits_C.json [visits_C2.json]"""
import json, sys, statistics as S
FD, CL, PV, RF, STEP = 2.0e-3, 9e-6, 17e-6, 29e-6, 1e-4
for path in sys.argv[1:]:
    d = json.load(open(path)); B = d["boards"]; per = {}
    for b in B:
        v = per.setdefault(b["visit"], {"boards": 0, "previews": 0, "py": 0.0, "rs_all_load": 0.0, "rs_refill": 0.0, "hands": 0, "refill_hands": 0})
        v["boards"] += 1; v["previews"] += b["previews"]; v["py"] += b["py_s"]; v["hands"] += b["hands"]; v["refill_hands"] += b["refill_hands"]
        pv = b["previews"] * (CL + PV)
        if b["stage"] == 1:
            v["rs_all_load"] += b["hands"] * FD + pv
            v["rs_refill"] += b["refill_hands"] * RF + (b["hands"] - b["refill_hands"]) * FD + pv
        else:
            pv = b["hands"] * 4.4 * (CL + PV)   # BoardSequence scores combos via score_hand directly; arm C measured 4.4 combos per hand
            rounds = b["hands"] / 3
            c = b["hands"] * (FD + STEP) + rounds * FD + pv
            v["rs_all_load"] += c; v["rs_refill"] += c
    vs = list(per.values()); n = len(vs)
    tot = lambda k: sum(v[k] for v in vs)
    print(f"{d['arm']}: {d['visits']} visits ({n} with valuation boards), seeds {d['seeds']}")
    print(f"  boards per visit: mean {S.mean(v['boards'] for v in vs):.1f}, median {S.median(v['boards'] for v in vs)}, max {max(v['boards'] for v in vs)}")
    print(f"  hands per visit {tot('hands') / n:.0f}, previews per visit {tot('previews') / n:.0f}, refill-eligible hands {tot('refill_hands') / max(1, tot('hands')):.0%}")
    print(f"  seconds per visit: Python {tot('py') / n:.3f} | Rust est. every hand loaded {tot('rs_all_load') / n:.3f} | Rust est. with refill {tot('rs_refill') / n:.3f}")
