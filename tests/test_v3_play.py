"""The v3 evaluation's games (scripts/v3_play.py): no script acts, no rule module loads (AO cut, 18 Dec 2026).

The byte-for-byte equality with the old scripted-shop path (every rule off) was proved once, on 50 test deals, before
that path left the tree: notes/decisions/v3/ao_cut/proof/. These tests keep the properties that proof rests on.
Deals 1098540 and 1098642 are test deals outside the v3 blocks."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import v3_play  # noqa: E402

DEAL = 1098540
# Rule and scripted-play modules: none may load while a game is evaluated.
RULES = ("rust_scripted_shop", "rust_shop_panel", "joker_order_rule", "joker_order_layer", "scripted_shop",
         "shop_in_loop", "spectral_layer", "lh_teacher", "shop_teacher", "shop26_stage_b", "shop26_stage_c",
         "rust_baselines", "lookahead_hand_rule", "replacement_rule", "owner_habits_rule", "copier_trade_rule")


def test_an_evaluation_game_loads_no_rule_module_and_only_the_policy_acts():
    """In a fresh interpreter: v3_play.run_job plays one driver game with the joker-order check on; every step is a
    policy prediction, the mechanics row counts each as an agent action, ao_check passes it as a no-reorder arm, and
    no module that held a scripted rule is loaded."""
    pytest.importorskip("balatro_native")
    import unit6_support
    unit6_support.driver()
    code = f"""
import json, sys
sys.path[:0] = ["scripts", "tests"]
import ao_check, v3_play, unit6_support as u
model = u.driver()
calls = []
predict = model.predict
model.predict = lambda *a, **k: calls.append(1) or predict(*a, **k)
from sb3_contrib import MaskablePPO
MaskablePPO.load = staticmethod(lambda *a, **k: model)
src = {{"model": str(u.DRIVER), "flags": u.scoring_flags(), "trained_obs_version": "v3"}}
r = v3_play.run_job(("drv_s1", 1, {DEAL}), None, "", src)
local = sorted(m for m, x in sys.modules.items() if (getattr(x, "__file__", "") or "").startswith("{ROOT}/scripts/"))
print(json.dumps({{"steps": r["rows"][0]["steps"], "calls": len(calls), "agent": r["mech"][0]["agent_steps"],
                  "acted": sum(r["mech"][0]["actions"].values()), "ao_check": ao_check.failures({{"results": [r]}}),
                  "arm": r["arm"], "local": local}}))
