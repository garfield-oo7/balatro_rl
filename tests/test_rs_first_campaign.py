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
    assert reevaluate.jackdaw_commit() == "0.2.3"
    assert reevaluate.data_dir().name == "jackdaw_0.2.3"
    assert reevaluate.previous_versions("0.2.3")[0] == "42404f6"


def test_engine_provenance_names_a_known_official_wheel():
    from balatro_wrappers import OFFICIAL_WHEELS, engine_provenance
    p = engine_provenance()
    assert p["version"] == "0.2.3" and p["label"].startswith("jackdaw 0.2.3")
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
    assert m["jackdaw_commit"] == "0.2.3"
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
    assert out.is_dir() and out.parent.name == "jackdaw_0.2.3"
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
def test_shop03_and_control_rows_are_registered_on_the_rust_run_folder():
    import reevaluate
    rows = {r[0]: r for r in reevaluate.ROWS}
    for run in ("shop03", "shop02x"):
        for k in (1, 2, 3):
            agent, path, mode, flags = rows[f"{run}_s{k}"]
            assert path == f"runs/jackdaw_0.2.3/{run}_s{k}/final.zip" and mode == "greedy"
            assert flags == rows[f"shop02_s{k}"][3]                       # the same evaluation stack as the baseline
            assert rows[f"{run}_s{k}@250k"][1].endswith("ppo_1251472_steps.zip")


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
