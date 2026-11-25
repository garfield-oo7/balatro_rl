"""Acceptance probes for b50b576b5. Run beside unchanged probe.py in jobs/.../tree/review."""
import copy
import gzip
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import importlib.util

r2_spec = importlib.util.spec_from_file_location("probe_r2", Path(__file__).with_name("probe.py"))
r2 = importlib.util.module_from_spec(r2_spec)
r2_spec.loader.exec_module(r2)

dispatch, arms, cases, old, r1 = r2.dispatch, r2.arms, r2.cases, r2.old, r2.r1
import round32_p2_alloc as alloc
import round32_p2_dlog as dlog
import round32_p2_loaders as loaders
import round32_replay_gate as gate
import test_round32_p2_writers as writers


def refused(call, expected):
    try:
        call()
    except ValueError as exc:
        assert expected in str(exc), exc
        return
    raise AssertionError(f"accepted, expected refusal containing {expected!r}")


def timer(folder, cap=1000.0, wall=7.5, frames=None):
    if frames is None:
        frames = {"K2": alloc.RuleFrames([alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)], [], [])}
    allocation = alloc.allocate(frames)
    units = r1._unit_rows(allocation)
    ledger = folder / "ledger.jsonl"
    out = folder / "TIMING"
    out.mkdir(parents=True, exist_ok=True)

    def spawn(unit, *_):
        token = unit["descriptor"]["token"]
        raw = json.dumps(complete_worker(token, 32)).encode()
        return SimpleNamespace(unit=unit, t0=0.0, ended=lambda: wall, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 0, pid=1, returncode=0),
                               thread=SimpleNamespace(join=lambda: None), box={"out": raw})

    args = SimpleNamespace(ledger=ledger, workers=1, cap_seconds=cap)
    with patch.object(dispatch, "_Proc", side_effect=spawn), \
         patch.object(dispatch.time, "monotonic", return_value=0.0), \
         patch.object(dispatch.time, "sleep", return_value=None):
        assert dispatch._timing(args, units, out, [], 0.0) == 0
    receipt = json.loads((out / "timing_receipt.json").read_text())
    kw = dict(frames=frames, units=units, units_of=r1._unit_rows, cap_seconds=cap, workers=1,
              out=folder / "dlog.json", units_out=folder / "scoring.json")
    doc = dlog.write_dlog(receipt, ledger, allocation, **kw)
    return receipt, args, allocation, kw, doc


def bound_setup(folder):
    _, args, _, kw, doc = timer(folder, cap=20.0)
    out = folder / "OUT"
    (out / "units").mkdir(parents=True, exist_ok=True)
    args.d_log = kw["out"]
    return kw["units"], args, out, doc


def complete_worker(token, D):
    worker = json.loads(r1._worker_out(token, D))
    for bank in dispatch.BANKS:
        for pair in worker["pairs"][bank]:
            for side in ("control", "treatment"):
                arm = pair[side]
                for cell in arm["results"].values():
                    cell["save"] = cell["save"] and cell["outcome"] == "cleared"
                flags = arm["flags"]
                flags["bones_save"] = any(c["save"] for c in arm["results"].values())
                flags["refused_recorded"] = flags["refused_rr78"] or flags["refused_first_action"]
    return worker


def engine_legal_tuples_rank_id():
    # Restore the modeled rank used by preferred(); native cards have base.id.
    brief = dispatch.rc.card_brief

    def rank_id(card):
        if "base" in card and card["base"].get("value") == "Ace":
            card["base"]["id"] = 14
        return brief(card)

    with patch.object(dispatch.rc, "card_brief", side_effect=rank_id):
        r2.engine_legal_tuples()


def route_outside_scope():
    unit, = r1._todo(["route"])
    pub, base = unit["public"], unit["descriptor"]
    b = dict(base, kind="b", first_action=dispatch.NR,
             rr78={"rerolls": 1, "next": "stop:floor", "sell_sid": None, "buy_sid": None})
    outside = cases._late(pub, "Small", 3)
    assert dispatch.input_failure(pub, b) is None
    assert dispatch.input_failure(outside, dict(base, rr78=None)) is None
    assert dispatch.input_failure(outside, base), "ruling 5: kind (a) exit with RR78 outside scope accepted"
    assert dispatch.input_failure(outside, b), "kind (b) outside scope accepted; _exit skips the recorded RR78 decision"