"""
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["steps"] == got["calls"] == got["agent"] == got["acted"] > 0
    assert got["arm"] == "V3" and got["ao_check"] == []
    assert not set(RULES) & set(got["local"]), sorted(set(RULES) & set(got["local"]))


@pytest.fixture
def model_zip(tmp_path, monkeypatch):
    from sb3_contrib import MaskablePPO

    monkeypatch.setattr(v3_play, "_MODEL_CACHE", {})
    model = MaskablePPO("MlpPolicy", "CartPole-v1", n_steps=8, batch_size=8, device="cpu", seed=1)
    path = tmp_path / "model.zip"
    model.save(path)
    return path, model


def test_model_cache_reloads_replaced_weights_and_stays_bounded(model_zip):
    path, model = model_zip
    stamp = path.stat()
    for i in range(5):
        model.policy.action_net.bias.detach().fill_(i)
        model.save(path)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        assert path.stat().st_size == stamp.st_size
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        loaded, _ = v3_play._load_model_cached(str(path), model_sha256=sha)
        assert loaded.policy.action_net.bias[0].item() == i
        assert v3_play._load_model_cached(str(path), model_sha256=sha)[0] is loaded
        assert len(v3_play._MODEL_CACHE) <= 2


def test_no_digest_never_reuses_same_size_and_timestamp(model_zip):
    path, model = model_zip
    stamp = path.stat()
    for i in (1, 2):
        model.policy.action_net.bias.detach().fill_(i)
        model.save(path)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        assert path.stat().st_size == stamp.st_size
        loaded, _ = v3_play._load_model_cached(str(path))
        assert loaded.policy.action_net.bias[0].item() == i
    path.write_bytes(bytes(stamp.st_size))
    os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    with pytest.raises(ValueError, match="zip"):
        v3_play._load_model_cached(str(path))
    assert not v3_play._MODEL_CACHE


@pytest.mark.parametrize("patch_base", [False, True])
def test_patched_load_bypasses_warm_cache(model_zip, monkeypatch, patch_base):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.base_class import BaseAlgorithm

    path, replacement = model_zip
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    original, _ = v3_play._load_model_cached(str(path), model_sha256=sha)
    calls = []

    def load(cls, filename, device):
        calls.append((filename, device))
        return replacement

    with monkeypatch.context() as patch:
        patch.setattr(BaseAlgorithm if patch_base else MaskablePPO, "load", classmethod(load))
        for _ in range(2):
            assert v3_play._load_model_cached(str(path), model_sha256=sha)[0] is replacement
    assert calls == [(str(path), "cpu")] * 2
    assert v3_play._load_model_cached(str(path), model_sha256=sha)[0] is original


def test_truncated_model_does_not_poison_cache(model_zip):
    path, _ = model_zip
    original = path.read_bytes()
    original_sha = hashlib.sha256(original).hexdigest()
    loaded, _ = v3_play._load_model_cached(str(path), model_sha256=original_sha)
    path.write_bytes(original[:32])
    with pytest.raises(SystemExit, match="sha256"):
        v3_play._load_model_cached(str(path), model_sha256=original_sha)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError) as err:
        v3_play._load_model_cached(str(path), model_sha256=sha)
    assert str(err.value) == f"Error: the file {path} wasn't a zip-file"
    assert len(v3_play._MODEL_CACHE) == 1
    path.write_bytes(original)
    assert v3_play._load_model_cached(str(path), model_sha256=original_sha)[0] is loaded
    assert v3_play._load_model_cached(str(path.with_suffix("")))[0].n_steps == 1


def _empty_job(path, **options):
    src = {"model": str(path), "flags": {"obs_version": "v3"}, "trained_obs_version": "v3", **options}
    return v3_play.run_job(("stub", 0, 0), str(path.parent), "", src)


def test_job_uses_hashed_snapshot_even_if_path_swaps_and_returns(model_zip, monkeypatch):
    pytest.importorskip("balatro_native")
    from stable_baselines3.common import base_class
    import v3_eval_amx as amx

    path, replacement = model_zip
    original = path.read_bytes()
    sha = hashlib.sha256(original).hexdigest()
    replacement.policy.action_net.bias.detach().fill_(7)
    load_zip = base_class.load_from_zip_file
    calls = []

    def swap(file, **kwargs):
        calls.append(file)
        assert not file.writable()
        replacement.save(path)
        try:
            return load_zip(file, **kwargs)
        finally:
            path.write_bytes(original)

    monkeypatch.setattr(base_class, "load_from_zip_file", swap)
    monkeypatch.setattr(amx, "can_use_eval_amx", lambda model: True)
    monkeypatch.setattr(amx, "AMXEvalActor", lambda model, fast_amx: SimpleNamespace(model=model, fast=fast_amx))
    for fast in (False, True):
        result = _empty_job(path, fast_amx=fast)
        assert result["identity"]["model_sha256"] == sha
        model, actor = v3_play._load_model_cached(str(path), fast, sha)
        assert model.policy.action_net.bias[0].item() == 0
        assert actor.model is model and actor.fast is fast
        assert _empty_job(path, fast_amx=fast)["rows"] == []
        model.policy.sell_rule = "mass"
        with pytest.raises(SystemExit) as err:
            _empty_job(path, fast_amx=fast)
        assert str(err.value) == f"stub V3 {path}: arm V3 plays the network's own choices; this policy has sell_rule 'mass'"
    assert len(calls) == 2


def test_job_refuses_mismatched_digest_before_cache_or_checkpoint(model_zip):
    pytest.importorskip("balatro_native")
    path, _ = model_zip
    with pytest.raises(SystemExit, match="sha256"):
        _empty_job(path, model_sha256="0" * 64)
    assert not v3_play._MODEL_CACHE and not (path.parent / "stub_V3.jsonl").exists()


def test_worker_checks_parent_pin_before_loading(tmp_path, monkeypatch):
    from contextlib import nullcontext
    pytest.importorskip("balatro_native")
    import v3_eval

    path = tmp_path / "model.zip"
    path.write_bytes(b"new weights")
    spec = dict(name="stub", arm="V3", model=str(path), model_sha256=hashlib.sha256(b"old weights").hexdigest(),
                manifest_sha256="0" * 64, trained_obs_version="v3", training_module_sha256s=[],
                flags={"obs_version": "v3"})
    monkeypatch.setattr(v3_eval, "ProcessPoolExecutor", lambda *a, **kw: nullcontext(SimpleNamespace(map=map)))
    monkeypatch.setattr(v3_play, "_load_model_cached", lambda *a, **kw: pytest.fail("loaded unpinned weights"))

    with pytest.raises(SystemExit, match="model sha256 differs"):
        v3_eval.play([spec], "V3_DEV", 1, tmp_path / "out", workers=1)
    assert not (tmp_path / "out" / "ckpt").exists()


def test_eval_cli_summary_and_missing_options_never_load_models(monkeypatch, capsys):
    import v3_eval

    monkeypatch.setattr(v3_play, "_load_model_cached", lambda *a, **kw: pytest.fail("unexpected model load"))
    summaries = []
    monkeypatch.setattr(v3_eval, "summary_only", summaries.append)
    v3_eval.main(["--summary-only", "existing"])
    assert summaries == [Path("existing")]
    with pytest.raises(SystemExit) as err:
        v3_eval.main([])
    assert err.value.code == 2
    assert "--models, --block and --out are required (or --summary-only OUT)" in capsys.readouterr().err


def test_scripted_model_never_enters_cache(tmp_path, monkeypatch):
    pytest.importorskip("balatro_native")
    from test_v3_eval import shop_head_copy

    monkeypatch.setattr(v3_play, "_MODEL_CACHE", {})
    path = shop_head_copy(tmp_path, "sellrule_s1", "mass")
    with pytest.raises(SystemExit) as err:
        _empty_job(path)
    assert str(err.value) == f"stub V3 {path}: arm V3 plays the network's own choices; this policy has sell_rule 'mass'"
    assert not v3_play._MODEL_CACHE


def test_inference_load_preserves_driver_and_game(monkeypatch):
    pytest.importorskip("balatro_native")
    import numpy as np
    from sb3_contrib import MaskablePPO
    import unit6_support as u

    def policy_hash(model):
        digest = hashlib.sha256()
        for name, tensor in sorted(model.policy.state_dict().items()):
            digest.update(name.encode())
            digest.update(tensor.detach().cpu().numpy().tobytes())
        return digest.digest()

    def array_bytes(value):
        if isinstance(value, dict):
            return sum(map(array_bytes, value.values()))
        return value.nbytes if isinstance(value, np.ndarray) else 0

    monkeypatch.setattr(v3_play, "_MODEL_CACHE", {})
    full = u.driver()
    path = str(u.DRIVER)
    src = {"model": path, "flags": u.scoring_flags(), "trained_obs_version": "v3"}
    job = (("unit6drv_s1", 1, 1098642), None, "", src)
    with monkeypatch.context() as patch:
        patch.setattr(MaskablePPO, "load", staticmethod(lambda path, device: full))
        reference = v3_play.run_job(*job)
    actual = v3_play.run_job(*job)
    for result in (actual, reference):
        result.pop("seconds")
    assert json.dumps(actual, sort_keys=True) == json.dumps(reference, sort_keys=True)

    sha = actual["identity"]["model_sha256"]
    model, _ = v3_play._load_model_cached(path, model_sha256=sha)
    assert model.n_steps == 1 and model.n_envs == full.n_envs
    slim_bytes = array_bytes(vars(model.rollout_buffer))
    full_bytes = array_bytes(vars(full.rollout_buffer))
    assert 0 < slim_bytes * full.n_steps == full_bytes
    if full.n_steps >= 100:  # BALATRO_DRIVER_MODEL can also name a short test fixture.
        assert slim_bytes <= full_bytes / 100
    assert type(model.policy) is type(full.policy)
    for attr in ("observation_space", "action_space", "policy_kwargs", "device"):
        assert getattr(model, attr) == getattr(full, attr)
    assert policy_hash(model) == policy_hash(full)


def _card(kind: str) -> SimpleNamespace:
    return SimpleNamespace(ability={"set": kind}, center_key="x", cost=4)


@pytest.mark.parametrize("t, area, kind, field", [(v3_play.BUY, "shop_cards", "Planet", "planet_buys"),
                                                    (v3_play.BUY, "shop_cards", "Joker", "joker_buys"),
                                                    (v3_play.PICK, "pack_cards", "Joker", "pack_picks")])
def test_shop_counters(t, area, kind, field):
    """The visit counters the 50-deal proof could not reach on the network's own play (it buys shop Planets with
    BuyAndUse, never BuyCard) count by the target's set, on the open visit."""
    visits, interest = [dict(v3_play.VISIT)], []
    raw = {area: [_card("Tarot"), _card(kind)]}
    v3_play.count_action(raw, "shop", SimpleNamespace(action_type=t, entity_target=1), visits, interest)
    v3_play.count_action(raw, "shop", SimpleNamespace(action_type=t, entity_target=0), visits, interest)
    assert visits[0][field] == 1 and sum(visits[0][k] for k in ("planet_buys", "joker_buys", "pack_picks")) == 1
    assert interest == []


