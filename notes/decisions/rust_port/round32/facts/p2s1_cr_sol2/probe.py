"""Round 32 stage 1 review r2. All gate inputs are synthetic.

Run with the Round 32 Python from the repository. Individual probe names
can be supplied on the command line.
"""
import copy
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests"), str(HERE.parent / "p2s1_cr_sol1")]

import probe as r1
import round32_replay_gate as gate
import test_round32_p2_stage1_r1 as samples

T = r1.fixtures
rc = r1.rc


def helper_target_tuple():
    firing, pairs, got = T._swap_case()
    fx = {"pre_hash": "initial", "stop": firing["stop"], "helper_trace": copy.deepcopy(firing["helpers"])}
    from jackdaw.engine.actions import BuyCard, Reroll, SellCard

    trace = gate.rb.Firing(
        actions=[{"action": a, "entity_sid": i} for a, i in
                 [(Reroll(), None), (SellCard(area="jokers", card_index=0), 12), (BuyCard(shop_index=0), 41)]],
        hashes=[h["hash_after"] for h in firing["helpers"]], stop="swap")
    assert gate.compare_check1(fx, "initial", trace)["status"] == "equal"
    assert T._cmp(gate, firing, 1, pairs, got[1])["status"] == "equal"
    for h in (fx["helper_trace"][1], firing["helpers"][1]):
        h.update(cards=[0], card_sids=[42])
    c1 = gate.compare_check1(fx, "initial", trace)["status"]
    c2 = T._cmp(gate, firing, 1, pairs, got[1])["status"]
    assert c1 != "equal" and c2 != "equal", f"helper selection was ignored by Check 1={c1}, Check 2={c2}"


def decision_artifact_uniqueness():
    docs, key, deal = samples._g2_docs(r1.pm)
    assert gate._check2(docs, key, 0, deal)["status"] == "equal"
    for name in ("public", "hidden"):
        records = docs[name]["records"]
        records.append(copy.deepcopy(records[0]))
    assert not rc.public_doc_failures(docs["public"]), "public schema must admit the duplicate for the probe"
    result = gate._check2(docs, key, 0, deal)
    assert result["status"] != "equal", "a duplicate full capture key still produces Check 2 equality"


def accepted_records_identity():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        out = Path(tmp)
        good = T._synthetic_game(2, 900110, [T.GOOD])
        wrong_game = T._synthetic_game(1, 980052, [T.GOOD])
        samples._accept(out, 2, 900110, {"records": samples._gz(good)})
        samples._accept(out, 2, 900111, {"records": samples._gz(wrong_game)})
        assert (2, 900111) in gate.acceptance.accepted_games(out, "census")

        result, _, _ = samples._compute(gate, out / "capture")
        assert isinstance(result, dict), result
        assert not result["pass"] and result["fresh_set"]["incomplete"], (
            "a non-excluded accepted game's records name an excluded game and disappear from the fresh audit")


def fresh_partial_pairs():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        out = Path(tmp)
        good = T._synthetic_game(2, 900110, [T.GOOD])
        partial = T._synthetic_game(2, 900111, [T.GOOD])
        partial["r_pairs"] = [p for p in partial["r_pairs"] if p["buy_key"] != gate.rb.FORTUNE_TELLER]
        assert partial["rr_firings"][0]["evals"][0]["pairs"] == 2
        for doc in (good, partial):
            samples._accept(out, doc["copy"], doc["deal"], {"records": samples._gz(doc)})

        result, _, _ = samples._compute(gate, out / "capture")
        assert isinstance(result, dict), result
        assert not result["pass"] and result["fresh_set"]["incomplete"], (
            f"missing qualifying pair rows shrank the fresh set to {result['fresh_set']['members']} and passed")


def _run(folder, log, name="verdict.json"):
    return gate.run(verdict=folder / name, capture=folder / "capture",
                    replay_list=gate.REPLAY_LIST, campaign_log=log)


def retry_while_running():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        log = samples._freeze_log(folder / "campaign.tsv")
        entered, release, second = Event(), Event(), Event()

        def compute(*_):
            if entered.is_set():
                second.set()
                return {"pass": True}
            entered.set()
            assert release.wait(30)
            return {"pass": False}

        with patch.object(gate, "compute", side_effect=compute), ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(_run, folder, log)
            try:
                assert entered.wait(30)
                samples._retry_row(log)
                try:
                    _run(folder, log)
                except gate.GateRefused:
                    pass
            finally:
                release.set()
            try:
                first.result(timeout=30)
            except gate.GateRefused:
                pass
        assert not second.is_set(), "two attempts reached compute while attempt 1 was still running"


