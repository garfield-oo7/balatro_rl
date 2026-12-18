"""The No-AO readout's copy-level numbers (notes/decisions/v3/noao_baseline/paired_noao.py) on A2's and v3.0's recorded
wins: A2 against A gives the training-seed differences and interval of ablation_a2/readout.md (+3.9, +2.0, +0.2;
-2.6 to +6.6), and the collapse floor and the outlier flag fire where hypothesis.md says."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("paired_noao", ROOT / "notes/decisions/v3/noao_baseline/paired_noao.py")
pn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pn)

A2 = {1: 133, 2: 149, 3: 126}
A = {1: 94, 2: 129, 3: 124}


def test_seed_differences_reproduce_a2_against_a():
    d = pn.seed_differences(A2, A)
    assert d["points"] == {"s1": 3.9, "s2": 2.0, "s3": 0.2}
    assert (d["mean"], d["sd"], d["t95_df2"]) == (2.03, 1.85, [-2.6, 6.6])


def test_copy_flags():
    assert not any(c["collapse"] or c["outlier"] for c in pn.copy_flags(A2)["per_copy"].values())
    assert pn.copy_flags(A2)["sd_points"] == 1.18
    v30 = pn.copy_flags({1: 66, 2: 118, 3: 65})["per_copy"]          # v3.0: every copy above 63 and the floor
    assert [c["outlier"] for c in v30.values()] == [False, False, False]
    f = pn.copy_flags({1: 32, 2: 140, 3: 130})["per_copy"]
    assert (f["s1"]["collapse"], f["s1"]["outlier"]) == (True, True)
    f = pn.copy_flags({1: 62, 2: 70, 3: 70})["per_copy"]              # below 63
    assert [c["outlier"] for c in f.values()] == [True, False, False]
    f = pn.copy_flags({1: 64, 2: 140, 3: 130})["per_copy"]            # above 63 but below half the others' mean
    assert (f["s1"]["collapse"], f["s1"]["outlier"]) == (False, True)
