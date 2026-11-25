"""Tests for c2o_endpoint.py through its CLI: hand-made valid cells (they pass the frozen `shop26_stage_c.validity`) on
a short deal list inside both C2-O blocks, and one cohort on the prereg's full 2,000-deal list.

    ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/shop26/stageC/readout/test_c2o_endpoint.py
"""
from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c2o_endpoint as ce  # noqa: E402

sc = ce.sc
DEALS = [939000, 939001, 974000, 974001]
BASE = {1: 8, 2: 12, 3: 16}                 # lineage levels differ, so pooling within arm (not cell) changes s^2
OFFSET = (-2, -1, 0, 1, 2)                  # copy offsets in every cell: SS 10 per cell, s^2 = 60 / 24 = 2.5
SE_HAND = math.sqrt(2 * 2.5 / 15)           # sqrt(1/3)
T975_24 = 2.063898561628021                 # t_0.975,24 (tables; and numeric integration of the t density)
T80_24 = 0.8568555                          # t_0.80,24 (numeric integration of the t density; tables 0.857)


# ------------------------------------------------------------------------------------------------ builders
def cell(arm, k, slot, blinds, agent=None):
    """A valid AO1C cell: `blinds` = {deal: blinds}; every stream present, one game end and one beaten-blind row per
    blind, steps and AO and Blueprint counts reconciled."""
    rows, ends, beaten = [], [], []
    for d, b in blinds.items():
        won = int(b == 24)
        rows.append({"seed": d, "blinds": b, "won": won, "c_blinds_end": b, "masked_taken": 0, "dead_end": 0,
                     "steps": 40, "engine_steps": 40, "agent_steps": 40, "rule_swaps": 0, "ao_firings": 0,
                     "ao_changing_firings": 0, "ao_swaps": 0, "c_bp_acquired": 0, "c_bp_sold": 0, "c_bp_entries": 0,
                     "c_bp_live_entries": 0, "c_opportunity": 0, "c_opportunity_fate": ""})
        ends.append({"seed": d, "outcome": "won" if won else "lost", "steps": 40})
        beaten += [{"seed": d, "outcome": "beaten"}] * b
    c = {"agent": agent or f"shop26c2{arm.lower()}{slot}_s{k}+ov2", "arm": "AO1C", "rows": rows,
         **{s: [] for s in sc.VALIDITY_STREAMS}}
    c["game_end"], c["blinds"] = ends, beaten
    return c


def cohort_cells(shift=lambda k, d: 0, deals=DEALS, value=None):
    """The 30 required copies: P copy (K, i) plays BASE[K] + OFFSET[i-1] on every deal, O copy adds shift(K, deal)."""
    out = []
    for k in (1, 2, 3):
        for slot in range(1, 6):
            for arm in ("P", "O"):
                v = value or (lambda a, k, s, d: BASE[k] + OFFSET[s - 1] + (shift(k, d) if a == "O" else 0))
                out.append(cell(arm, k, slot, {d: v(arm, k, slot, d) for d in deals}))
    return out


def write(tmp_path, cells, name="r.json", stage="C2O"):
    p = tmp_path / name
    raw = json.dumps({"stage_c": {"stage": stage}, "results": cells}).encode()
    p.write_bytes(gzip.compress(raw) if name.endswith(".gz") else raw)
    return str(p)


def run(tmp_path, cells, deals=DEALS):
    out = tmp_path / "out.json"
    ce.main(["--results", write(tmp_path, cells), "--out", str(out), "--n-boot", "400"], deals=deals)
    return json.loads(out.read_text())


def test_builder_cell_is_valid_and_a_broken_one_is_not():
    c = cell("O", 1, 1, {939000: 10, 939001: 24})
    assert sc.validity(c) == []
    c["rows"][0]["dead_end"] = 1
    assert sc.validity(c)


# ------------------------------------------------------------------------------------------------ Student t
@pytest.mark.parametrize("t,df,p", [(2.063899, 24, 0.05), (2.796940, 24, 0.01), (1.710882, 24, 0.10),
                                    (1.0, 1, 0.5), (2.228139, 10, 0.05), (0.0, 24, 1.0)])
def test_student_t_two_sided_p_matches_tables(t, df, p):
    assert ce.t_p2(t, df) == pytest.approx(p, abs=2e-6)


def test_student_t_quantiles_match_tables():
    assert ce.t_ppf(0.975, 24) == pytest.approx(T975_24, abs=1e-6)
    assert ce.t_ppf(0.80, 24) == pytest.approx(T80_24, abs=1e-6)


