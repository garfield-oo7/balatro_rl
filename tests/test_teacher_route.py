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


def test_recorded_observations_replay_bitwise_in_a_fresh_env(tmp_path):
    """The advisor's encoding gate: replaying a recorded game's actions in a fresh make_teacher_env reproduces every
    recorded observation exactly, so the student trains on what it will see."""
    import scripted_shop as ss
    from record_teacher import make_teacher_env
    _record(tmp_path, "--games", "1", "--first-seed", "7")
    z = np.load(tmp_path / "game_7.npz")
    keys = [k[4:] for k in z.files if k.startswith("obs_")]
    assert {"hands_left", "discards_left", "v_play", "v_discard"} <= set(z.files)
    env, ctrl = make_teacher_env(), ss.ShopController("C")
    obs, _ = env.reset(seed=7)
    ctrl.start(7)
    i, done = 0, False
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        decision = ctrl.act(raw, phase, mask, table)
        if decision is None:
            for k in keys:
                assert np.array_equal(obs[k], z["obs_" + k][i]), (i, k)
            cr = raw.get("current_round") or {}                      # the live counters the teacher reads (advisor, 26 Oct:
            assert int(z["hands_left"][i]) == int(cr.get("hands_left", 0) or 0)       # the top-level fields are stale)
            assert int(z["discards_left"][i]) == int(cr.get("discards_left", 0) or 0)
            a = int(z["acted"][i])
            i += 1
        else:
            a = decision[0]
        fa = table[a] if a < len(table) else None
        if fa is not None:
            ctrl.record_action(raw, phase, fa, decision[1] if decision is not None else "")
        obs, _, term, trunc, _ = env.step(a)
        done = term or trunc
    assert i == len(z["label"])
    hand = z["phase"] == "selecting_hand"
    assert z["hands_left"][hand].max() == 4 and z["discards_left"][hand].max() >= 3     # a fresh blind shows its full counters


def test_train_bc_reports_heldout_agreement_per_phase():
    """teacher01 readout 2: held-out agreement per phase. per_phase splits a stacked set by its recorded phase and
    evaluates each part; the parts' counts add up to the whole and their hits to the overall accuracy."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import numpy as np
    import train_bc
    data = {"label": np.array([0, 1, 2, 0]), "phase": np.array(["a", "b", "a", "b"])}
    calls = []

    def fake_eval(policy, d, keys):
        calls.append(d["label"].tolist())
        return {"accuracy": 0.5, "nll": 1.0, "n": len(d["label"])}
    out = train_bc.per_phase(None, data, [], evaluate=fake_eval)
    assert out == {"a": {"accuracy": 0.5, "nll": 1.0, "n": 2}, "b": {"accuracy": 0.5, "nll": 1.0, "n": 2}}
    assert calls == [[0, 2], [1, 0]]
    stacked = train_bc.stack([{"label": np.array([1]), "phase": np.array(["a"])}, {"label": np.array([2]), "phase": np.array(["b"])}])
    assert stacked["phase"].tolist() == ["a", "b"]


def test_train_bc_keep_best_saves_the_best_heldout_hand_play_epoch(tmp_path):
    """teacher01 amendment 1: --keep-best saves the epoch with the best held-out selecting_hand agreement, logs it, and the
    saved model reproduces that epoch's held-out figure."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import train_bc
    data, bc = tmp_path / "data", tmp_path / "bc"
    _record(data, "--games", "4")
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(data), "--epochs", "4", "--holdout", "0.5", "--lr", "3e-3",
                    "--keep-best", "--out", str(bc)], capture_output=True, text=True, check=True, cwd=ROOT)
    log = json.loads((bc / "bc_log.json").read_text())
    hand = [e["heldout_hand"]["accuracy"] for e in log["epochs"]]
    assert log["best_epoch"] == 1 + int(np.argmax(hand))
    from sb3_contrib import MaskablePPO
    m = MaskablePPO.load(str(bc / "final.zip"), device="cpu")
    games = train_bc.load_games([str(data)])
    test = train_bc.stack([g for s, g in games if s in set(log["heldout_seeds"])])
    keys = sorted(m.observation_space.spaces)
    assert abs(train_bc.per_phase(m.policy, test, keys)["selecting_hand"]["accuracy"] - max(hand)) < 1e-9
    assert log["heldout_per_phase"]["selecting_hand"]["accuracy"] == max(hand)


def test_panel_prefix_only_for_labelling_a_student_and_never_for_training(tmp_path):
    """teacher01 readout 2 (agreement on matched panel states): record_teacher --prefix EVAL plays panel deals, so it
    must have a student acting (beta 0: the teacher only labels) and train_bc must refuse such a folder."""
    bad = subprocess.run([PY, str(ROOT / "scripts/record_teacher.py"), "--teacher", "greedy", "--prefix", "EVAL", "--games", "1",
                          "--out", str(tmp_path / "x")], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode != 0 and "--prefix EVAL needs --student" in bad.stderr
    data, bc = tmp_path / "data", tmp_path / "bc"
    _record(data, "--games", "2")
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(data), "--epochs", "1", "--out", str(bc)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    ev = tmp_path / "ev"
    _record(ev, "--games", "1", "--first-seed", "100000", "--prefix", "EVAL", "--student", str(bc / "final.zip"), "--beta", "0")
    assert json.loads((ev / "config.json").read_text())["prefix"] == "EVAL"
    refused = subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(ev), "--epochs", "1", "--out", str(tmp_path / "bc2")],
                             capture_output=True, text=True, cwd=ROOT)
    assert refused.returncode != 0 and "panel deals" in refused.stderr + refused.stdout
