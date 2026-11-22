"""Round 30 Stage F Track D: the go-forward gates of facts_plan.md section 4.1 in one machine-readable file.

Reads block_check.json, f1.json, f2.json and f4.json under notes/decisions/rust_port/round30/facts/ and writes
trackD.json there: each gate's value and PASS/FAIL, and whether the Track D gates all hold (the honesty ruling and the
owner's notice are recorded elsewhere and are not Track D's to judge).

    python scripts/round30_trackd.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"


def pf(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def main() -> int:
    blk = json.loads((OUT / "block_check.json").read_text())
    f1 = json.loads((OUT / "f1.json").read_text())
    f2 = json.loads((OUT / "f2.json").read_text())
    f4 = json.loads((OUT / "f4.json").read_text())
    it = f2["items"]
    f2_items = {
        "1": it["1a_no_dc"]["pass"] and it["1b_dc_9"]["pass"] and it["1c_dc_10"]["pass"],
        "2": it["2_redeem"]["pass"],
        "3": it["3_reroll"]["pass"],
        "4": it["4_new_boss"]["pass"],
        "5": all(v["names_function"] for v in f2["lua"].values()),
    }
    gates = {
        "block_check": {"block": blk["block"], "result": blk["verdict"]},
        "f1_validity_1": {"cells": f1["check1"]["cells"], "disagree": f1["check1"]["n_failures"],
                          "result": pf(f1["check1"]["pass"])},
        "f1_validity_2": {"games": f1["check2"]["games"], "visits_checked": f1["check2"]["visits_checked"],
                          "failures": f1["check2"]["n_failures"], "per_ante": f1["check2"]["per_ante"],
                          "result": pf(f1["check2"]["pass"])},
        "f1_validity_3": {"games": f1["check3"]["games"], "failures": f1["check3"]["n_failures"],
                          "result": pf(f1["check3"]["pass"])},
        "candidate_share": {"value": f1["share"]["share"], "dc_deals": f1["share"]["dc_deals"],
                            "deals": f1["share"]["deals"], "threshold": 0.25, "result": pf(f1["share"]["pass"])},
        "f2": {"deal": f2["deal"], **{f"item_{k}": pf(v) for k, v in f2_items.items()},
               "result": pf(all(f2_items.values()))},
        "f4_gate": {"value_points": f4["gate_points"], "a_in_sample": f4["main"]["gate_a_points"],
                    "b_round27": f4["main"]["gate_b_points"], "threshold": 0.3,
                    "predicted_rerolls_per_copy": f4["predicted_rerolls_per_copy"],
                    "result": pf(f4["gate_pass"])},
    }
    track_d = all(g["result"] == "PASS" for g in gates.values())
    doc = {"plan": "notes/decisions/rust_port/round30/facts_plan.md (sha256 "
                   "a3a4c773171c66f6fa008964a60876a0dd85e781b456b2f0004378c0b5d7b545)",
           "gates": gates, "track_d_gates_pass": track_d,
           "not_judged_here": ["the honesty ruling (recorded: Sol r2, Opus r2)", "the owner told in plain words"],
           "f2_item_8_owned_voucher_bit": {
               "status": "not done: a deviation from the brief (descriptive, no gate; the thread decides)",
               "reason": "the shop13c finals are on Linux (jobs/round29/run/runs/jackdaw_0.2.3+scoreapi.597d581/"
                         "shop13c_s{1,2,3}/final.zip, sha256 equal to the Round 29 records' model_sha256), but no "
                         "recorded obs-v2 decision state of these finals exists on Linux (the Round 29 and shop19 "
                         "records hold no observations); building states would mean replaying recorded games, "
                         "outside Stage F's 'no games'"}}
    (OUT / "trackD.json").write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
