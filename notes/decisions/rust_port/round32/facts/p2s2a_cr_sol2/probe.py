"""Stage 2a acceptance probes. Inputs are synthetic or Round 24 development data."""
import copy
import gzip
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROBE_DIR = Path(__file__).resolve().parent
HERE = PROBE_DIR
ROOT = next(p for p in HERE.parents if (p / "scripts").is_dir())
sys.path[:0] = [str(HERE / "r1_unchanged"), str(ROOT / "tests"), str(ROOT / "scripts")]
import probe as old
# Loading by path avoids the same basename when this file is run as a script.
import test_round32_p2_stage2a_r1 as r1
import test_round32_p2_stage2a_r1_extra as extra
import round32_p2_dlog as dlog

A, arms, policy, dispatch, rules, cases = (old.A, old.arms, old.policy, old.dispatch, old.rules, old.cases)


def _firewall(event, args):
    if event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    if isinstance(p, (str, bytes, os.PathLike)):
        s = os.fsdecode(p)
        if any(v in s for v in ("runs/round32_phase1", "runs/round32_phase2", "phase1_result_v2.json")):
            raise PermissionError("review firewall")


sys.addaudithook(_firewall)


def _out(name):
    out = HERE / name
    (out / "units").mkdir(parents=True, exist_ok=True)
    return out


def r1_launch_variants():
    # Add the real runner's result-time and input fields to the old probes' doubles.
    real_patch = patch.object

    def adapter(target, attr, *args, **kwargs):
        if target is dispatch and attr == "_Proc":
            value = args[0] if args else kwargs.pop("return_value")

            def spawn(u, argv, payload):
                w = value(u, argv, payload) if callable(value) else value
                w.box = getattr(w, "box", {})
                w.ended = lambda: w.t0
                return w

            return real_patch(target, attr, spawn)
        return real_patch(target, attr, *args, **kwargs)

    launch = dispatch._launch

    def valid_launch(mode, todo, D, workers, limit, roots, out, ledger, on_done):
        return launch(mode, r1._todo([u["unit"] for u in todo]), D, workers, limit, roots, out, ledger, on_done)

    with real_patch(dispatch, "_launch", valid_launch), real_patch(old, "HERE", _out("adapted-r1")):
        with real_patch(old.patch, "object", adapter):
            for fn in (old.cap_before_refill, old.cleanup_charge, old.wall_through_last_worker):
                fn()
                print(f"  adapted {fn.__name__}: PASS")


def engine_legal_tuples():
    # Two Aces are both preferred. The public target-count API permits either.
    # The engine adds one restriction: position 0 cannot be used by this action.
    hand = [{"sort_id": i + 1, "center": "c_base", "base": {"value": "Ace", "suit": "Spades"}}
            for i in range(2)]
    native = SimpleNamespace(consumable_target_info=lambda *_: (1, 1, True))
    got = {}
    for rule, center in (("K4", "c_magician"), ("K5", "c_magician"), ("K9", "c_talisman")):
        card = {"center": center, "sort_id": 7}
        state = {"areas": {"hand": hand, "deck": [], "discard": [], "pack_cards": [card], "consumables": [card]},
                 "hands": {"High Card": {"played": 0, "level": 1}}}
        game = SimpleNamespace(_g=native, to_dict=lambda: state,
                               check=lambda a: None if getattr(a, "target_indices", ()) == (1,) else "refused")
        if rule == "K4":
            action = arms._k4_try(policy.Arm(game, k4_sid=7))
        else:
            action = arms.pack_pick(rule, game)
        got[rule] = getattr(action, "target_indices", None)
    assert got == dict.fromkeys(("K4", "K5", "K9"), (1,)), got