def m2_shop_phase():
    docs, row, _, _, first = old.capture_case()
    clean, _, _ = dispatch._anchor(docs, first)
    facts = dispatch._rr78_facts(docs, clean)
    gate.bound_decision(docs, clean["rr_firing"], facts["rerolls"], clean["deal"])
    clean["phase"] = "blind_select"
    try:
        gate.bound_decision(docs, clean["rr_firing"], facts["rerolls"], clean["deal"])
    except gate.ArchiveGap:
        pass
    else:
        raise AssertionError("test construction: the gate should refuse the nonshop RR78 row")
    _require_gap(docs, first)


def _require_gap(docs, first):
    p = dispatch.prepare("K2", docs, first, "pass")
    if p["reason"] == dispatch.GAP:
        return
    raise AssertionError(f"invalid M2 row reached another disposition: {p['reason']!r}, {p['detail']!r}")


def dlog_guardrails():
    receipt, args, allocation, kw, doc = timer(HERE / "guardrails")
    dispatch.verify_dlog(doc, kw["units"], args)
    altered = dict(doc, forecast_seconds=doc["forecast_seconds"] * 100)
    refused(lambda: dispatch.verify_dlog(altered, kw["units"], args), "forecast")
    assert doc["D"] == 256
    smaller = dict(doc, D=128, forecast_seconds=doc["forecast_seconds"] / 2)
    refused(lambda: dispatch.verify_dlog(smaller, kw["units"], args), "largest D")
    copied = args.ledger.with_name("copy.jsonl")
    copied.write_bytes(args.ledger.read_bytes())
    refused(lambda: dlog.write_dlog(receipt, copied, allocation, **kw), "pinned host ledger")
    refused(lambda: dispatch.verify_dlog(doc, kw["units"], SimpleNamespace(**(vars(args) | {"ledger": copied}))),
            "pinned host ledger")
    altered_units = copy.deepcopy(kw["units"])
    altered_units[0]["public"]["game/dollars"] += 10
    refused(lambda: dlog.write_dlog(receipt, args.ledger, allocation, **(kw | {"units": altered_units})),
            "did not time this full-cap manifest")


def scoring_changed_after_timing():
    receipt, args, _, kw, doc = timer(HERE / "changed-scoring")
    units = copy.deepcopy(kw["units"])
    units[0]["public"]["game/dollars"] += 10
    altered = dict(doc, units_sha256=dispatch.rc.sha(units))
    assert doc["timing_units_sha256"] == dispatch.rc.sha(kw["units"])
    refused(lambda: dispatch.verify_dlog(altered, units, args), "manifest")


def receipt_changed_after_timing():
    receipt, args, allocation, kw, _ = timer(HERE / "changed-receipt")
    units = copy.deepcopy(kw["units"])
    units[0]["public"]["game/dollars"] += 10
    altered = dict(receipt, units_sha256=dispatch.rc.sha(units))
    refused(lambda: dlog.write_dlog(altered, args.ledger, allocation, **(kw | {"units": units})), "manifest")


def portable_missing_provenance():
    receipt, _, _, _, doc = timer(HERE / "portable-provenance")
    dlog.verify_receipt(receipt, doc)
    stripped = {k: v for k, v in receipt.items() if k not in dispatch.RECEIPT_BINDING_KEYS}
    changed = dict(doc, receipt=stripped, receipt_sha256=dispatch.rc.sha(stripped))
    del changed["charge"]
    refused(lambda: dlog.verify_receipt(stripped, changed), "provenance")


