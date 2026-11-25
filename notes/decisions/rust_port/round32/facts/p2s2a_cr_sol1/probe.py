"""Red acceptance probes. Run from the worktree with the pinned Python.

All data are synthetic or derived from Round 24 development exits.
"""
import copy
import json
import os
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts").is_dir())
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]

import jackdaw.engine.actions as A
import round32_p2_arms as arms
import round32_p2_dispatch as dispatch
import round32_p2_policy as policy
import round32_rules as rules
import test_round32_p2_stage2a as cases


def pair_stop():
    public, desc = cases._credit_case(4, rule="K4")
    visited = []

    def qualify(arm, dr, rule_arm):
        visited.append(rule_arm)
        if not rule_arm:
            raise policy.Stop("private history")

    with patch.object(arms, "_qualifying", side_effect=qualify), patch.object(policy, "play_horizon"):
        got = arms.play_pair(public, desc, "A", 0)
    assert got["status"] == "unsupported"
    assert visited == [False], f"started treatment after first unsupported condition: {visited}"


def zero_debit():
    public, desc = cases._credit_case(4, free=1, rule="K4")
    public["game/dollars"] = -1  # Synthetic cash after a candidate, below zero under Credit Card.
    built = cases._rebuild(public, desc, "A", 0)
    arm = policy.Arm(built.game)
    assert arm.game.check(A.Reroll()) is None
    with patch.object(arms, "_candidate"), patch.object(arms, "_exit"), patch.object(policy, "run_s32"):
        arms._qualifying(arm, arms._Draw(built, "A", 0), True)
    assert [s["action"] for s in arm.trace] == ["Reroll"] and not arm.refused_first, (
        f"legal free reroll rejected with cash -1: {arm.trace}, refusal={arm.refused_first}"
    )


def missing_price():
    public, desc = cases._credit_case(4, rule="K4")
    built = cases._rebuild(public, desc, "A", 0)
    live = built.game
    dr = arms._Draw(built, "A", 0)
    state = live.to_dict()
    del state["current_round"]["reroll_cost"]
    arm = policy.Arm(SimpleNamespace(to_dict=lambda: state, check=live.check))
    with patch.object(arms, "_candidate"), patch.object(arms, "_exit"), patch.object(policy, "run_s32"):
        arms._play(arm, dr, public, True)
    assert arm.stop, "unknown required price must become a missing pair"


def k4_known_illegal():
    game = SimpleNamespace(to_dict=lambda: {"areas": {"consumables": [{"sort_id": 7}]}},
                           check=lambda action: "known illegal")
    arm = policy.Arm(game, k4_sid=7)
    with patch.object(arms, "_ut", return_value=rules.Tuple_("tuple", (0,))):
        try:
            action = arms._k4_try(arm)
        except policy.Stop as exc:
            raise AssertionError(f"known unavailable K4 use stopped the pair: {exc}") from exc
    assert action is None


HORIZON_ANCHOR = {"round_resets/ante": 8,
                  "round_resets/blind_states": {"Small": "Defeated", "Big": "Defeated", "Boss": "Select"}}


def blind_relabel():
    # A stale progression table says Boss. The settled SelectBlind enters Big.
    snapshots = [
        {"phase": "blind_select", "round_resets": {"ante": 8, "blind_states": HORIZON_ANCHOR["round_resets/blind_states"]}},
        {"phase": "selecting_hand", "round_resets": {"ante": 8, "blind_states": {"Big": "Current", "Boss": "Select"}},
         "game": {"blind_on_deck": "Big"}, "blind": {"key": "bl_big", "disabled": False, "chips": 100}},
        {"phase": "round_eval", "game": {"chips": 100}},
    ]
    arm = policy.Arm(SimpleNamespace(to_dict=lambda: snapshots[0], check=lambda action: None))
    with patch.object(policy, "step", side_effect=lambda *args: snapshots.pop(0)), \
         patch.object(policy, "face_down", return_value=False), patch.object(policy, "hand_decision"):
        try:
            policy.play_horizon(arm, HORIZON_ANCHOR, "round32-p2-A:0")
        except policy.Stop as exc:
            assert str(exc) == "blind progression"
            return
    assert not arm.cleared, f"credited {arm.cleared} to the wrong blind"


