"""scripts/preflight.py, the read-only pre-launch check (ops audit, owner 26 Nov 2026): one test per incident it covers,
a full pass, the false passes the Sol r1 review found (omitted keys, unreadable manifest, unpinned model, a note outside
the job copy, a used output), the recovery routes (fresh host record, owner battery permission), and a real CLI run
that leaves the job tree unchanged."""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import platform
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import preflight as pf  # noqa: E402

AC = "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true\n"
BATTERY = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t80%; discharging; 4:10 remaining\n"
WHEEL = "jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl"
WHEEL_SHA = "c" * 64
PACKAGES = {"python": "3.13.5", "torch": "2.14.1", "numpy": "2.5.4", "stable-baselines3": "2.9.0",
            "sb3-contrib": "2.9.0", "gymnasium": "1.4.0"}


def fake_env(**kw):
    base = dict(hostname=lambda: "Mac.lan", system=lambda: "Darwin", pmset=lambda: AC, cores=lambda: 15,
                free_gb=lambda path: 100.0,
                provenance=lambda python, job, names: {"wheel": WHEEL, "wheel_sha256": WHEEL_SHA, "official": True,
                                                       "packages": {n: PACKAGES.get(n) for n in names}})
    return pf.Env(**{**base, **kw})


def make_job(tmp: Path, venv: str = "py-rust023", official: bool = True):
    """A job copy with a model, a ckpt model, their training manifest, a note, a receipt, a stub balatro_wrappers, and
    an interpreter shim inside a venv folder named `venv`."""
    job = tmp / "job"
    run = job / "runs" / "shop_s1"
    (run / "ckpt").mkdir(parents=True)
    (run / "final.zip").write_bytes(b"model")
    (run / "ckpt" / "m_1000000.zip").write_bytes(b"ckpt")
    (run / "manifest.json").write_text("{}")
    (job / "notes").mkdir()
    (job / "notes" / "plan.md").write_text("plan")
    (job / "receipt.json").write_text(json.dumps({"host": "mac:Mac.lan"}))
    (job / "scripts").mkdir()
    (job / "scripts" / "balatro_wrappers.py").write_text(
        f"def engine_provenance():\n    return {{'wheel': 'stub.whl', 'wheel_sha256': '{WHEEL_SHA}', 'official': {official}}}\n")
    py = tmp / venv / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    py.chmod(0o755)
    return job, py


def write_expect(tmp: Path, job: Path, py: Path, **kw) -> str:
    e = {"job": str(job), "kind": "evaluation", "python": str(py), "engine_wheel_sha256": WHEEL_SHA,
         "packages": dict(PACKAGES),
         "host_from": "receipt.json",
         "pins": {"runs/shop_s1/final.zip": hashlib.sha256(b"model").hexdigest(),
                  "runs/shop_s1/ckpt/m_1000000.zip": hashlib.sha256(b"ckpt").hexdigest()},
         "models": ["runs/shop_s1/final.zip", "runs/shop_s1/ckpt/m_1000000.zip"], "notes": ["notes/plan.md"],
         "workers": 15, "out": "out/panel", "min_free_gb": 20, "mac_power": "ac", **kw}
    e = {k: v for k, v in e.items() if v is not None}
    p = tmp / "expect.json"
    p.write_text(json.dumps(e))
    return str(p)


def run(capsys, path, env):
    code = pf.main([path], env)
    return code, capsys.readouterr().out.splitlines()


def checks(lines, status):
    return {ln.split()[1].rstrip(":") for ln in lines if ln.startswith(status + " ")}


def test_full_pass_runs_every_check_and_prints_a_summary(tmp_path, capsys):
    job, py = make_job(tmp_path)
    code, lines = run(capsys, write_expect(tmp_path, job, py), fake_env())
    assert code == 0
    assert checks(lines, "PASS") == {"job", "python", "host", "pins", "models", "notes", "workers", "out", "mac_power"}
    assert not checks(lines, "FAIL")
    assert any(WHEEL in ln for ln in lines) and any("AC Power" in ln for ln in lines)
    assert lines[-1].startswith("preflight PASS") and "\t" not in lines[-1]