# ------------------------------------------------------------------------------------------------ primary
def test_hand_worked_helps(tmp_path, capsys):
    shifts = {1: 1, 2: 1, 3: 2}
    out = run(tmp_path, cohort_cells(lambda k, d: shifts[k]))
    text = capsys.readouterr().out
    pr = out["primary"]
    assert text.startswith(ce.HEADER)
    assert out["cohort"]["complete"] and out["deal_list"]["is_prereg_list"] is False
    assert pr["d_K"] == {"s1": 1.0, "s2": 1.0, "s3": 2.0}
    assert pr["B_O"] == pytest.approx(4 / 3)
    assert (pr["df"], pr["pooled_var"]) == (24, pytest.approx(2.5))
    assert pr["SE"] == pytest.approx(SE_HAND)
    assert pr["t"] == pytest.approx((4 / 3) / SE_HAND)
    assert 0.02 < pr["p"] < 0.05                  # t 2.309 lies between t_.975 (2.064) and t_.99 (2.492) at 24 df
    assert pr["ci95"] == pytest.approx([4 / 3 - T975_24 * SE_HAND, 4 / 3 + T975_24 * SE_HAND], abs=1e-6)
    assert pr["verdict"] == "HELPS" and pr["family_p"] == pr["p"]
    assert "VERDICT: HELPS" in text
    assert pr["pooled_copy_sd"] == pytest.approx(math.sqrt(2.5))
    assert pr["mdd80"] == pytest.approx((T975_24 + T80_24) * SE_HAND, abs=1e-6)


def test_hurts_when_o_is_lower(tmp_path):
    shifts = {1: -1, 2: -1, 3: -2}
    pr = run(tmp_path, cohort_cells(lambda k, d: shifts[k]))["primary"]
    assert pr["B_O"] == pytest.approx(-4 / 3) and pr["verdict"] == "HURTS"


@pytest.mark.parametrize("o_extra,verdict", [(5, "HELPS"), (2, "UNRESOLVED (no significant difference)")])
def test_boundary_around_the_critical_value(tmp_path, o_extra, verdict):
    # O = P + 1 on every deal, plus o_extra blinds on deal 939000 in every lineage-3 O copy: d_3 = 1 + o_extra / 4,
    # B_O = 1 + o_extra / 12, s^2 unchanged; critical |B_O| = 2.064 x SE = 1.192: 1.417 helps, 1.167 (p 0.055) does not
    pr = run(tmp_path, cohort_cells(lambda k, d: 1 + (o_extra if (k == 3 and d == 939000) else 0)))["primary"]
    assert pr["B_O"] == pytest.approx(1 + o_extra / 12)
    assert pr["SE"] == pytest.approx(SE_HAND)
    assert pr["verdict"] == verdict
    assert (pr["p"] < 0.05) == (verdict == "HELPS")


def test_no_ordinary_block_guard_on_hurts(tmp_path):
    # B_O significantly negative while the 939xxx block's estimate is positive: C2-O still says HURTS
    out = run(tmp_path, cohort_cells(lambda k, d: 1 if d < 940000 else -4))
    assert out["descriptive"]["per_block"]["939000-939999"]["B_O"] == pytest.approx(1.0)
    assert out["primary"]["B_O"] == pytest.approx(-1.5) and out["primary"]["verdict"] == "HURTS"


# ------------------------------------------------------------------------------------------------ descriptive
def test_descriptive_lines(tmp_path):
    out = run(tmp_path, cohort_cells(lambda k, d: 2 if d < 940000 else 0))
    ds, pr = out["descriptive"], out["primary"]
    assert pr["B_O"] == pytest.approx(1.0)
    assert ds["per_block"]["939000-939999"]["B_O"] == pytest.approx(2.0)
    assert ds["per_block"]["974000-974999"]["B_O"] == pytest.approx(0.0)
    w = ds["unequal_variance"]                    # equal cell variances: Welch reduces to the pooled test
    assert w["df"] == pytest.approx(24) and w["SE"] == pytest.approx(pr["SE"]) and w["p"] == pytest.approx(pr["p"])
    b = ds["deal_only"]
    assert b["deals"] == 4 and b["B_O"] == pytest.approx(1.0) and 0.0 <= b["ci95"][0] <= b["ci95"][1] <= 2.0
    assert ds["per_copy"]["O|1|1"]["mean_blinds"] == pytest.approx(BASE[1] - 2 + 1)
    assert ds["per_copy"]["O|1|1"]["ppo_seed"] == sc.seed_slots()[("O", 1, 1)]
    assert ds["per_cell"]["P|s2"] == {"copies": 5, "mean": 12.0, "sd": pytest.approx(math.sqrt(2.5))}
    assert ds["wins"]["P"] == {"wins": 0, "games": 60, "rate": 0.0}


