"""Replay gate round 3. Run with python -B. All OUTs, receipts and states are synthetic."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts" / "round32_replay_gate.py").is_file())
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]


def firewall(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        if "round32_phase1" in Path(os.fsdecode(args[0])).parts:
            raise PermissionError("Phase 1 states and fixtures are outside this probe")


sys.addaudithook(firewall)
import round32_replay_gate as gate
import test_round32_p2_stage1_r1 as samples

T = samples.T


def scratch(name):
    return Path(tempfile.mkdtemp(prefix=f"{name}-", dir=HERE))


def accept(out, doc):
    samples._accept(out, doc["copy"], doc["deal"], {"records": samples._gz(doc)})


def new_case(out=None):
    if out is None:
        out = scratch("case")
    (out / "capture").mkdir(exist_ok=True)
    return out, samples._freeze_log(out / "campaign.tsv")


def run(out, log, *, capture=None):
    return gate.run(verdict=out / "verdict.json", capture=capture or out / "capture",
                    replay_list=gate.REPLAY_LIST, campaign_log=log)


def malformed_check1_helper():
    firing, _, _ = T._swap_case()
    r2 = __import__("test_round32_p2_stage1_r2")
    fx = {"pre_hash": "initial", "stop": firing["stop"], "helper_trace": copy.deepcopy(firing["helpers"])}
    trace = r2._trace(gate, firing["helpers"], firing["stop"])
    assert gate.compare_check1(fx, "initial", trace)["status"] == "equal"
    sell = fx["helper_trace"][1]
    sell["type"] += 0.5
    sell["entity_sid"] = float(sell["entity_sid"])
    got = gate.compare_check1(fx, "initial", trace)
    assert got["status"] != "equal", f"noninteger helper type and identity compared {got['status']}"


def duplicate_decision_point():
    docs, key, deal = samples._g2_docs(gate.pm)
    assert gate._check2(docs, key, 0, deal)["status"] == "equal"
    row = docs["records"]["decisions"][0]
    docs["records"]["decisions"].append({**row, "row": row["row"] + 1})
    got = gate._check2(docs, key, 0, deal)
    assert got["status"] != "equal", "two decision rows at the same full capture point compared equal"


def foreign_decision_row():
    out = scratch("foreign")
    good = T._synthetic_game(2, 900110, [T.GOOD])
    foreign = T._synthetic_game(2, 900111, [T.GOOD])
    foreign["decisions"][0]["deal"] = 900110
    accept(out, good)
    accept(out, foreign)
    got, _, _ = samples._compute(gate, out / "capture")
    assert not got["pass"] and got["fresh_set"]["incomplete"]
    assert samples._members(got) == samples._firing_keys(good)


def fresh_gap(name, mutate):
    out = scratch(name)
    good = T._synthetic_game(2, 900110, [T.GOOD])
    suspect = T._synthetic_game(2, 900111, [T.GOOD])
    accept(out, good)
    mutate(suspect)
    accept(out, suspect)
    got, _, _ = samples._compute(gate, out / "capture")
    assert isinstance(got, dict), f"verified OUT did not yield a binding verdict: {got}"
    assert not got["pass"] and got["fresh_set"]["incomplete"], (
        f"pass={got['pass']}, fresh population={got['fresh_set']['population_size']}, "
        f"population gaps={got['fresh_set']['incomplete']}")
    assert samples._firing_keys(good) <= samples._members(got)


def partial_consistent_pair_count():
    def mutate(doc):
        ev = doc["rr_firings"][0]["evals"][0]
        assert gate._eligible_complete({**ev, "rows": doc["r_pairs"]})
        doc["r_pairs"].pop()
        ev["pairs"] -= 1
        assert not gate._eligible_complete({**ev, "rows": doc["r_pairs"]})

    fresh_gap("short-pairs", mutate)


def removed_evaluation():
    def mutate(doc):
        f = doc["rr_firings"][0]
        f["evals"].clear()
        doc["r_pairs"].clear()
        assert f["evaluations"] == 1

    fresh_gap("missing-eval", mutate)


def unknown_buy_key():
    def mutate(doc):
        doc["r_pairs"][-1]["buy_key"] = None

    fresh_gap("missing-buy-kind", mutate)



def known_members_remain_under_gap():
    out = scratch("keep-known")
    good = T._synthetic_game(2, 900110, [T.GOOD])
    partial = T._synthetic_game(2, 900111, [T.GOOD])
    partial["r_pairs"].pop(0)
    assert partial["r_pairs"][0]["buy_key"] == gate.rb.FORTUNE_TELLER
    for doc in (good, partial):
        accept(out, doc)
    got, c1, c2 = samples._compute(gate, out / "capture")
    assert not got["pass"] and got["fresh_set"]["incomplete"]
    assert samples._members(got) == samples._firing_keys(good) | samples._firing_keys(partial)
    assert len(c1) == 20 and len(c2) == 49 + len(samples._members(got))


def receipt_failed_selection_evidence():
    out = scratch("receipt-failure")
    good = T._synthetic_game(2, 900110, [T.GOOD])
    suspect = T._synthetic_game(2, 900111, [samples.NONQ])
    accept(out, good)
    accept(out, suspect)
    ledger = out / "ledger.jsonl"
    rows = [json.loads(r) for r in ledger.read_text().splitlines()]
    row = rows[-1]
    receipt = out / row["coverage"]["file"]
    cov = json.loads(receipt.read_bytes())
    cov["fields"]["firings"] = ["R pair buy key does not match the shelf card at the decision point"]
    raw = json.dumps(cov).encode()
    receipt.write_bytes(raw)
    row["coverage"]["sha256"] = hashlib.sha256(raw).hexdigest()
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows))
    games = gate.acceptance.accepted_games(out, "census")
    assert games[(2, 900111)]["coverage"]["fields"]["firings"]
    got, _, _ = samples._compute(gate, out / "capture")
    assert isinstance(got, dict), f"verified OUT did not yield a binding verdict: {got}"
    assert not got["pass"] and got["fresh_set"]["incomplete"], (
        "receipt identifies an unresolved pair's buy key, yet fresh population is reported complete")


def stale_dependency_cache_moved():
    out, log = new_case(scratch("moved-cache"))
    driver = r"""