def test_round31_model_copied_without_its_training_manifest(tmp_path, capsys):
    job, py = make_job(tmp_path)
    manifest = job / "runs" / "shop_s1" / "manifest.json"
    manifest.unlink()
    code, lines = run(capsys, write_expect(tmp_path, job, py), fake_env())
    assert code == 1
    assert any(ln.startswith("FAIL models") and str(manifest) in ln for ln in lines)


def test_round32_job_copy_without_the_amendment_note(tmp_path, capsys):
    job, py = make_job(tmp_path)
    note = "notes/decisions/round32/amendment_A1.md"
    code, lines = run(capsys, write_expect(tmp_path, job, py, notes=["notes/plan.md", note]), fake_env())
    assert code == 1
    assert any(ln.startswith("FAIL notes") and str(job / note) in ln for ln in lines)


@pytest.mark.parametrize("venv, official", [("py-rust023", False), ("py-rust023-local", True)])
def test_shop26_c1_evaluation_on_a_non_official_interpreter(tmp_path, capsys, venv, official):
    job, py = make_job(tmp_path, venv=venv, official=official)
    real = fake_env(provenance=pf.Env().provenance)        # runs the interpreter for real, against the stub
    code, lines = run(capsys, write_expect(tmp_path, job, py), real)
    assert code == 1
    assert any(ln.startswith("FAIL python") for ln in lines)


@pytest.mark.parametrize("recorded", ["Agamjyots-MacBook-Pro.local", "mac:Agamjyots-MacBook-Pro.local"])
def test_round32_host_drift_fails_with_the_fresh_record_route(tmp_path, capsys, recorded):
    job, py = make_job(tmp_path)
    (job / "receipt.json").write_text(json.dumps({"host": recorded}))
    code, lines = run(capsys, write_expect(tmp_path, job, py), fake_env())
    assert code == 1
    fail = [ln for ln in lines if ln.startswith("FAIL host")]
    assert fail and "Mac.lan" in fail[0] and "fresh write-once record" in fail[0]


def test_pin_mismatch_names_path_and_both_hashes(tmp_path, capsys):
    job, py = make_job(tmp_path)
    code, lines = run(capsys, write_expect(tmp_path, job, py, pins={"runs/shop_s1/final.zip": "0" * 64}),
                      fake_env())
    found = hashlib.sha256(b"model").hexdigest()
    assert code == 1
    assert any(ln.startswith("FAIL pins") and "final.zip" in ln and "0" * 64 in ln and found in ln for ln in lines)


def test_mac_on_battery_fails(tmp_path, capsys):
    job, py = make_job(tmp_path)
    code, lines = run(capsys, write_expect(tmp_path, job, py), fake_env(pmset=lambda: BATTERY))
    assert code == 1
    assert any(ln.startswith("FAIL mac_power") and "Battery Power" in ln for ln in lines)


@pytest.mark.parametrize("change", [{"modles": []}, {"python": None}, {"models": None}, {"host_from": None},
                                    {"kind": "eval"}, {"mac_power": "yes"}, {"packages": {}},
                                    {"packages": {"torch": "2.14.1"}}])
def test_bad_expectation_file_exits_2(tmp_path, capsys, change):
    job, py = make_job(tmp_path)
    code, _ = run(capsys, write_expect(tmp_path, job, py, **change), fake_env())
    assert code == 2


def test_an_expectation_with_only_the_job_is_refused(tmp_path, capsys):
    job, _ = make_job(tmp_path)
    (tmp_path / "only.json").write_text(json.dumps({"job": str(job)}))
    code, lines = run(capsys, str(tmp_path / "only.json"), fake_env())
    assert code == 2 and "missing keys" in lines[0]


def test_engine_wheel_other_than_the_pinned_one_fails(tmp_path, capsys):
    job, py = make_job(tmp_path)
    code, lines = run(capsys, write_expect(tmp_path, job, py, kind="training", engine_wheel_sha256="d" * 64),
                      fake_env())
    assert code == 1 and any(ln.startswith("FAIL python") and "d" * 64 in ln for ln in lines)


