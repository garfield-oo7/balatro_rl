"""ft01 (notes/decisions/ft01_preregistration.md, "Tooling"): panel registration of the fine-tuned copies and their
checkpoints, agreement_readout.py --model (score a PPO checkpoint against the clone's games), and the lane script's
choice of what to resume from."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
PY = sys.executable
FIX = ROOT / "tests/fixtures/gapw01_games"
FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640}


def test_ft01_is_registered_with_the_run10_encoding_and_its_checkpoints():
    import reevaluate
    import scripted_shop as ss
    for agent in ("ft01_s1", "ft01_s2@500k", "ft01_s3@1M", "ft01_s1@2M"):
        assert ss.recipe_flags(agent) == {"discard_menu": True, "actions": 640}
    assert ss.model_set("ft01@500k") == [(f"ft01_s{k}@500k", f"runs/ft01_s{k}/ckpt/ppo_500000_steps.zip") for k in (1, 2, 3)]
    assert ss.model_set("ft01@1M") == [(f"ft01_s{k}@1M", f"runs/ft01_s{k}/ckpt/ppo_1000000_steps.zip") for k in (1, 2, 3)]
    assert ss.CHECKPOINTS["2M"] == 2_000_000                       # unchanged, shared with run08's rows
    rows = {(r[0], r[1], r[2]): r[3] for r in reevaluate.ROWS}
    for k in (1, 2, 3):
        for tag, step in (("500k", 500_000), ("1M", 1_000_000), ("2M", 2_000_000)):
            assert rows[(f"ft01_s{k}@{tag}", f"runs/ft01_s{k}/ckpt/ppo_{step}_steps.zip", "greedy")] == FLAGS
    assert not any(a.startswith("ft01") and "@" not in a for a, _, _ in rows)   # final.zip is never a panel row


def test_agreement_readout_model_override_scores_another_zip_with_the_run_s_game_split(tmp_path):
    """--model PATH scores that zip instead of <run>/final.zip; --run still supplies the trained-on games for the
    refusal check. The clone's own final.zip given as --model must reproduce the default numbers exactly."""
    golden = json.loads((FIX / "golden.json").read_text())
    run = tmp_path / "bc"
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), *golden["args"], "--out", str(run)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    other = tmp_path / "other"
    other.mkdir()
    for s, new in ((205, 9205), (406, 9406)):
        (other / f"game_{new}.npz").write_bytes((FIX / f"game_{s}.npz").read_bytes())
    copy = tmp_path / "ckpt.zip"
    copy.write_bytes((run / "final.zip").read_bytes())
    base = [PY, str(ROOT / "scripts/agreement_readout.py"), "--run", str(run), "--eval-data", str(other)]
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    subprocess.run([*base, "--out", str(a)], capture_output=True, text=True, check=True, cwd=ROOT)
    subprocess.run([*base, "--model", str(copy), "--out", str(b)], capture_output=True, text=True, check=True, cwd=ROOT)
    ra, rb = json.loads(a.read_text()), json.loads(b.read_text())
    assert rb.pop("model") == str(copy) and ra.pop("model") == str(run / "final.zip")
    assert ra == rb
    bad = subprocess.run([*base[:-2], "--eval-data", str(FIX), "--model", str(copy)], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode != 0 and "trained on" in bad.stderr


def _zip(path: Path, steps: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data", json.dumps({"num_timesteps": steps}))


def _lane(runs: Path, total: int, *seeds: int) -> str:
    env = {**os.environ, "RUNS_DIR": str(runs), "DRY": "1"}
    r = subprocess.run(["bash", str(ROOT / "scripts/ft01_lanes.sh"), str(total), *map(str, seeds)],
                       capture_output=True, text=True, check=True, cwd=ROOT, env=env)
    return r.stdout


def test_lanes_resume_from_the_newest_model_or_the_clone(tmp_path):
    runs = tmp_path / "runs"
    out = _lane(runs, 1_000_000, 1)                                              # nothing yet: start from the clone
    assert f"--resume {runs}/gapw01_s1/final.zip --timesteps 1000000" in out and "--run-name ft01_s1" in out
    assert "--seed 1 " in out and "--seed-in-prefix" in out and "--shop C --shop-pool 4" in out
    for s in (50_000, 100_000):                                                  # crashed at 100k: newest checkpoint
        _zip(runs / f"ft01_s2/ckpt/ppo_{s}_steps.zip", s)
    assert f"--resume {runs}/ft01_s2/ckpt/ppo_100000_steps.zip --timesteps 1000000" in _lane(runs, 1_000_000, 2)
    _zip(runs / "ft01_s3/ckpt/ppo_1000000_steps.zip", 1_000_000)
    _zip(runs / "ft01_s3/final.zip", 1_003_520)
    assert "skip" in _lane(runs, 1_000_000, 3) and "--resume" not in _lane(runs, 1_000_000, 3)   # done
    ext = _lane(runs, 2_000_000, 3)                    # extension: from the 1M checkpoint, never final.zip (1,003,520)
    assert f"--resume {runs}/ft01_s3/ckpt/ppo_1000000_steps.zip --timesteps 2000000" in ext
    assert "ends at 2003520, last checkpoint ppo_2000000_steps.zip" in ext            # the @2M row will exist
    _zip(runs / "ft01_s3/ckpt/ppo_1250000_steps.zip", 1_250_000)                 # extension crashed at 1.25M
    assert f"--resume {runs}/ft01_s3/ckpt/ppo_1250000_steps.zip --timesteps 2000000" in _lane(runs, 2_000_000, 3)
    _zip(runs / "ft01_s3/ckpt/ppo_1253520_steps.zip", 1_253_520)                 # off the grid: never a source
    assert "ppo_1253520" not in _lane(runs, 2_000_000, 3)
    assert "ends at 1003520, last checkpoint ppo_1000000_steps.zip" in _lane(runs, 1_000_000, 1)
    assert not any(runs.glob("*.lock"))                                          # a dry run takes no lock
