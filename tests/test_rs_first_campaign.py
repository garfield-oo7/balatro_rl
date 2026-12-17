"""First Rust campaign (shop03 warm start): the wiring the trainer and the evaluator need on jackdaw 0.2.3.

Plan: notes/decisions/rust_port/first_campaign/plan.md step 3 (a)-(c); facts.md sections 1-3.
Game seeds 796101+ only (never panel or pilot seeds).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3 (py-rust023)")
from jackdaw.env.action_space import ACTION_VERSION  # noqa: E402,F401

SEED = 796101


def _play_to_shop(env, seed: int, max_steps: int = 4000):
    """Random legal actions until the first shop phase (random play loses most first blinds, so it tries the next game
    seed after each loss); returns the observation there."""
    rng = np.random.default_rng(0)
    obs, _ = env.reset(seed=seed)
    for _ in range(max_steps):
        if env._phase() == "shop":  # noqa: SLF001
            return obs
        obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        if term or trunc:
            seed += 1
            obs, _ = env.reset(seed=seed)
    raise AssertionError("no shop phase reached")


# ---------------------------------------------------------------- (a) both make_envs use the Rust shop view
def test_evaluate_make_env_uses_rust_shop_view_and_reaches_a_shop():
    import rust_shop_view
    from evaluate import make_env
    env = make_env(seed_prefix="FCTEST", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
    assert isinstance(env, rust_shop_view.ShopActionsWrapper)
    obs = _play_to_shop(env, SEED)
    rows = obs["shop_actions"]
    assert rows.shape == (rust_shop_view.N_ROWS, rust_shop_view.N_FEATURES)
    assert np.abs(rows).sum() > 0, "a shop state must describe at least one action"


def test_evaluate_make_env_passes_the_cap():
    import rust_shop_view
    from evaluate import make_env
    env = make_env(seed_prefix="FCTEST", honest_menu=True, discard_menu=True, actions=640, shop_actions=True, shop_cap=8)
    assert isinstance(env, rust_shop_view.ShopActionsWrapper) and env.cap == 8


def test_training_make_env_uses_rust_shop_view():
    import rust_shop_view
    from train_ppo_baseline import make_env
    env = make_env(0, True, 600, wrapped=True, honest_menu=True, discard_menu=True, actions=640, seed_prefix="FCTEST",
                   shop_actions=True)()
    assert isinstance(env, rust_shop_view.ShopActionsWrapper)
    _play_to_shop(env, SEED + 10)


# ---------------------------------------------------------------- (b) provenance without vcs_info
def test_jackdaw_commit_names_the_wheel_version_and_the_data_folder():
    import reevaluate
    assert reevaluate.jackdaw_commit() == "1.3.0"
    assert reevaluate.data_dir().name == "jackdaw_1.3.0"
    assert reevaluate.previous_versions("0.2.3")[0] == "42404f6"


def test_previous_versions_of_1_3_0_are_the_older_ones_nearest_first():
    import reevaluate
    assert reevaluate.previous_versions("1.3.0") == ["0.2.3", "42404f6", "ca0c061", "e66de78"]
    assert reevaluate.previous_versions("0.2.3") == ["42404f6", "ca0c061", "e66de78"]


def test_win_panel_export_defaults_to_the_installed_engine_folder():
    import export_win_panel
    assert export_win_panel.default_data() == ROOT / "data" / "jackdaw_1.3.0" / "win_panel.csv"


def test_engine_provenance_names_a_known_official_wheel():
    from balatro_wrappers import OFFICIAL_WHEELS, engine_provenance
    p = engine_provenance()
    assert p["version"] == "1.3.0" and p["label"].startswith("jackdaw 1.3.0")
    assert p["wheel"] in OFFICIAL_WHEELS, p
    assert p["wheel_sha256"] == OFFICIAL_WHEELS[p["wheel"]]
    assert p["official"] is True


def test_engine_provenance_flags_an_unknown_hash(tmp_path, monkeypatch):
    import balatro_wrappers as bw
    fake = tmp_path / "jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl"
    fake.write_bytes(b"not the release")
    monkeypatch.setattr(bw, "_wheel_path", lambda: fake)
    p = bw.engine_provenance()
    assert p["official"] is False and p["wheel_sha256"] != bw.OFFICIAL_WHEELS[fake.name]


def test_run_manifest_runs_on_the_wheel():
    import train_ppo_baseline as t
    args = t.build_parser().parse_args(["--shop-actions", "--discard-menu", "--actions", "640"])
    m = t.run_manifest(args)
    assert m["jackdaw_commit"] == "1.3.0"
    assert m["engine"]["official"] is True
    json.dumps(m)


# ---------------------------------------------------------------- (c) warm start into a new run folder
def _parse(argv):
    import train_ppo_baseline as t
    p = t.build_parser()
    args = p.parse_args(argv)
    t.check_args(p, args)
    return args


def test_init_from_is_exclusive_with_resume_and_carries_the_resume_overrides():
    a = _parse(["--init-from", "x.zip", "--resume-lr", "1e-4", "--resume-ent-coef", "0.01", "--shop-actions",
                "--freeze-trunk"])
    assert a.init_from == "x.zip" and a.resume is None
    with pytest.raises(SystemExit):
        _parse(["--init-from", "x.zip", "--resume", "y.zip"])
    with pytest.raises(SystemExit):
        _parse(["--resume-lr", "1e-4"])                    # still needs a zip to start from


def test_output_folder_new_for_init_from_existing_for_resume(tmp_path):
    import train_ppo_baseline as t
    out = t.output_dir(argparse.Namespace(run_name="w1", resume=None, init_from="a.zip"), root=tmp_path)
    assert out.is_dir() and out.parent.name == "jackdaw_1.3.0"
    with pytest.raises(FileExistsError):                  # a warm start never reuses a run folder
        t.output_dir(argparse.Namespace(run_name="w1", resume=None, init_from="a.zip"), root=tmp_path)
    assert t.output_dir(argparse.Namespace(run_name="w1", resume="ck.zip", init_from=None), root=tmp_path) == out
    with pytest.raises(FileNotFoundError):                # crash recovery keeps the mistyped-name guard
        t.output_dir(argparse.Namespace(run_name="w2", resume="ck.zip", init_from=None), root=tmp_path)


def test_warm_start_keeps_the_step_counter_and_weights(tmp_path):
    """A tiny model saved at 1,234 steps loads with its counter, so --timesteps T trains T - 1,234 more."""
    from sb3_contrib import MaskablePPO
    import train_ppo_baseline as t
    from evaluate import make_env
    env = make_env(seed_prefix="FCTEST", honest_menu=True, discard_menu=True, actions=640)
    m = MaskablePPO("MultiInputPolicy", env, n_steps=64, batch_size=64, device="cpu", seed=0)
    m.num_timesteps = 1234
    zp = tmp_path / "tiny.zip"
    m.save(zp)
    loaded = t.load_for_resume(str(zp), env, learning_rate=1e-4, ent_coef=0.01)
    assert loaded.num_timesteps == 1234
    assert loaded.lr_schedule(1.0) == pytest.approx(1e-4)
    for (n, a), (_, b) in zip(m.policy.state_dict().items(), loaded.policy.state_dict().items()):
        assert np.array_equal(a.numpy(), b.numpy()), n
    assert t.zip_sha256(zp) == t.zip_sha256(zp) and len(t.zip_sha256(zp)) == 64


# ---------------------------------------------------------------- registry rows
def test_shop03_and_control_rows_are_registered_on_the_native_run_folder():
    """A12: shop03 and shop02x train on the native route (campaign venv, jackdaw 0.2.3+scoreapi.597d581), so their run
    folders are runs/jackdaw_0.2.3+scoreapi.597d581/; their panel rows are still played on the official wheel and
    written to data/jackdaw_0.2.3/."""
    import reevaluate
    assert reevaluate.SHOP03_RUNS == "runs/jackdaw_0.2.3+scoreapi.597d581"
    rows = {r[0]: r for r in reevaluate.ROWS}
    for run in ("shop03", "shop02x"):
        for k in (1, 2, 3):
            agent, path, mode, flags = rows[f"{run}_s{k}"]
            assert path == f"runs/jackdaw_0.2.3+scoreapi.597d581/{run}_s{k}/final.zip" and mode == "greedy"
            assert flags == rows[f"shop02_s{k}"][3]                       # the same evaluation stack as the baseline
            for tag, step in (("250k", 1251472), ("500k", 1501472), ("750k", 1751472)):
                assert rows[f"{run}_s{k}@{tag}"][1] == (
                    f"runs/jackdaw_0.2.3+scoreapi.597d581/{run}_s{k}/ckpt/ppo_{step}_steps.zip")
                assert rows[f"{run}_s{k}@{tag}"][2:] == ("greedy", flags)
    for k in (1, 2, 3):                                                   # the baseline stays where step 5 played it
        assert rows[f"shop02_s{k}"][1] == f"runs/shop02_s{k}/final.zip"


def test_the_native_run_folder_is_the_lanes_and_the_panel_rows_go_to_the_wheels_folder():
    """The lane's NATIVE=1 folder is runs/jackdaw_<installed jackdaw version>; the evaluation venv (official wheel,
    no vcs_info) reports "0.2.3", so reevaluate writes data/jackdaw_0.2.3/, never the native version's folder."""
    import reevaluate
    assert reevaluate.SHOP03_RUNS == "runs/jackdaw_" + "0.2.3+scoreapi.597d581"
    assert reevaluate.data_dir("0.2.3", ROOT) == ROOT / "data" / "jackdaw_0.2.3"
    lane = (ROOT / "scripts" / "shop03_mac_lanes.sh").read_text()
    assert """RUNS="runs/jackdaw_$("$PY" -c 'from importlib.metadata import version; print(version("jackdaw"))')\"""" in lane