def test_a_pack_opened_outside_a_shop_counts_on_the_last_visit_and_none_before_the_first():
    fa = SimpleNamespace(action_type=v3_play.PICK, entity_target=0)
    raw = {"pack_cards": [_card("Joker")]}
    visits: list[dict] = []
    v3_play.count_action(raw, "pack_opening", fa, visits, [])
    visits.append(dict(v3_play.VISIT))
    v3_play.count_action(raw, "pack_opening", fa, visits, [])
    assert visits[0]["pack_picks"] == 1


def test_chunks_cover_the_range_larger_first_and_merge_back_in_deal_order():
    jobs = v3_play.chunk_jobs([("a_s1", 5, 100)], 2)
    assert jobs == [(("a_s1", 3, 100), "_part0of2"), (("a_s1", 2, 103), "_part1of2")]
    assert v3_play.chunk_jobs([("a_s1", 1, 100)], 3) == [(("a_s1", 1, 100), "")]

    def part(seeds):
        return {"agent": "a_s1", "arm": "V3", "identity": {"x": 1}, "rows": [{"seed": s} for s in seeds],
                **{k: [{"seed": s} for s in seeds] for k in v3_play.STREAMS if k != "ld_log"}, "seconds": 1.0}
    (m,) = v3_play.merge_chunks([part([103, 104]), part([100, 101, 102])])
    assert [r["seed"] for r in m["rows"]] == [100, 101, 102, 103, 104] and m["seconds"] == 2.0
    assert all([e["seed"] for e in m[k]] == [100, 101, 102, 103, 104] for k in v3_play.STREAMS if k != "ld_log")
    assert list(m)[-1] == "ld_log" and m["ld_log"] == []
    with pytest.raises(SystemExit, match="different models"):
        v3_play.merge_chunks([part([100]), {**part([101]), "identity": {"x": 2}}])
