"""Synthetic stage 2b review probes. Run at the worktree root with TMPDIR under jobs/p2s2b_cr_sol3."""
import argparse
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from contextlib import ExitStack
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
JOBS = ROOT / "jobs/p2s2b_cr_sol3"
assert Path(os.environ["TMPDIR"]).resolve().is_relative_to(JOBS)

spec = importlib.util.spec_from_file_location("review_r2", HERE.parent / "p2s2b_cr_sol2/probes.py")
r2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r2)
sys.addaudithook(r2.firewall)
r2.JOBS = JOBS
load = r2.loader.load


def fresh(name):
    return Path(tempfile.mkdtemp(prefix=f"{name}-", dir=JOBS))


def review_r2(adapt_prefix):
    def archive(**settings):
        g = genuine(**settings)
        prefix = g.tmp / "ledger_prefix.bin"
        ledger = g.launch / "ledger.jsonl"
        data = ledger.read_bytes() if ledger.exists() else b""
        prefix.write_bytes(data[:g.dlog["ledger"]["bytes"]])
        return g

    def with_prefix(*args, **kwargs):
        path = Path(args[4]).with_name("ledger_prefix.bin")
        if path.exists():
            kwargs["ledger_prefix"] = path
        return load(*args, **kwargs)

    genuine = r2.genuine
    with ExitStack() as stack:
        if adapt_prefix:
            stack.enter_context(patch.object(r2, "genuine", archive))
            stack.enter_context(patch.object(r2.loader, "load", with_prefix))
        for probe in r2.PROBES:
            try:
                probe()
            except Exception as exc:
                print(f"{probe.__name__}: {type(exc).__name__}: {exc}", flush=True)
            else:
                print(f"{probe.__name__}: PASS", flush=True)


def strengths_and_limits():
    from test_round32_p2_stage2b import World, draws

    out, allocation, phase1 = r2.sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    name = out["exit"]["finished"][0]
    host = "recorded-mac"
    base = {"unit": name, "host": host, "mode": "run", "status": "ok"}
    out["timing"] = {"host": host, "worker_count": 2, "workers": [
        dict(base, active_seconds=bad) for bad in (False, 0.0, -3, "64", float("inf"), float("nan"), 60)]}
    cost = r2.old.estimator.estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
    assert cost["inputs"]["units"] == 1 and cost["inputs"]["mean_active_seconds"] == 60
    print("E7 mixed invalid values and integer guard: PASS")
    w = World()
    w.add("K1", "loss", 1, [700], "A8-Boss", 1, draws(0, 4))
    est = r2.run(w)
    md, _ = r2.old.rule_table.table(est)
    lines = md.split("### K1\n", 1)[1].split("### ", 1)[0].splitlines()
    labels = next(line for line in lines if line.startswith("| Cell |")).split("|")
    cell = next(line for line in lines if line.startswith("| A8-Boss |")).split("|")
    for label in ("AUC rule bootstrap interval", "AUC pooled bootstrap interval"):
        col = [s.strip() for s in labels].index(label)
        assert cell[col].strip() == "unavailable", (label, cell[col])
    print("T2 missing bootstrap intervals in their respective columns: PASS")