# ---------------------------------------------------------------- hand-play drift readout
def test_drift_readout_of_the_start_model_on_its_own_states_agrees_fully(tmp_path):
    """Control: shop02_s1 read on the decisions it made itself agrees 1.0 everywhere (1 game, seed 796990)."""
    zp = ROOT / "runs" / "shop02_s1" / "final.zip"
    if not zp.exists():
        pytest.skip("runs/shop02_s1/final.zip not copied into this checkout")
    import hand_drift
    states = hand_drift.record(1, games=1, seed0=796990, out=tmp_path / "s1.npz")
    res = hand_drift.readout(str(zp), 1, states=states)
    assert res["all"]["n"] > 10 and res["all"]["agree"] == 1.0
    assert hand_drift.SELL_JOKER == 9 and hand_drift.USE_CONSUMABLE == 11


# ---------------------------------------------------------------- Sol code review r1 fixes
OFFICIAL_LINUX = "jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl"
URL = "https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/" + OFFICIAL_LINUX


def test_provenance_of_a_url_install_reads_the_install_record(monkeypatch):
    """Finding 3: an install from requirements-rust.txt's URL has no local file; the hash is in archive_info."""
    import balatro_wrappers as bw
    sha = bw.OFFICIAL_WHEELS[OFFICIAL_LINUX]
    for archive in ({"hashes": {"sha256": sha}}, {"hash": f"sha256={sha}"}):
        monkeypatch.setattr(bw, "_direct_url", lambda a=archive: {"url": URL, "archive_info": a})
        p = bw.engine_provenance()
        assert p["wheel"] == OFFICIAL_LINUX and p["wheel_sha256"] == sha and p["official"] is True
        assert p["hash_source"] == "install record"
    monkeypatch.setattr(bw, "_direct_url", lambda: {"url": URL, "archive_info": {"hashes": {"sha256": "0" * 64}}})
    assert bw.engine_provenance()["official"] is False
    monkeypatch.setattr(bw, "_direct_url", lambda: {"url": "file:///gone/" + OFFICIAL_LINUX, "archive_info": {}})
    p = bw.engine_provenance()                       # a local wheel deleted after the install: no hash, not official
    assert p["wheel_sha256"] is None and p["official"] is False