def unknown_target_info():
    hand = [{"sort_id": 1, "center": "c_base", "base": {"value": "Ace", "suit": "Spades"}}]
    state = {"areas": {"hand": hand, "deck": [], "discard": [], "consumables": [{"center": "c_magician", "sort_id": 7}]},
             "hands": {"High Card": {"played": 0, "level": 1}}}
    native = SimpleNamespace(consumable_target_info=lambda *_: (None, None, None))
    g = SimpleNamespace(_g=native, to_dict=lambda: state, check=lambda _: None)
    try:
        arms._k4_try(policy.Arm(g, k4_sid=7))
    except policy.Stop as e:
        assert str(e) == "unknown targeting"
        return
    raise AssertionError("unknown required target information did not stop the pair")


def ox_enabled_unknown_after_boss():
    pre = {"ante": 8, "blind_states": old.HORIZON_ANCHOR["round_resets/blind_states"]}
    states = [{"phase": "blind_select", "round_resets": pre},
              {"phase": "selecting_hand", "round_resets": {"ante": 8, "blind_states": {"Boss": "Current"}},
               "game": {"blind_on_deck": "Boss"}, "blind": {"key": "bl_ox", "chips": 100}},
              {"phase": "game_over"}]
    arm = policy.Arm(SimpleNamespace(to_dict=lambda: states[0], check=lambda _: None))
    with patch.object(policy.pm, "post_boss", return_value=True), \
         patch.object(policy, "step", side_effect=lambda *_: states.pop(0)), \
         patch.object(policy, "face_down", return_value=False), patch.object(policy, "hand_decision") as hand:
        try:
            policy.play_horizon(arm, old.HORIZON_ANCHOR, "round32-p2-A:0")
        except policy.Stop as e:
            assert str(e) == "private history" and not hand.called
            return
    raise AssertionError(f"unknown enabled status reached hand policy: {hand.called}")


def rr_route_binding():
    u = r1._todo(["route"])[0]
    pub, base = u["public"], u["descriptor"]
    desc = dict(base, kind="b", first_action=cases._action("Reroll"),
                rr78={"rerolls": 1, "next": "stop:floor", "sell_sid": None, "buy_sid": None})
    assert dispatch._in_scope(pub), "need an in-scope anchor"
    exit_without_join = dict(base, kind="a", first_action=dispatch.NR, rr78=None)
    assert not [name for name, d in (("kind b with Reroll first", desc), ("in-scope exit without recorded RR78", exit_without_join))
                if dispatch.input_failure(pub, d) is None], "worker accepted an unbound RR78 route"


def m2_required_fields():
    docs, row, _, rule, first = old.capture_case()
    errors = []
    for name in ("public document identity absent", "scripted RR row contradictory", "reroll helper target fact absent",
                 "trade legs disagree with final R chosen pair"):
        d = copy.deepcopy(docs)
        index = d["records"]["rr_firings"][0]["evals"][0]["decision_row"]
        firing = d["records"]["rr_firings"][0]
        if name.startswith("public"):
            del d["public"]["copy"]
        elif name.startswith("scripted"):
            d["records"]["decisions"][index]["scripted_exclusions"] = {
                "rule": "RR78", "firing": firing["key"], "k": 0, "outcome": firing["evals"][0]["outcome"],
                "next": "stop:floor"}
        elif name.startswith("reroll"):
            del firing["helpers"][0]["card_sids"]
        else:
            td, tr, _ = extra._trade_docs()
            f = td["records"]["rr_firings"][0]
            before = dict(tr, step=f["step"], kind="a", proposal={"type": dispatch.rc.NEXT_ROUND}, rr_k=None,
                          rr_next="reroll", row=f["evals"][0]["decision_row"])
            f["evals"][-1]["eval"]["buy_sid"] += 1
            try:
                dispatch._rr78_facts(td, before)
            except dispatch._Gap:
                continue
            errors.append(name)
            continue
        got = dispatch.prepare(rule, d, first, "pass")
        if got["ok"] or got["reason"] != "reconstruction gap":
            errors.append(name)
    assert not errors, errors


def malformed_capture_part():
    allocation = r1._one_unit_allocation()
    docs = {"records": [1], "public": {}, "hidden": {}}
    [row] = dispatch.build_units(allocation, lambda *_: docs, lambda *_: [1, 0, "a"], "pass")
    assert row["reason"] == "reconstruction gap" and row["public"] is None and row["descriptor"] is None


