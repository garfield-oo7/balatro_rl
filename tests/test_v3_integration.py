"""v3.0 integration (build_plan 3, A1 + A7 + 2.9 end to end): a tiny v3 run trained by the real trainer with the
recipe's flags (small sizes only), then played by scripts/v3_eval.py, on the native route since unit 6.3
(notes/decisions/upstream/jackdaw_130/adapter_design.md): the No-AO model plays arm V3; a model whose manifest records
the AO1 joker layer (every v3 run before 16 Dec 2026) is refused (AO is a script the native route does not run).

Deals 1098090-1098091 (a fresh test block; never a V3 evaluation block). Linux-sized: 2 envs, 2 updates, 2 games."""
from __future__ import annotations

import json
import multiprocessing as mp
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

from test_v3_trainer import NO_AO, assert_ledger_covers, run_folder, run_main  # noqa: E402

import v3_eval as ve  # noqa: E402

SMALL = {"--n-envs": "2", "--n-steps": "64", "--batch-size": "64", "--n-epochs": "1", "--timesteps": "128",
         "--schedule-steps": "128", "--torch-threads": "1", "--native-threads": "1"}
DROP = ("--stop-at", "--keep-ckpt")


def tiny_recipe(name: str, recipe: list[str] = NO_AO) -> list[str]:
    argv, i = [], 0
    while i < len(recipe):
        a = recipe[i]
        has_value = i + 1 < len(recipe) and not recipe[i + 1].startswith("--")
        value = recipe[i + 1] if has_value else None
        i += 2 if has_value else 1
        if a in DROP:
            continue
        value = SMALL.get(a, name if a == "--run-name" else value)
        argv += [a] if value is None else [a, value]
    return argv


def train_tiny(root: Path, name: str, recipe: list[str]) -> Path:
    mpatch = pytest.MonkeyPatch()
    try:
        run_main(mpatch, root, tiny_recipe(name, recipe))
    finally:
        mpatch.undo()
    return run_folder(root, name)


def play_tiny(run: Path, out: Path) -> dict:
    specs = ve.copy_specs([run / "final.zip"])
    saved = dict(ve.BLOCKS)
    ve.BLOCKS["V3_INT_TEST"] = 1098090
    try:
        return ve.play(specs, "V3_INT_TEST", 2, out, workers=1, chunks=1, mp_context=mp.get_context("spawn"))
    finally:
        ve.BLOCKS.clear()
        ve.BLOCKS.update(saved)


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    return train_tiny(tmp_path_factory.mktemp("v3int"), "v3noao_s1", NO_AO)


def test_tiny_v3_run_records_the_v3_recipe(trained):
    m = json.loads((trained / "manifest.json").read_text())
    a = m["args"]
    assert (a["obs_version"], a["reward"], a["shop_visit_cap"], a["max_steps"], a["actions"]) == ("v3", "v3", 30, 1000, 2304)
    assert m["engine"]["obs_version"] == "v3"
    eff = m["effective"]["v3"]
    assert eff["policy"] == "V3Policy" and eff["joker_layer"] is None and eff["joker_exposure"] is None
    assert eff["reward_mode"] == ["v3", "v3"] and eff["shop_visit_cap"] == [30, 30] and eff["max_steps"] == [1000, 1000]
    assert (trained / "final.zip").is_file()
    assert_ledger_covers(trained)


def test_v3_eval_refuses_a_model_trained_with_the_ao1_layer(trained, tmp_path):
    """Unit 6.3 (decision 3): a manifest that records --joker-layer ao1 (v3.0, A, A2, v3.1; the trainer refuses the flag
    since 16 Dec 2026) makes v3_eval refuse the model before any game. The tiny run's folder with that one arg added."""
    import shutil
    run = tmp_path / "v3ao1_s1"
    shutil.copytree(trained, run)
    m = json.loads((run / "manifest.json").read_text())
    m["args"]["joker_layer"] = "ao1"
    (run / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(SystemExit, match=r"joker layer 'ao1' \(arm V3AO1\).*no-reorder \(V3\) copies only"):
        play_tiny(run, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_no_ao_baseline_trains_without_a_layer_and_evaluates_with_arm_v3(trained, tmp_path):
    """The No-AO baseline end to end at unit size: the real trainer with NO_AO's flags records no joker layer, and
    v3_eval plays its model with arm V3, which ao_check accepts as a no-reorder arm."""
    import ao_check
    root, run = tmp_path, trained
    m = json.loads((run / "manifest.json").read_text())
    assert "joker_layer" not in m["args"] and "joker_layer" not in m and m["effective"]["v3"]["joker_layer"] is None
    assert_ledger_covers(run)                                    # what the A2 supervisor resumes and evaluates from
    data = play_tiny(run, root / "out")
    (r,) = data["results"]
    assert r["arm"] == "V3" and [x["seed"] for x in r["rows"]] == [1098090, 1098091]
    assert all(x["masked_taken"] == 0 and not x["dead_end"] for x in r["rows"])
    assert (root / "out/ckpt/v3noao_s1_V3.jsonl").is_file() and ao_check.failures(data) == []
    assert r["identity"]["engine"]["route"] == "native" and r["identity"]["obs"]["trained_obs_version"] == "v3"
    assert all(sum(m["actions"].values()) == m["agent_steps"] > 0 for m in r["mech"])


def test_the_trainer_logs_the_v3_gate_counters():
    """night1_plan.md gate A6 reads these from the training log (per-episode means over the stats window)."""
    import train_ppo_baseline as tpb
    assert {"shop/ref_overflow", "table/subsampled", "run/forced_exits"} <= set(tpb.SHOP_KEYS)


def _stats_after(infos_per_step):
    """Run the trainer's real stats callback over episode-end infos, then one rollout end; return what it logged."""
    import types

    import train_ppo_baseline as tpb
    logged = {}
    logger = types.SimpleNamespace(record=lambda k, v: logged.__setitem__(k, v), dump=lambda *_: None)
    policy = types.SimpleNamespace()
    cb = tpb.stats_callback()
    cb.model = types.SimpleNamespace(logger=logger, policy=policy)
    cb.num_timesteps = 0
    for infos in infos_per_step:
        cb.locals = {"infos": infos}
        cb.num_timesteps += 1
        cb._on_step()
    cb._on_rollout_end()
    return logged


def _episode(overflow=0, subsampled=0):
    return {"run/ante": 1, "run/blinds_beaten": 0, "run/won": False, "shop/ref_overflow": overflow,
            "table/subsampled": subsampled, "run/forced_exits": 0}


def test_gate_counters_are_cumulative_and_survive_the_window():
    """Astra r2 B3: one overflow followed by 200 clean episodes inside one rollout must still show in the log."""
    logged = _stats_after([[_episode(overflow=1, subsampled=2)]] + [[_episode()] for _ in range(200)])
    assert logged["balatro/ref_overflow_total"] == 1 and logged["balatro/subsampled_total"] == 2
    clean = _stats_after([[_episode()] for _ in range(3)])
    assert clean["balatro/ref_overflow_total"] == 0 and clean["balatro/subsampled_total"] == 0


def test_hand_ref_overflow_is_a_gate_total():
    """v3.1 amendment 2: an episode's hand/ref_overflow (a selected card past hand row 32) reaches the gate's total."""
    logged = _stats_after([[{**_episode(), "hand/ref_overflow": 2}]] + [[{**_episode(), "hand/ref_overflow": 0}]] * 3)
    assert logged["balatro/hand_ref_overflow_total"] == 2
    assert "balatro/hand_ref_overflow_total" not in _stats_after([[_episode()]])     # a v3.0 env: not reported