from pathlib import Path
import importlib.util
import py_compile
import sys

root, out, log = map(Path, sys.argv[1:])
scripts = root / "scripts"
sys.path.insert(0, str(scripts))
compiled = scripts / "round32_p2_check.py"
altered = out / "altered.py"
altered.write_bytes(compiled.read_bytes() + b"\nROUND3_FROM_STALE_CACHE = True\n")
cache = Path(importlib.util.cache_from_source(str(compiled)))
assert cache.is_relative_to(out)
py_compile.compile(str(altered), cfile=str(cache), dfile=str(compiled), doraise=True,
                   invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
import round32_replay_gate as gate
if not getattr(gate.checker, "ROUND3_FROM_STALE_CACHE", False):
    print("source loaded")
    sys.exit(0)
cache.rename(out / "saved.pyc")
gate.compute = lambda *_: {"pass": True, "used_stale_checker": gate.checker.ROUND3_FROM_STALE_CACHE}
try:
    gate.run(verdict=out / "verdict.json", capture=out / "capture",
             replay_list=gate.REPLAY_LIST, campaign_log=log)
except gate.GateRefused:
    print("refused")
else:
    print("published from stale import")
"""
    p = subprocess.run([sys.executable, "-B", "-X", f"pycache_prefix={out / 'cache'}", "-c", driver,
                        str(ROOT), str(out), str(log)], capture_output=True, text=True, check=True)
    assert p.stdout.strip() in {"source loaded", "refused"}, p.stdout.strip()


def copied_nonempty_out(rebase_receipt_paths=False):
    a, log_a = new_case(scratch("copy-source"))
    b, log_b = new_case(scratch("copy-dest"))
    doc = T._synthetic_game(2, 900110, [T.GOOD])
    accept(a, doc)
    # A byte-for-byte copy of all receipt-bound files. Preserve ledger metadata too.
    for p in a.rglob("*"):
        if p.is_file() and p != log_a:
            dest = b / p.relative_to(a)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
    if rebase_receipt_paths:
        ledger = b / "ledger.jsonl"
        row = json.loads(ledger.read_text())
        row["file"] = str(b / "ckpt" / Path(row["file"]).name)
        ledger.write_text(json.dumps(row) + "\n")
        original = gate.acceptance.accepted_games(a, "census")
        copied = gate.acceptance.accepted_games(b, "census")
        assert original.keys() == copied.keys()
        for key in original:
            assert original[key]["line"] == copied[key]["line"]
            assert original[key]["coverage"] == copied[key]["coverage"]
    else:
        assert gate.input_snapshot(a / "capture") == gate.input_snapshot(b / "capture")
    with patch.object(gate, "compute", return_value={"pass": False}) as compute:
        run(a, log_a)
        try:
            run(b, log_b)
        except gate.GateRefused:
            pass
        assert compute.call_count == 1 and not (b / "verdict.json").exists(), (
            "a copy of the same verified accepted data reached compute after the first verdict")


def copied_out_with_rebased_receipt_path():
    copied_nonempty_out(rebase_receipt_paths=True)


def disappeared_verdict_after_rename():
    out, log = new_case(scratch("publish-interrupted"))
    accept(out, T._synthetic_game(2, 900110, [T.GOOD]))
    target = out / "verdict.json"
    rename = os.rename

    def interrupt_after_rename(src, dst, *args, **kwargs):
        rename(src, dst, *args, **kwargs)
        if Path(dst) == target:
            raise InterruptedError("simulated process death after the verdict rename")

    with patch.object(gate, "compute", return_value={"pass": False}), patch.object(gate.os, "rename",
                                                                                  interrupt_after_rename):
        try:
            run(out, log)
        except InterruptedError:
            pass
    assert json.loads(target.read_bytes())["pass"] is False
    target.rename(out / "archived-first-verdict.json")
    samples._retry_row(log)
    with patch.object(gate, "compute", return_value={"pass": True}) as compute:
        try:
            run(out, log)
        except gate.GateRefused:
            pass
        assert not compute.called, "retry reached compute after the first verdict was published and moved"


def transient_out_replacement():
    out, log = new_case(scratch("transient-out"))
    accept(out, T._synthetic_game(2, 900110, [T.GOOD]))
    path = out / "ledger.jsonl"
    first = path.read_bytes()
    accept(out, T._synthetic_game(2, 900111, [T.GOOD]))
    changed = path.read_bytes()
    path.write_bytes(first)
    compute = gate.compute

    def temporary_change(*args, **kwargs):
        path.write_bytes(changed)
        try:
            return compute(*args, **kwargs)
        finally:
            path.write_bytes(first)

    with patch.object(gate, "compute", temporary_change), patch.object(
            gate, "_check1", return_value={"status": "equal"}), patch.object(
            gate, "_check2", return_value={"status": "equal"}):
        try:
            got = run(out, log)
        except gate.GateRefused:
            return
    marker = json.loads((out / "verdict.json.started").read_bytes())
    assert marker["input_snapshot"] == gate.input_snapshot(out / "capture")
    assert got["accepted_games"] == 1, f"claim binds 1 game but published verdict compares {got['accepted_games']}"


def absent_capture_consumes_attempt():
    out = scratch("missing-capture")
    log = samples._freeze_log(out / "campaign.tsv")
    with patch.object(gate, "compute", return_value={"pass": False}) as compute:
        try:
            run(out, log)
        except (gate.GateRefused, ValueError):
            pass
        assert not compute.called and not (out / "verdict.json.started").exists(), (
            "nonexistent capture folder with no acceptance ledger spent attempt 1")


def corrupt_receipt_can_be_restored():
    out, log = new_case(scratch("recoverable-invalid"))
    accept(out, T._synthetic_game(2, 900110, [T.GOOD]))
    part = next((out / "capture" / "records").iterdir())
    raw = part.read_bytes()
    part.write_bytes(raw + b"changed")
    with patch.object(gate, "compute", return_value={"pass": False}) as compute:
        try:
            run(out, log)
        except (gate.GateRefused, ValueError):
            pass
        assert compute.call_count == 0
        assert not (out / "verdict.json.started").exists()
        part.write_bytes(raw)
        assert run(out, log)["pass"] is False
        assert compute.call_count == 1


PROBES = (
    malformed_check1_helper, duplicate_decision_point, foreign_decision_row, partial_consistent_pair_count,
    removed_evaluation, unknown_buy_key, known_members_remain_under_gap, receipt_failed_selection_evidence,
    stale_dependency_cache_moved,
    copied_nonempty_out, copied_out_with_rebased_receipt_path, disappeared_verdict_after_rename,
    transient_out_replacement, absent_capture_consumes_attempt,
    corrupt_receipt_can_be_restored,
)

if __name__ == "__main__":
    failures = []
    for probe in PROBES:
        if len(sys.argv) > 1 and probe.__name__ not in sys.argv[1:]:
            continue
        try:
            probe()
        except Exception as e:
            failures.append(probe.__name__)
            print(f"RED {probe.__name__}: {type(e).__name__}: {e}", flush=True)
        else:
            print(f"GREEN {probe.__name__}", flush=True)
    sys.exit(bool(failures))