def _timing_inputs(name):
    out = _out(name)
    unit = dispatch.alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)
    frames = {"K2": dispatch.alloc.RuleFrames([unit], [], [])}
    allocation = dispatch.alloc.allocate(frames)
    return out, frames, allocation, r1._unit_rows(allocation)


def stale_timing_manifest():
    out, frames, allocation, units = _timing_inputs("stale-timing")
    ledger = out / "ledger.jsonl"
    ledger.write_text("")
    args = SimpleNamespace(ledger=ledger, workers=1, cap_seconds=1000.0)

    def finish(*args):
        dispatch._append(ledger, {"mode": "timing", "host": dispatch.socket.gethostname(), "wall_seconds": 1.0,
                                  "status": "complete"})
        return "complete", {units[0]["unit"]: 1.0}

    with patch.object(dispatch, "_launch", side_effect=finish):
        assert dispatch._timing(args, units, out, [], 0.0) == 0
    receipt = json.loads((out / "timing_receipt.json").read_text())
    options = dict(frames=frames, units=units, units_of=None, cap_seconds=args.cap_seconds, workers=args.workers,
                   out=out / "dlog.json", units_out=out / "scoring.json")
    dlog.write_dlog(receipt, ledger, allocation, **options)
    units[0]["public"]["game/dollars"] += 1
    try:
        dlog.write_dlog(receipt, ledger, allocation, **options)
    except ValueError:
        return
    raise AssertionError("the receipt verified after changing the timed public input under the same unit name")


def dlog_unbound_budget():
    out, frames, allocation, units = _timing_inputs("dlog-budget")
    ledger = out / "ledger.jsonl"
    ledger.write_text("")
    receipt = r1._receipt([units[0]["unit"]], wall=10.0)
    kw = dict(frames=frames, units=units, units_of=None, cap_seconds=1000.0, workers=1,
              out=out / "dlog.json", units_out=out / "scoring.json")
    try:
        got = dlog.write_dlog(receipt, ledger, allocation, **kw)
    except ValueError:
        return
    assert False, f"uncharged timing receipt authorized D={got['D']}"


def dlog_forecast_change():
    out, frames, allocation, units = _timing_inputs("dlog-forecast")
    ledger = out / "ledger.jsonl"
    ledger.write_text("")
    args = SimpleNamespace(ledger=ledger, workers=1, cap_seconds=1000.0)

    def finish(*args):
        dispatch._append(ledger, {"mode": "timing", "host": dispatch.socket.gethostname(), "wall_seconds": 1.0,
                                  "status": "complete"})
        return "complete", {units[0]["unit"]: 1.0}

    with patch.object(dispatch, "_launch", side_effect=finish):
        assert dispatch._timing(args, units, out, [], 0.0) == 0
    receipt = json.loads((out / "timing_receipt.json").read_text())
    got = dlog.write_dlog(receipt, ledger, allocation, frames=frames, units=units, units_of=None,
                          cap_seconds=args.cap_seconds, workers=1, out=out / "dlog.json", units_out=out / "scoring.json")
    dispatch.verify_dlog(got, units, args)
    got["forecast_seconds"] *= 100
    try:
        dispatch.verify_dlog(got, units, args)
    except ValueError:
        return
    raise AssertionError("the verified 1.5x limit can change without changing the measured receipt or allocation")