def test_welch_differs_when_cell_variances_differ(tmp_path):
    def value(a, k, s, d):
        spread = 3 if (a, k) == ("O", 1) else 1
        return BASE[k] + spread * OFFSET[s - 1] + (1 if a == "O" else 0)
    out = run(tmp_path, cohort_cells(value=value))
    w, pr = out["descriptive"]["unequal_variance"], out["primary"]
    # cell variances 22.5 (O s1) and 2.5 (the other five): pooled 6.667; Welch-Satterthwaite df falls below 24
    assert pr["pooled_var"] == pytest.approx((22.5 + 5 * 2.5) / 6)
    v = [22.5 / 45] + [2.5 / 45] * 5
    assert w["SE"] == pytest.approx(math.sqrt(sum(v)))
    assert w["df"] == pytest.approx(sum(v) ** 2 / sum(x * x / 4 for x in v))
    assert w["df"] < 24


def test_wins_are_counted_per_arm(tmp_path):
    def value(a, k, s, d):
        return 24 if (a, k, s, d) in {("O", 2, 3, 939000), ("O", 3, 5, 974001), ("P", 1, 1, 939001)} else 10
    ds = run(tmp_path, cohort_cells(value=value))["descriptive"]
    assert ds["wins"]["O"]["wins"] == 2 and ds["wins"]["P"]["wins"] == 1
    assert ds["wins"]["O"]["rate"] == pytest.approx(2 / 60)
    assert ds["per_copy"]["O|2|3"]["wins"] == 1


# ------------------------------------------------------------------------------------------------ full cohort rule
def huge():
    return cohort_cells(lambda k, d: 6)


def test_the_untouched_huge_cohort_helps(tmp_path):
    assert run(tmp_path, huge())["primary"]["verdict"] == "HELPS"


@pytest.mark.parametrize("break_it,reason", [
    (lambda cs: cs.pop(7), "missing"),
    (lambda cs: cs.__setitem__(3, cell("O", 1, 2, {d: 11 for d in DEALS[:3]})), "deals of the list missing"),
    (lambda cs: cs[4]["rows"][0].update(masked_taken=1), "invalid"),
])
def test_incomplete_cohort_has_no_confirmatory_reading(tmp_path, capsys, break_it, reason):
    cs = huge()
    break_it(cs)
    out = run(tmp_path, cs)
    text = capsys.readouterr().out
    assert out["primary"] == {"verdict": ce.NO_READING, "family_p": 1.0}
    assert not out["cohort"]["complete"] and any(reason in r for r in out["cohort"]["reasons"])
    s = out["survivors_descriptive"]
    assert s["B_O"] == pytest.approx(6.0, abs=0.1) and s["p"] < 1e-6   # a huge survivor effect, labelled descriptive
    assert f"VERDICT: {ce.NO_READING}" in text and "DESCRIPTIVE ONLY" in text


def test_extra_deal_has_no_confirmatory_reading(tmp_path):
    cs = huge()
    cs[0] = cell("P", 1, 1, {d: 6 for d in [*DEALS, 939500]})
    out = run(tmp_path, cs)
    assert out["primary"]["verdict"] == ce.NO_READING
    assert any("outside the list" in r for r in out["cohort"]["reasons"])
    assert out["cohort"]["survivors"] == 29 and out["descriptive"]["per_copy"]["P|1|1"]["survivor"] is False


def test_a_partial_shard_of_one_lineage(tmp_path, capsys):
    out = run(tmp_path, [c for c in huge() if c["agent"].endswith("_s1+ov2")])
    assert out["primary"]["verdict"] == ce.NO_READING and len(out["cohort"]["reasons"]) == 20
    s = out["survivors_descriptive"]
    assert s["lineages"] == ["s1"] and s["B_O"] == pytest.approx(6.0) and s["df"] == 8
    assert "DESCRIPTIVE ONLY" in capsys.readouterr().out


def test_missing_copy_named_and_survivors_exclude_it(tmp_path):
    cs = [c for c in huge() if c["agent"] != "shop26c2o3_s2+ov2"]
    out = run(tmp_path, cs)
    assert out["cohort"]["reasons"] == ["O|2|3: missing"]
    assert out["survivors_descriptive"]["df"] == 23


