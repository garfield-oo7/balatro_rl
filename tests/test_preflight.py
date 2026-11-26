"""scripts/preflight.py, the read-only pre-launch check (ops audit, owner 26 Nov 2026): one test per incident it covers,
a full pass, a pin mismatch, a Mac on battery, and a real CLI run that leaves the job tree unchanged."""
from __future__ import annotations

import hashlib
import json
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


def fake_env(**kw):
    base = dict(hostname=lambda: "Mac.lan", system=lambda: "Darwin", pmset=lambda: AC, cores=lambda: 15,
                free_gb=lambda path: 100.0, provenance=lambda python, job: {"wheel": WHEEL, "official": True})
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
        f"def engine_provenance():\n    return {{'wheel': 'stub.whl', 'official': {official}}}\n")
    py = tmp / venv / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    py.chmod(0o755)
    return job, py


def write_expect(tmp: Path, job: Path, py: Path, **kw) -> str:
    e = {"job": str(job), "python": str(py), "evaluation": True, "host_from": "receipt.json",
         "pins": {"runs/shop_s1/final.zip": hashlib.sha256(b"model").hexdigest()},
         "models": ["runs/shop_s1/final.zip", "runs/shop_s1/ckpt/m_1000000.zip"], "notes": ["notes/plan.md"],
         "workers": 15, "out": "out/panel", "min_free_gb": 20, **kw}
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
    assert checks(lines, "PASS") == {"job", "python", "host", "pins", "models", "notes", "workers", "disk", "mac_power"}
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


@pytest.mark.parametrize("change", [{"modles": []}, {"python": None}])   # a typo, or evaluation with no interpreter
def test_bad_expectation_file_exits_2(tmp_path, capsys, change):
    job, py = make_job(tmp_path)
    code, _ = run(capsys, write_expect(tmp_path, job, py, **change), fake_env())
    assert code == 2


def test_real_cli_run_leaves_the_job_tree_unchanged(tmp_path):
    job, py = make_job(tmp_path)
    for name in ("preflight.py", "machine.py"):
        shutil.copy(SCRIPTS / name, job / "scripts" / name)
    expect = write_expect(tmp_path, job, py, host=socket.gethostname(), host_from=None, workers=1, min_free_gb=0,
                          mac_power=False)

    def snapshot():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(tmp_path.rglob("*"))}

    before = snapshot()
    r = subprocess.run([str(py), str(job / "scripts" / "preflight.py"), expect], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert snapshot() == before
