"""Round 32 stage 2b review probes. Use synthetic fixtures under jobs/p2s2b_cr_sol2."""
import argparse
import copy
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
JOBS = ROOT / "jobs/p2s2b_cr_sol2"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("round_one", HERE.parent / "p2s2b_cr_sol1/probes.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

import test_round32_p2_stage2a as a
import test_round32_p2_stage2a_r1 as a1

lf, sf, run = old.lf, old.sf, old.run
rc, p1, alloc, dispatch, loader = lf.rc, lf.p1, lf.alloc, lf.dispatch, lf.L
dlogmod = loader.dlogmod

_blocked = None


def firewall(event, args):
    if event not in {"open", "os.listdir", "os.scandir"} or not args or not isinstance(args[0], (str, bytes, Path)):
        return
    import os
    p = Path(os.fsdecode(args[0])).resolve()
    forbidden = (ROOT / "runs/round32_phase1", ROOT / "runs/round32_phase2", Path("/tmp"))
    if any(p.is_relative_to(parent) for parent in forbidden) or (_blocked and p.is_relative_to(_blocked)):
        raise AssertionError(f"unexpected file access: {p}")


def legacy():
    for probe in old.EST + old.LOAD:
        if probe in old.EST:
            fn = probe
        else:
            fn = lambda: probe(lf.Case(Path(tempfile.mkdtemp(prefix=probe.__name__ + "-", dir=JOBS))))
        try:
            fn()
        except Exception as e:
            print(f"{probe.__name__}: FAIL {type(e).__name__}: {e}")
        else:
            print(f"{probe.__name__}: PASS")


def rejects(fn):
    try:
        fn()
    except ValueError as e:
        print(f"refused: {e}")
        return
    raise AssertionError("loader accepted inconsistent evidence")


def read(p):
    return json.loads(p.read_text())


def write(p, doc):
    p.write_text(json.dumps(doc))


def sync(g, log):
    binding = read(g.out / "binding.json")
    binding["d_log"] = log
    binding["cap_seconds"] = log["cap_seconds"]
    binding["units"] = log["units_sha256"]
    binding["implementation"] = log["implementation"]
    write(g.out / "binding.json", binding)
    write(g.log, log)


def genuine(*, shrink=False, shortfall=False, no_prepared=False):
    """Time through main and write the D log with the frozen producer. Publish through main."""
    tmp = Path(tempfile.mkdtemp(prefix="fixture-", dir=JOBS))
    launch = tmp / "launch"
    launch.mkdir()
    ledger, timing = launch / "ledger.jsonl", launch / "timing"
    n = 11 if shrink else 1
    games = lf._games("K2", 500000, n, 23)
    sample = [{"copy": str(g["copy"]), "deal": str(g["deal"]), "won": "0", "end_cell": "A8_Boss",
               "design_weight": "1"} for g in games]
    conv = lf._conv()
    samples = loader._tsv(sample)
    import hashlib
    result = {"schema": p1.SCHEMA, "inputs": {"conversion_sha256": p1.sha(conv),
              "lists": {"sample": hashlib.sha256(samples).hexdigest()}},
              "table": [{"rule": "K2", "coverage_ledger": [],
                         "windows": [{"window": "late", "roster": True, "games": games,
                                      "winners": {"certain": [], "possible": []}}]}]}
    result["digest"] = p1.sha(result)
    roster = tmp / "roster.md"
    roster.write_text(f"result digest `{result['digest']}`\n")
    frames = alloc.frames(result, sample)
    full = alloc.allocate(frames)

    def rows_of(allocation):
        rows = a1._unit_rows(allocation)
        if no_prepared:
            for row in rows:
                row.update(ok=False, public=None, descriptor=None, reason="reconstruction gap")
        return rows

    manifest = rows_of(full)
    prepared, scoring, log, out = (tmp / s for s in ("prepared.json", "scoring.json", "dlog.json", "OUT"))
    write(prepared, manifest)
    cap = 44.0 if shrink else 40.0 if shortfall else 45.0
    receipt = None if no_prepared else a._exact_timing(manifest, ledger, timing, wall=20.0, cap=cap)
    dl = dlogmod.write_dlog(receipt, ledger, full, frames=frames, units=manifest, units_of=rows_of, cap_seconds=cap,
                           workers=1, out=log, units_out=scoring)
    g = SimpleNamespace(tmp=tmp, launch=launch, frames=frames, rows_of=rows_of, result=result, samples=samples,
                        roster=roster, conv=conv, prepared=prepared, scoring=scoring, log=log, out=out, dlog=dl)
    if shortfall or no_prepared:
        assert dl["shortfall"] and not scoring.exists() and not out.exists()
        return g
    assert dl["loss_cap"] == (10 if shrink else 600) and dl["D"] == 32, dl

    def run_one(mode, todo, D, workers, limit, roots, actual_out, actual_ledger, done, **kw):
        assert mode == "run" and done(todo[0], a1._worker_out(a1.TOKEN, D))
        return ("capped" if shrink else "complete"), {}

    with patch.object(dispatch, "_launch", run_one):
        dispatch.main(["run", "--units", str(scoring), "--out", str(out), "--ledger", str(ledger),
                       "--workers", "1", "--cap-seconds", str(cap), "--d-log", str(log), *a._campaign_argv(ledger)])
    return g


def offline(g, *, prepared=True):
    global _blocked
    _blocked = g.launch
    trap = AssertionError("loader consulted scoring host state")
    try:
        with patch.object(dispatch, "implementation", side_effect=trap), patch.object(dispatch, "runtime", side_effect=trap), \
                patch.object(dispatch.socket, "gethostname", side_effect=trap), \
                patch.object(dispatch, "verify_dlog", side_effect=trap):
            return loader.load(g.result, g.samples, g.out, g.scoring, g.log, roster_md=g.roster, conversion=g.conv,
                               roster_check=False, prepared_path=g.prepared if prepared else None,
                               accepted_implementation=g.dlog["implementation"])
    finally:
        _blocked = None


def offline_integration():
    for shrink in (False, True):
        g = genuine(shrink=shrink)
        loaded = offline(g, prepared=shrink)
        out = loaded["out"]
        assert out["exit"]["status"] == ("capped" if shrink else "complete")
        assert len(out["results"]) == 1 and len(out["exit"]["missing"]) == (9 if shrink else 0)
        assert str(g.launch / "timing") in read(g.out / "inventory.json")["outputs"]
        assert all(row["units"] for row in out["units"])
        if shrink:
            rejects(lambda: offline(g, prepared=False))
            full = read(g.prepared)
            full[0]["detail"] = "wrong manifest"
            write(g.prepared, full)
            rejects(lambda: offline(g))
        print(f"offline {'shrink' if shrink else 'full caps'}: PASS")
    for no_prepared in (False, True):
        g = genuine(shortfall=True, no_prepared=no_prepared)
        assert offline(g)["shortfall"]
        print(f"offline shortfall, no prepared unit = {no_prepared}: PASS")


def nonmaximal_shrink():
    g = genuine(shrink=True)
    assert offline(g)["allocation"].loss_cap == 10
    log = copy.deepcopy(g.dlog)
    a9 = alloc.allocate(g.frames, 9, 9)
    rows = g.rows_of(a9)
    log.update(D=32, loss_cap=9, clear_cap=9, forecast_seconds=180 / 11, work_units=9,
               shrink_search=[[cap, 11] for cap in range(599, 9, -1)] + [[9, 9]], units_sha256=rc.sha(rows),
               order=[r["unit"] for r in rows], allocation={"log": a9.log, "weights": a9.weights},
               zero_strata=[s for s in a9.log["strata"] if s["n"] == 0])
    log["allocation_sha256"] = rc.sha(log["allocation"])
    sync(g, log)
    write(g.scoring, rows)
    write(g.out / "exit.json", {"mode": "run", "status": "capped", "finished": [],
                               "missing": log["order"], "refused": {}, "error": None})
    # Use a separate OUT with no unit files, as on a cap before the first publication.
    clean = g.tmp / "capped"
    clean.mkdir()
    for name in ("binding.json", "exit.json", "inventory.json"):
        (clean / name).write_bytes((g.out / name).read_bytes())
    g.out = clean
    rejects(lambda: offline(g))


def charge_binding():
    g = genuine()
    assert offline(g)["out"]["results"]
    changes = (("manifest_sha256", "e" * 64),
               ("settings", {"D": 64, "banks": ["A", "B"], "workers": 2}),
               ("manifest_sha256", None))
    bad = []
    for field, value in changes:
        log = copy.deepcopy(g.dlog)
        row = log["charge"]["row"]
        if value is None:
            row.pop(field)
        else:
            row[field] = value
        sync(g, log)
        try:
            rejects(lambda: offline(g))
        except AssertionError:
            bad.append((field, value))
    assert not bad, f"accepted wrong embedded charge fields {bad}"


def ledger_snapshot():
    g = genuine()
    assert offline(g)["out"]["results"]
    log = copy.deepcopy(g.dlog)
    log["ledger"].update(rows=2, bytes=0, sha256="0" * 64)
    sync(g, log)
    rejects(lambda: offline(g))


def ledger_path():
    g = genuine()
    assert offline(g)["out"]["results"]
    log = copy.deepcopy(g.dlog)
    log["receipt"]["charge"]["ledger"] += ".other"
    log["receipt_sha256"] = rc.sha(log["receipt"])
    sync(g, log)
    rejects(lambda: offline(g))


def runtime_mismatch():
    g = genuine()
    assert offline(g)["out"]["results"]
    binding = read(g.out / "binding.json")
    binding["runtime"] = None
    write(g.out / "binding.json", binding)
    rejects(lambda: offline(g))


def no_receipt_metadata():
    g = genuine(no_prepared=True)
    assert offline(g)["shortfall"]
    log = copy.deepcopy(g.dlog)
    log.update(full_work_units=0, charge={"index": 0, "row": {"mode": "timing"}})
    write(g.log, log)
    rejects(lambda: offline(g))


def invalid_inventory():
    g = genuine()
    assert offline(g)["out"]["results"]
    write(g.out / "inventory.json", {"outputs": False})
    rejects(lambda: offline(g))


def implementation_digest():
    case = lf.Case(Path(tempfile.mkdtemp(prefix="impl-", dir=JOBS)))
    assert case.load()["out"]["results"]
    impl = {"round32_p2_dispatch.py": "not-a-digest"}
    log = copy.deepcopy(case.dlog)
    log["implementation"] = log["receipt"]["implementation"] = impl
    log["receipt_sha256"] = rc.sha(log["receipt"])
    g = SimpleNamespace(out=case.out, log=case.tmp / "dlog.json")
    sync(g, log)
    rejects(case.load)


def pilot_refusal_flip():
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 114), "A8-Boss", 1, sf.draws(0, 3))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(3, 0))
    clears = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": 47 / 75, "upper": 47 / 75}
    before = run(w)["rules"]["K1"]
    w.refused[clears[0].key] = "reconstruction gap"
    after = run(w)["rules"]["K1"]
    for r in (before, after):
        print(f"E={r['E']['main']['lower']:.3f} outside={r['exposure']['outside_ceiling']:.3f} "
              f"plausible={r['outside_reach_closes_gap']} eligible={r['direct_pilot_eligible']}")
    assert before["cells"]["A8-Small"]["validated"] and after["cells"]["A8-Small"]["coverage_case"]
    assert not before["direct_pilot_eligible"]
    assert not after["direct_pilot_eligible"], "a refusal made a direct pilot eligible"