def launcher_pin_boundary():
    folder = HERE / "pin-boundary"
    record, _ = writers._campaign(folder, writers._games(1))
    pins = loaders.Pins(record)
    u, = r1._todo(["unit"])
    u.update(ok=True, hash="1", rule="K2")
    units = folder / "dispatch-input.json"
    units.write_text(json.dumps([u]))
    wrong_ledger = folder / "wrong-ledger.jsonl"
    wrong_ledger.write_bytes(pins.ledger.read_bytes())
    fake = r1._FakeLaunch()
    argv = ["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60"]
    with patch.object(dispatch, "_launch", fake):
        dispatch.main(argv + ["--ledger", str(wrong_ledger), "--out", str(folder / "alternate-ledger")])
    assert not fake.calls, "timing accepted a copy instead of the campaign's pinned host ledger"


def uncovered_capture_root():
    folder = HERE / "root-boundary"
    capture = folder / "relocated-capture"
    record, _ = writers._campaign(folder, writers._games(1), capture_root=capture)
    pins = loaders.Pins(record)
    u, = r1._todo(["unit"])
    u.update(ok=True, hash="1", rule="K2")
    units = folder / "dispatch-input.json"
    units.write_text(json.dumps([u]))
    seen = []

    def launch(mode, todo, D, workers, limit, roots, *args, **kwargs):
        seen.extend(roots)
        return "interrupted", {}

    with patch.object(dispatch, "_launch", side_effect=launch):
        dispatch.main(["timing", "--units", str(units), "--workers", "1", "--cap-seconds", "60",
                       "--ledger", str(pins.ledger), "--out", str(folder / "OUT")])
    assert not seen or any(capture.resolve().is_relative_to(p) for p in seen), seen


def nonmaximal_shrink():
    frame = [alloc.Unit("K2", 1, deal, "A8-Boss", "loss", 1.0) for deal in range(1, 26)]
    frames = {"K2": alloc.RuleFrames(frame, [], [])}
    receipt, args, _, kw, doc = timer(HERE / "shrink", cap=30.0, wall=20.0, frames=frames)
    assert doc["D"] == 32 and 1 < doc["loss_cap"] < 600, doc["loss_cap"]
    smaller = alloc.allocate(frames, 1, 1)
    units = r1._unit_rows(smaller)
    core = dict(doc, loss_cap=1, clear_cap=1, work_units=len(units), forecast_seconds=float(len(units)))
    altered = dlog.assemble(core, receipt=receipt, allocation=smaller, timing_units=kw["units"], units=units,
                            ledger=args.ledger, cap_seconds=args.cap_seconds)
    refused(lambda: dispatch.verify_dlog(altered, units, args), "largest")


def disk_cap_resume():
    units, args, out, _ = bound_setup(HERE / "disk-resume")
    args.disk_cap_bytes = 50_000
    failed = r1._FakeLaunch(lambda u: b"malformed")
    with patch.object(dispatch, "_launch", failed):
        dispatch._run(args, units, out, [], 7.5, 0)
    assert failed.calls and (out / "binding.json").exists()
    args.disk_cap_bytes += 1
    again = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", again):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert not again.calls and "raised" in json.loads((out / "exit.json").read_text())["error"]


def timing_disk_cap():
    units, args, _, _ = bound_setup(HERE / "disk-timing")
    out = r2._out("disk-timing/another-timing")
    phase1_size_double = r2._out("disk-timing/prior-output")
    (phase1_size_double / "prior.bin").write_bytes(b"a" * 70_000)
    args.host_output = [str(phase1_size_double)]
    args.disk_cap_bytes = 70_000
    launch = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", launch):
        dispatch._timing(args, units, out, [], 7.5)
    assert not launch.calls, "timing spawned with cumulative output already at cap"