def campaign_offline():
    import test_round32_p2_campaign as ct
    from round32_p2_campaign import DLOG, LEDGER_PREFIX, RUN, SCORING, UNITS

    from types import SimpleNamespace

    conv = r2.lf._conv()

    def campaign(root):
        src = root / "pinned"
        src.mkdir()
        phase1_out = root / "phase1_out"
        phase1_out.mkdir()
        coverage = phase1_out / "ledger.jsonl"
        coverage.write_bytes(b"")
        games = r2.lf._games("K2", 500000, 11, 23)
        sample = [{"copy": str(g["copy"]), "deal": str(g["deal"]), "won": "0", "end_cell": "A8_Boss",
                   "design_weight": "1"} for g in games]
        sample_path = src / "sample.tsv"
        sample_path.write_bytes(r2.loader._tsv(sample))
        result = {"schema": r2.p1.SCHEMA, "inputs": {
            "conversion_sha256": r2.p1.sha(conv),
            "lists": {"sample": ct._sha(sample_path.read_bytes())},
            "snapshot": {"ledger_sha256": ct._sha(b""), "games": 0}},
            "table": [{"rule": "K2", "coverage_ledger": [], "windows": [{
                "window": "late", "roster": True, "games": games, "winners": {"certain": [], "possible": []}}]}]}
        result["digest"] = r2.p1.sha(result)
        result_path = src / "result.json.gz"
        result_path.write_bytes(ct._gz(result))
        gate_path, pin_path = src / "gate.json", src / "gate_pin.json"
        r2.write(gate_path, {"pass": True, "failures": [], "incomplete": []})
        gate_sha = ct._sha(gate_path.read_bytes())
        r2.write(pin_path, {"verdict": "pass", "source": gate_path.name, "source_sha256": gate_sha})
        expect = {"roster_digest": result["digest"], "gate_sha256": gate_sha}
        directory = root / "producer"
        ct.camp.make_record(directory, phase1_out, result=result_path, sample=sample_path, gate=pin_path, **expect)
        return SimpleNamespace(dir=directory, expect=expect, inp={"result": result_path, "sample": sample_path})

    for label, cap in (("full", 120.0), ("shrink", 44.0), ("shortfall", 20.5), ("no_prepared", 120.0)):
        root = fresh(label)
        ct._GUARD["on"] = True
        try:
            c = campaign(root)
            if label != "no_prepared":
                # Start from synthetic prepared rows. Use the same preparation double for a shrink.
                with patch.object(r2.dispatch, "build_units", side_effect=lambda a, *_: r2.a1._unit_rows(a)):
                    ct._timed(c, cap)
                    dlog = ct.camp.write_dlog(c.dir, **c.expect)
            else:
                ct.camp.write_units(c.dir, check=lambda a: [], **c.expect)
                ct.camp.timing(c.dir, workers=1, cap_seconds=cap, **c.expect)
                dlog = ct.camp.write_dlog(c.dir, **c.expect)
            if label in {"full", "shrink"}:
                cmd = ct.camp.run(c.dir, **c.expect)
                assert ct._launch(cmd) == 0
            reader = root / "offline"
            reader.mkdir()
            for filename in (UNITS, SCORING, DLOG, LEDGER_PREFIX):
                p = c.dir / filename
                if p.exists():
                    shutil.copyfile(p, reader / filename)
            if (c.dir / RUN).exists():
                shutil.copytree(c.dir / RUN, reader / RUN)
            result = r2.loader._json(c.inp["result"])
            sample = c.inp["sample"].read_bytes()
            roster = reader / "roster.md"
            roster.write_text(f"result digest `{result['digest']}`\n")
            trap = AssertionError("reader consulted launch-host state")
            r2._blocked = c.dir
            with ExitStack() as stack:
                for name in ("runtime", "verify_dlog", "implementation"):
                    stack.enter_context(patch.object(r2.dispatch, name, side_effect=trap))
                stack.enter_context(patch.object(r2.dispatch.socket, "gethostname", side_effect=trap))
                loaded = load(result, sample, reader / RUN, reader / SCORING, reader / DLOG, roster_md=roster,
                              conversion=conv, roster_check=False, prepared_path=reader / UNITS,
                              ledger_prefix=reader / LEDGER_PREFIX, accepted_implementation=dlog["implementation"])
            assert loaded["shortfall"] == (label in {"shortfall", "no_prepared"}), dlog
            print(f"{label}: D={dlog['D']}, cap={dlog['loss_cap']}, "
                  f"receipt={dlog['receipt'] is not None}, ledger prefix accepted, "
                  f"finished={len(loaded.get('out', {}).get('results', {}))}", flush=True)
            if not loaded["shortfall"]:
                assert loaded["out"]["results"]
        finally:
            r2._blocked = None
            ct._GUARD["on"] = False