def test_milestone_checkpoints_are_named_by_milestone_whatever_the_env_count(tmp_path):
    """Finding 1: with 3 envs SB3's CheckpointCallback would save at +49,998; the milestones stay START + k x 50k."""
    import train_ppo_baseline as t

    class FakeModel:
        def save(self, path):
            Path(str(path) + ".zip").write_bytes(b"z")

    cb = t.milestone_callback(tmp_path / "ckpt", anchor=1_001_472)
    cb.model, cb.num_timesteps = FakeModel(), 1_001_472
    cb._on_training_start()
    for n in range(1_001_472 + 3, 1_160_000, 3):     # 3 envs: the counter moves by 3
        cb.num_timesteps = n
        cb._on_step()
    names = sorted(p.name for p in (tmp_path / "ckpt").glob("*.zip"))
    assert names == ["ppo_1051472_steps.zip", "ppo_1101472_steps.zip", "ppo_1151472_steps.zip"]
    side = json.loads((tmp_path / "ckpt" / "ppo_1051472_steps.json").read_text())
    assert side["milestone"] == 1_051_472 and 1_051_472 <= side["num_timesteps"] < 1_051_475
    cb2 = t.milestone_callback(tmp_path / "ckpt", anchor=1_001_472)    # a recovery from 1,101,474 continues the grid
    cb2.model, cb2.num_timesteps = FakeModel(), 1_101_474
    cb2._on_training_start()
    assert cb2.next == 1_151_472


