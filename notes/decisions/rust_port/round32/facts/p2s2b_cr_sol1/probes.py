"""Named red probes for the Round 32 stage 2b Sol review. Run from the repository root."""
import argparse
import copy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]

import test_round32_p2_load as lf
import test_round32_p2_stage2b as sf
import round32_p2_estimate as estimator
import round32_p2_table as rule_table


def run(world):
    out, allocation, phase1 = world.build()
    vouchers = world.voucher_map(out) if world.vouchers is not None else None
    return estimator.estimate(out, allocation, phase1, vouchers)


def unpaired_support():
    world = sf.World()
    target = "A8-Boss"
    world.add("K1", "loss", 1, range(100, 109), target, 2, sf.draws(0, 4))
    world.add("K1", "clear", 1, range(200, 210), target, 1, sf.draws(4, 4))
    world.add("K2", "loss", 1, [300], target, 1, sf.draws(0, 0))
    rule = run(world)["rules"]["K1"]
    cell = rule["cells"][target]
    assert rule["status"] != "passes", (rule["status"], cell["support"])
    assert not cell["validated"]
    assert cell["support"]["pooled_observed"]["loss"] == 9


def validation_drop_pass():
    world = sf.World()
    world.add("K1", "loss", 1, range(100, 112), "A8-Boss", 1, sf.draws(0, 4))
    world.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    world.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(3, 0))
    clears = world.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    full = run(world)["rules"]["K1"]
    assert full["cells"]["A8-Small"]["validated"] and full["status"] == "unresolved"
    world.refused[clears[0].key] = "reconstruction gap"
    refused = run(world)["rules"]["K1"]
    assert not refused["cells"]["A8-Small"]["validated"]
    assert refused["status"] != "passes", (full["E"]["main"], refused["E"]["main"])


def pooled_case(n_clear, treatment=0):
    world = sf.World()
    target = "A8-Boss"
    world.add("K1", "loss", 1, range(100, 112), target, 1, sf.draws(0, treatment))
    world.add("K1", "clear", 1, range(200, 200 + n_clear), target, 1, sf.draws(4, 4))
    world.add("K2", "loss", 1, [300], target, 1, sf.draws(0, 0))
    [gap] = world.add("K2", "clear", 1, [400], target, 1)
    world.refused[gap.key] = "reconstruction gap"
    return run(world)["rules"]["K1"]


def pooled_reason():
    rule = pooled_case(9)
    assert rule["coverage"]["validation"]["open"]
    assert rule["coverage"]["validation"]["causes"].get("reconstruction gap") == 1.0, rule["reason"]
    assert "pooled" in rule["reason"] and "support" in rule["reason"], rule["reason"]


def pooled_e_floor():
    rule = pooled_case(9, treatment=4)
    assert rule["coverage"]["E floor"]["open"]
    assert rule["coverage"]["E floor"]["causes"].get("reconstruction gap") == 1.0, rule["reason"]
    assert rule["status"] == "unresolved"


def fixed_auc_mass():
    rule = pooled_case(10)
    assert rule["cells"]["A8-Boss"]["validated"]
    assert not rule["coverage"]["validation"]["open"]
    assert rule["coverage"]["validation"]["causes"].get("reconstruction gap") == 1.0, rule["coverage"]


def ignores_descriptor():
    out, allocation, phase1 = sf.base_world().build()
    baseline = estimator.estimate(out, allocation, phase1)
    for row in out["units"]:
        row["descriptor"]["token"] = "unused-descriptor-field"
    assert estimator.estimate(out, allocation, phase1) == baseline


def net_point():
    result = run(sf._harm_world())["rules"]["K1"]
    expected = result["E"]["main"]["estimate"] - result["W"]["bound"] - result["harm"]["estimate"]
    assert result["net"].get("estimate") == expected, (expected, result["net"])


def voucher_unknown():
    world = sf.World()
    losses = world.add("K11", "loss", 1, range(100, 112), "A8-Boss", 1, sf.draws(0, 4))
    world.add("K11", "clear", 1, range(200, 212), "A8-Boss", 1, sf.draws(4, 4))
    world.vouchers = {unit.key: "v_seed_money" for unit in losses}
    report = run(world)["rules"]["K11"]["vouchers"]
    assert "unknown" in report["keys"], report


def cash_caveat_scope():
    world = sf.World()
    losses = world.add("K11", "loss", 1, range(100, 112), "A8-Boss", 1, sf.draws(0, 4), sf.draws(0, 0))
    world.add("K11", "clear", 1, range(200, 212), "A8-Boss", 1, sf.draws(4, 4))
    world.vouchers = {unit.key: "v_seed_money" for unit in losses}
    rule = run(world)["rules"]["K11"]
    assert rule["reason"].startswith("direction mismatch"), rule["reason"]
    assert "cash caveat" not in rule["reason"], rule["reason"]


def wrong_worker_host():
    out, allocation, phase1 = sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    out["timing"] = {
        "host": "launch-mac",
        "worker_count": 2,
        "workers": [{"status": "ok", "mode": "run", "unit": name, "host": "foreign-host", "active_seconds": 64.0}
                    for name in out["exit"]["finished"]],
    }
    cost = estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
    assert cost["subtotal"] is None, cost