def capture_case():
    docs, _, _, _ = cases._capture_docs()
    firing = docs["records"]["rr_firings"][0]
    row = docs["records"]["decisions"][firing["evals"][0]["decision_row"]]
    rule = cases._selecting_rule(docs, row)
    first = cases._first(row)
    assert dispatch.prepare(rule, docs, first, "pass")["ok"]
    return docs, row, firing, rule, first


def join_duplicate():
    docs, row, _, rule, first = capture_case()
    for name in ("public", "hidden"):
        docs[name]["records"].append(copy.deepcopy(docs[name]["records"][row["public_ref"]]))
    got = dispatch.prepare(rule, docs, first, "pass")
    assert not got["ok"] and got["reason"] == "reconstruction gap", "accepted ambiguous artifact keys"


def join_foreign():
    docs, row, firing, rule, first = capture_case()
    foreign = firing["key"].split(":")
    foreign[1] = str(int(foreign[1]) + 1)
    firing["key"] = row["rr_firing"] = ":".join(foreign)
    got = dispatch.prepare(rule, docs, first, "pass")
    assert not got["ok"] and got["reason"] == "reconstruction gap", "accepted foreign firing key"


def join_wrong_step():
    docs, _, firing, rule, first = capture_case()
    firing["evals"][0]["next"] = "stop:floor"
    got = dispatch.prepare(rule, docs, first, "pass")
    assert not got["ok"] and got["reason"] == "reconstruction gap", "accepted a stop against the archived reroll helper"


def join_wrong_blob():
    docs, row, _, rule, first = capture_case()
    ref = docs["public"]["records"][row["public_ref"]]["parts"]["game/dollars"]
    docs["public"]["blobs"][ref] += 1
    got = dispatch.prepare(rule, docs, first, "pass")
    assert not got["ok"] and got["reason"] == "reconstruction gap", "accepted a value under the wrong blob digest"


def missing_map_detail():
    docs, row, _, rule, first = capture_case()
    pub, hidden = dispatch.rc.record_state(docs["public"], docs["hidden"], row["public_ref"])
    pub["sets/used_vouchers"] = ["v_grabber"]
    with patch.object(dispatch, "_anchor", return_value=(row, pub, hidden)):
        got = dispatch.prepare(rule, docs, first, "pass")
    assert got["reason"] == "unsupported", got
    assert "an owned voucher" in repr(got), "normalized refusal lost the map message"


def absent_anchor():
    rule = "K2"
    unit = dispatch.alloc.Unit(rule, 1, 2, "A8-Boss", "loss", 1.0)
    alloc = dispatch.alloc.allocate({rule: dispatch.alloc.RuleFrames([unit], [], [])})
    docs = {"records": {"copy": 1, "deal": 2, "decisions": [{"step": 1, "order": 0, "kind": "a"}]}}
    rows = dispatch.build_units(alloc, lambda *args: docs, lambda *args: None, "pass")
    assert len(rows) == 1 and rows[0]["reason"] == "reconstruction gap"


def normalized_shape():
    docs, row, _, rule, first = capture_case()
    pub, hidden = dispatch.rc.record_state(docs["public"], docs["hidden"], row["public_ref"])
    row["phase"], row["proposal"] = "pack_opening", None
    row["resolved"] = {"type": dispatch.rc.SKIP_PACK}
    pub["pack"] = {"return_phase": "shop"}
    with patch.object(dispatch, "_anchor", return_value=(row, pub, hidden)), \
         patch.object(dispatch.checker, "scorable", return_value={"ok": False, "reason": "unsupported"}):
        got = dispatch.prepare(rule, docs, first, "pass")
    assert got["reason"] == "unsupported", f"pack classified as {got['reason']}"


def descriptor_leak():
    public, desc = cases._instant_anchor()
    desc = cases._desc(desc, token="opaque", cells=["A8-Boss"])
    desc["first_action"]["archive_path"] = "synthetic-source"
    unit = {"unit": "one", "public": public, "descriptor": desc}
    received = []
    with patch.object(dispatch, "_Proc", side_effect=lambda u, argv, payload: received.append(payload) or
                      (_ for _ in ()).throw(ValueError("stop at the worker boundary"))):
        try:
            dispatch._launch("timing", [unit], 32, 1, 10, [], HERE, HERE / "leak.ledger", None)
        except ValueError:
            pass
    assert not any(b"synthetic-source" in line for line in received), "private descriptor key reached child stdin"