def test_milestone_sidecars_carry_the_update_history_across_a_recovery(tmp_path):
    """Sol r2 finding 2: each update's approx_kl and clip fraction are read at the next rollout's start (SB3 logs them
    one rollout late) and saved with the milestone; a recovery reloads that history, so the update finished just before
    the checkpoint is never lost to the restarted logger."""
    import types
    import train_ppo_baseline as t

    class FakeModel:
        def __init__(self):
            self.logger, self._n_updates = types.SimpleNamespace(name_to_value={}), 0

        def save(self, path):
            Path(str(path) + ".zip").write_bytes(b"z")

    def run(cb, steps, kl_of):
        for n in steps:
            cb.num_timesteps = n
            if (n - 1_001_472) % 2560 == 0:                        # a rollout ends, an update runs, the next starts
                cb.model._n_updates += 1
                cb.model.logger.name_to_value = {"train/approx_kl": kl_of(cb.model._n_updates), "train/clip_fraction": 0.03}
                cb._on_rollout_start()
            cb._on_step()

    cb = t.milestone_callback(tmp_path / "ckpt", anchor=1_001_472)
    cb.model, cb.num_timesteps = FakeModel(), 1_001_472
    cb._on_training_start()
    run(cb, range(1_001_477, 1_052_000, 5), lambda u: 0.30 if u == 19 else 0.005)    # update 19 is the last one in
    side = json.loads((tmp_path / "ckpt" / "ppo_1051472_steps.json").read_text())
    assert [u[0] for u in side["updates"]] == list(range(8, 20)) and side["updates"][-1][2] == 0.30
    cb2 = t.milestone_callback(tmp_path / "ckpt", anchor=1_001_472)  # recovery from that checkpoint: a fresh logger
    m = FakeModel()
    m._n_updates = 19
    cb2.model, cb2.num_timesteps = m, side["num_timesteps"]
    cb2._on_training_start()
    cb2._on_rollout_start()                                        # nothing logged yet: no new entry
    assert cb2.history == side["updates"]
    run(cb2, range(side["num_timesteps"] + 5, 1_102_000, 5), lambda u: 0.005)
    later = json.loads((tmp_path / "ckpt" / "ppo_1101472_steps.json").read_text())["updates"]
    assert len(later) == 12 and later[0][0] > 19


LANE = ROOT / "scripts" / "shop03_mac_lanes.sh"


def _lane(tmp_path, *args, **env):
    import os
    import shutil
    import subprocess
    root = tmp_path / "wt"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(LANE, root / "scripts" / LANE.name)
    (root / "runs" / "shop02_s1").mkdir(parents=True)
    (root / "runs" / "shop02_s1" / "final.zip").write_bytes(b"z")
    return root, lambda: subprocess.run(["bash", str(root / "scripts" / LANE.name), *args], capture_output=True, text=True,
                                        env={**os.environ, "PY": shutil.which("true"), "DRY": "1", **env})


def test_lane_dry_run_waiver_and_recovery(tmp_path):
    root, run = _lane(tmp_path, "shop03", "1")
    assert "next train shop03_s1: --init-from runs/shop02_s1/final.zip --timesteps 2001472" in run().stdout
    runs = root / "runs" / "jackdaw_0.2.3"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "shop03_gate_stop_s1_1251472.fired").write_text("{}")
    assert "present: stop" in run().stdout                       # a fired gate stops the lane
    (runs / "shop03_gate_stop_s1_1251472.waived").write_text("amendment row")
    assert "next train" in run().stdout                          # finding 7: fired + waived continues, both kept
    ck = runs / "shop03_s1" / "ckpt"
    ck.mkdir(parents=True)
    (ck / "ppo_1501472_steps.zip").write_bytes(b"z")
    (ck / "ppo_1501472_steps.json").write_text("{}")
    r = run()
    assert "interrupted" in r.stdout and r.returncode == 1        # refused without RECOVER=1
    _, run_rec = _lane(tmp_path / "b", "shop02x", "1", RECOVER="1")
    ck2 = tmp_path / "b" / "wt" / "runs" / "jackdaw_0.2.3" / "shop02x_s1" / "ckpt"
    ck2.mkdir(parents=True)
    for n in (1051472, 1101472):
        (ck2 / f"ppo_{n}_steps.zip").write_bytes(b"z")
    (ck2 / "ppo_1051472_steps.json").write_text("{}")             # 1101472 has no .json: its save did not finish
    out = run_rec().stdout
    assert "next recover shop02x_s1: --resume runs/jackdaw_0.2.3/shop02x_s1/ckpt/ppo_1051472_steps.zip" in out
    assert "--freeze-trunk" in out