def markdown_data():
    markdown, rows = rule_table.table(run(sf._roster_world()))
    late = next(row for row in rows if row["rule"] == "K1" and row["window"] == "late")
    assert late["E_undiscounted"] != late["E_main"]
    labels = ("Scored-only", "Undiscounted", "Heavier", "Pooled observed support", "Winner unknown mass")
    missing = [label for label in labels if label.lower() not in markdown.lower()]
    assert not missing, missing


def expect_reject(case):
    try:
        case.load()
    except ValueError:
        return
    raise AssertionError("loader accepted the inconsistent artifact")


def missing_exit_list(case):
    case.edit_json(case.out / "exit.json", lambda exit_doc: exit_doc.pop("missing"))
    expect_reject(case)


def wrong_exit_list_type(case):
    case.edit_json(case.out / "exit.json", lambda exit_doc: exit_doc.update(missing={}))
    expect_reject(case)


def bogus_shortfall(case):
    case.edit_json(case.tmp / "dlog.json", lambda log: log.update(shortfall="false"))
    expect_reject(case)


def inconsistent_shortfall(case):
    case.edit_json(case.tmp / "dlog.json", lambda log: log.update(shortfall=True))
    expect_reject(case)


def absent_implementation(case):
    case.dlog["implementation"] = None
    case.dlog["receipt"]["implementation"] = None
    case.dlog["receipt_sha256"] = lf.rc.sha(case.dlog["receipt"])
    case.write()
    case.edit_json(case.out / "binding.json", lambda binding: binding.update(implementation=None))
    expect_reject(case)


def wrong_receipt_digest(case):
    names = [row["unit"] for row in case.rows if row["ok"]][:20]
    receipt = case.dlog["receipt"]
    receipt.update(complete=True, D=32, banks=["A", "B"], workers=2, units=names,
                   active_seconds=dict.fromkeys(names, 1.0), sum_active_seconds=len(names), wall_seconds=1.0)
    case.dlog["receipt_sha256"] = lf.rc.sha(receipt)
    receipt["wall_seconds"] = 2.0
    case.write()
    expect_reject(case)


def foreign_pair_token(case):
    case.edit_unit(lambda doc: doc["pairs"]["A"][0].update(token="foreign"))
    expect_reject(case)


def incomplete_cell_records(case):
    def empty(doc):
        for pairs in doc["pairs"].values():
            for pair in pairs:
                for arm in ("control", "treatment"):
                    pair[arm]["results"] = {}
    case.edit_unit(empty)
    expect_reject(case)


def incomplete_arm_flags(case):
    case.edit_unit(lambda doc: doc["pairs"]["A"][0]["treatment"].pop("flags"))
    expect_reject(case)


def wrong_document_cells(case):
    case.edit_unit(lambda doc: doc.update(cells=["A1-Boss"]))
    expect_reject(case)


def optional_keys(case):
    expected = {row["unit"]: row["units"] for row in case.rows}
    for row in case.rows:
        row.pop("units")
    ordered = lf.dispatch._ordered(copy.deepcopy(case.rows))
    case.dlog["units_sha256"] = lf.rc.sha(ordered)
    case.write()
    loaded = case.load()
    assert {row["unit"]: row["units"] for row in loaded["out"]["units"]} == expected


def sample_unbound(case):
    game = {"copy": 1, "deal": 999999}
    sample = {"copy": "1", "deal": "999999", "won": "1", "end_cell": "", "design_weight": "1"}
    case.sample.append(sample)
    row = case.result["table"][0]["windows"][0]
    row["winners"]["possible"].append([game["copy"], game["deal"]])
    # Give the synthetic result a pinned sample, as the real Phase 1 result has.
    import csv
    import hashlib
    from io import StringIO

    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(sample), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(case.sample)
    case.result["inputs"]["lists"] = {"sample": hashlib.sha256(stream.getvalue().encode()).hexdigest()}
    del case.result["digest"]
    case.result["digest"] = lf.p1.sha(case.result)
    case.roster.write_text(f"Frozen result digest `{case.result['digest']}`.\n")
    assert case.load()["phase1"]["weights"]["1:999999"] == 1.0
    sample["design_weight"] = "20"
    expect_reject(case)


EST = (unpaired_support, validation_drop_pass, pooled_reason, pooled_e_floor, fixed_auc_mass, ignores_descriptor, net_point, voucher_unknown,
       cash_caveat_scope, wrong_worker_host, markdown_data)
LOAD = (missing_exit_list, wrong_exit_list_type, bogus_shortfall, inconsistent_shortfall, absent_implementation,
        wrong_receipt_digest, foreign_pair_token, incomplete_cell_records, incomplete_arm_flags,
        wrong_document_cells, optional_keys, sample_unbound)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    probes = {probe.__name__: probe for probe in EST + LOAD}
    parser.add_argument("probe", choices=probes)
    name = parser.parse_args().probe
    probe = probes[name]
    if probe in EST:
        probe()
    else:
        jobs = ROOT / "jobs/p2s2b_cr_sol1"
        jobs.mkdir(parents=True, exist_ok=True)
        probe(lf.Case(Path(tempfile.mkdtemp(prefix=name + "-", dir=jobs))))


if __name__ == "__main__":
    main()