def receipt_oversized():
    receipt = cases._receipt(n=21, workers=1, active=60.0)
    try:
        dispatch.check_receipt(receipt, 1)
    except ValueError:
        return
    raise AssertionError("accepted timing receipt for 21 units")


def receipt_against_empty_frame():
    receipt = cases._receipt(n=1, workers=1, active=60.0)
    try:
        got = dispatch.choose_D(receipt, 100.0, 1, frames={})
    except ValueError:
        return
    assert got["shortfall"], f"chose D={got['D']} from a timing receipt impossible for this frame"


def equality_fit():
    unit = dispatch.alloc.Unit("K2", 1, 2, "A8-Boss", "loss", 1.0)
    frames = {"K2": dispatch.alloc.RuleFrames([unit], [], [])}
    # At D=256 both sides equal 8.0. The uncancelled expression rounds up.
    active = 9 / 17
    got = dispatch.choose_D(cases._receipt(n=1, wall=1.0, active=active, workers=3), 10.0, 3, frames)
    assert got["D"] == 256, f"equal forecast misses: active={active!r} D={got['D']}"


def resume_incomplete():
    out = HERE / "resume"
    (out / "units").mkdir(parents=True, exist_ok=True)
    dpath = out / "dlog.json"
    dpath.write_text(json.dumps({"D": 32, "host": socket.gethostname(), "workers": 1, "forecast_seconds": 10.0}))
    args = SimpleNamespace(d_log=str(dpath), cap_seconds=60.0, workers=1, ledger=str(out / "ledger.jsonl"))
    units = [{"unit": "one", "ok": True, "descriptor": {"token": "opaque"}}]
    # Make the normal binding, then emulate a partial or malformed result under that binding.
    with patch.object(dispatch, "_launch", return_value=("interrupted", {})):
        dispatch._run(args, units, out, [], 0, 0)
    (out / "units" / "one.json").write_text('{"unit":"one","token":"opaque","pairs":{"A":[]}}')
    with patch.object(dispatch, "_launch", return_value=("interrupted", {})) as launch:
        dispatch._run(args, units, out, [], 0, 0)
    assert launch.called or json.loads((out / "exit.json").read_text())["status"] != "complete", (
        "resume reported complete from filename alone"
    )


def unbound_dlog():
    out = HERE / "unbound-dlog"
    out.mkdir(exist_ok=True)
    dpath = out / "dlog.json"
    dpath.write_text(json.dumps({"D": 256, "host": socket.gethostname(), "workers": 1, "forecast_seconds": 10.0}))
    args = SimpleNamespace(d_log=str(dpath), cap_seconds=60.0, workers=1, ledger=str(out / "ledger.jsonl"))
    units = [{"unit": "one", "ok": True}]
    with patch.object(dispatch, "_launch", return_value=("interrupted", {})) as launch:
        try:
            dispatch._run(args, units, out, [], 0, 0)
        except ValueError:
            return
    assert not launch.called, "scoring launched with a D log unbound to a receipt or allocation"


def cap_before_refill():
    clock = [0.0]
    started = []

    class Proc:
        def __init__(self, u, argv, payload):
            self.unit, self.t0, self.paused, self.box = u, clock[0], 0.0, {"out": b"ok"}
            self.p = SimpleNamespace(poll=lambda: 0, pid=1, returncode=0)
            self.thread = SimpleNamespace(join=lambda: None)
            started.append((u["unit"], clock[0]))

        def kill(self):
            pass

    def complete(u, raw):
        clock[0] += 1.0
        return True

    todo = [{"unit": n, "public": {}, "descriptor": {}} for n in ("one", "two")]
    with ExitStack() as stack:
        for target, attr, value in (
            (dispatch, "_Proc", Proc), (dispatch.time, "monotonic", lambda: clock[0]),
            (dispatch.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)),
        ):
            stack.enter_context(patch.object(target, attr, value))
        dispatch._launch("run", todo, 32, 1, 0.5, [], HERE, HERE / "refill.ledger", complete)
    assert len(started) == 1, f"dispatched again after the deadline: {started}"