@pytest.mark.parametrize("agent", ["shop26c2ot1_s1+ov2", "shop26c2o6_s1+ov2", "shop26c2p10_s2+ov2",
                                   "shop26c2o10_s1+ov2", "shop26co_s1+ov2", "shop26c2o1_s4+ov2"])
def test_cells_outside_the_cohort_are_refused(tmp_path, agent):
    cs = huge() + [cell("O", 1, 1, {d: 9 for d in DEALS}, agent=agent)]
    with pytest.raises(SystemExit, match="not a C2-O cohort copy"):
        run(tmp_path, cs)


def test_other_evaluation_arm_is_refused(tmp_path):
    cs = huge()
    cs[0]["arm"] = "AO1SC"
    with pytest.raises(SystemExit, match="not AO1C"):
        run(tmp_path, cs)


def test_slot_and_arm_parsing(tmp_path):
    # o1 is slot 1 of O and p1 slot 1 of P; giving only O's lineage-1 slot-1 copy a different value moves only it
    cs = cohort_cells()
    for c in cs:
        if c["agent"] == "shop26c2o1_s1+ov2":
            c.update(cell("O", 1, 1, {d: 30 for d in DEALS}))
    pc = run(tmp_path, cs)["descriptive"]["per_copy"]
    assert pc["O|1|1"]["mean_blinds"] == 30 and pc["P|1|1"]["mean_blinds"] == BASE[1] - 2
    assert pc["O|1|5"]["agent"] == "shop26c2o5_s1+ov2"


# ------------------------------------------------------------------------------------------------ shards
def test_shards_union_plain_and_gzip(tmp_path):
    cs = cohort_cells(lambda k, d: 2)
    one = run(tmp_path, cs)

    def part(keep):
        return [cell(c["agent"][8].upper(), 0, 0, {r["seed"]: r["blinds"] for r in c["rows"] if r["seed"] in keep},
                     agent=c["agent"]) for c in cs]
    out = tmp_path / "split.json"
    ce.main(["--results", write(tmp_path, part(DEALS[:2]), "a.json"), write(tmp_path, part(DEALS[2:]), "b.json.gz"),
             "--out", str(out), "--n-boot", "400"], deals=DEALS)
    two = json.loads(out.read_text())
    assert two["cohort"]["complete"] and two["primary"] == one["primary"]


def test_duplicate_deal_across_shards_is_refused(tmp_path):
    cs = cohort_cells()
    with pytest.raises(SystemExit, match="twice"):
        ce.main(["--results", write(tmp_path, cs, "a.json"), write(tmp_path, cs[:1], "b.json")], deals=DEALS)


# ------------------------------------------------------------------------------------------------ the real list
def test_full_prereg_deal_list(tmp_path):
    rng = np.random.default_rng(7)
    deals = sc.C2O_LIST
    data = {}
    cs = []
    for k in (1, 2, 3):
        for slot in range(1, 6):
            for arm in ("P", "O"):
                b = rng.integers(0, 4, size=len(deals)) + (1 if arm == "O" and k == 2 else 0)
                data[(arm, k, slot)] = b.mean()
                cs.append(cell(arm, k, slot, dict(zip(deals, b.tolist()))))
    p = tmp_path / "full.json.gz"
    p.write_bytes(gzip.compress(json.dumps({"stage_c": {"stage": "C2O"}, "results": cs}).encode()))
    out_path = tmp_path / "out.json"
    ce.main(["--results", str(p), "--out", str(out_path), "--n-boot", "200"])
    out = json.loads(out_path.read_text())
    assert out["deal_list"] == {"n": 2000, "first": 939000, "last": 974999, "is_prereg_list": True}
    assert out["cohort"]["complete"] and out["cohort"]["deals_per_copy"] == 2000
    cells = {(a, k): [data[(a, k, s)] for s in range(1, 6)] for a in ("P", "O") for k in (1, 2, 3)}
    d = [np.mean(cells[("O", k)]) - np.mean(cells[("P", k)]) for k in (1, 2, 3)]
    s2 = sum(((np.array(v) - np.mean(v)) ** 2).sum() for v in cells.values()) / 24
    pr = out["primary"]
    assert pr["B_O"] == pytest.approx(np.mean(d)) and pr["SE"] == pytest.approx(math.sqrt(2 * s2 / 15))
    assert pr["verdict"] == "HELPS"               # O s2 is one blind higher: B_O about 1/3 with tiny copy spread
    blocks = out["descriptive"]["per_block"]
    assert np.mean([v["B_O"] for v in blocks.values()]) == pytest.approx(pr["B_O"])
    assert out["descriptive"]["deal_only"]["deals"] == 2000