def auc_interval_table():
    w = sf._roster_world()
    losses = w.units["K1"]["loss"]
    boss = [u for u in losses if u.target == "A8-Boss"]
    for unit in boss[:2]:
        w.set(unit, sf.draws(4, 4))
    est = run(w)
    c = est["rules"]["K1"]["cells"]["A8-Boss"]
    intervals = [c[k]["interval"] for k in ("auc_rule", "auc_pooled")]
    assert all(lo < hi for lo, hi in intervals) and intervals[0] != intervals[1]
    md, _ = old.rule_table.table(est)
    lines = md.split("### K1\n", 1)[1].split("### ", 1)[0].splitlines()
    print("expected intervals", intervals)
    cell = next(line for line in lines if line.startswith("| A8-Boss |"))
    missing = [v for v in intervals if f"[{v[0]:.6g}, {v[1]:.6g}]" not in cell]
    assert not missing, (missing, cell)


def pilot_bad_timing():
    out, allocation, phase1 = sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    name = out["exit"]["finished"][0]
    for s in (64.0, True):
        out["timing"] = {"host": "recorded-mac", "worker_count": 2, "workers": [
            {"unit": name, "host": "recorded-mac", "mode": "run", "status": "ok", "active_seconds": s}]}
        cost = old.estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
        assert (cost["subtotal"] is None) == (s is True), cost