def wrong_game_manifest():
    docs, row, _, rule, first = capture_case()
    copy_, deal = docs["records"]["copy"], docs["records"]["deal"]
    wrong = dispatch.alloc.Unit(rule, copy_, deal + 1, "A8-Boss", "loss", 1.0)
    allocation = dispatch.alloc.allocate({rule: dispatch.alloc.RuleFrames([wrong], [], [])})
    try:
        units = dispatch.build_units(allocation, lambda *args: docs, lambda *args: first, "pass")
    except ValueError:
        return
    assert not units[0]["ok"], "an anchor from one deal was attached to another deal's allocated weight"


def no_candidate():
    i, public = cases._cheap_anchor(1)[0]
    desc = cases._desc(cases._ex(i, 0)["visit"], rr78=cases.STOP, rule="K4", cells=["A8-Boss"])
    try:
        got = arms.play_pair(public, desc, "A", 0)
    except (ValueError, arms.pm.Malformed):
        return
    assert got["status"] != "ok", "K4 scored without taking any candidate action"


def cleanup_charge():
    out = HERE / "cleanup"
    out.mkdir(exist_ok=True)
    ledger = out / "ledger.jsonl"
    before = dispatch._jsonl(ledger)
    proc = SimpleNamespace(unit={"unit": "one"}, t0=0.0, paused=0.0,
                           p=SimpleNamespace(pid=1, poll=lambda: None), kill=lambda: None)
    append = dispatch._append

    def fail_worker_log(path, row):
        if path.name == "workers.jsonl":
            raise OSError("synthetic log write error")
        return append(path, row)

    todo = [{"unit": "one", "public": {}, "descriptor": {}}]
    with patch.object(dispatch, "_Proc", return_value=proc), patch.object(dispatch, "_append", fail_worker_log):
        try:
            dispatch._launch("run", todo, 32, 1, 0.01, [], out, ledger, None)
        except OSError:
            pass
    assert len(dispatch._jsonl(ledger)) == len(before) + 1, "lost launch charge on worker-log failure"


def wall_through_last_worker():
    out = HERE / "wall"
    out.mkdir(exist_ok=True)
    clock = [0.0]

    class Proc:
        def __init__(self, unit, argv, payload):
            self.unit, self.t0, self.paused, self.box = unit, clock[0], 0.0, {"out": b"ok"}
            self.p = SimpleNamespace(poll=lambda: 0, pid=1, returncode=0)
            self.thread = SimpleNamespace(join=lambda: None)

    def complete(u, raw):
        clock[0] += 1
        return True

    todo = [{"unit": "one", "public": {}, "descriptor": {}}]
    with ExitStack() as stack:
        for target, attr, value in (
            (dispatch, "_Proc", Proc), (dispatch.time, "monotonic", lambda: clock[0]),
            (dispatch.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)),
        ):
            stack.enter_context(patch.object(target, attr, value))
        status, active = dispatch._launch("timing", todo, 32, 1, 10.0, [], out, out / "ledger.jsonl", complete)
    wall = dispatch._jsonl(out / "ledger.jsonl")[-1]["wall_seconds"]
    assert status == "complete"
    assert wall < 0.1 and active["one"] < 0.1, (
        f"charged result processing after the last worker had ended: {wall=}, {active=}"
    )


def worker_process_identity():
    i, public = cases._cheap_anchor(1)[0]
    desc = cases._desc(cases._ex(i, 0)["visit"], rr78=cases.STOP, cells=["A8-Boss"])
    data = json.dumps({"public": public, "descriptor": desc, "D": 1}).encode()
    results = []
    for salt in ("19", "97"):
        result = subprocess.run(dispatch.worker_argv([]), input=data, capture_output=True, check=True,
                                env=dict(os.environ, PYTHONHASHSEED=salt))
        results.append(json.loads(result.stdout))
    assert results[0] == results[1], "worker output changed with PYTHONHASHSEED"


if __name__ == "__main__":
    selectable = {n: fn for n, fn in list(globals().items()) if callable(fn) and
                  getattr(fn, "__module__", None) == "__main__" and n != "capture_case"}
    bad = 0
    for name in sys.argv[1:] or selectable:
        try:
            selectable[name]()
            print(f"{name}: PASS", flush=True)
        except Exception as exc:
            bad += 1
            print(f"{name}: RED {type(exc).__name__}: {exc}", flush=True)
    sys.exit(bool(bad))