def disk_replacement_peak():
    units, args, out, _ = bound_setup(HERE / "disk-peak")
    u, = units
    args.disk_cap_bytes = 50_000
    with patch.object(dispatch, "_launch", r1._FakeLaunch()):
        dispatch._run(args, units, out, [], 7.5, 0)
    raw = json.dumps(complete_worker(u["descriptor"]["token"], 32)).encode()
    stored = dispatch._unit_doc(u, json.loads(raw), 32)
    data = gzip.compress(json.dumps(stored, sort_keys=True, separators=(",", ":")).encode(), mtime=0)
    old_path = dispatch.unit_path(out, u["unit"])
    _, other_bytes = dispatch._inventory(args, out)
    old_path.write_bytes(b"x" * (args.disk_cap_bytes - other_bytes - dispatch._out_size(out) - len(data) // 2))
    attempted = []

    def publish(path, payload):
        attempted.append(other_bytes + dispatch._out_size(out) + len(payload))

    with patch.object(dispatch, "_launch", r1._FakeLaunch(lambda _: raw)), \
         patch.object(dispatch, "_publish", side_effect=publish):
        dispatch._run(args, units, out, [], 7.5, 0)
    assert all(peak <= args.disk_cap_bytes for peak in attempted), attempted


def disk_untracked_attempt():
    units, args, out, _ = bound_setup(HERE / "disk-untracked")
    # Refuse before spawning. The output still contains a dispatch exit artifact.
    denied = r1._FakeLaunch()
    args.disk_cap_bytes = 1
    with patch.object(dispatch, "_launch", denied):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert not denied.calls and (out / "exit.json").is_file()
    _, old_bytes = dispatch._inventory(args, out)
    fresh = r2._out("disk-untracked/fresh")
    args.disk_cap_bytes = old_bytes + dispatch._out_size(out)
    launched = r1._FakeLaunch()
    with patch.object(dispatch, "_launch", launched):
        dispatch._run(args, units, fresh, [], 7.5, 0)
    assert not launched.calls, "a new scoring OUT ignored the artifacts from the first no-spawn attempt"


def timing_incomplete_pairs():
    units, args, _, _ = bound_setup(HERE / "incomplete-timing")
    out = r2._out("incomplete-timing/fresh")
    u, = units
    raw = json.dumps({"token": u["descriptor"]["token"], "pairs": {b: [{} for _ in range(32)]
                                                                 for b in dispatch.BANKS}}).encode()
    w = out / "worker.bin"
    w.write_bytes(raw)

    def worker(_):
        return [sys.executable, "-c", "import sys; from pathlib import Path; sys.stdin.buffer.read(); "
                "sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())", str(w)]

    with patch.object(dispatch, "worker_argv", worker):
        code = dispatch._timing(args, units, out, [], 7.5)
    assert code != 0, "timing marked shape-only empty pair records as complete"


def unit_inconsistent_pair():
    units, _, _, _ = bound_setup(HERE / "corrupt-unit")
    u, = units
    worker = complete_worker(u["descriptor"]["token"], 32)
    doc = dispatch._unit_doc(u, worker, 32)
    bound = {"unit": u, "D": 32}
    dispatch.validate_unit(doc, bound)
    invalid = []
    for member in ("NaN cash difference", "save on uncleared cell"):
        changed = copy.deepcopy(doc)
        pair = changed["pairs"]["A"][0]
        if member == "NaN cash difference":
            pair["cash_diff"] = float("nan")
        else:
            pair["treatment"]["results"][changed["cells"][0]].update(outcome="not_cleared", save=True)
        try:
            dispatch.validate_unit(changed, bound)
        except ValueError:
            continue
        invalid.append(member)
    assert not invalid, invalid


def isolation_stops_new_outputs():
    units, args, out, _ = bound_setup(HERE / "new-output")
    child = [sys.executable, "-c", "import sys; sys.stdin.buffer.read(); "
             "raise AssertionError('isolation_state changed around the control continuation')"]
    with patch.object(dispatch, "worker_argv", return_value=child):
        assert dispatch._run(args, units, out, [], 7.5, 0) != 0
    assert dispatch._fatal(dispatch._jsonl(Path(args.ledger)))
    for name, call in (("run", dispatch._run), ("timing", dispatch._timing)):
        fresh = r2._out(f"new-output/{name}-fresh")
        launch = r1._FakeLaunch(lambda u: b"")
        with patch.object(dispatch, "_launch", launch):
            assert call(args, units, fresh, [], 8, *([0.5] if name == "run" else [])) != 0
        assert not launch.calls
        assert "isolation failure" in json.loads((fresh / "exit.json").read_text())["error"]


def isolation_after_other_worker_failure():
    out = r2._out("concurrent-failure")
    ledger = out / "ledger.jsonl"
    todo = r1._todo(["ordinary-crash", "isolation-crash"])

    def spawn(u, *_):
        err = b"RuntimeError: ordinary crash" if u is todo[0] else b"AssertionError: isolation_state changed"
        return SimpleNamespace(unit=u, t0=0.0, ended=lambda: 0.1, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 1, pid=1, returncode=1),
                               thread=SimpleNamespace(join=lambda: None), box={"err": err})

    with patch.object(dispatch, "_Proc", side_effect=spawn), \
         patch.object(dispatch.time, "monotonic", return_value=0.1), \
         patch.object(dispatch.time, "sleep", return_value=None):
        status, _ = dispatch._launch("run", todo, 32, 2, 10, [], out, ledger, lambda *_: False)
    assert status == "failed"
    assert dispatch._fatal(dispatch._jsonl(ledger)), "the first failure hid another worker's isolation assertion"


def deadline_during_power_probe():
    out = r2._out("deadline-probe")
    clock, kills = [0.0], []
    u, = r1._todo(["running"])

    def spawn(*_):
        return SimpleNamespace(unit=u, t0=clock[0], ended=lambda: kills[0], kill=lambda: kills.append(clock[0]),
                               signal=lambda _: None, p=SimpleNamespace(poll=lambda: None, pid=1), box={})

    def power():
        if clock[0] > 0:
            clock[0] += 2
        return True, "AC"

    with patch.object(dispatch, "_Proc", side_effect=spawn), patch.object(dispatch, "power", power),          patch.object(dispatch, "POWER_EVERY", 0.125), patch.object(dispatch.time, "monotonic", lambda: clock[0]),          patch.object(dispatch.time, "sleep", lambda _: clock.__setitem__(0, clock[0] + 0.125)):
        status, _ = dispatch._launch("run", [u], 32, 1, 0.5, [], out, out / "ledger.jsonl", lambda *_: True)
    assert status == "capped" and kills and kills[0] <= 0.625, (status, kills)


def capture_schema():
    folder = HERE / "capture-schema"
    games = writers._games(1)
    record, paths = writers._campaign(folder, games)
    c, d, _ = games[0]
    assert loaders.docs_of(loaders.Pins(record))(c, d)
    hidden = paths[(c, d)]["hidden"]
    doc = json.loads(gzip.decompress(hidden.read_bytes()))
    doc["schema"] = "wrong/hidden"
    hidden.write_bytes(gzip.compress(json.dumps(doc).encode()))
    index = Path(record["capture_index"]["path"])
    parsed = json.loads(index.read_text())
    parsed["games"][0]["parts"]["hidden"] = writers._pin(hidden)
    index.write_text(json.dumps(parsed))
    record["capture_index"] = writers._pin(index)
    assert loaders.docs_of(loaders.Pins(record))(c, d) is None, "wrong capture schema accepted by pinned loader"


if __name__ == "__main__":
    HERE = Path(os.environ["R3_OUTPUT"])
    HERE.mkdir(parents=True, exist_ok=True)
    r2.HERE = HERE
    checks = [engine_legal_tuples_rank_id, route_outside_scope, m2_shop_phase, dlog_guardrails,
              scoring_changed_after_timing, receipt_changed_after_timing, portable_missing_provenance,
              launcher_pin_boundary, uncovered_capture_root, nonmaximal_shrink, disk_cap_resume,
              timing_disk_cap, disk_replacement_peak, disk_untracked_attempt, timing_incomplete_pairs, unit_inconsistent_pair, isolation_stops_new_outputs,
              isolation_after_other_worker_failure, deadline_during_power_probe, capture_schema]
    failed = False
    for check in checks:
        if len(sys.argv) > 1 and check.__name__ not in sys.argv[1:]:
            continue
        try:
            check()
            print(f"{check.__name__}: PASS", flush=True)
        except Exception as exc:
            failed = True
            print(f"{check.__name__}: RED {type(exc).__name__}: {exc}", flush=True)
    sys.exit(failed)
