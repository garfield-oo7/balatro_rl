"""shop10 registry and panel-identity refusals (notes/decisions/rust_port/shop09_next_plan.md section 3, Registry; 4.1).

The registry rows of shop10v_sK+ov2 (trained v2) and shop08c_sK+ov2 (trained v1), panel-only like shop09's rows, and
`rust_shop_panel.identity`'s binding of a shop10v model to its training manifest's obs_version. Manifests are written
under tmp_path only (in the Mac clone runs/ is a symlink into the launch checkout). No engine and no model file, except
the one test that needs the evaluate stack and skips without it."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import obs_version as ov  # noqa: E402
import reevaluate  # noqa: E402

RUNS = "runs/jackdaw_0.2.3+scoreapi.597d581"
FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"}


def rsp():
    return pytest.importorskip("rust_shop_panel")


# ------------------------------------------------------------------------------------------------ the registry
def test_rows_are_registered_panel_only_with_shop09s_flags():
    rows = {(r[0], r[2]): r for r in reevaluate.ROWS}
    for k in (1, 2, 3):
        base = rows[(f"shop04c_s{k}+ov2", "greedy")]
        for run in ("shop10v", "shop08c"):
            agent, path, mode, flags = rows[(f"{run}_s{k}+ov2", "greedy")]
            assert path == f"{RUNS}/{run}_s{k}/final.zip" and mode == "greedy"
            assert flags == FLAGS == base[3]
            assert ov.has_ov2(agent)
    names = [r[0] for r in reevaluate.ROWS]
    assert len(names) == len(set((r[0], r[2]) for r in reevaluate.ROWS))      # no duplicate (agent, mode)
    assert not any(n.startswith(("shop10v", "shop08c")) and "ov2" in n for n in
                   (r[0] for r in reevaluate.select_rows(None, None)))          # a full re-evaluation never plays them
    assert [r[0] for r in reevaluate.select_rows(["shop10v_s2+ov2"], None)] == ["shop10v_s2+ov2"]


def test_trained_version_registry():
    t = reevaluate.TRAINED_OBS_VERSION
    for k in (1, 2, 3):
        assert t[f"{RUNS}/shop04c_s{k}/final.zip"] == "v1"
        assert t[f"{RUNS}/shop08c_s{k}/final.zip"] == "v1"
        assert t[f"{RUNS}/shop10v_s{k}/final.zip"] == "v2"
    assert len(t) == 9
    for agent, path, _m, flags in reevaluate.ROWS:                 # every v2 row has an entry
        if flags.get("obs_version") == "v2":
            assert path in t, agent
    assert reevaluate.MANIFEST_BOUND_RUNS == ("shop10v",)


def test_evaluate_row_refuses_the_new_rows():
    pytest.importorskip("jackdaw._core")
    for name in ("shop10v_s1+ov2", "shop08c_s3+ov2"):
        row = next(r for r in reevaluate.ROWS if r[0] == name)
        with pytest.raises(SystemExit, match="does not forward"):
            reevaluate.evaluate_row(row, 1, 909900)


# ------------------------------------------------------------------------------------------------ manifest binding
def manifest(version: str | None, engine_version: str | None = "same", recoveries=None) -> dict:
    args = {"seed": 1} if version is None else {"seed": 1, "obs_version": version}
    ev = version if engine_version == "same" else engine_version
    engine = {"route": "native"} if ev is None else {"route": "native", "obs_version": ev}
    m = {"args": args, "engine": engine}
    if recoveries is not None:
        m["recoveries"] = recoveries
    return m


def put(root: Path, run: str, m: dict | None) -> Path:
    d = root / RUNS / run
    d.mkdir(parents=True, exist_ok=True)
    if m is not None:
        (d / "manifest.json").write_text(json.dumps(m))
    return d


def test_manifest_bound_paths():
    p = rsp()
    assert p.manifest_bound(f"{RUNS}/shop10v_s1/final.zip")
    assert p.manifest_bound(f"{RUNS}/shop10v_s3/ckpt/ppo_3503392_steps.zip")
    for other in (f"{RUNS}/shop04c_s1/final.zip", f"{RUNS}/shop08c_s2/final.zip", f"{RUNS}/shop10vx_s1/final.zip",
                  f"{RUNS}/shop10v_s1_stopped_final/final.zip", "runs/run07_s1/final.zip", f"{RUNS}/shop10v/final.zip"):
        assert not p.manifest_bound(other), other
    assert p.training_run_dir(f"{RUNS}/shop10v_s3/ckpt/ppo_1_steps.zip", Path("/r")) == Path("/r") / RUNS / "shop10v_s3"


def test_manifest_version_reads_args_and_engine(tmp_path):
    import v3_play as p                                                # the reader v3_eval uses (AO cut, 18 Dec 2026)
    assert p.training_run_dir(f"{RUNS}/shop10v_s3/ckpt/ppo_1_steps.zip", Path("/r")) == Path("/r") / RUNS / "shop10v_s3"
    path = f"{RUNS}/shop10v_s1/final.zip"
    put(tmp_path, "shop10v_s1", manifest("v2"))
    assert p.manifest_obs_version(path, tmp_path) == "v2"
    put(tmp_path, "shop10v_s1", manifest(None))                        # v1 by absence, as the trainer writes it
    assert p.manifest_obs_version(path, tmp_path) == "v1"
    put(tmp_path, "shop10v_s1", manifest("v2", engine_version=None))   # args v2 but the engine says nothing: refused
    with pytest.raises(SystemExit, match="engine.obs_version"):
        p.manifest_obs_version(path, tmp_path)
    put(tmp_path, "shop10v_s1", manifest("v2", recoveries=[manifest("v1")]))
    with pytest.raises(SystemExit, match="several obs versions"):
        p.manifest_obs_version(path, tmp_path)
    put(tmp_path, "shop10v_s1", manifest("v2", recoveries=[manifest("v2")]))
    assert p.manifest_obs_version(f"{RUNS}/shop10v_s1/ckpt/ppo_9_steps.zip", tmp_path) == "v2"
    (tmp_path / RUNS / "shop10v_s1" / "manifest.json").write_text("{not json")
    with pytest.raises(SystemExit, match="unreadable"):
        p.manifest_obs_version(path, tmp_path)


def test_identity_refuses_a_registry_manifest_disagreement(tmp_path):
    p = rsp()
    path = f"{RUNS}/shop10v_s2/final.zip"
    with pytest.raises(SystemExit, match="no training manifest"):      # a missing manifest is refused
        p.check_trained_version(path, tmp_path)
    put(tmp_path, "shop10v_s2", manifest(None))                        # trained v1 per the manifest, v2 per the registry
    with pytest.raises(SystemExit, match="registry says trained on obs v2 but the training manifest says v1"):
        p.check_trained_version(path, tmp_path)
    put(tmp_path, "shop10v_s2", manifest("v2"))
    assert p.check_trained_version(path, tmp_path) is None
    put(tmp_path, "shop10v_s4", manifest("v2"))                        # an unregistered shop10v model
    with pytest.raises(SystemExit, match="no trained_obs_version registered"):
        p.check_trained_version(f"{RUNS}/shop10v_s4/final.zip", tmp_path)
    # a registry entry that disagrees with a v2 manifest (the registry edited to v1)
    import reevaluate as rv
    old = rv.TRAINED_OBS_VERSION[path]
    try:
        rv.TRAINED_OBS_VERSION[path] = "v1"
        with pytest.raises(SystemExit, match="registry says trained on obs v1 but the training manifest says v2"):
            p.check_trained_version(path, tmp_path)
    finally:
        rv.TRAINED_OBS_VERSION[path] = old


def test_other_models_read_no_manifest(tmp_path):
    p = rsp()
    for path in (f"{RUNS}/shop04c_s1/final.zip", f"{RUNS}/shop08c_s1/final.zip", "runs/run07_s1/final.zip"):
        assert p.check_trained_version(path, tmp_path) is None          # nothing under tmp_path: never read


def test_identity_calls_the_check_first(tmp_path, monkeypatch):
    """identity() refuses a shop10v model whose run folder has no manifest before hashing anything."""
    p = rsp()
    monkeypatch.setattr(p, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="no training manifest"):
        p.identity(f"{RUNS}/shop10v_s1/final.zip", dict(FLAGS), "AO")
