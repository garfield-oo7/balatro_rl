"""shop18_check (notes/decisions/rust_port/shop18_plan.md sections 4, 8 and AM1): decision boundaries (gate, verdict,
route), blocks and recording plan, identities, the gate's descriptive readouts, the registry. Synthetic data only."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop18_check as s18  # noqa: E402


def test_names_blocks_and_cells():
    assert s18.RUNS_NEW == ("shop18t", "shop18c", "shop18d")
    assert s18.FRESH == range(920000, 922000) and len(s18.FRESH) == 2000
    assert s18.block_of("fresh") == s18.FRESH and s18.block_of("panel") == range(100000, 100300)
    with pytest.raises(s18.Refused):
        s18.block_of("confirm")
    assert len(s18.all_cells("fresh")) == 9 and len(s18.all_cells("panel")) == 18
    assert s18.cell("shop18t", 1, "AO") == "shop18t_s1+ov2+shopAO" and s18.cell("shop18d", 3, "A") == "shop18d_s3+ov2"
    assert s18.model_path("shop18c", 2).endswith("/shop18c_s2/final.zip")


def test_registry():
    import reevaluate
    rows = {r[0]: r for r in reevaluate.ROWS}
    for run in s18.RUNS_NEW:
        for k in (1, 2, 3):
            r = rows[f"{run}_s{k}+ov2"]
            assert r[1] == s18.model_path(run, k) and r[3]["obs_version"] == "v2"
            assert reevaluate.TRAINED_OBS_VERSION[r[1]] == "v2"
        assert run in reevaluate.MANIFEST_BOUND_RUNS


def test_gate_rule_boundaries():
    t = {1: 0.40, 2: 0.30, 3: 0.25}
    assert s18.gate_rule(t, {1: 0.35, 2: 0.25, 3: 0.20})["met"]                  # exactly +0.05 passes
    r = s18.gate_rule(t, {1: 0.35, 2: 0.25, 3: 0.2001})
    assert not r["met"] and r["pass"] == {"1": True, "2": True, "3": False}
    assert not s18.gate_rule({1: 0.4, 2: 0.4}, {1: 0.1, 2: 0.1, 3: 0.1})["met"]   # a missing copy fails
    assert not s18.gate_rule({1: 0.4, 2: 0.4, 3: None}, {1: 0.1, 2: 0.1, 3: 0.1})["met"]


def test_verdict_boundaries():
    assert s18.verdict(0.01, 0.3, False, [0.1, 0.1, 0.1]) == s18.TNL            # gate first
    assert s18.verdict(0.01, 0.3, True, [0.1, 0.1, 0.1]) == s18.HELPS
    assert s18.verdict(0.0, 0.3, True, [0.1, 0.1, 0.1]) == s18.NMR              # 0 is not above 0
    assert s18.verdict(0.01, 0.3, True, [0.1, 0.1, 0.0]) == s18.NMR             # every copy above 0
    assert s18.verdict(0.01, 0.3, True, [0.1, 0.1]) == s18.NMR                  # three copies
    assert s18.verdict(-0.3, -0.01, True, [-0.1, -0.1, -0.1]) == s18.HURTS
    assert s18.verdict(-0.3, 0.0, True, [-0.1, -0.1, -0.1]) == s18.NMR


def test_route_section8():
    assert s18.route(s18.TNL, 0.5, True) == s18.ROUTE_MONEY_TNL
    assert s18.route(s18.HELPS, 0.1499, True) == s18.ROUTE_SET_ASIDE           # whatever the verdict
    assert s18.route(s18.HURTS, -0.1, True) == s18.ROUTE_SET_ASIDE
    assert s18.route(s18.NMR, 0.14, None) == s18.ROUTE_SET_ASIDE
    assert s18.route(s18.HELPS, 0.15, True) == s18.ROUTE_BASE
    assert s18.route(s18.HELPS, 0.30, False) == s18.ROUTE_PENDING
    assert s18.route(s18.NMR, 0.15, True) == s18.ROUTE_NEW_REASON


def test_decision():
    R = {"primary": {"verdict": s18.HELPS, "lower": 0.02, "upper": 0.25, "gate": {"met": True}}}
    assert s18.decision(R, "clean")["route"] == s18.ROUTE_BASE
    d = s18.decision(R, "pending")
    assert d["verdict"].startswith("HELPS (pending") and d["route"] == s18.ROUTE_PENDING


def test_record_plan():
    assert s18.record_plan("panel", s18.PANEL_DATA) == {"arms": ("A", "AO"), "export_a": True}
    assert s18.record_plan("fresh", s18.DEFAULT_FRESH_DATA) == {"arms": ("AO",), "export_a": False}
    with pytest.raises(s18.Refused):
        s18.record_plan("fresh", s18.PANEL_DATA)


def _idents(same_hash_copy=None):
    out = {}
    for k in (1, 2, 3):
        for i, run in enumerate(s18.RUNS_NEW):
            h = "h1" if same_hash_copy == k else f"h{k}{i}"
            base = {"model_sha256": h, "agent": f"{run}_s{k}+ov2"}
            out[s18.cell(run, k, "A")] = dict(base)
            out[s18.cell(run, k, "AO")] = {**base, "ao": {"x": 1}}
    return out


def test_pair_failures():
    assert s18.pair_failures(_idents(), "panel") == []
    assert s18.pair_failures({k: v for k, v in _idents().items() if "shopAO" in k}, "fresh") == []
    bad = s18.pair_failures(_idents(same_hash_copy=2), "panel")
    assert any("copy 2" in b for b in bad)
    i = _idents()
    i[s18.cell("shop18t", 1, "A")]["lh"] = {}
    assert s18.pair_failures(i, "panel")


def test_structure():
    jobs = [{"agent": s18.agent(run, k), "arm": "AO"} for run in s18.RUNS_NEW for k in (1, 2, 3)]
    cells, bad = s18.structure(jobs, "fresh")
    assert not bad and len(cells) == 9
    assert s18.structure(jobs, "panel")[1]                                     # arm A missing on the panel
    assert s18.structure(jobs + jobs[:1], "fresh")[1]                          # duplicate


def test_gate_descriptives():
    P, D = 0, 1
    types = np.tile(np.array([P, P, D, D, D], dtype=np.int8), (4, 1))
    ratio = np.tile(np.array([0, 0, 0.9, 0.5, 0.1], np.float32), (4, 1))
    data = {"n": 4, "label": np.array([2, 3, 0, 1]), "types": types, "mask": np.ones((4, 5), bool),
            "exact": np.array([True, True, True, False]), "kind": np.array(["searched", "searched", "forced", "searched"]),
            "obs": {"menu_discard_ratio": ratio}}
    g = np.array([2, 2, 0, 3])
    dd = s18.discard_detail(g, data)
    assert dd["chose_discard_on_eligible"] == [2, 2]
    assert dd["exact_when_discarding"] == [1, 2] and dd["top_ratio_rule"] == [1, 2] and dd["model_discard_is_top_ratio"] == [2, 2]
    ks = s18.kind_split(g, data)
    assert ks == {"all": [1, 2], "forced": [1, 1], "searched": [0, 1]}
