"""The No-AO baseline smoke's pass predicate (notes/decisions/v3/noao_baseline/smoke_check.py) on a smoke-shaped run
folder around the unit 6 driver model (tests/unit6_support.py, read only), evaluated on the native route on 2 fresh
test deals (1098070-1098071, a test block injected as test_v3_eval.tiny_eval does; never V3_SMOKE or a v3 block): it
passes, and each broken input fails its own line."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
spec = importlib.util.spec_from_file_location("smoke_check", ROOT / "notes/decisions/v3/noao_baseline/smoke_check.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

PIN_DIGEST = "64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06"
PIN_JACKDAW = "02635fb9654c23359ad422b77a8da5937c4f622d"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def smoke(tmp_path_factory):
    import v3_eval as ve
    from test_v3_eval import driver_copy
    root = tmp_path_factory.mktemp("noao_smoke")
    model = driver_copy(root / "runs" / "jackdaw_1.3.0", "v3noao_smoketest_s1")
    run = model.parent
    m = json.loads((run / "manifest.json").read_text())
    m["args"] = {**{k: v for k, v in m["args"].items() if k != "stop_at"}, "keep_ckpt_at": [15_000_000], "seed": 1}
    live = sc.live_engine()
    m["engine"].update(module_sha256=live["module_sha256"], native_dirty=False)
    m["recoveries"] = [{"args": m["args"], "engine": dict(m["engine"])}]
    (run / "manifest.json").write_text(json.dumps(m))
    (run / "ckpt").mkdir()
    shutil.copyfile(model, run / "ckpt/ppo_49152_steps.zip")
    (run / "ckpt/ppo_49152_steps.resume.pkl").write_bytes(b"bundle")
    (run / "artifacts.jsonl").write_text("".join(
        json.dumps({"file": f, "run": run.name, "sha256": sha(run / f)}) + "\n"
        for f in ("ckpt/ppo_49152_steps.resume.pkl", "ckpt/ppo_49152_steps.zip", "final.zip")))
    (run / "deals.jsonl").write_text("".join(
        json.dumps({"env": i, "deal": f"TRAIN1x{i}_0", "episode_count": 1, "event": "reset"}) + "\n" for i in range(8))
        + json.dumps({"env": 3, "deal": "TRAIN1x3_1", "episode_count": 2, "event": "autoreset"}) + "\n")
    ev = root / "eval"
    saved = dict(ve.BLOCKS)
    ve.BLOCKS["NOAO_SMOKE_TEST"] = 1098070
    try:
        data = ve.play(ve.copy_specs([model]), "NOAO_SMOKE_TEST", 2, ev, workers=1)
    finally:
        ve.BLOCKS.clear()
        ve.BLOCKS.update(saved)
    (ev / "summary.json").write_text(json.dumps(ve._round(ve.summarize(data))))
    return run, ev


@pytest.fixture
def case(smoke, tmp_path, monkeypatch):
    """A writable copy of the smoke (run folder under runs/jackdaw_1.3.0, evaluation), checked from the checkout."""
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(sc, "N_DEALS", 2)
    monkeypatch.setattr(sc, "BLOCK", "NOAO_SMOKE_TEST")
    run = shutil.copytree(smoke[0], tmp_path / "runs" / "jackdaw_1.3.0" / smoke[0].name)
    ev = shutil.copytree(smoke[1], tmp_path / "eval")
    return run, ev, lambda: dict(sc.checks(run, ev, PIN_DIGEST, PIN_JACKDAW, sc.live_engine()))


def edit(path: Path, change) -> None:
    d = json.loads(path.read_text())
    change(d)
    path.write_text(json.dumps(d))


def test_a_smoke_shaped_run_passes(case):
    res = case[2]()
    assert all(res.values()), [k for k, ok in res.items() if not ok]


@pytest.mark.parametrize("label, breaks", [
    ("recipe: no joker layer", lambda run, ev: edit(run / "manifest.json", lambda m: m["args"].update(joker_layer="ao1"))),
    ("recipe: no joker layer", lambda run, ev: edit(run / "manifest.json", lambda m: m["args"].update(stop_at="07:40"))),
    ("a resume ran", lambda run, ev: edit(run / "manifest.json", lambda m: m.pop("recoveries"))),
    ("manifest entry 1", lambda run, ev: edit(run / "manifest.json",
                                               lambda m: m["recoveries"][0]["engine"].update(native_dirty=True))),
    ("manifest entry 0", lambda run, ev: edit(run / "manifest.json",
                                               lambda m: m["engine"].update(v2_digest="72f24886" + "0" * 56))),
    ("ledger: final.zip", lambda run, ev: (run / "final.zip").write_bytes(b"cut")),
    ("first deals", lambda run, ev: (run / "deals.jsonl").write_text(
        (run / "deals.jsonl").read_text().replace("TRAIN1x0_0", "TRAIN2x0_0"))),
    ("evaluation: arm V3", lambda run, ev: edit(ev / "v3_eval.json", lambda p: p.update(arm="V3AO1"))),
    ("evaluation: 2 games", lambda run, ev: edit(ev / "summary.json", lambda s: s["pooled"].update(masked_taken=1))),
    ("joker-order readout", lambda run, ev: edit(ev / "summary.json", lambda s: s["pooled"].update(joker_order=None))),
    ("joker-order readout", lambda run, ev: edit(ev / "summary.json", lambda s: s["pooled"]["joker_order"].update(hands=0))),
    ("joker-order readout", lambda run, ev: edit(ev / "summary.json",
                                                 lambda s: s["pooled"]["joker_order"].update(order_errors=1))),
    ("joker-order readout", lambda run, ev: edit(ev / "summary.json",
                                                 lambda s: s["pooled"]["joker_order"].update(premise_fail=1))),
])
def test_each_broken_input_fails_its_line(case, label, breaks):
    run, ev, check = case
    breaks(run, ev)
    res = check()
    assert [k for k, ok in res.items() if not ok and k.startswith(label)], res
    assert sum(not ok for ok in res.values()) >= 1


def test_a_run_outside_the_1_3_0_root_fails(case, tmp_path):
    run, ev, _ = case
    other = shutil.copytree(run, tmp_path / "runs" / "jackdaw_0.2.3" / run.name)
    res = dict(sc.checks(other, ev, PIN_DIGEST, PIN_JACKDAW, sc.live_engine()))
    assert not res["run root runs/jackdaw_1.3.0"]


def test_a_module_outside_the_job_copy_fails(case, monkeypatch, tmp_path):
    run, ev, _ = case
    monkeypatch.chdir(tmp_path)                       # the loaded module is not under this cwd's native/python
    live = {**sc.live_engine(), "path": ROOT / "native/python/balatro_native/_native.abi3.so"}
    res = dict(sc.checks(run, ev, PIN_DIGEST, PIN_JACKDAW, live))
    assert not res["loaded module is this job copy's build (native/python under the cwd)"]
