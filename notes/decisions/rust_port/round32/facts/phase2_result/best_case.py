"""Diagnostic (coordinator, after the run; no gate): pooled AUC lower bound per cell under two variants of the
frozen estimator's concordance, on the real Phase 2 outputs: (a) frozen; (b) every non-missing pair concordant (the
ceiling given the observed support; within-unit score ends cost nothing). For the ceiling knowable before launch
(every pair of two allocated units credited, scored or not), use Sol's `sol/check_result.py` (result review, 26 Nov)."""
import sys, json, os
import numpy as np
sys.path.insert(0, "scripts")
import round32_p2_load as L
import round32_p2_estimate as est
M = os.path.expanduser("~/personal_projects/balatro_rl/runs/round32_phase2/mac_b")
R = "notes/decisions/rust_port/round32/results/phase1_result_v2.json.gz"
loaded = L.load(L._json(R), __import__("pathlib").Path("notes/decisions/rust_port/round32/lists/sample.tsv"),
                f"{M}/run", f"{M}/scoring_units.json", f"{M}/dlog.json", prepared_path=f"{M}/units.json",
                ledger_prefix=f"{M}/ledger_prefix.bin")
def run(label):
    e = L.score(loaded)
    cells = e["rules"]["K1"]["cells"]
    print(label, {k: (round(c["auc_pooled"]["lower"], 3) if c["auc_pooled"]["lower"] is not None else None,
                      round(c["auc_pooled"]["upper"], 3) if c["auc_pooled"]["upper"] is not None else None)
                  for k, c in sorted(cells.items())})
run("frozen")
orig = est._conc
est._conc = lambda a, b: np.ones(np.broadcast(a, b).shape)
run("best case (all non-missing pairs concordant)")
est._conc = orig