def test_unreadable_manifest_and_unpinned_model_fail(tmp_path, capsys):
    job, py = make_job(tmp_path)
    (job / "runs" / "shop_s1" / "manifest.json").write_text("{not json")
    pins = {"runs/shop_s1/final.zip": hashlib.sha256(b"model").hexdigest()}
    code, lines = run(capsys, write_expect(tmp_path, job, py, pins=pins), fake_env())
    fails = [ln for ln in lines if ln.startswith("FAIL models")]
    assert code == 1
    assert any("unreadable" in ln for ln in fails) and any("m_1000000.zip" in ln and "pin" in ln for ln in fails)


def test_a_note_outside_the_job_copy_fails(tmp_path, capsys):
    job, py = make_job(tmp_path)
    outside = tmp_path / "plan.md"
    outside.write_text("plan")
    code, lines = run(capsys, write_expect(tmp_path, job, py, notes=[str(outside)]), fake_env())
    assert code == 1 and any(ln.startswith("FAIL notes") and "outside" in ln for ln in lines)


@pytest.mark.parametrize("make, resume, code", [("file", None, 1), ("empty", None, 1), ("used", None, 1),
                                               ("used", "manifest.json", 1), ("used", "binding.json", 0)])
def test_output_must_be_fresh_or_a_resume_holding_its_receipt(tmp_path, capsys, make, resume, code):
    job, py = make_job(tmp_path)
    out = job / "out" / "panel"
    out.parent.mkdir()
    if make == "file":
        out.write_text("x")
    else:
        out.mkdir()                                       # an empty folder: the trainer's exclusive mkdir refuses it
    if make == "used":
        (out / "binding.json").write_text("{}")           # a round32 p2 dispatcher's receipt, no manifest.json
    got, lines = run(capsys, write_expect(tmp_path, job, py, resume=resume), fake_env())
    assert got == code and any(ln.startswith(("FAIL out", "PASS out")) for ln in lines)


def test_a_package_version_other_than_the_pinned_one_fails(tmp_path, capsys):
    job, py = make_job(tmp_path)
    code, lines = run(capsys, write_expect(tmp_path, job, py, packages=dict(PACKAGES, torch="2.15.0")), fake_env())
    assert code == 1 and any(ln.startswith("FAIL python") and "torch 2.15.0" in ln for ln in lines)


def test_drift_recovered_by_a_fresh_record_named_in_host_from(tmp_path, capsys):
    job, py = make_job(tmp_path)
    (job / "receipt.json").write_text(json.dumps({"host": "mac:Agamjyots-MacBook-Pro.local"}))
    (job / "receipt_b.json").write_text(json.dumps({"host": "mac:Mac.lan"}))
    code, _ = run(capsys, write_expect(tmp_path, job, py, host_from="receipt_b.json"), fake_env())
    assert code == 0


@pytest.mark.parametrize("power, code", [("owner:2026-11-26T03:00:00Z", 0), (None, 1)])
def test_battery_needs_the_owner_permission_named(tmp_path, capsys, power, code):
    job, py = make_job(tmp_path)
    got, lines = run(capsys, write_expect(tmp_path, job, py, mac_power=power), fake_env(pmset=lambda: BATTERY))
    assert got == code and any("Battery Power" in ln for ln in lines)


def test_real_cli_run_leaves_the_job_tree_unchanged(tmp_path):
    job, py = make_job(tmp_path)
    for name in ("preflight.py", "machine.py"):
        shutil.copy(SCRIPTS / name, job / "scripts" / name)
    expect = write_expect(tmp_path, job, py, host=socket.gethostname(), host_from=None, workers=1, min_free_gb=0,
                          mac_power="owner:test", packages={n: platform.python_version() if n == "python" else md.version(n)
                                                             for n in pf.PACKAGES})

    def snapshot():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(tmp_path.rglob("*"))}

    before = snapshot()
    r = subprocess.run([str(py), str(job / "scripts" / "preflight.py"), expect], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert snapshot() == before