def incomplete_gzip_unit():
    _, _, _, [u] = _timing_inputs("unit-schema")
    cells = u["descriptor"]["cells"]
    result = {"outcome": "not_cleared", "reason": None, "save": False}
    def arm():
        return {"flags": dict.fromkeys(arms.FLAG_KEYS, False), "trace": [], "start_hash": "0" * 64,
                "exit_cash": 0, "hand_decisions": 0, "adapter_rr78": False,
                "results": {c: dict(result) for c in cells}}

    doc = dispatch._unit_doc(u, {"pairs": {b: [{"status": "ok", "reason": None, "cash_diff": 0,
                                                "control": arm(), "treatment": arm()}] for b in dispatch.BANKS}}, 1)
    assert not dispatch.unit_problems(doc, u, 1)
    bad = []
    for name, change in (
        ("all allocated cells absent", lambda arm: arm.update(results={})),
        ("target payload absent", lambda arm: arm["results"].update({cells[0]: None})),
        ("flags absent", lambda arm: arm.pop("flags")),
    ):
        d = copy.deepcopy(doc)
        for b in dispatch.BANKS:
            for side in ("control", "treatment"):
                change(d["pairs"][b][0][side])
        out = HERE / "unit-schema" / "units" / f"{len(bad)}.json.gz"
        out.write_bytes(gzip.compress(json.dumps(d).encode()))
        if not dispatch.unit_problems(dispatch.read_unit(out), u, 1):
            bad.append(name)
    assert not bad, bad


def spawn_after_serialization_deadline():
    out = _out("serialize-deadline")
    clock, started = [0.0], []
    dumps = dispatch.json.dumps

    def serialize(obj, *a, **kw):
        if isinstance(obj, dict) and obj.get("descriptor", {}).get("token") == "u-000000000000000000000001":
            clock[0] += 1.0
        return dumps(obj, *a, **kw)

    def spawn(u, argv, payload):
        start = clock[0]
        started.append(start)
        return SimpleNamespace(unit=u, t0=start, paused=0.0, ended=lambda: start + 0.005, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 0, pid=1, returncode=0),
                               thread=SimpleNamespace(join=lambda: None), box={"out": b"ok"})

    with patch.object(dispatch, "_Proc", side_effect=spawn), patch.object(dispatch.json, "dumps", serialize), \
         patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
         patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
        dispatch._launch("run", r1._todo(["one", "two"]), 32, 1, 0.5, [], out, out / "ledger.jsonl",
                         lambda *_: True)
    assert len(started) == 1, started


def first_worker_after_battery():
    out = _out("battery-before-spawn")
    clock, started = [0.0], []
    def spawn(u, argv, payload):
        start = clock[0]
        started.append(start)
        return SimpleNamespace(unit=u, t0=start, paused=0.0, ended=lambda: start + 0.05, kill=lambda: None,
                               p=SimpleNamespace(poll=lambda: 0, pid=1, returncode=0),
                               thread=SimpleNamespace(join=lambda: None), box={"out": b"ok"})

    with patch.object(dispatch, "_Proc", side_effect=spawn), patch.object(dispatch, "POWER_EVERY", 0.01), \
         patch.object(dispatch, "power", side_effect=lambda: (clock[0] >= 0.4, "synthetic power")), \
         patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
         patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
        dispatch._launch("timing", r1._todo(["one"]), 32, 1, 1, [], out, out / "ledger.jsonl", lambda *_: True)
    [row] = dispatch._jsonl(out / "ledger.jsonl")
    assert abs(row["wall_seconds"] - 0.05) < 1e-9, row


def kill_error_charge():
    out = _out("kill-error")
    clock = [0.0]

    def kill():
        raise OSError("synthetic teardown error")

    def spawn(u, argv, payload):
        return SimpleNamespace(unit=u, t0=clock[0], paused=0.0, ended=lambda: clock[0],
                               kill=kill, p=SimpleNamespace(poll=lambda: None, pid=1), box={})

    original = dispatch.signal.getsignal(dispatch.signal.SIGTERM)
    ledger = out / "ledger.jsonl"
    try:
        with patch.object(dispatch, "_Proc", side_effect=spawn), \
             patch.object(dispatch.time, "monotonic", lambda: clock[0]), \
             patch.object(dispatch.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + t)):
            try:
                dispatch._launch("run", r1._todo(["one"]), 32, 1, 0.01, [], out, ledger, lambda *_: True)
            except OSError:
                pass
        restored = dispatch.signal.getsignal(dispatch.signal.SIGTERM) == original
    finally:
        dispatch.signal.signal(dispatch.signal.SIGTERM, original)
    rows = dispatch._jsonl(ledger)
    assert restored and rows and rows[-1]["status"] == "failed", (restored, rows)