def test_lane_term_kills_the_trainer_group_and_unlocks(tmp_path):
    """Recovery smoke finding (10 Nov): a TERM to the lane must kill the trainer's forkserver and workers at once and
    remove the lock. A fake trainer starts two child sleeps, as SubprocVecEnv starts workers."""
    import os
    import shutil
    import signal
    import subprocess
    import time
    root = tmp_path / "wt"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(LANE, root / "scripts" / LANE.name)
    (root / "runs" / "shop02_s1").mkdir(parents=True)
    (root / "runs" / "shop02_s1" / "final.zip").write_bytes(b"z")
    fake = tmp_path / "fakepy"
    fake.write_text("#!/usr/bin/env bash\nsleep 300 &\nsleep 301 &\nwait\n")
    fake.chmod(0o755)
    lane = subprocess.Popen(["bash", str(root / "scripts" / LANE.name), "shop03", "1"], cwd=root,
                            env={**os.environ, "PY": str(fake)}, start_new_session=True)
    lock = root / "runs" / "jackdaw_0.2.3" / "shop03_s1.lock"
    for _ in range(50):
        if (lock / "pid").exists() and subprocess.run(["pgrep", "-f", "sleep 30[01]"], capture_output=True).stdout:
            break
        time.sleep(0.2)
    assert int((lock / "pid").read_text()) == lane.pid
    os.kill(lane.pid, signal.SIGTERM)
    lane.wait(timeout=20)
    time.sleep(0.5)
    left = subprocess.run(["pgrep", "-f", "sleep 30[01]"], capture_output=True, text=True).stdout.split()
    assert not left, f"trainer children left running: {left}"
    assert not lock.exists()


def test_lane_fails_closed_when_a_required_milestone_is_missing(tmp_path):
    """Sol r2 finding 1: a folder with final.zip but no 500k sidecar must not be marked done; with every milestone
    present and every check passing, it is."""
    for case, have in (("missing", (1251472, 1751472)), ("complete", (1251472, 1501472, 1751472))):
        root, run = _lane(tmp_path / case, "shop03", "1", DRY="")
        d = root / "runs" / "jackdaw_0.2.3" / "shop03_s1"
        (d / "ckpt").mkdir(parents=True)
        (d / "final.zip").write_bytes(b"z")
        for n in have:
            (d / "ckpt" / f"ppo_{n}_steps.zip").write_bytes(b"z")
            (d / "ckpt" / f"ppo_{n}_steps.json").write_text("{}")
        r = run()
        log = (root / "logs" / "first_campaign" / "shop03_lanes.log").read_text()
        done = (root / "runs" / "jackdaw_0.2.3" / "shop03_s1.gates" / "lane_done").exists()
        if case == "missing":
            assert r.returncode == 1 and not done and "required milestone 1501472" in log, log
        else:
            assert r.returncode == 0 and done and "done shop03_s1" in log, log


def test_lane_native_opt_in_swaps_the_vec_env_and_uses_the_interpreters_run_folder(tmp_path):
    """NATIVE=1 (owner Q10 opt-in): --native instead of --subproc, the same 5 envs (the rollout size is part of the
    recipe), runs under the installed jackdaw's folder; an interpreter without balatro_native is refused."""
    fake = tmp_path / "fakepy"
    fake.write_text('#!/usr/bin/env bash\ncase "$*" in *version*) echo "0.2.3+scoreapi.597d581";; esac\nexit 0\n')
    fake.chmod(0o755)
    root, run = _lane(tmp_path / "n", "shop02x", "2", NATIVE="1", PY=str(fake))
    (root / "runs" / "shop02_s2").mkdir(parents=True)
    (root / "runs" / "shop02_s2" / "final.zip").write_bytes(b"z")
    out = run().stdout
    assert "--native --native-threads 4" in out and "--subproc" not in out and "--n-envs 5" in out, out
    assert "--freeze-trunk" in out and (root / "runs" / "jackdaw_0.2.3+scoreapi.597d581").is_dir()
    no_native = tmp_path / "nopy"
    no_native.write_text("#!/usr/bin/env bash\nexit 1\n")
    no_native.chmod(0o755)
    _, run2 = _lane(tmp_path / "m", "shop03", "1", NATIVE="1", PY=str(no_native))
    r = run2()
    assert r.returncode == 2 and "cannot import balatro_native" in r.stdout
    _, run3 = _lane(tmp_path / "d", "shop03", "1")
    assert "--subproc" in run3().stdout                                 # the default is unchanged