def malformed_finished_records():
    base = lf.Case(Path(tempfile.mkdtemp(prefix="records-", dir=JOBS)))
    assert base.load()["out"]["results"]

    def position(doc):
        doc["pairs"]["A"][1]["draw"] = True

    def contradictory_status(doc):
        doc["pairs"]["A"][0].update(status="unsupported", reason="private history", cash_diff=None)

    failures = []
    for patch_doc in (position, contradictory_status):
        base.write()
        base.edit_unit(patch_doc)
        try:
            rejects(base.load)
        except AssertionError:
            failures.append(patch_doc.__name__)
    assert not failures, f"accepted malformed draw records {failures}"


def variant_guards():
    # Unpaired clear frames cannot lift pooled support. Use a frame that can supply neither pairs nor mass.
    w = sf.World()
    boss = "A8-Boss"
    w.add("K1", "loss", 1, range(100, 111), boss, 1, sf.draws(0, 4))
    w.add("K1", "clear", 1, range(200, 209), boss, 1, sf.draws(4, 4))
    w.add("K4", "clear", 1, [300, 301], boss, 3, sf.draws(4, 4))
    [pending] = w.add("K2", "clear", 1, [400], boss, 2, sf.draws(4, 4))
    w.add("K2", "loss", 1, [500], boss, 1, sf.draws(0, 0))
    w.missing.add(pending.key)
    r = run(w)["rules"]["K1"]
    assert r["cells"][boss]["support"]["pooled_observed"]["clear"] == 9
    assert r["cells"][boss]["support"]["pooled_possible"]["clear"] == 10
    assert r["coverage"]["validation"]["causes"] == {"unfinished": 2.0}
    assert r["coverage"]["E floor"]["causes"] == {"unfinished": 2.0}

    out, allocation, phase1 = sf.base_world().build()
    snapshot = old.estimator.estimate(out, allocation, phase1)
    for row in out["units"]:
        row["descriptor"] = object()
        row.pop("public", None)
    assert old.estimator.estimate(out, allocation, phase1) == snapshot

    harm_world = sf._harm_world()
    target = next(u for frame in harm_world.units["K1"].values() for u in frame if u.key in harm_world.spec)
    harm_world.spec[target.key]["A"][0] = None
    r = run(harm_world)["rules"]["K1"]
    assert r["net"]["estimate"] == r["E"]["main"]["estimate"] - r["W"]["bound"] - r["harm"]["estimate"]
    for e, h in (("lower", "upper"), ("upper", "lower")):
        assert r["net"][e] == r["E"]["main"][e] - r["W"]["bound"] - r["harm"][h]

    w = sf.World()
    losses = w.add("K11", "loss", 1, range(100, 113), boss, 1, sf.draws(0, 1))
    w.add("K11", "clear", 1, range(200, 212), boss, 1, sf.draws(4, 4))
    w.vouchers = {u.key: "v_overstock_norm" for u in losses[1:]}
    r = run(w)["rules"]["K11"]
    assert "cash caveat" in r["reason"] and "effect below the floor" in r["reason"]
    assert r["vouchers"]["keys"]["unknown"]["scored_units"] == 1

    out, allocation, phase1 = sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    name = out["exit"]["finished"][0]
    timings = [{"unit": name, "mode": "run", "status": "ok", "active_seconds": 58.0},
               {"unit": name, "host": "foreign", "mode": "run", "status": "ok", "active_seconds": 32.0},
               {"unit": name, "host": "bound", "mode": "timing", "status": "ok", "active_seconds": 49.0},
               {"unit": name, "host": "bound", "mode": "run", "status": "ok", "active_seconds": 64.0}]
    out["timing"] = {"host": "bound", "worker_count": 2, "workers": timings}
    cost = old.estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
    assert cost["inputs"]["units"] == 1 and cost["inputs"]["mean_active_seconds"] == 64.0

    print("E1 through E6 variants: PASS")



def invalid_refusal_reason():
    g = genuine(no_prepared=True)
    assert offline(g)["shortfall"]
    rows = read(g.prepared)
    rows[0]["reason"] = "unrecognized refusal"
    log = copy.deepcopy(g.dlog)
    log["timing_units_sha256"] = rc.sha(rows)
    write(g.prepared, rows)
    write(g.log, log)
    rejects(lambda: offline(g))


PROBES = (legacy, offline_integration, nonmaximal_shrink, charge_binding, ledger_snapshot, ledger_path,
          runtime_mismatch, no_receipt_metadata, invalid_inventory, implementation_digest, pilot_refusal_flip,
          auc_interval_table, pilot_bad_timing, malformed_finished_records, variant_guards, invalid_refusal_reason)

if __name__ == "__main__":
    sys.addaudithook(firewall)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=[p.__name__ for p in PROBES])
    name = parser.parse_args().probe
    next(p for p in PROBES if p.__name__ == name)()
