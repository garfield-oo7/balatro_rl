"""Tests for c1_readout.py: the real 9-game fixture through the CLI, and hand-made cells that pin each gate line.

    ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/shop26/stageC/readout/test_c1_readout.py
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c1_readout as cr  # noqa: E402

FIX = HERE / "fixtures"
BP, BS = "j_blueprint", "j_brainstorm"
AGENT = {"P": "shop26cp", "O": "shop26co", "OT": "shop26cot"}


# ------------------------------------------------------------------------------------------------ builders
def row(seed, blinds=10, won=0, end=None):
    return {"seed": seed, "blinds": blinds, "won": won, "c_blinds_end": blinds if end is None else end}


def acq(seed, sid, step, b, how="buy", key=BP):
    return {"seed": seed, "sid": sid, "step": step, "blinds_done": b, "how": how, "key": key}


def rem(seed, sid, step, b, how, key=BP):
    return {"seed": seed, "sid": sid, "step": step, "blinds_done": b, "how": how, "key": key, "final": 0}


def ent(seed, sid, step, b, live, key=BP):
    return {"seed": seed, "sid": sid, "step": step, "blinds_done": b, "live": live, "key": key}


def sale(seed, sid, step, b, live, ao1_live, target, ao1_target, key=BP):
    return {"seed": seed, "sid": sid, "step": step, "blinds_done": b, "key": key, "live": live, "ao1_live": ao1_live,
            "target_key": target, "ao1_target_key": ao1_target}


def shard(arm, k, rows, **streams):
    return {"agent": f"{AGENT[arm]}_s{k}+ov2", "arm": "AO1C", "rows": rows,
            **{s: streams.get(s, []) for s in cr.STREAMS}}


def cells_of(*shards):
    return cr.build_cells([("mem", {"results": list(shards)})])


# ------------------------------------------------------------------------------------------------ real fixture
def test_cli_on_the_real_fixture(tmp_path, capsys):
    out_path = tmp_path / "out.json"
    cr.main(["--results", str(FIX / "fixture_c1_results.json"), "--jl-root", str(FIX / "jl"),
             "--probes", str(FIX / "probe_cot_s1.json"), "--out", str(out_path), "--n-boot", "500"])
    text = capsys.readouterr().out
    out = json.loads(out_path.read_text())
    assert text.startswith("shop26 Stage C C1 readouts per frozen prereg 5.1")
    assert "applied by the run thread" in text
    assert out["coverage"]["fixed_sample"] is False and "descriptive only" in out["gate_reading"]
    assert list(out["per_copy"]) == ["P|s1", "O|s1", "OT|s1"]
    p = out["per_copy"]["P|s1"]
    assert (p["games"], p["mean_blinds"], p["wins"]) == (3, round(55 / 3, 6), 0)
    assert all(c["reconcile_ok"] for c in out["per_copy"].values())
    assert all(c["brainstorm"]["acq"] == 1 and c["blueprint"]["acq"] == 0 for c in out["per_copy"].values())
    assert out["games"]["O"]["arm"] == "INCOMPLETE"
    assert out["blinds"]["O-P"]["per_lineage"] == {"s1": round((11 + 16 + 18 - 55) / 3, 6)}
    assert out["exposure"]["runs"]["shop26cot_s1"]["episodes"] == 99
    assert out["probes"][0]["summary"]["blueprint_sale_full"]["median"] == pytest.approx(0.0002011127959354337)


def test_cli_unions_a_plain_and_a_gzipped_shard(tmp_path):
    doc = json.loads((FIX / "fixture_c1_results.json").read_text())
    deals = sorted({int(r["seed"]) for c in doc["results"] for r in c["rows"]})

    def part(keep):
        return {**doc, "results": [{**c, "rows": [r for r in c["rows"] if int(r["seed"]) in keep],
                                    **{s: [x for x in c[s] if int(x["seed"]) in keep] for s in cr.STREAMS}}
                                   for c in doc["results"]]}
    (tmp_path / "a.json").write_text(json.dumps(part(set(deals[:1]))))
    (tmp_path / "b.json.gz").write_bytes(gzip.compress(json.dumps(part(set(deals[1:]))).encode()))
    whole = cr.main(["--results", str(FIX / "fixture_c1_results.json"), "--n-boot", "200"])
    split = cr.main(["--results", str(tmp_path / "a.json"), str(tmp_path / "b.json.gz"), "--n-boot", "200"])
    for k in ("per_copy", "games", "kept", "trace", "opportunity", "blinds", "no_collapse"):
        assert split[k] == whole[k]
    with pytest.raises(SystemExit):
        cr.main(["--results", str(tmp_path / "a.json"), str(tmp_path / "a.json")])


# ------------------------------------------------------------------------------------------------ loading
def test_run_prefix_maps_to_arm_and_lineage():
    assert cr.arm_lineage("shop26co_s3+ov2") == ("O", "s3")
    assert cr.arm_lineage("shop26cot_s1+ov2") == ("OT", "s1")
    assert cr.arm_lineage("shop26cp_s2+ov2") == ("P", "s2")
    with pytest.raises(SystemExit):
        cr.arm_lineage("shop13c_s1+ov2")


def test_shards_union_and_a_repeated_deal_is_refused():
    a = shard("O", 1, [row(1)], c_acq=[acq(1, 5, 3, 0)])
    b = shard("O", 1, [row(2)], c_acq=[acq(2, 5, 3, 0)])
    cells = cells_of(a, b)
    assert cr.copy_readout(cells[("O", "s1")])["games"] == 2
    assert cr.copy_readout(cells[("O", "s1")])["blueprint"]["acq"] == 2
    with pytest.raises(SystemExit):
        cells_of(a, shard("O", 1, [row(1)]))


# ------------------------------------------------------------------------------------------------ (games)
def _games_pair(o_acq, o_live, k="1"):
    """P: 2 games, 1 Blueprint acquisition and 1 live entry; O: 2 games with the given counts."""
    p = shard("P", k, [row(1), row(2)], c_acq=[acq(1, 9, 1, 0)], c_entries=[ent(1, 9, 2, 0, 1), ent(1, 9, 5, 1, 0)])
    o = shard("O", k, [row(1), row(2)], c_acq=[acq(1, 10 + i, 1, 0, how="pick" if i else "buy") for i in range(o_acq)],
              c_entries=[ent(1, 10 + i, 2, 0, 1) for i in range(o_live)])
    return [p, o]


@pytest.mark.parametrize("o_acq,o_live,ok", [(1, 1, False), (2, 1, False), (1, 2, False), (2, 2, True)])
def test_games_line_is_strict_on_both_counts(o_acq, o_live, ok):
    g = cr.games_line(cells_of(*_games_pair(o_acq, o_live)))
    assert g["O"]["lineages"]["s1"]["pass"] is ok


def test_games_arm_line_needs_all_three_lineages():
    two = cells_of(*_games_pair(2, 2, "1"), *_games_pair(2, 2, "2"))
    assert cr.games_line(two)["O"]["arm"] == "INCOMPLETE"
    three = cells_of(*_games_pair(2, 2, "1"), *_games_pair(2, 2, "2"), *_games_pair(2, 2, "3"))
    assert cr.games_line(three)["O"]["arm"] == "PASS"
    mixed = cells_of(*_games_pair(2, 2, "1"), *_games_pair(2, 2, "2"), *_games_pair(1, 2, "3"))
    assert cr.games_line(mixed)["O"]["arm"] == "FAIL"


# ------------------------------------------------------------------------------------------------ (kept)
def _kept_cell(n_acq=30, n_sold=7):
    """`n_acq` Blueprint buys at blinds 3, one per deal: `n_sold` sold at blinds 4 (within one blind), one sold at
    blinds 5 (outside: kept), one forced at blinds 3, one game ending at blinds 4 with it held, the rest kept; 10
    Blueprint entries, 5 live; a Brainstorm sold within one blind that must not count."""
    rows, a, r, s = [], [], [], []
    for d in range(n_acq):
        rows.append(row(d, blinds=4 if d == n_sold + 2 else 10))
        a.append(acq(d, 100 + d, 10, 3))
    for d in range(n_sold):
        r.append(rem(d, 100 + d, 20, 4, "sold"))
        s.append(sale(d, 100 + d, 20, 4, int(d < 2), int(d < 4), "j_a" if d < 5 else "j_b", "j_c"))
    r += [rem(n_sold, 100 + n_sold, 30, 5, "sold"), rem(n_sold + 1, 100 + n_sold + 1, 12, 3, "forced")]
    a.append(acq(0, 900, 10, 3, key=BS))
    r.append(rem(0, 900, 11, 3, "sold", key=BS))
    e = [ent(n_acq - 1 - i, 100 + n_acq - 1 - i, 15, 3, int(i < 5)) for i in range(10)]
    return shard("O", 1, rows, c_acq=a, c_removed=r, c_sales=s, c_entries=e)


def test_kept_line_pass_with_known_classes_and_sale_shares():
    k = cr.kept_line(cells_of(_kept_cell()), "O")
    assert k["acq"] == 30
    assert k["classes"] == {"sold_within": 7, "forced_within": 1, "ended_within": 1, "kept": 21}
    assert k["observed"] == 29
    assert k["sold_within_share"] == round(7 / 30, 6) and k["live_share"] == 0.5
    assert k["verdict"] == "PASS"
    s = k["sales"]
    assert (s["with_sale_row"], s["ao1_live"], s["live"]) == (7, 4, 2)
    assert s["target_keys"] == {"j_a": 5, "j_b": 2} and s["ao1_target_keys"] == {"j_c": 7}


def test_kept_line_fails_above_a_quarter_and_holds_under_30():
    assert cr.kept_line(cells_of(_kept_cell(n_sold=8)), "O")["verdict"] == "FAIL"   # 8/30 > 25%
    assert cr.kept_line(cells_of(_kept_cell(n_acq=29)), "O")["verdict"] == "HOLD: under 30"


def test_kept_line_fails_below_half_live():
    c = _kept_cell()
    c["c_entries"].append(ent(20, 120, 40, 6, 0))   # 5 live of 11
    assert cr.kept_line(cells_of(c), "O")["verdict"] == "FAIL"


# ------------------------------------------------------------------------------------------------ trace
def test_trace_classes():
    rows = [row(d) for d in range(1, 8)]
    a = [acq(d, 10 * d, 10, 2, how="pick" if d == 2 else "buy") for d in range(1, 7)] + [acq(7, 70, 10, 2, how="other")]
    e = [ent(1, 10, 12, 2, 1), ent(2, 20, 12, 2, 0), ent(6, 60, 20, 3, 1)]
    r = [rem(3, 30, 11, 2, "sold"), rem(4, 40, 11, 2, "forced"), rem(6, 60, 15, 2, "sold")]
    t = cr.trace(cells_of(shard("OT", 2, rows, c_acq=a, c_entries=e, c_removed=r))[("OT", "s2")])
    assert t == {"reached_live": 1, "reached_not_live": 1, "sold_first": 2, "forced_first": 1, "game_ended_first": 1}


# ------------------------------------------------------------------------------------------------ opportunity
def _opp_shard(arm, k, n, bought):
    return shard(arm, k, [row(d) for d in range(n)],
                 c_opp=[{"seed": d, "fate": "bought" if d < bought else "lost_exit"} for d in range(n)],
                 c_visits=[{"seed": 0, "seen_sids": "5 6", "eligible_sids": "5", "bought_sids": ""},
                           {"seed": 1, "seen_sids": "7", "eligible_sids": "", "bought_sids": ""}],
                 c_packs=[{"seed": 0, "picked": 1}, {"seed": 1, "picked": 0}])


def test_opportunity_wilson_and_adequacy():
    o = cr.opportunity(cells_of(_opp_shard("P", 1, 10, 5)))
    arm = o["arms"]["P"]
    assert arm["buy_share"] == 0.5 and arm["wilson95"] == pytest.approx([0.236593, 0.763407], abs=1e-6)
    assert arm["status"] == "sparse" and arm["by_lineage"] == {"s1": 10}
    assert arm["fates"]["lost_exit"] == 5
    assert (arm["visits_seen"], arm["visits_eligible"], arm["visits_bought"]) == (2, 1, 0)
    assert (arm["pack_shown"], arm["pack_picked"]) == (2, 1)
    assert cr.opportunity(cells_of(_opp_shard("P", 1, 10, 0)))["arms"]["P"]["wilson95"] == \
        pytest.approx([0.0, 0.277533], abs=1e-6)
    big = cr.opportunity(cells_of(_opp_shard("O", 1, 50, 1), _opp_shard("O", 2, 50, 1)))["arms"]["O"]
    assert big["status"] == "adequate" and big["opportunities"] == 100


# ------------------------------------------------------------------------------------------------ blinds
def _blinds_cells(o_blinds, p_blinds):
    """One O and one P copy per lineage; o_blinds[k][i] / p_blinds[k][i] = blinds on deal i of lineage k."""
    out = []
    for k, (ob, pb) in enumerate(zip(o_blinds, p_blinds), 1):
        out += [shard("O", k, [row(d, b) for d, b in enumerate(ob)]), shard("P", k, [row(d, b) for d, b in enumerate(pb)])]
    return cells_of(*out)


def test_bootstrap_constant_difference_gives_a_point_interval():
    c = cr.contrast(_blinds_cells([[3, 5, 7]] * 3, [[2, 4, 6]] * 3), "O", "P")
    assert c["equal_lineage_mean"] == 1.0 and c["ci95"] == [1.0, 1.0] and c["deals"] == 3


def test_bootstrap_resamples_deals_jointly_across_lineages():
    # per-deal differences: s1 (0, 3), s2 (0, 3), s3 (0, 6); the lineage mean per deal is (0, 4). A joint draw puts a
    # quarter of resamples at each end, so the interval is [0, 4]; independent per-lineage draws reach an end only
    # 1/64 of the time and give about [0.5, 3.5].
    c = cr.contrast(_blinds_cells([[5, 8], [5, 8], [5, 11]], [[5, 5]] * 3), "O", "P")
    assert c["per_lineage"] == {"s1": 1.5, "s2": 1.5, "s3": 3.0}
    assert c["equal_lineage_mean"] == 2.0 and c["ci95"] == [0.0, 4.0]


def test_no_collapse_boundary():
    def cells(o_total):
        return cells_of(shard("P", 1, [row(d, 1) for d in range(100)]),
                        shard("O", 1, [row(d, 1 if d < o_total else 0) for d in range(100)]))
    assert cr.no_collapse(cells(67))["O"]["pass"] is True     # 0.67 - 1.00 = -0.33
    assert cr.no_collapse(cells(66))["O"]["pass"] is False


def test_fixed_sample_only_when_all_nine_copies_hold_both_blocks():
    deals = [*range(971000, 972000), *range(973000, 974000)]
    full = [shard(a, k, [row(d) for d in deals]) for a in cr.ARMS for k in (1, 2, 3)]
    assert cr.coverage(cells_of(*full))["fixed_sample"] is True
    assert cr.coverage(cells_of(*full[:-1]))["fixed_sample"] is False
    extra = full[:-1] + [shard("OT", 3, [row(d) for d in deals + [989000]])]
    assert cr.coverage(cells_of(*extra))["fixed_sample"] is False


# ------------------------------------------------------------------------------------------------ exposure
def test_exposure_totals_and_rates(tmp_path):
    ep = {c: 0 for c in cr.EXPO}
    lines = [{"event": "reset", "deals": ["81"]}, {**ep, "event": "episode_end", "buy_blueprint": 3, "pick_brainstorm": 1,
             "game_held_copier": 1, "truncated": False}, {**ep, "event": "episode_end", "sell_blueprint": 2,
             "game_held_copier": 1, "truncated": True}]
    (tmp_path / "shop26co_s2.jsonl").write_text("\n".join(json.dumps(x) for x in lines))
    (tmp_path / "shop13c_s1.jsonl").write_text(json.dumps({**ep, "event": "episode_end", "buy_blueprint": 50}))
    e = cr.exposure(str(tmp_path))
    assert list(e["runs"]) == ["shop26co_s2"]
    r = e["runs"]["shop26co_s2"]
    assert (r["arm"], r["lineage"], r["episodes"]) == ("O", "s2", 2)
    assert (r["total"]["buy_blueprint"], r["total"]["sell_blueprint"], r["total"]["game_held_copier"],
            r["total"]["truncated"]) == (3, 2, 2, 1)
    assert r["per_100k"]["buy_blueprint"] == 0.3 and r["per_100k"]["game_held_copier"] == 0.2