# ---------------------------------------------------------------- verdict with a stopped copy (Sol freeze r1 B3)
def _verdict(tmp_path, agents, partial=None):
    """Run logs/shop01c_primary.py on fabricated rows (identifiers 796701-797000, never panel games)."""
    import subprocess
    path = tmp_path / "per_seed.csv"
    with open(path, "w") as f:
        f.write("agent,mode,seed,blinds\n")
        for agent, add in agents.items():
            seeds = range(796701, 797001) if agent != partial else range(796701, 796900)
            for s in seeds:
                f.write(f"{agent},greedy,{s},{10 + add + (s % 7) * 0.1}\n")
    return subprocess.run([sys.executable, str(ROOT / "logs" / "shop01c_primary.py"), "--arm", "shop03", "--base",
                           "shop02x", "--data", str(path), "--panel-offset", "796701"], capture_output=True, text=True)


def test_control_verdict_leaves_out_a_pair_whose_control_stopped(tmp_path):
    full = {f"{run}_s{k}": (1.0 if run == "shop03" else 0.0) for run in ("shop03", "shop02x") for k in (1, 2, 3)}
    assert "VERDICT (shop03 vs shop02x): HELPS" in _verdict(tmp_path, full).stdout
    del full["shop02x_s2"]                                        # the control copy s2 stopped by its own gate
    out = _verdict(tmp_path, full)
    assert out.returncode == 0, out.stderr
    assert "seed 2: no shop02x_s2 row (stopped or not run); pair left out" in out.stdout
    assert "copies-mean over 2 seeds" in out.stdout
    assert "NO MEASURED READING (fewer than three seeds)" in out.stdout   # never HELPS without all three pairs
    del full["shop02x_s1"], full["shop02x_s3"]
    assert "NO MEASURED READING (no rows)" in _verdict(tmp_path, full).stdout


def test_control_verdict_still_refuses_a_partial_panel(tmp_path):
    full = {f"{run}_s{k}": 0.0 for run in ("shop03", "shop02x") for k in (1, 2, 3)}
    out = _verdict(tmp_path, full, partial="shop02x_s1")
    assert out.returncode != 0 and "rows must cover the same 300 panel seeds" in out.stderr


def test_shop04_primary_with_the_arm_suffix_pairs_and_leaves_out_a_stopped_copy(tmp_path):
    """shop04's primary (pre-registration "Primary verdict"): --arm shop04s --suffix +shopAS --base shop04c pairs
    shop04s_sK+shopAS with shop04c_sK; the stopped-copy rule holds with the suffix."""
    import subprocess
    path = tmp_path / "per_seed.csv"

    def run(agents):
        with open(path, "w") as f:
            f.write("agent,mode,seed,blinds\n")
            for agent, add in agents.items():
                for s in range(796701, 797001):
                    f.write(f"{agent},greedy,{s},{10 + add + (s % 7) * 0.1}\n")
        return subprocess.run([sys.executable, str(ROOT / "logs" / "shop01c_primary.py"), "--arm", "shop04s", "--suffix",
                               "+shopAS", "--base", "shop04c", "--data", str(path), "--panel-offset", "796701"],
                              capture_output=True, text=True)
    full = {**{f"shop04s_s{k}+shopAS": 1.0 for k in (1, 2, 3)}, **{f"shop04c_s{k}": 0.0 for k in (1, 2, 3)},
            **{f"shop04s_s{k}": -5.0 for k in (1, 2, 3)}}                  # plain shop04s rows (S_off) must not be used
    out = run(full)
    assert out.returncode == 0, out.stderr
    assert "VERDICT (shop04s vs shop04c): HELPS" in out.stdout and "copies-mean over 3 seeds: +1.000" in out.stdout
    del full["shop04s_s2+shopAS"]                                   # the treatment copy s2 stopped by its own gate
    out = run(full)
    assert "pair left out" in out.stdout and "NO MEASURED READING (fewer than three seeds)" in out.stdout