def a9_worlds():
    import council_worlds as worlds

    work = worlds.WORLDS + [
        ("Sol straddle (193/300)", lambda: worlds.sol_straddle(193 / 300)),
        ("Sol straddle (0.6433)", lambda: worlds.sol_straddle(0.6433)),
        ("Sol fourth, original council fixture", worlds.sol_fourth_original),
    ]
    for name, make in work:
        for mode in ("complete", "refused", "unfinished"):
            world, clears = make()
            if mode == "refused":
                world.refused[clears[0].key] = "reconstruction gap"
            elif mode == "unfinished":
                world.missing.add(clears[0].key)
            rule = r2.run(world)["rules"]["K1"]
            eligible = "positive control" in name
            assert rule["direct_pilot_eligible"] is eligible, (name, mode, rule["exposure"])
            assert rule["status"] == "unresolved"
            if mode != "complete" and name.startswith("Sol fourth"):
                assert not rule["cells"]["A8-Small"]["coverage_case"]
                assert "A8-Small" in rule["exposure"]["note"]
            print(f"{name}, {mode}: eligible={eligible} | {rule['exposure']['note']}", flush=True)


def subset_extrema():
    """Compare the actual A9 function with explicit subsets, including exact-zero signs and negative credit."""
    from random import Random

    est = r2.old.estimator
    rng = Random(34)
    conv = {key: {c: factor for c, factor in zip(est.CONVERSIONS, factors)}
            for key, factors in (("A8-Boss", (1, 1, 1)), ("A8-Big", (0.5, 1, 0.25)),
                                 ("A8-Small", (0.25, 1, 0.125)))}

    def signs(d):
        lo, hi = d["lower"], d["upper"]
        return ({-1} if lo < 0 else set()) | ({0} if lo <= 0 <= hi else set()) | ({1} if hi > 0 else set())

    v, p = ["A8-Boss"], ["A8-Big", "A8-Small"]
    subsets = [v + list(s) for n in range(len(p) + 1) for s in combinations(p, n)]
    for _ in range(200):
        def cell():
            lo, hi = sorted(rng.choices(range(-12, 13, 3), k=2))
            return [lo, 0, hi, None, 12]

        sums = {b: {t: cell() for t in v + p} for b in est.BANKS}
        outside = rng.choice((0.0, 0.1, 0.5, 1.0))
        W = rng.choice((0.0, 0.1))
        credit = outside - sum(est.SCALE * conv[t]["main"] * sums["A"][t][4] for t in p)

        def limits(b, c, cells):
            return {field: sum(est.SCALE * conv[t][c] * sums[b][t][i] for t in cells)
                    for field, i in (("lower", 0), ("upper", 2))}

        base = limits("A", "main", v)
        failures = {s.split()[0] for s in est._a9_failures(p, v, sums, conv, base, W, outside, signs)}
        ref = set()
        for cells in subsets:
            a = limits("A", "main", cells)
            if a["lower"] + credit < est.FLOOR or a["lower"] + credit - W < est.FLOOR:
                ref.add("lower")
            if a["upper"] >= est.FLOOR:
                ref.add("upper")
        for c in est.CONVERSIONS:
            # Require one sign over every possible subset and both banks.
            all_signs = set().union(*(signs(limits(b, c, cells)) for cells in subsets for b in est.BANKS))
            if len(all_signs) != 1:
                ref.add("direction")
        assert ref == failures, (ref, failures, sums)
    print("A9 subset extrema: exhaustive subsets agree in 200 deterministic synthetic members")


def unrepresentable_timing_integer():
    out, allocation, phase1 = r2.sf.base_world().build()
    phase1["qualifying"] = {"K1": 100}
    unit = out["exit"]["finished"][0]
    base = {"unit": unit, "host": "mac", "mode": "run", "status": "ok"}
    out["timing"] = {"host": "mac", "worker_count": 2, "workers": [dict(base, active_seconds=64)]}
    estimate = r2.old.estimator.estimate
    before = estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
    assert before["inputs"]["mean_active_seconds"] == 64
    out["timing"]["workers"].append(json.loads(json.dumps(dict(base, active_seconds=10**400))))
    after = estimate(out, allocation, phase1)["rules"]["K1"]["pilot_cost"]
    assert after == before, (before, after)