def boss_eval_engine_contract():
    # Select and clear development Boss blinds with the installed wheel.
    seen = []
    actual = policy._evaluates

    def observed(d, cell):
        seen.append((cell, d["round_resets"]["ante"], d["game"]["blind_on_deck"],
                     d["round_resets"]["blind_states"].get("Boss")))
        return actual(d, cell)

    with patch.object(policy, "_evaluates", side_effect=observed):
        for ante in (5, 8):
            public = cases._late(cases._pub(364, 8), "Boss", ante)
            desc = cases._desc(cases._ex(364, 8)["visit"], rr78=cases.STOP, cells=[f"A{ante}-Boss"])
            arms.play_pair(public, desc, "A", 2)
    boss = {x for x in seen if x[0] in ("A5-Boss", "A8-Boss")}
    print(f"  native entries at round_eval: {sorted(boss)}")
    assert {x[0] for x in boss} == {"A5-Boss", "A8-Boss"}
    assert all(current == int(cell[1]) + 1 and slot == "Boss" for cell, current, slot, _ in boss)
    d = {"round_resets": {"ante": 8, "blind_states": {"Boss": "Defeated"}}, "game": {"blind_on_deck": "Boss"}}
    assert not actual(d, "A8-Boss"), "accepted a non-advancing final Boss evaluation"


def disk_counted_across_outputs():
    units, args, out, _ = r1._bound_setup(HERE / "disk")
    prior = _out("disk-prior")
    cap = 70_000
    (prior / "units" / "existing.json.gz").write_bytes(b"x" * cap)
    # The independently recorded previous OUT uses the entire host budget.
    dispatch._append(Path(args.ledger), {"mode": "timing", "host": dispatch.socket.gethostname(),
                                       "wall_seconds": 1.0, "status": "complete", "out": str(prior)})
    args.disk_cap_bytes = cap
    launch = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", launch):
        dispatch._run(args, dispatch._ordered(units), out, [], 1, 0)
    assert not launch.calls and not list((out / "units").glob("*.json.gz")), "per-OUT check ignored another OUT"


def isolation_failure_then_resume():
    units, args, out, _ = r1._bound_setup(HERE / "isolation")
    child = [sys.executable, "-c", "import sys; sys.stdin.buffer.read(); "
             "raise AssertionError('isolation_state changed around the control continuation')"]
    with patch.object(dispatch, "worker_argv", return_value=child):
        assert dispatch._run(args, units, out, [], 0, 0) != 0
    failed = json.loads((out / "exit.json").read_text())
    charge = dispatch._jsonl(Path(args.ledger))[-1]["wall_seconds"]
    launch = r1._FakeLaunch(lambda u: r1._worker_out(u["descriptor"]["token"], 32))
    with patch.object(dispatch, "_launch", launch):
        dispatch._run(args, units, out, [], charge, charge)
    assert failed["status"] == "failed" and not launch.calls, f"resumed an isolation failure: {failed}, {launch.calls}"


if __name__ == "__main__":
    HERE = Path(tempfile.mkdtemp(prefix="probe-", dir=PROBE_DIR))
    print(f"Artifacts: {HERE}")
    probes = [r1_launch_variants, engine_legal_tuples, unknown_target_info, ox_enabled_unknown_after_boss, rr_route_binding,
              m2_required_fields, malformed_capture_part, stale_timing_manifest, dlog_unbound_budget, dlog_forecast_change,
              incomplete_gzip_unit, spawn_after_serialization_deadline, first_worker_after_battery, kill_error_charge,
              boss_eval_engine_contract,
              disk_counted_across_outputs, isolation_failure_then_resume]
    bad = 0
    for fn in probes:
        if len(sys.argv) > 1 and fn.__name__ not in sys.argv[1:]:
            continue
        try:
            fn()
            print(f"{fn.__name__}: PASS", flush=True)
        except Exception as e:
            bad += 1
            print(f"{fn.__name__}: RED {type(e).__name__}: {e}", flush=True)
    sys.exit(bool(bad))
