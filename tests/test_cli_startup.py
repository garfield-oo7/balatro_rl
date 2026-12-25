"""Check CLI imports in fresh interpreters, independent of pytest collection order."""
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

PROBE = """
import runpy, sys
sys.argv.pop(0)
blocked = {"torch", "stable_baselines3", "sb3_contrib", "v3_buffer", "v3_train"}
if "--resume" not in sys.argv:
    blocked.update({"numpy", "balatro_wrappers", "balatro_native"})
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    loaded = blocked.intersection(sys.modules)
    if loaded:
        print("Unexpected imports:", sorted(loaded), file=sys.stderr)
        sys.exit(99)
"""


def cli(cwd, script, *args, code=0):
    result = subprocess.run([sys.executable, "-c", PROBE, SCRIPTS / f"{script}.py", *args],
                            cwd=cwd, capture_output=True, text=True)
    assert result.returncode == code, result.stderr
    return result


@pytest.mark.parametrize("script", ["late_starts", "fast_scorer_replay_parity", "train_ppo_baseline"])
def test_help(tmp_path, script):
    assert "usage:" in cli(tmp_path, script, "--help").stdout


def test_json_readers(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text('{"event":"totals","total_steps":4,"late_steps":1}\n')
    assert json.loads(cli(tmp_path, "late_starts", "exposure", log).stdout) == {
        "total_steps": 4, "late_steps": 1, "share": 0.25}
    (tmp_path / "bank.jsonl").write_text('{"j":2,"actions":[1]}\n{"j":1,"actions":[3]}\n{"j":3,"actions":null}\n')
    (tmp_path / "complete.json").write_text('{"entries":2}')
    assert json.loads(cli(tmp_path, "late_starts", "summary", tmp_path).stdout) == {"entries": 2}


def test_bad_json_and_missing_inputs(tmp_path):
    log = tmp_path / "events.jsonl"
    assert "FileNotFoundError" in cli(tmp_path, "late_starts", "exposure", log, code=1).stderr
    log.write_text("{")
    assert "JSONDecodeError" in cli(tmp_path, "late_starts", "exposure", log, code=1).stderr
    result = cli(tmp_path, "late_starts", "summary", "missing", code=1)
    assert "FileNotFoundError" in result.stderr and "missing/complete.json" in result.stderr


def test_bad_arguments(tmp_path):
    replay = cli(tmp_path, "fast_scorer_replay_parity", "--threads", "bad", code=2)
    assert "--threads: invalid int value" in replay.stderr
    trainer = cli(tmp_path, "train_ppo_baseline", "--keep-ckpt", "0", code=2)
    assert "--keep-ckpt needs N >= 1" in trainer.stderr


def test_missing_resume_directory(tmp_path):
    result = cli(tmp_path, "train_ppo_baseline", "--run-name", "probe", "--resume", "missing.zip", code=1)
    error = result.stderr.splitlines()[-1]
    assert error.startswith("FileNotFoundError: --resume into runs/jackdaw_")
    assert error.endswith("/probe: no such run folder")
    assert not (tmp_path / "runs").exists()


def test_failed_training_import_creates_no_run(tmp_path, monkeypatch):
    import train_ppo_baseline

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["train_ppo_baseline.py", "--run-name", "probe"])
    monkeypatch.setitem(sys.modules, "sb3_contrib", None)
    with pytest.raises(ModuleNotFoundError, match="sb3_contrib"):
        train_ppo_baseline.main()
    assert not (tmp_path / "runs").exists()


def test_report_without_training_packages():
    result = subprocess.run([sys.executable, "-S", SCRIPTS / "late_starts.py", "exposure", os.devnull],
                            check=True, text=True, capture_output=True)
    assert json.loads(result.stdout) == {"total_steps": 0, "late_steps": 0, "share": None}


def test_layer_imports():
    import late_starts as ls
    from late_starts import LateStartLayer
    from stable_baselines3.common.vec_env import VecEnvWrapper

    assert issubclass(LateStartLayer, VecEnvWrapper)
    assert ls.LateStartLayer is LateStartLayer
    assert pickle.loads(pickle.dumps(LateStartLayer)) is LateStartLayer
    assert pickle.loads(pickle.dumps(LateStartLayer.reset)) is LateStartLayer.reset


def test_env_factories():
    import evaluate
    import train_ppo_baseline
    from balatro_wrappers import RunWrapper

    for factory in (evaluate.make_env, train_ppo_baseline.make_env(0, False, 600, True)):
        env = factory()
        try:
            assert isinstance(env, RunWrapper)
            assert env.action_space.n == 500
        finally:
            env.close()