def embedded_charge_type():
    """A numeric-looking type mismatch must not pass as the charge row in the archived bytes."""
    from types import SimpleNamespace

    g = r2.genuine()
    ledger = g.launch / "ledger.jsonl"
    prefix = g.tmp / "ledger_prefix.bin"
    prefix.write_bytes(ledger.read_bytes()[:g.dlog["ledger"]["bytes"]])
    args = (g.result, g.samples, g.out, g.scoring, g.log)
    kwargs = dict(roster_md=g.roster, conversion=g.conv, roster_check=False, ledger_prefix=prefix)
    assert load(*args, **kwargs)["out"]["results"]
    log = r2.read(g.log)
    row = log["charge"]["row"]
    assert type(row["settings"]["workers"]) is int and row["settings"]["workers"] == 1
    row["settings"]["workers"] = True
    archived = json.loads(prefix.read_bytes().splitlines()[log["charge"]["index"]])
    assert r2.rc.canon(archived) != r2.rc.canon(row)
    r2.sync(SimpleNamespace(out=g.out, log=g.log), log)
    try:
        load(*args, **kwargs)
    except ValueError as exc:
        print(f"refused differing JSON types: {exc}")
    else:
        raise AssertionError("loader accepted a boolean worker count whose archived charge has integer 1")


def loader_variants():
    from types import SimpleNamespace

    case = r2.lf.Case(fresh("loader-members"))
    paths = SimpleNamespace(out=case.out, log=case.tmp / "dlog.json")
    assert case.load()["out"]["results"]
    log = r2.read(paths.log)
    log["shrink_search"] = [[599, log["work_units"]]]
    r2.sync(paths, log)
    r2.rejects(case.load)
    print("L7 full caps with a spurious search entry: refused")

    case.write()
    path = case.out / "binding.json"
    binding = r2.read(path)
    binding["runtime"]["executable"] += "-other"
    r2.write(path, binding)
    r2.rejects(case.load)
    print("L8 nonempty but different binding runtime: refused")

    g = r2.genuine(no_prepared=True)
    assert r2.offline(g)["shortfall"]
    log = r2.read(g.log)
    log["shrink_search"] = [[599, 1]]
    r2.write(g.log, log)
    r2.rejects(lambda: r2.offline(g))
    print("L10 no-prepared shortfall with a spurious search entry: refused")

    case.write()
    case.edit_unit(lambda doc: doc["pairs"]["B"][0].update(draw=False))
    r2.rejects(case.load)
    print("L11 bank B draw 0 supplied as false: refused")
    case.write()

    def one_outside_horizon_cell(doc):
        cell = doc["pairs"]["A"][0]["control"]["results"][doc["cells"][0]]
        cell.update(outcome="unsupported", reason="outside horizon", save=False)

    case.edit_unit(one_outside_horizon_cell)
    assert case.load()["out"]["results"]
    print("L11 ok pair with one unsupported outside-horizon cell: accepted")

    log = r2.read(paths.log)
    name = next(iter(log["implementation"]))
    log["implementation"][name] = "A" * 64
    log["receipt"]["implementation"] = log["implementation"]
    log["receipt_sha256"] = r2.rc.sha(log["receipt"])
    r2.sync(paths, log)
    r2.rejects(case.load)
    print("L12 uppercase hex digest bound consistently at all three locations: refused")


PROBES = (strengths_and_limits, campaign_offline, a9_worlds, subset_extrema, unrepresentable_timing_integer,
          embedded_charge_type, loader_variants)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=["r2_exact", "r2_prefix", *(p.__name__ for p in PROBES)])
    name = parser.parse_args().probe
    if name in {"r2_exact", "r2_prefix"}:
        review_r2(name == "r2_prefix")
    else:
        next(p for p in PROBES if p.__name__ == name)()
