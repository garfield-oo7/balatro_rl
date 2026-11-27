"""Round 34 build fix round 1 (round34/fix_brief_r1.md F1-F14): one test per property, red before its fix. Sol's four
probes (advisor/round34_r1_tests/test_review.py) are mirrored here unchanged in substance. No game is played."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import round33_run as R  # noqa: E402
import round34_check as C  # noqa: E402
import round34_run as D  # noqa: E402
import rust_scripted_shop as S  # noqa: E402
from test_round34_run import as_committed, clean, finished, inputs, receipt_doc, receipts  # noqa: E402,F401  (fixtures)

on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="the pinned Linux host (its wheel, /proc, fork)")
needs_models = pytest.mark.skipif(any(C.model_failures(a) for a in C.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


# ------------------------------------------------------------------------------------------------ F11
@pytest.mark.parametrize("raw", ["{bad", "[]", "1", "null", '"pilot"'])
def test_f11_a_malformed_admission_admits_nothing(monkeypatch, raw):
    monkeypatch.setenv(S.ROUND34_ADMISSION_ENV, raw)
    assert S.round34_admission() is not None                      # never "no admission": that admits every deal
    assert not S.round34_admits(980562, C.ARM, C.agent("parent", 1))
    for deal in (980562, 100000, 5):
        with pytest.raises(S.Round34ReservedDeal):
            S.check_round34_deal(deal, C.ARM, C.agent("parent", 1))


@pytest.mark.parametrize("var", ["BALATRO_SCORE_GUARD", "BALATRO_SCORE_ROUTE", "BALATRO_SCORE_RNG"])
def test_f11_the_driver_refuses_scorer_overrides(monkeypatch, var):
    monkeypatch.setenv(var, "1")
    with pytest.raises(SystemExit, match=var):
        D.check_manifest({})


# ------------------------------------------------------------------------------------------------ F12
def test_f12_panel_without_the_pilot_receipt_refuses(receipts):
    receipts("smoke_mac")
    sha = receipts("fresh", status="HELPS")
    with pytest.raises(SystemExit, match="pilot"):
        D.derive("panel", "mac", inputs(machine_workers=12), sha, D.present_receipts())


def test_f12_panel_binds_the_mac_smoke_whose_rss_sets_w(receipts):
    mac = receipts("smoke_mac")
    receipts("pilot")
    sha = receipts("fresh", status="HELPS")
    got = D.derive("panel", "mac", inputs(machine_workers=8), sha, D.present_receipts())
    assert got["receipts"]["smoke_mac"] == mac and got["workers_rule"]["m_source"] == "the Mac smoke's peak worker RSS"


# ------------------------------------------------------------------------------------------------ F13
def test_f13_code_pins_cover_every_script_a_stage_runs():
    """In a fresh interpreter (other suites load unrelated scripts): every scripts/ module a stage, its checks and its
    exports import is pinned."""
    import subprocess
    code = ("import sys, json; from pathlib import Path; sys.path.insert(0, %r)\n"
            "import round34_run, round34_check, rust_shop_panel, ao_check, finalize_panel, raw_files\n"
            "here = Path(%r).resolve()\n"
            "print(json.dumps(sorted({Path(m.__file__).name for m in list(sys.modules.values()) if getattr(m, "
            "'__file__', None) and Path(m.__file__).resolve().parent == here})))") % (str(ROOT / "scripts"),
                                                                                       str(ROOT / "scripts"))
    loaded = set(json.loads(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                                           timeout=300).stdout.splitlines()[-1]))
    assert "lhf_rule.py" in loaded and loaded - set(D.code_pins()) == set()


def test_f13_panel_outcome_refuses_a_missing_or_invalid_game(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "scan_output", lambda *a, **k: {"games": {}, "full": {}, "failures": ["x missing"]})
    (tmp_path / "results.json").write_text(json.dumps({"results": []}))
    cert = {"manifest": {"deals": {"lists": {}}, "host_key": "mac"}}
    with pytest.raises(SystemExit, match="unresolved"):
        C.panel_outcome(tmp_path, cert)


def test_f13_ckpt_lines_refuses_jsonl_and_gz_twins(tmp_path):
    import gzip
    (tmp_path / "ckpt").mkdir()
    name = f"{C.agent('parent', 1)}_{C.ARM}_part0of4"
    (tmp_path / "ckpt" / f"{name}.jsonl").write_text('{"a": 1}\n')
    (tmp_path / "ckpt" / f"{name}.jsonl.gz").write_bytes(gzip.compress(b'{"a": 1}\n'))
    with pytest.raises(SystemExit, match="twin"):
        list(C.ckpt_lines(tmp_path))


# ------------------------------------------------------------------------------------------------ F14
def game(**streams) -> dict:
    return {"identity": {"flags": {}}, "row": {"seed": 1, "blinds": 3}, **streams}


def test_f14_a_stream_missing_on_one_side_is_named():
    streams = C.r29.r28.declared_streams(C.CTRL, {})
    full = game(**{s: [] for s in (*streams, "lhf_exec")})
    gone = "hand_events"                                 # an empty declared stream the normalisation does not refill
    short = {k: v for k, v in full.items() if k != gone}
    assert any(f"stream {gone} missing" in m for m in C.r29.c25.compare_games("x", full, short, streams))
    for a, b in ((full, short), (short, full)):
        got = C.first_difference(a, b, False)
        assert got is not None and got["stream"] == gone and "missing" in got["keys"][0]


def test_f14_a_failure_with_no_stream_difference_still_names_one():
    streams = C.r29.r28.declared_streams(C.CTRL, {})
    g = game(**{s: [] for s in (*streams, "lhf_exec")})
    got = C.first_difference(g, g, False, ["copy 1 deal 1: hand event 1 has step None"])
    assert got is not None and got["stream"] and got["keys"] == ["copy 1 deal 1: hand event 1 has step None"]


# ------------------------------------------------------------------------------------------------ F8
def test_f8_publication_is_all_or_nothing_and_a_retry_keeps_or_finishes(tmp_path, monkeypatch):
    p = tmp_path / "receipts" / "pilot.json"
    p.parent.mkdir()
    stale = p.parent / ".pilot.json.99.tmp"                  # an interrupted earlier attempt's temporary file
    stale.write_bytes(b'{"half"')
    real_write = os.write

    def torn(fd, data):                                       # the process stops in the middle of the bytes
        real_write(fd, data[:5])
        raise KeyboardInterrupt
    monkeypatch.setattr(C.os, "write", torn)
    with pytest.raises(KeyboardInterrupt):
        C.publish_once(p, b'{"complete": true}\n')
    assert not p.exists()                                     # no final path, never a torn one
    monkeypatch.setattr(C.os, "write", real_write)
    sha = C.publish_once(p, b'{"complete": true}\n')          # the retry finishes it
    assert p.read_bytes() == b'{"complete": true}\n' and sha == C.sha256(p.read_bytes())
    assert stale.read_bytes() == b'{"half"'                   # evidence of the attempt is not deleted
    assert C.publish_once(p, b'{"complete": true}\n') == sha  # a retry keeps the complete artifact
    with pytest.raises(SystemExit, match="never replaced"):
        C.publish_once(p, b'{"other": true}\n')
    assert p.read_bytes() == b'{"complete": true}\n'


# ------------------------------------------------------------------------------------------------ F2
def test_f2_probe_export_rejects_a_missing_bound_fresh_receipt(monkeypatch, tmp_path):     # Sol probe 2, mirrored
    hashes = {k: "b" * 64 for k in ("done_sha256", "ckpt_set_sha256", "results_sha256", "ledger_sha256")}
    cert = {**hashes, "manifest": {"stage": "panel", "deals": {"lists": D.stage_lists("panel")}, "host_key": "mac",
                                   "receipts": {"fresh": "f" * 64, "pilot": "c" * 64}},
            "key": "panel", "manifest_sha256": "a" * 64}
    own = {"manifest_sha256": cert["manifest_sha256"], "out": tmp_path.name, "certified": hashes}
    monkeypatch.setattr(D, "certify", lambda _: cert)
    monkeypatch.setattr(D, "present_receipts", lambda: {"panel": ("d" * 64, own)})
    monkeypatch.setattr(C, "scan_output", lambda *a: {"failures": []})
    with pytest.raises(SystemExit, match="fresh"):
        C.stage_evidence(tmp_path, "panel")


def shared_cert(host: str = "linux", active: str = "100", peak: int = 1000, have: dict | None = None) -> dict:
    """What certify returns for a smoke launched when `have` (default none) held the shared receipts."""
    man = {"stage": "smoke", "host_key": host, **D.derive("smoke", host, inputs(machine_workers=8), None, have or {})}
    return {"manifest": man, "key": f"smoke_{host}", "manifest_sha256": "a" * 64, "done_sha256": "b" * 64,
            "ckpt_set_sha256": "c" * 64, "results_sha256": "d" * 64, "ledger_sha256": "e" * 64, "active": active,
            "peak_bytes": peak}


@pytest.fixture
def stub_outcome(monkeypatch):
    calls = []

    def outcome(*a, **k):
        calls.append(a)
        return {"status": "PASS", "pass": True}
    monkeypatch.setattr(C, "smoke_outcome", outcome)
    return calls


def test_f2_a_receipt_refuses_before_any_output_when_a_bound_receipt_changed(receipts, monkeypatch, stub_outcome):
    receipts("smoke_mac", active="500")
    cert = shared_cert("linux", have=D.present_receipts())
    assert cert["manifest"]["receipts"].keys() == {"smoke_mac"}
    receipts("smoke_mac", active="501")                  # the bound bytes changed after the launch
    real_bindings = D.check_bindings                     # certify's own check (fix round 2, finding 9), its rest stubbed
    monkeypatch.setattr(D, "certify", lambda out: (real_bindings(cert["manifest"], D.present_receipts()), cert)[1])
    with pytest.raises(SystemExit, match="smoke_mac receipt the manifest bound"):
        C.write_receipt(Path("x"))
    assert not stub_outcome and not D.receipt_path("smoke_linux").exists()


def test_f2_later_receipts_outside_the_bindings_stay_compatible(receipts):
    receipts("smoke_mac")
    receipts("pilot")
    cert = shared_cert("linux", have={})                 # a smoke launched before any receipt
    D.check_bindings(cert["manifest"], D.present_receipts())


# ------------------------------------------------------------------------------------------------ F3
@pytest.fixture
def static_doc(monkeypatch, receipts):
    """A manifest built on 'host' for 'stage' (the host id faked; no model file is read)."""
    def build(stage: str, host: str, fresh_sha: str | None = None, **kw) -> dict:
        monkeypatch.setattr(D, "host_key", lambda: host)
        monkeypatch.setattr(R, "host", lambda: {"id": R.HOST_PINS[host], "name": "h"})
        doc = D.build_manifest(stage, inputs(**kw), fresh_sha)
        D.check_static(doc)
        return doc
    return build


def fresh_ready(receipts) -> None:
    receipts("smoke_mac")
    receipts("pilot", outcome_host="mac")


@pytest.mark.parametrize("field,change,match", [
    ("deals", lambda d: {**d, "lists": {k: v for k, v in d["lists"].items() if k.startswith("shop13c")}},
     "committed fresh lists"),
    ("agents", lambda a: a[:3], "committed fresh lists"),
    ("host_key", lambda h: "linux", "stage table"),
    ("host", lambda h: {**h, "id": R.HOST_PINS["linux"]}, "host id"),
    ("engine", lambda e: {**e, "wheel": "other.whl"}, "wheel"),
    ("arms", lambda a: [*a, "LH2RR78AOa4"], "plays"),
    ("caps", lambda c: {**c, "time_seconds": c["time_seconds"] + 1}, "caps"),
    ("chunk_games", lambda c: 9000, "chunk"),
    ("workers", lambda w: 999, "chunk"),
    ("admission", lambda a: {**a, "stage": "pilot"}, "admission"),
    ("fresh_receipt_sha256", lambda s: "f" * 64, "fresh receipt")])
def test_f3_certification_refuses_a_manifest_off_the_frozen_stage_pins(static_doc, receipts, field, change, match):
    fresh_ready(receipts)
    doc = static_doc("fresh", "mac", machine_workers=12, available="9.6")
    with pytest.raises(SystemExit, match=match):
        D.check_static({**doc, field: change(doc[field])})


def test_f3_the_narrowed_12_game_smoke_does_not_certify_against_the_real_table(static_doc, monkeypatch):
    real = D.STAGES["smoke"]
    monkeypatch.setitem(D.STAGES, "smoke", D.Stage(("smoke_parent",), D.HOSTS, 1, None, None))   # the e2e harness
    narrowed = static_doc("smoke", "linux", machine_workers=8)
    monkeypatch.setitem(D.STAGES, "smoke", real)
    with pytest.raises(SystemExit, match="committed smoke lists"):
        D.check_static(narrowed)


def test_f3_certify_checks_the_frozen_pins_before_anything_else(monkeypatch, tmp_path):
    (tmp_path / "done.json").write_text("{}")
    (tmp_path / "manifest.json").write_text(json.dumps({"tool": D.TOOL, "stage": "smoke", "host_key": "linux"}))
    with pytest.raises(SystemExit, match="manifest needs exactly"):
        D.certify(tmp_path)                              # check_static runs before anything is attested


def test_f3_shared_time_is_reconciled_from_every_committed_receipt(receipts, monkeypatch, stub_outcome):
    cert = shared_cert("linux", active="50000")          # both smokes manifested before either receipt existed
    f = F(cert["manifest"]["balance"]["factor"])
    receipts("smoke_mac", active="1200")
    monkeypatch.setattr(D, "certify", lambda out: cert)
    with pytest.raises(SystemExit, match="overdrawn"):
        C.write_receipt(Path("x"))                       # 50000 / f + 1200 > 14400
    assert F(50000) / f + 1200 > 14400 >= F(50000) / f + 1000
    receipts("smoke_mac", active="1000")
    assert C.write_receipt(Path("x"))[0].exists()


def test_f3_reconciliation_reads_active_and_factor_not_the_rounded_charge(receipts, monkeypatch, stub_outcome):
    cert = shared_cert("linux", active="50000")
    doc = receipt_doc("smoke_mac", active="1200")
    doc["watchdog"]["mac_equivalent"] = "0"              # a display value; the charge is active / factor
    (D.RECEIPT_DIR / "smoke_mac.json").write_text(json.dumps(doc))
    monkeypatch.setattr(D, "certify", lambda out: cert)
    with pytest.raises(SystemExit, match="overdrawn"):
        C.write_receipt(Path("x"))


def test_f3_shared_disk_is_reconciled_across_hosts(receipts, monkeypatch, stub_outcome):
    cert = shared_cert("linux", active="100", peak=200_000_000)
    receipts("smoke_mac", peak=300_000_001)
    monkeypatch.setattr(D, "certify", lambda out: cert)
    with pytest.raises(SystemExit, match="overdrawn"):
        C.write_receipt(Path("x"))


# ------------------------------------------------------------------------------------------------ F1
def test_f1_probe_a_launched_pilot_refuses_an_alternate_output_parent(monkeypatch, tmp_path):    # Sol probe 1
    monkeypatch.setattr(D, "LEDGER", tmp_path / "launches.tsv")
    first, second = tmp_path / "first_parent" / "pilot", tmp_path / "second_parent" / "pilot"
    for out in (first, second):
        out.mkdir(parents=True)
        (out / "manifest.json").write_text('{"stage":"pilot","host_key":"linux"}\n')
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    as_committed(monkeypatch)
    D.reserve(first, "pilot", "linux", R.manifest_sha(first))
    assert D.admit(first, R.manifest_sha(first))["stage"] == "pilot"
    with pytest.raises(SystemExit, match="launch ledger"):
        D.admit(second, R.manifest_sha(second))
    with pytest.raises(SystemExit, match="launched already"):
        D.reserve(second, "pilot", "linux", R.manifest_sha(second))


@needs_models
@on_linux
def test_f1_one_launch_identity_per_stage_across_outs_and_hosts(clean, tmp_path):
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    D.write_manifest(tmp_path / "run" / "smoke", doc)
    with pytest.raises(SystemExit, match="launched already"):
        D.write_manifest(tmp_path / "recovery" / "smoke", doc)
    with open(D.LEDGER, "a") as f:                       # the Mac checkout's committed pilot row, pulled
        f.write(f"pilot\tmac\t/Users/x/jobs/round34/run/pilot\t{'a' * 64}\t2026-11-27T00:00:00Z\n")
    with pytest.raises(SystemExit, match="launched already"):
        D.reserve(tmp_path / "pilot", "pilot", "linux", "b" * 64)
    D.reserve(tmp_path / "smoke_mac", "smoke_mac", "mac", "c" * 64)       # the two smokes have their own keys
    assert [r["key"] for r in D.ledger_rows()] == ["smoke_linux", "pilot", "smoke_mac"]


@needs_models
@on_linux
def test_f1_run_admits_only_the_committed_row_of_this_host_out_and_manifest(clean, tmp_path, monkeypatch):
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    out = tmp_path / "smoke"
    sha = D.write_manifest(out, doc)
    assert D.admit(out, sha) == doc
    monkeypatch.setattr(D, "ledger_committed", lambda: False)
    with pytest.raises(SystemExit, match="not committed"):
        D.admit(out, sha)
    with pytest.raises(SystemExit, match="uncommitted"):
        D.write_manifest(out, doc)
    monkeypatch.setattr(D, "ledger_committed", lambda: True)
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "manifest.json").write_bytes((out / "manifest.json").read_bytes())
    with pytest.raises(SystemExit, match="launch ledger"):
        D.admit(copy, sha)


@needs_models
@on_linux
def test_f1_a_manifest_is_replaced_on_its_out_only_before_any_game(clean, tmp_path):
    out = tmp_path / "smoke"
    a = D.write_manifest(out, D.build_manifest("smoke", inputs(machine_workers=2)))
    b = D.write_manifest(out, D.build_manifest("smoke", inputs(machine_workers=3)))   # a deferred first launch
    assert a != b and D.launch_identity("smoke_linux")["manifest_sha256"] == b
    with pytest.raises(SystemExit, match="logged"):
        D.admit(out, a)
    (out / "ckpt").mkdir()
    (out / "ckpt" / "x.jsonl").write_text("{}\n")
    with pytest.raises(SystemExit, match="recorded games"):
        D.write_manifest(out, D.build_manifest("smoke", inputs(machine_workers=2)))


# ------------------------------------------------------------------------------------------------ F4
def test_f4_launch_inputs_take_one_memory_reading(monkeypatch):
    import machine
    readings = iter([8.5] + [7.0] * 10)
    monkeypatch.setattr(machine, "available_memory_gb", lambda: next(readings))
    got = D.launch_inputs(None)
    assert F(got["available_gb"]) == F("8.5")
    assert got["machine_workers"] == max(1, min(machine.physical_cores(), int((8.5 - 1.5) // 0.75)))


def mac_reading(available: str, cores: int = 15) -> dict:
    a = F(available)
    return {"machine": "test", "machine_workers": max(1, min(cores, int((a - F("1.5")) // F("0.75")))),
            "available_gb": available, "swap_used_gb": "0"}


@pytest.fixture
def m046(receipts):
    receipts("smoke_mac", rss={"m_gb": "0.46", "covered": True})
    return {k: v for k, v in D.present_receipts().items()}


def test_f4_a_first_mac_launch_defers_when_the_window_no_longer_gives_its_w(m046):
    doc = {"host_key": "mac", "stage": "fresh", "workers": 12}
    assert D.window_check(doc, mac_reading("8.5"), m046, initial=True)["workers"] == 12
    with pytest.raises(SystemExit, match="deferred.*W=9"):                   # Sol r1 3: 7 GB gives W=9, not 12
        D.window_check(doc, mac_reading("7.0"), m046, initial=True)
    with pytest.raises(SystemExit, match="deferred.*W=15"):                  # more room: write the manifest again
        D.window_check(doc, mac_reading("16"), m046, initial=True)


def test_f4_a_resume_keeps_w_and_defers_below_it(m046):
    doc = {"host_key": "mac", "stage": "fresh", "workers": 12}
    assert D.window_check(doc, mac_reading("16"), m046, initial=False)["workers"] == 15
    with pytest.raises(SystemExit, match="resume keeps W"):
        D.window_check(doc, mac_reading("7.0"), m046, initial=False)


def test_f4_linux_keeps_machine_py_s_pinned_count(m046):
    assert D.window_check({"host_key": "linux", "stage": "pilot", "workers": 8}, mac_reading("2"), m046, True) == {}


# ------------------------------------------------------------------------------------------------ F6
def test_f6_probe_resume_preflight_refuses_a_wrong_wheel(tmp_path):                       # Sol probe 3, mirrored
    model = C.agent("parent", 1)
    deal = D.stage_lists("smoke")[model][0]
    doc = {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": {model: [deal]}}, "host_key": "linux",
           "models": {model: C.MODEL_PINS[model][0]}}
    record = {"thresholds": asdict(S.THRESHOLDS),
              "identity": {**C.with_digest(C.want_gameplay(1, C.ARM), C.approved_v2()),
                           "engine": C.r29.PLATFORM_ENGINES["mac"]},
              "row": {"seed": deal}}
    _, tag = R.chunks(doc)[0]
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt" / f"{model}_{C.ARM}{tag}.jsonl").write_text(json.dumps(record) + "\n")
    assert D.resume_failures(tmp_path, doc)


def real_resume(tmp_path) -> tuple[Path, dict, dict]:
    from test_round34_run import smoke_doc, write_real_chunks
    doc = smoke_doc()
    f = write_real_chunks(tmp_path, doc, 1)[0]
    return f, doc, json.loads(f.read_text())


@needs_models
@on_linux
@pytest.mark.parametrize("change,match", [
    (lambda g: g["identity"].__setitem__("engine", C.r29.PLATFORM_ENGINES["mac"]), "mismatched thresholds or model"),
    (lambda g: g["identity"]["obs"].__setitem__("v2_digest", "0" * 64), "mismatched"),
    (lambda g: g["identity"]["lhf"].__setitem__("S", -1), "mismatched"),
    (lambda g: g["thresholds"].__setitem__(next(iter(g["thresholds"])), -1), "mismatched thresholds"),
    (lambda g: g["row"].__setitem__("masked_taken", 1), "masked actions"),
    (lambda g: g["row"].__setitem__("dead_end", 1), "dead end"),
    (lambda g: g["game_end"][0].__setitem__("outcome", "truncated"), "truncated"),
    (lambda g: g.pop("hand_events"), "streams"),
    (lambda g: g.pop("ao_log"), "streams"),
    (lambda g: g.__setitem__("identity", "bad"), "malformed"),
    (lambda g: g.__setitem__("identity", [1]), "malformed"),
    (lambda g: g.__setitem__("game_end", "bad"), "game_end")])
def test_f6_resume_refuses_a_mismatched_or_invalid_cached_line_before_any_worker(tmp_path, change, match):
    f, doc, g = real_resume(tmp_path)
    assert D.resume_failures(tmp_path, doc) == []
    change(g)
    f.write_text(json.dumps(g) + "\n")
    got = D.resume_failures(tmp_path, doc)
    assert any(match in m for m in got), got


def test_f6_a_non_object_line_is_a_refusal_not_a_crash(tmp_path):
    from test_round34_run import smoke_doc
    doc = smoke_doc()
    job, tag = R.chunks(doc)[0]
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt" / f"{job[0]}_{job[1]}{tag}.jsonl").write_text(json.dumps({"row": {"seed": job[3][0]},
                                                                                  "identity": "bad"}) + "\n")
    assert any("malformed" in m for m in D.resume_failures(tmp_path, doc))


# ------------------------------------------------------------------------------------------------ the live pool (F7, F9, F10)
POOL = r"""
import json, sys, threading, time, warnings
from pathlib import Path
sys.path[:0] = [SCRIPTS, TESTS]
import round33_run as R, round34_run as D, round34_pool_fake
seen = []                                              # CPython warns at a fork in a process with threads
warnings.simplefilter("always")                         # (an "error" filter is swallowed at os.fork: record instead)
warnings.showwarning = lambda message, *a, **k: seen.append(str(message))
R.play_chunk = round34_pool_fake.play_chunk
threading.Thread(target=time.sleep, args=(60,), daemon=True).start()   # a live thread, as the sampler's
doc, out = json.loads(DOC), Path(OUT)
(out / "ckpt").mkdir(parents=True, exist_ok=True)
s, timings, err = D.RssSampler(interval=0.5), [], None
try:
    R.play(out, doc, timings, started=lambda pool: s.start(pool._processes), poll=D.LineWatch(out, doc),
           context=CONTEXT)
    joined = True