def duplicate_freeze_log():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        log = r1.freeze_log(folder)
        duplicate = folder / "copy.tsv"
        duplicate.write_bytes(log.read_bytes())
        with patch.object(gate, "compute", return_value={"pass": True}) as compute:
            _run(folder, log)
            try:
                _run(folder, duplicate, "second.json")
            except gate.GateRefused:
                pass
        assert compute.call_count == 1 and not (folder / "second.json").exists(), (
            "the same freeze row, capture and implementation ran twice via two log names")


def retry_changed_inputs():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        log = samples._freeze_log(folder / "campaign.tsv")
        first_doc = T._synthetic_game(2, 900110, [T.GOOD])
        samples._accept(folder, 2, 900110, {"records": samples._gz(first_doc)})

        def crash(capture, _):
            assert set(gate.acceptance.accepted_games(capture.parent, "census")) == {(2, 900110)}
            raise RuntimeError("synthetic failure after verifying the original inputs")

        with patch.object(gate, "compute", side_effect=crash):
            try:
                _run(folder, log)
            except RuntimeError:
                pass
        assert not (folder / "verdict.json").exists()
        second_doc = T._synthetic_game(2, 900111, [T.GOOD])
        samples._accept(folder, 2, 900111, {"records": samples._gz(second_doc)})
        samples._retry_row(log)
        with patch.object(gate, "compute", return_value={"pass": True}) as compute:
            try:
                _run(folder, log)
            except gate.GateRefused:
                pass
        assert not compute.called, "the retry accepted a changed set of input receipts at the same path"


def invalid_out_claim():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        log = samples._freeze_log(folder / "campaign.tsv")
        doc = T._synthetic_game(2, 900110, [T.GOOD])
        samples._accept(folder, 2, 900110, {"records": samples._gz(doc)})
        artifact = next((folder / "capture" / "records").iterdir())
        artifact.write_bytes(b"not the bytes in the acceptance receipt")
        try:
            _run(folder, log)
        except (ValueError, gate.GateRefused):
            pass
        else:
            raise AssertionError("the gate ran with a broken acceptance receipt")
        assert not (folder / "verdict.json.started").exists(), "an unverifiable OUT spent the first attempt"


def stale_dependency_bytecode():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        checkout = folder / "source"
        shutil.copytree(ROOT / "scripts", checkout / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        for rel in (gate.MAP_REL, gate.LIST_REL):
            dest = checkout / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / rel).read_bytes())
        executable = checkout / "scripts" / "round32_p2_check.py"
        original = executable.read_bytes()
        executable.write_bytes(original + b"\nREVIEW_STALE_BYTECODE = True\n")
        py_compile.compile(str(executable), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        executable.write_bytes(original)
        folder.joinpath("capture").mkdir()
        log = r1.freeze_log(folder)
        driver = """
import sys
from pathlib import Path
source, root, folder, log = map(Path, sys.argv[1:])
sys.path.insert(0, str(source / "scripts"))
import round32_replay_gate as gate
gate.ROOT = root
if not getattr(gate.checker, "REVIEW_STALE_BYTECODE", False):
    print("loaded source")
else:
    try:
        gate.run(verdict=folder / "verdict.json", capture=folder / "capture",
                 replay_list=gate.REPLAY_LIST, campaign_log=log)
    except gate.GateRefused:
        print("refused bytecode")
    else:
        print("ran stale bytecode")
"""
        proc = subprocess.run([sys.executable, "-B", "-c", driver, str(checkout), str(ROOT), str(folder), str(log)],
                              capture_output=True, text=True, check=True, cwd=ROOT, env=os.environ.copy())
        assert proc.stdout.strip() in {"loaded source", "refused bytecode"}, proc.stdout.strip()


PROBES = (helper_target_tuple, decision_artifact_uniqueness, accepted_records_identity, fresh_partial_pairs,
          retry_while_running, duplicate_freeze_log, retry_changed_inputs, invalid_out_claim,
          stale_dependency_bytecode)

if __name__ == "__main__":
    failures = []
    for run in PROBES:
        if len(sys.argv) > 1 and run.__name__ not in sys.argv[1:]:
            continue
        try:
            run()
        except Exception as exc:
            failures.append(run.__name__)
            print(f"RED {run.__name__}: {type(exc).__name__}: {exc}", flush=True)
        else:
            print(f"GREEN {run.__name__}", flush=True)
    sys.exit(bool(failures))
