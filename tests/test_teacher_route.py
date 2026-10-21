"""Teacher-route tooling (notes/decisions/advisor/run10_s1.md): the recorder saves the student's observation, a
legal teacher label and the reward that followed at every non-shop decision; DAgger mode acts with the student
and still labels with the teacher; cloning produces an ordinary run10-recipe MaskablePPO with the recipe's PPO
settings. The greedy scripted player stands in for the lookahead, which is too slow for a test."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
PY = sys.executable


def _record(out: Path, *extra: str) -> str:
    cmd = [PY, str(ROOT / "scripts/record_teacher.py"), "--teacher", "greedy", "--out", str(out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=ROOT).stdout


def test_recorder_saves_legal_labels_in_the_run10_encoding(tmp_path):
    from record_teacher import make_teacher_env
    _record(tmp_path, "--games", "2", "--first-seed", "1")
    space = make_teacher_env().observation_space.spaces
    z = np.load(tmp_path / "game_1.npz")
    n = len(z["label"])
    assert n > 0 and z["mask"].shape == (n, 640)
    assert all(z["mask"][i, z["label"][i]] for i in range(n))                  # every label legal under its mask
    assert np.array_equal(z["acted"], z["label"])                              # no student: the teacher acts
    assert {k[4:] for k in z.files if k.startswith("obs_")} == set(space)
    for k in space:
        assert z["obs_" + k].shape[1:] == space[k].shape
    assert not ({"shop", "pack_opening"} & set(z["phase"].tolist()))           # shop C's decisions are not labels
    ret = 0.0                                                                  # returns are the discounted rewards
    for i in range(n - 1, -1, -1):
        ret = float(z["reward"][i]) + 0.99 * ret
        assert abs(ret - float(z["return_"][i])) < 1e-4
    meta = json.loads((tmp_path / "game_1.json").read_text())
    assert meta["decisions"] == n and meta["illegal_labels"] == 0
    before = (tmp_path / "game_1.npz").stat().st_mtime_ns                      # a rerun resumes: finished games are kept
    _record(tmp_path, "--games", "2", "--first-seed", "1")
    assert (tmp_path / "game_1.npz").stat().st_mtime_ns == before


def test_cloning_saves_a_run10_model_and_dagger_labels_with_the_teacher(tmp_path):
    data, bc, dagger = tmp_path / "data", tmp_path / "bc", tmp_path / "dagger"
    _record(data, "--games", "3")
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(data), "--epochs", "3", "--out", str(bc)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    log = json.loads((bc / "bc_log.json").read_text())
    assert len(log["epochs"]) == 3 and len(log["menu_w"]) == 5               # honest (3) + discard (2) menu weights
    assert log["epochs"][-1]["loss"] < log["epochs"][0]["loss"]
    from sb3_contrib import MaskablePPO
    m = MaskablePPO.load(str(bc / "final.zip"), device="cpu")
    assert (m.n_steps, m.batch_size, m.ent_coef, m.gamma, m.n_epochs) == (512, 1024, 0.01, 0.99, 10)
    assert m.action_space.n == 640
    _record(dagger, "--games", "2", "--first-seed", "50", "--student", str(bc / "final.zip"), "--beta", "0")
    for f in sorted(dagger.glob("game_*.npz")):
        z = np.load(f)
        assert all(z["mask"][i, z["label"][i]] and z["mask"][i, z["acted"][i]] for i in range(len(z["label"])))
    moves = sum(json.loads(f.read_text())["student_moves"] for f in dagger.glob("game_*.json"))
    assert moves > 0                                                           # beta 0: the student acted, and differed somewhere
