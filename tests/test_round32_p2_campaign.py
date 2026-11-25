"""Round 32 Phase 2 launch driver (`scripts/round32_p2_campaign.py`, `round32/p2_launch_wiring_brief.md`), on synthetic
files only: a synthetic Phase 1 OUT that `round32_check.accepted_games` accepts, whose capture parts are the stage 2a
writer-shaped documents (Round 24 development states, relabelled per game), a synthetic Phase 1 result and sample list
bound to it, and a gate verdict in the committed file's shape. The roster digest, gate sha256 and roster check are
injected as function arguments; the CLI has no switch for them. Timing launches go through the real
`round32_p2_dispatch.main` with process doubles on a frozen clock (as in `tests/test_round32_p2_stage2a.py`); no
worker plays a game. A firewall refuses any open of the real Phase 1 or Phase 2 paths.

Run: `TMPDIR=jobs/round32_p2_wiring/tmp ~/.cache/jdvenvs/py-rust023/bin/python -m pytest
tests/test_round32_p2_campaign.py --basetemp jobs/round32_p2_wiring/basetemp` (Linux, at most 4 cores).
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import json
import os
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_check  # noqa: E402
import round32_p2_alloc as alloc  # noqa: E402
import round32_p2_campaign as camp  # noqa: E402
import round32_p2_dispatch as dispatch  # noqa: E402
import round32_p2_loaders as loaders  # noqa: E402
import round32_phase1  # noqa: E402
import test_round32_p2_writers as writers  # noqa: E402

GAP = dispatch.GAP
FORBIDDEN = (os.path.join("runs", "round32_phase1"), os.path.join("runs", "round32_phase2"), "phase1_result_v2.json",
             "replay_gate_verdict.json")
_GUARD = {"on": False}


def _audit(event, args):
    if not _GUARD["on"] or event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    if isinstance(p, (str, bytes, os.PathLike)) and any(f in os.fsdecode(p) for f in FORBIDDEN):
        raise PermissionError(f"campaign firewall: a test opened the real Phase 1 or Phase 2 path {os.fsdecode(p)}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _GUARD["on"] = True
    try:
        yield
    finally:
        _GUARD["on"] = False


# ------------------------------------------------------------------------------------------------ synthetic inputs
def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _gz(doc) -> bytes:
    return gzip.compress(json.dumps(doc).encode(), mtime=0)


def _phase1_out(tmp: Path, games: list[tuple]) -> Path:
    """A finished production OUT in the Phase 1 dispatcher's accepted layout: ckpt lines, capture parts, coverage
    receipts, and a ledger.jsonl of pass rows binding them (`round32_check.accepted_games`)."""
    out = tmp / "phase1_out"
    rows = []
    for c, d, _ in games:
        docs = writers._docs_for(c, d)
        parts = {}
        for part in camp.PARTS:
            rel = f"{part}/g{c}_{d}.json.gz"
            data = _gz(docs[part])
            (out / "capture" / part).mkdir(parents=True, exist_ok=True)
            (out / "capture" / rel).write_bytes(data)
            parts[part] = {"bytes": len(data), "file": rel, "sha256": _sha(data)}
        line = json.dumps({"row": {"seed": d}, "round32": {"capture": True, "parts": parts}}).encode()
        (out / "ckpt").mkdir(parents=True, exist_ok=True)
        (out / "ckpt" / f"line_{c}_{d}.jsonl").write_bytes(line)
        cov = json.dumps({"record_sha256": _sha(line), "copy": c, "deal": d,
                          "fields": {f: [] for f in round32_check.COVERAGE_FIELDS}}).encode()
        (out / "coverage").mkdir(parents=True, exist_ok=True)
        (out / "coverage" / f"cov_{c}_{d}.json").write_bytes(cov)
        rows.append({"status": "pass", "cell": "census", "copy": c, "deal": d, "capture": True, "run_id": "r1",
                     "file": f"/Users/elsewhere/phase1_out/ckpt/line_{c}_{d}.jsonl", "sha256": _sha(line),
                     "parts": parts, "coverage": {"file": f"coverage/cov_{c}_{d}.json", "sha256": _sha(cov)}})
    (out / "ledger.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return out


def _inputs(tmp: Path, games: list[tuple], out: Path, *, gate_doc=None) -> dict:
    """The synthetic Phase 1 result, sample list and gate verdict, bound to `out` the way the real ones are."""
    src = tmp / "accepted"
    src.mkdir(parents=True, exist_ok=True)
    rows = writers._sample(games)
    sample = ("\t".join(rows[0]) + "\n" + "".join("\t".join(r.values()) + "\n" for r in rows)).encode()
    (src / "sample.tsv").write_bytes(sample)
    result = writers._phase1(games)
    result["inputs"] = {"lists": {"sample": _sha(sample)},
                        "snapshot": {"ledger_sha256": _sha((out / "ledger.jsonl").read_bytes()), "games": len(games)}}
    result = json.loads(round32_phase1.canonical(result))
    result["digest"] = round32_phase1.sha(result)
    (src / "phase1_result.json.gz").write_bytes(_gz(result))
    gate = json.dumps(gate_doc or {"pass": True, "failures": [], "incomplete": [], "accepted_games": len(games)})
    (src / "gate.json").write_bytes(gate.encode())
    pin = {"verdict": "pass", "source": "gate.json", "source_sha256": _sha(gate.encode())}   # the committed pin's form
    (src / "gate_pin.json").write_text(json.dumps(pin))
    return {"result": src / "phase1_result.json.gz", "sample": src / "sample.tsv", "gate": src / "gate_pin.json",
            "gate_source": src / "gate.json",
            "expect": {"roster_digest": result["digest"], "gate_sha256": _sha(gate.encode())}}


def _campaign(tmp: Path, n: int = 25, *, gate_doc=None, name="host_a"):
    games = writers._games(n)
    out = _phase1_out(tmp, games)
    inp = _inputs(tmp, games, out, gate_doc=gate_doc)
    d = tmp / name
    rec = camp.make_record(d, out, result=inp["result"], sample=inp["sample"], gate=inp["gate"],
                           prior_outputs=[tmp / "identity_out"], **inp["expect"])
    return SimpleNamespace(games=games, out=out, inp=inp, dir=d, record=rec, expect=inp["expect"])


class _Double:
    """A worker double that answers at once with a valid timing output (stage 2a `_exact_timing`'s shape)."""
    wall = 20.0

    def __init__(self, u, argv, payload):
        job = json.loads(payload)
        self.unit, self.t0 = u, dispatch.time.monotonic()
        tok, cells = job["descriptor"]["token"], list(job["descriptor"]["cells"])
        arm = {"start_hash": "s", "trace": [], "exit_cash": 4, "hand_decisions": 1, "adapter_rr78": False,
               "results": {c: {"outcome": "cleared", "reason": None, "save": False} for c in cells},
               "flags": dict.fromkeys(("refused_recorded", "refused_rr78", "refused_first_action", "face_down",
                                       "bones_save"), False)}
        pairs = {b: [{"token": tok, "status": "ok", "reason": None, "cash_diff": 0, "control": arm,
                      "treatment": copy.deepcopy(arm)} for _ in range(int(job["D"]))] for b in ("A", "B")}
        self.box = {"out": json.dumps({"token": tok, "pairs": pairs}).encode(), "err": b""}
        self.p = SimpleNamespace(poll=lambda: 0, pid=0, returncode=0, wait=lambda *a, **k: 0)
        self.thread = SimpleNamespace(join=lambda *a, **k: None)

    def ended(self):
        return self.t0 + self.wall

    def kill(self):
        pass

    def signal(self, sig):
        pass


def _launch(cmd: list[str]) -> int:
    """The printed dispatcher command run through `round32_p2_dispatch.main`, workers doubled, clock frozen."""
    assert cmd[1] == str(camp.SCRIPTS / "round32_p2_dispatch.py"), cmd
    with patch.object(dispatch, "_Proc", _Double), patch.object(dispatch.time, "monotonic", lambda: 0.0), \
            patch.object(dispatch.time, "sleep", lambda t: None):
        return dispatch.main(cmd[2:])


def _arg(cmd: list[str], flag: str) -> str:
    return cmd[cmd.index(flag) + 1]


# ------------------------------------------------------------------------------------------------ record
def test_record_pins_each_input_and_derives_the_capture_index(tmp_path):
    """`record`: each pin is {path, sha256, bytes} of the bytes at its path on this host; coverage is the OUT's
    acceptance ledger; the capture index holds every accepted game's three parts with absolute paths, sha256 from the
    acceptance record and size on disk; the ledger and outputs are as given; Pins accepts the record."""
    c = _campaign(tmp_path)
    rec = c.record
    for name in loaders.PINNED:
        data = Path(rec[name]["path"]).read_bytes()
        assert rec[name] == {"path": rec[name]["path"], "sha256": _sha(data), "bytes": len(data)}, name
    assert rec["coverage"]["path"] == str((c.out / "ledger.jsonl").resolve())
    assert rec["capture_index"]["path"] == str(c.dir.resolve() / camp.INDEX)
    index = json.loads(Path(rec["capture_index"]["path"]).read_bytes())
    assert [(g["copy"], g["deal"]) for g in index["games"]] == sorted((g[0], g[1]) for g in c.games)
    for g in index["games"]:
        assert sorted(g["parts"]) == sorted(camp.PARTS)
        for m in g["parts"].values():
            p = Path(m["path"])
            assert p.is_absolute() and _sha(p.read_bytes()) == m["sha256"] and p.stat().st_size == m["bytes"]
    assert rec["ledger"] == str(c.dir.resolve() / camp.LEDGER)
    assert rec["outputs"] == [str(c.out.resolve()), str((tmp_path / "identity_out").resolve())]
    assert rec["capture_index_content_sha256"] == camp.index_content_sha(index)
    assert rec["gate_verdict"] == "pass" and rec["accepted_games"] == len(c.games)
    loaders.Pins(json.loads((c.dir / camp.CAMPAIGN).read_text()))
    with pytest.raises(camp.CampaignError, match="written once"):
        camp.make_record(c.dir, c.out, result=c.inp["result"], sample=c.inp["sample"], gate=c.inp["gate"],
                         **c.expect)


def _refused_record(tmp: Path, mutate) -> str:
    games = writers._games(4)
    out = _phase1_out(tmp, games)
    inp = _inputs(tmp, games, out)
    kw = dict(result=inp["result"], sample=inp["sample"], gate=inp["gate"], **inp["expect"])
    mutate(SimpleNamespace(out=out, inp=inp, kw=kw, tmp=tmp))
    with pytest.raises(camp.CampaignError) as e:
        camp.make_record(tmp / "dir", out, **kw)
    assert not (tmp / "dir" / camp.CAMPAIGN).exists()
    return str(e.value)


def _rewrite_result(s, edit):
    doc = json.loads(gzip.decompress(s.inp["result"].read_bytes()))
    edit(doc)
    s.inp["result"].write_bytes(_gz(doc))


@pytest.mark.parametrize("case, mutate, why", [
    ("roster digest", lambda s: s.kw.update(roster_digest="0" * 64), "not the roster's"),
    ("altered body", lambda s: _rewrite_result(s, lambda d: d["table"].append({})), "own digest"),
    ("sample", lambda s: s.inp["sample"].write_bytes(s.inp["sample"].read_bytes() + b"\n"), "sample list"),
    ("acceptance ledger", lambda s: (s.out / "ledger.jsonl").write_text(
        (s.out / "ledger.jsonl").read_text() + "\n"), "acceptance ledger"),
    ("gate sha256", lambda s: s.kw.update(gate_sha256="0" * 64), "not a pass pin naming the committed verdict"),
    ("gate not pass", lambda s: (s.inp["gate_source"].write_text('{"pass": false, "failures": [1], "incomplete": []}'),
                                 s.kw.update(gate_sha256=_sha(s.inp["gate_source"].read_bytes())),
                                 s.inp["gate"].write_text(json.dumps({"verdict": "pass", "source": "gate.json",
                                     "source_sha256": _sha(s.inp["gate_source"].read_bytes())}))), "not PASS"),
    ("gate pin names another verdict", lambda s: s.inp["gate"].write_text(json.dumps(
        {"verdict": "pass", "source": "gate.json", "source_sha256": "0" * 64})), "not a pass pin"),
    ("gate pin not pass", lambda s: s.inp["gate"].write_text(json.dumps(
        {"verdict": "fail", "source": "gate.json", "source_sha256": s.kw["gate_sha256"]})), "not a pass pin"),
    ("phase 1 ledger", lambda s: s.kw.update(ledger=s.out / "ledger.jsonl"), "Phase 1 ledger"),
])
def test_record_refuses_inputs_that_are_not_the_reviewed_ones(tmp_path, case, mutate, why):
    """`record` checks the result's digest against the roster and recomputes it, ties the sample list and the
    acceptance ledger to the digests the result names, requires the committed PASS verdict, and refuses a Phase 1
    ledger as the Phase 2 host ledger. Nothing is written on a refusal."""
    assert why in _refused_record(tmp_path, mutate), case


def test_record_refuses_an_out_whose_accepted_files_changed(tmp_path):
    """The capture index comes only from re-verified acceptance records: a changed capture part refuses the record."""
    games = writers._games(3)
    out = _phase1_out(tmp_path, games)
    inp = _inputs(tmp_path, games, out)
    victim = next((out / "capture" / "public").iterdir())
    victim.write_bytes(victim.read_bytes() + b"x")
    with pytest.raises(ValueError, match="not the bytes its acceptance record binds"):
        camp.make_record(tmp_path / "dir", out, result=inp["result"], sample=inp["sample"], gate=inp["gate"],
                         **inp["expect"])
    assert not (tmp_path / "dir" / camp.CAMPAIGN).exists()


def test_capture_index_leaves_out_an_absent_part_and_checks_sizes(tmp_path):
    """A part the acceptance row binds absent is left out of the index (that game then gives a refused row through
    `docs_of`); a part whose size on disk is not the row's `bytes` refuses."""
    cap = tmp_path / "capture"
    (cap / "records").mkdir(parents=True)
    (cap / "records" / "r.json.gz").write_bytes(b"abc")
    row = {"parts": {"records": {"file": "records/r.json.gz", "sha256": "s", "bytes": 3},
                     "public": {"file": "public/p.json.gz", "sha256": "t", "bytes": 1}}, "absent": ["public"]}
    idx = camp.capture_index(tmp_path, {(1, 5): {"ledger": row, "capture_dir": cap}})
    assert idx["games"] == [{"copy": 1, "deal": 5, "parts": {"records": {
        "path": str((cap / "records" / "r.json.gz").resolve()), "sha256": "s", "bytes": 3}}}]
    row["parts"]["records"]["bytes"] = 4
    with pytest.raises(camp.CampaignError, match="bytes on disk"):
        camp.capture_index(tmp_path, {(1, 5): {"ledger": row, "capture_dir": cap}})


# ------------------------------------------------------------------------------------------------ units
def test_units_writes_the_full_cap_manifest_and_its_prepare_summary(tmp_path):
    """`units`: `write_units` on the pinned bytes; a capture part changed after the record gives a refused row
    (reconstruction gap), never a dropped one; the summary counts ok and refused work units by reason and by rule;
    UNITS is written once."""
    c = _campaign(tmp_path)
    index = json.loads(Path(c.record["capture_index"]["path"]).read_bytes())
    victim = Path(index["games"][0]["parts"]["public"]["path"])
    victim.write_bytes(victim.read_bytes() + b"x")
    s = camp.write_units(c.dir, check=lambda a: [], **c.expect)
    rows = json.loads((c.dir / camp.UNITS).read_bytes())
    assert len(rows) == s["work_units"] == len(dispatch.work_units(alloc.allocate(alloc.frames(
        writers._phase1(c.games), writers._sample(c.games)))))
    assert s["ok"] + s["refused"] == len(rows) and s["ok"] == sum(r["ok"] for r in rows)
    assert s["refused"] >= 1 and s["by_reason"].get(GAP, 0) >= 1
    assert sum(v["ok"] + v["refused"] for v in s["by_rule"].values()) == len(rows)
    assert s["units_bytes"] == (c.dir / camp.UNITS).stat().st_size
    assert s["units_sha256"] == camp.rc.sha(rows) and s["units_file_sha256"] == _sha((c.dir / camp.UNITS).read_bytes())
    assert json.loads((c.dir / camp.SUMMARY).read_text()) == s
    with pytest.raises(camp.CampaignError, match="written once"):
        camp.write_units(c.dir, check=lambda a: [], **c.expect)


def test_units_refuses_a_changed_pin_or_a_roster_difference(tmp_path):
    """A pinned file changed after the record is a launch refusal (PinError); a roster difference stops before UNITS
    is written (the frozen writer's ValueError)."""
    c = _campaign(tmp_path)
    with pytest.raises(ValueError, match="frozen roster"):
        camp.write_units(c.dir, check=lambda a: ["K1: loss 3 != 4"], **c.expect)
    assert not (c.dir / camp.UNITS).exists()
    Path(c.record["sample"]["path"]).write_bytes(Path(c.record["sample"]["path"]).read_bytes() + b"\n")
    with pytest.raises(loaders.PinError):
        camp.write_units(c.dir, check=lambda a: [], **c.expect)
    assert not (c.dir / camp.UNITS).exists()


# ------------------------------------------------------------------------------------------------ timing, dlog, run
def test_timing_prints_the_command_and_fixes_the_settings(tmp_path):
    """`timing` returns the exact dispatcher command (campaign, units, a fresh timing OUT, workers, hard cap, disk
    cap) and fixes the settings once; another worker count or cap afterwards refuses. Neither cap can rise above
    plan 9's (6 h, 1 GB): that needs a reviewed amendment, not a flag."""
    c = _campaign(tmp_path)
    camp.write_units(c.dir, check=lambda a: [], **c.expect)
    with pytest.raises(camp.CampaignError, match="out of range"):
        camp.timing(c.dir, workers=2, cap_seconds=camp.HARD_CAP_SECONDS + 1, **c.expect)
    with pytest.raises(camp.CampaignError, match="out of range"):
        camp.timing(c.dir, workers=2, disk_cap_bytes=dispatch.DISK_CAP + 1, **c.expect)
    assert not (c.dir / camp.SETTINGS).exists()
    cmd = camp.timing(c.dir, workers=2, **c.expect)
    d = c.dir.resolve()
    assert cmd == [sys.executable, str(camp.SCRIPTS / "round32_p2_dispatch.py"), "timing",
                   "--campaign", str(d / camp.CAMPAIGN), "--units", str(d / camp.UNITS), "--out", str(d / "timing_1"),
                   "--workers", "2", "--cap-seconds", "21600.0", "--disk-cap-bytes", str(dispatch.DISK_CAP)]
    assert json.loads((c.dir / camp.SETTINGS).read_text())["workers"] == 2
    assert camp.timing(c.dir, **c.expect) == cmd
    for kw in ({"workers": 3}, {"cap_seconds": 5.0}, {"disk_cap_bytes": 10}):
        with pytest.raises(camp.CampaignError, match="do not change"):
            camp.timing(c.dir, **kw, **c.expect)


def _timed(c, cap: float | None) -> list[str]:
    camp.write_units(c.dir, check=lambda a: [], **c.expect)
    cmd = camp.timing(c.dir, workers=1, cap_seconds=cap, **c.expect)
    assert _launch(cmd) == 0
    receipt = json.loads((Path(_arg(cmd, "--out")) / "timing_receipt.json").read_text())
    assert receipt["complete"] and receipt["wall_seconds"] == _Double.wall
    return cmd


def test_timing_dlog_run_end_to_end_at_the_full_caps(tmp_path):
    """The printed timing command, run by the real dispatcher, gives a receipt that `dlog` accepts on the pinned
    ledger; the D log is at the full caps; `run` verifies it and prints the run command. A second timing step picks
    a new timing OUT; a second `dlog` refuses."""
    c = _campaign(tmp_path)
    tcmd = _timed(c, None)
    dl = camp.write_dlog(c.dir, **c.expect)
    assert dl["shortfall"] is False and (dl["loss_cap"], dl["clear_cap"]) == (alloc.CAP, alloc.CAP)
    assert dl["ledger"]["path"] == c.record["ledger"] and dl["charge"]["row"]["mode"] == "timing"
    rcmd = camp.run(c.dir, **c.expect)
    d = c.dir.resolve()
    assert rcmd[2] == "run" and _arg(rcmd, "--units") == str(d / camp.SCORING) and \
        _arg(rcmd, "--d-log") == str(d / camp.DLOG) and _arg(rcmd, "--out") == str(d / camp.RUN)
    assert [_arg(rcmd, f) for f in ("--campaign", "--workers", "--cap-seconds", "--disk-cap-bytes")] == \
        [_arg(tcmd, f) for f in ("--campaign", "--workers", "--cap-seconds", "--disk-cap-bytes")]
    assert _arg(camp.timing(c.dir, **c.expect), "--out") == str(d / "timing_2")
    with pytest.raises(camp.CampaignError, match="written once"):
        camp.write_dlog(c.dir, **c.expect)


def test_dlog_saves_the_ledger_prefix_the_loader_needs(tmp_path):
    """Stage 2b r2 L9 needs the archived prefix of the host ledger that the D log's snapshot records
    (`round32_p2_load.check_ledger_prefix`). `dlog` saves it beside the D log at once; later charges on the ledger
    leave it unchanged; `run` refuses a missing or altered prefix."""
    import round32_p2_load as p2load
    c = _campaign(tmp_path)
    _timed(c, None)
    dl = camp.write_dlog(c.dir, **c.expect)
    prefix = c.dir / camp.LEDGER_PREFIX
    data = prefix.read_bytes()
    assert len(data) == dl["ledger"]["bytes"] > 0 and hashlib.sha256(data).hexdigest() == dl["ledger"]["sha256"]
    p2load.check_ledger_prefix(dl, prefix)
    with open(c.record["ledger"], "a") as f:                  # the scoring run charges the same ledger later
        f.write(json.dumps({"mode": "run", "wall_seconds": 5.0}) + "\n")
    assert camp.run(c.dir, **c.expect)[2] == "run"
    prefix.write_bytes(data[:-1] + b" ")
    with pytest.raises(camp.CampaignError, match="ledger prefix"):
        camp.run(c.dir, **c.expect)
    prefix.unlink()
    with pytest.raises(camp.CampaignError, match="ledger prefix"):
        camp.run(c.dir, **c.expect)


def test_dlog_shrink_works_through_the_gate_pin(tmp_path):
    """Coordinator ruling 25 Nov 2026 (option b). A shrink prepares units through the frozen
    `round32_p2_loaders.units_of`, which reads a top-level "verdict" key. The record pins the gate pin
    {"verdict": "pass", "source", "source_sha256"}, which names the verdict file in the committed shape ({"pass": true},
    no "verdict"). The shrunk allocation then prepares and the D log verifies for `run`."""
    c = _campaign(tmp_path)
    _timed(c, 20.0 + 15.0 / 0.8 * 0.5)          # 20 s charged; 0.8 x the rest fits about half the work units at D 32
    dl = camp.write_dlog(c.dir, **c.expect)
    assert dl["shortfall"] is False and dl["D"] == dispatch.TIMING_D and dl["loss_cap"] < alloc.CAP
    assert camp.run(c.dir, **c.expect)[2] == "run"


def test_dlog_passes_other_pin_refusals_through(tmp_path):
    """A pin refusal inside `units_of` (a changed pin) passes through as itself, and nothing is written."""
    c = _campaign(tmp_path)
    _timed(c, 20.0 + 15.0 / 0.8 * 0.5)
    def changed(pins, gate):
        def build(allocation):
            raise loaders.PinError("capture_index: the bytes at the pinned path are not the pinned artifact")
        return build
    with patch.object(camp.loaders, "units_of", changed), pytest.raises(loaders.PinError, match="capture_index"):
        camp.write_dlog(c.dir, **c.expect)
    assert not (c.dir / camp.DLOG).exists()


def test_dlog_and_run_refuse_without_their_inputs(tmp_path):
    """`dlog` before `timing` refuses (no settings); `run` before `dlog` refuses; with ok units and no receipt the
    frozen writer refuses."""
    c = _campaign(tmp_path)
    camp.write_units(c.dir, check=lambda a: [], **c.expect)
    with pytest.raises(camp.CampaignError, match="timing step first"):
        camp.write_dlog(c.dir, **c.expect)
    camp.timing(c.dir, workers=1, **c.expect)
    with pytest.raises(camp.CampaignError, match="D log"):
        camp.run(c.dir, **c.expect)
    with pytest.raises(ValueError, match="no timing receipt"):
        camp.write_dlog(c.dir, **c.expect)
    assert not (c.dir / camp.DLOG).exists()


# ------------------------------------------------------------------------------------------------ compare
def test_compare_matches_pins_across_hosts(tmp_path):
    """Two records of the same inputs (two hosts' folders) match by name and sha256; the capture index, whose sha256
    differs with its absolute paths, matches by its path-free content digest, read from a copy beside the record
    when its pinned path is not on this machine. A different artifact or a tampered index copy is reported."""
    c = _campaign(tmp_path)
    b = tmp_path / "host_b"
    rec_b = camp.make_record(b, c.out, result=c.inp["result"], sample=c.inp["sample"], gate=c.inp["gate"],
                             **c.expect)
    a_path = c.dir / camp.CAMPAIGN
    assert camp.compare(a_path, b / camp.CAMPAIGN) == []
    # the other host's record and index, copied here; its pinned index path does not exist on this machine
    moved = tmp_path / "from_mac"
    moved.mkdir()
    idx = json.loads((b / camp.INDEX).read_text())
    idx["out"] = "/Users/mac/phase1_out"
    for g in idx["games"]:
        for m in g["parts"].values():
            m["path"] = "/Users/mac/phase1_out/capture/" + os.path.relpath(m["path"], str(c.out.resolve()) + "/capture")
    data = json.dumps(idx, sort_keys=True, separators=(",", ":")).encode()
    (moved / camp.INDEX).write_bytes(data)
    mac = dict(rec_b, capture_index={"path": "/Users/mac/host_b/capture_index.json", "sha256": _sha(data),
                                     "bytes": len(data)})
    (moved / camp.CAMPAIGN).write_text(json.dumps(mac))
    assert mac["capture_index"]["sha256"] != c.record["capture_index"]["sha256"]
    assert camp.compare(a_path, moved / camp.CAMPAIGN) == []
    (moved / camp.INDEX).write_bytes(data.replace(b'"bytes":', b'"bytes": ', 1))
    with pytest.raises(camp.CampaignError, match="no copy of its capture index"):
        camp.compare(a_path, moved / camp.CAMPAIGN)
    (moved / camp.INDEX).write_bytes(data)
    other = dict(mac, sample={**mac["sample"], "sha256": "0" * 64})
    (moved / camp.CAMPAIGN).write_text(json.dumps(other))
    assert [x.split(":")[0] for x in camp.compare(a_path, moved / camp.CAMPAIGN)] == ["sample"]


# ------------------------------------------------------------------------------------------------ CLI
def test_cli_prints_commands_and_refuses_cleanly(tmp_path, capsys):
    """The CLI: `timing` prints the machine line, the pmset line and the shell-quoted command; `compare` exits 0 on
    a match; a missing record exits 2 with a refusal on stderr."""
    c = _campaign(tmp_path)
    camp.write_units(c.dir, check=lambda a: [], **c.expect)
    with patch.object(camp, "ROSTER_DIGEST", c.expect["roster_digest"]), \
            patch.object(camp, "GATE_SHA256", c.expect["gate_sha256"]):
        assert camp.main(["timing", "--dir", str(c.dir), "--workers", "1"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("# ") and ("pmset" in lines[1] or "Linux" in lines[1])
    assert shlex.split(lines[2])[2] == "timing"
    assert camp.main(["timing", "--dir", str(c.dir)]) == 2      # the committed digests refuse the synthetic inputs
    assert camp.main(["compare", str(c.dir / camp.CAMPAIGN), str(c.dir / camp.CAMPAIGN)]) == 0
    assert camp.main(["units", "--dir", str(tmp_path / "nowhere")]) == 2
    assert "refused" in capsys.readouterr().err