except SystemExit as e:
    joined, err = False, str(e)
print("RESULT " + json.dumps({"reading": s.stop(joined), "timings": len(timings), "err": err, "warnings": seen}))
"""
COPY1 = [d for k, d in C.SMOKE_KEYS if k == 1]


def run_pool(tmp_path, context, workers=2, change=None, sleep="0.5"):
    import subprocess
    from test_round34_run import unit1_lines
    agent = C.agent("parent", 1)
    lines = {f"{a} {d}": line for (a, d), line in unit1_lines().items() if a == agent}
    if change is not None:
        g = json.loads(lines[f"{agent} {COPY1[0]}"])
        change(g)
        lines[f"{agent} {COPY1[0]}"] = json.dumps(g) + "\n"
    (tmp_path / "stash.json").write_text(json.dumps(lines))
    doc = {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": {agent: COPY1}}, "workers": workers, "host_key": "linux"}
    out = tmp_path / "out"
    code = (f"SCRIPTS, TESTS, DOC, OUT, CONTEXT = {str(ROOT / 'scripts')!r}, {str(ROOT / 'tests')!r}, "
            f"{json.dumps(doc)!r}, {str(out)!r}, {context!r}\n" + POOL)
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "R34_FAKE_STASH": str(tmp_path / "stash.json"), "R34_FAKE_SLEEP": sleep})
    got = [json.loads(ln[7:]) for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    return p, (got[0] if got else None), out


@on_linux
def test_f10_the_spawn_pool_never_forks_while_the_sampler_runs(tmp_path):
    p, got, out = run_pool(tmp_path, "spawn")
    assert p.returncode == 0 and got is not None, p.stderr[-2000:]
    assert got["err"] is None and got["timings"] == 4 and not any("multi-threaded" in w for w in got["warnings"])
    r = got["reading"]                                   # F9: the pool's own workers, sampled through their exit
    assert r["covered"] is True and r["pool_pids"] == 2 and r["worker_samples"] >= 1 and r["alive_at_stop"] == 0


@on_linux
def test_f10_control_a_fork_pool_with_a_live_thread_is_caught(tmp_path):
    p, got, _ = run_pool(tmp_path, "fork")               # the platform default on Linux before this fix
    assert got is not None and any("multi-threaded" in w for w in got["warnings"]), (p.stderr[-2000:], got)


@on_linux
@needs_models
def test_f7_a_recorded_invalid_game_stops_the_pool_when_it_ends(tmp_path):
    p, got, out = run_pool(tmp_path, "spawn", workers=1, change=lambda g: g["row"].__setitem__("masked_taken", 1),
                           sleep="3")
    assert p.returncode == 0 and got is not None, p.stderr[-2000:]
    assert got["err"] and "recorded game fails its checks" in got["err"]
    problems = json.loads((out / "invalid.json").read_text())["problems"]
    assert any("masked actions" in m for m in problems)
    assert len(list((out / "ckpt").glob("*.jsonl"))) == 1    # no later chunk recorded a game


# ------------------------------------------------------------------------------------------------ F5
def test_f5_probe_a_fast_tail_is_not_the_full_smoke():                                   # Sol probe 4, mirrored
    games = {f"{k}:{d}": {"e2e": "25" if i == 11 else None, "archived": "100", "ckpt": "25" if i == 11 else "150"}
             for i, (k, d) in enumerate(C.SMOKE_KEYS)}
    have = {"smoke_mac": ("a", {"outcome": {"games": {"parent": games}}}),
            "pilot": ("b", {"host": "mac", "outcome": {"mean_candidate_worker_s": "125"}})}
    with pytest.raises(SystemExit, match="unresolved"):
        D.fresh_price(have, 12)


def test_f5_timings_of_every_segment_are_kept_and_a_torn_line_dropped(tmp_path):
    first, second = [], []
    log1, log2 = D.TimingLog(tmp_path, 1, first), D.TimingLog(tmp_path, 3, second)
    first += [("a", "_part0of36", 2500.0, 25), ("a", "_part1of36", 2600.0, 10)]
    log1()                                               # segment 1 is stopped here: its file keeps both chunks
    second += [("a", "_part1of36", 1560.0, 15), ("a", "_part0of36", 0.7, 0)]
    log2()
    with open(tmp_path / "timings" / "3.jsonl", "a") as f:
        f.write('["a", "_part2of')                       # a line cut by a kill
    assert D.all_timings(tmp_path) == [["a", "_part0of36", 2500.0, 25], ["a", "_part1of36", 2600.0, 10],
                                       ["a", "_part1of36", 1560.0, 15]]


def test_f5_a_partial_pilot_gets_a_receipt_but_never_prices(monkeypatch, receipts):
    games = {(C.agent("candidate", k), d): {"blinds": 5, "won": 0, "seconds": 100.0, "bytes": 1, "end_ante": 2,
                                           "end_slot": 1, **{f: 0 for f in C.ACTIVITY}}
             for k in C.COPIES for d in C.hash_order()[:300]}
    monkeypatch.setattr(C, "scan_output", lambda *a, **k: {"games": games, "full": {}, "failures": []})
    man = {"arm": C.ARM, "chunk_games": 1, "deals": {"lists": D.stage_lists("pilot")}, "host_key": "mac"}
    cert = {"manifest": man, "done": {"bytes": 1, "timings": [[job[0], tag, 100.0, 1]
                                                              for job, tag in R.chunks(man)[:875]]}}
    got = C.pilot_outcome(Path("."), cert)               # a stop before the last 25 games were timed
    assert got["mean_candidate_worker_s"] is None and got["timing"] == {"games": 900, "timed": 875, "complete": False}
    cert["done"]["timings"] = []                         # an all-cached recovery with no timing file: no crash either
    assert C.pilot_outcome(Path("."), cert)["timing"]["timed"] == 0
    receipts("smoke_mac")
    receipts("pilot", mean_candidate_worker_s=None)
    with pytest.raises(SystemExit, match="unresolved"):
        D.fresh_price(D.present_receipts(), 12)


def test_f5_linux_conversion_and_transfer_need_the_complete_samples(receipts):
    from test_round34_run import game_table
    partial = {**game_table(), "1:980562": {**game_table()["1:980562"], "e2e": None}}
    receipts("smoke_linux", factor="3.749673752284", games={"parent": game_table(), "candidate": partial})
    with pytest.raises(SystemExit, match="unresolved"):
        D.derive("pilot", "linux", inputs(machine_workers=8), None, D.present_receipts())


@needs_models
@on_linux
def test_f5_a_stopped_and_resumed_stage_keeps_every_segment_s_timings(clean, tmp_path):
    from test_round34_run import watched
    out = tmp_path / "jobs" / "smoke_linux"
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    sha = D.write_manifest(out, doc)
    caps = (str(doc["caps"]["time_seconds"]), str(doc["caps"]["disk_bytes"]))
    assert watched(out, sha, *caps, stop=10) == 9        # stopped after 10 timed games, no done.json
    assert len(D.all_timings(out)) == 10 and not (out / "done.json").exists()
    assert watched(out, sha, *caps) == 0
    cert = D.certify(out)
    assert sum(t[3] for t in cert["done"]["timings"]) == 24 and cert["segments"] == [1, 2]
    assert len(C.per_game_e2e(cert["manifest"], cert["done"])) == 24


@needs_models
@on_linux
def test_f3_certify_refuses_a_watchdog_ledger_kept_under_another_host_rule(finished, monkeypatch):
    out, _ = finished
    assert D.certify(out)["key"] == "smoke_linux"
    real = R.certified_ledger
    monkeypatch.setattr(R, "certified_ledger", lambda *a: [*real(*a)[:-1], {**real(*a)[-1], "rule": "mac"}])
    with pytest.raises(SystemExit, match="rule"):
        D.certify(out)


def test_pricing_stages_time_every_game_so_a_stop_cannot_strand_the_price():
    """The smoke and the pilot feed the fresh price (prereg 10). With one game per chunk, every finished game is timed
    and a stop loses only games that were never recorded, which the resume replays and times."""
    import round34_run as r34
    assert r34.STAGES["smoke"].chunk_games == 1
    assert r34.STAGES["pilot"].chunk_games == 1
