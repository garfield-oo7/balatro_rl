"""shop09 versioning and provenance (plan section 5) and the exposure wrapper's hygiene (section 6, H7).

Model-dependent tests need runs/ (the shop04c finals) in the checkout; they skip without it."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import obs_version as ov  # noqa: E402
import reevaluate  # noqa: E402
from evaluate import make_env  # noqa: E402

FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True}
FINAL = "runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{}/final.zip"
need_models = pytest.mark.skipif(not (ROOT / FINAL.format(1)).exists(), reason="shop04c finals not in this checkout")


def _layers(env):
    from balatro_wrappers import run_wrapper_of
    sw = env
    hs = sw.env
    return sw, hs, run_wrapper_of(env).env


def test_version_propagates_through_make_env():
    for v, public in (("v1", False), ("v2", True)):
        kw = {} if v == "v1" else {"obs_version": v}
        sw, hs, base = _layers(make_env(seed_prefix="S9V", **FLAGS, **kw))
        assert base.obs_version == v and hs.obs_version == v and sw.public is public


def test_unknown_or_unsupported_versions_refused():
    with pytest.raises(ValueError):   # v4: v3 is a version since the v3 build (notes/decisions/v3/build_plan.md)
        make_env(seed_prefix="S9V", **FLAGS, obs_version="v4")
    with pytest.raises(ValueError):
        make_env(seed_prefix="S9V", obs_version="v2")              # v2 needs the honest stack


def test_rows_flags_are_forwarded_or_panel_only():
    for agent, _path, _mode, flags in reevaluate.ROWS:
        extra = set(flags) - reevaluate.FORWARDED_FLAGS
        assert extra <= {"obs_version"}, (agent, extra)
        assert ("obs_version" in flags) == ov.has_ov2(agent), agent


def test_evaluate_row_refuses_an_unforwarded_flag():
    row = next(r for r in reevaluate.ROWS if r[0] == "shop04c_s1+ov2")
    with pytest.raises(SystemExit, match="does not forward"):
        reevaluate.evaluate_row(row, 1, 909900)


def test_full_reevaluation_excludes_ov2_rows():
    assert not any(ov.has_ov2(r[0]) for r in reevaluate.select_rows(None, None))
    assert [r[0] for r in reevaluate.select_rows(["shop04c_s1+ov2"], None)] == ["shop04c_s1+ov2"]


def test_trained_version_registry_covers_ov2_models():
    for agent, path, _m, flags in reevaluate.ROWS:
        if flags.get("obs_version") == "v2":
            # shop10 (plan section 3): the shop10v continuations were trained on v2; every other model on v1
            assert reevaluate.TRAINED_OBS_VERSION[path] == ("v2" if agent.startswith("shop10v_") else "v1"), agent


@need_models
@pytest.mark.parametrize("k", [1, 2, 3])
@pytest.mark.parametrize("arm,folder", [("AO", "+shopAO"), ("A", "+ownshopG0")])
def test_v1_identity_equals_the_recorded_one(k, arm, folder):
    """H4 for provenance: a v1 identity today is byte-for-byte the recorded shop07 identity (minus model/thresholds)."""
    import rust_shop_panel as rsp
    rec = json.loads((ROOT / f"data/jackdaw_0.2.3/shop_baseline/shop04c_s{k}{folder}/identity.json").read_text())
    rec.pop("model"), rec.pop("thresholds")
    got = rsp.identity(FINAL.format(k), dict(next(r for r in reevaluate.ROWS if r[0] == f"shop04c_s{k}")[3]), arm)
    assert "obs" not in got
    assert json.dumps(got, sort_keys=True) == json.dumps(rec, sort_keys=True)


@need_models
def test_v2_identity_block_and_name_check():
    import public_view as pv
    import rust_shop_panel as rsp
    path, flags = rsp.agent_row("shop04c_s1+ov2")
    ident = rsp.identity(path, flags, "AO")
    assert ident["obs"] == {"eval_obs_version": "v2", "trained_obs_version": "v1", "v2_digest": pv.digest(),
                            "exposure": True}
    ov.name_matches_provenance("shop04c_s1+ov2", ident)
    with pytest.raises(ov.ObsVersionError):
        ov.name_matches_provenance("shop04c_s1", ident)
    v1 = rsp.identity(*rsp.agent_row("shop04c_s1"), "AO")
    with pytest.raises(ov.ObsVersionError):
        ov.name_matches_provenance("shop04c_s1+ov2", v1)
    assert ident != v1                                          # a v1 cache line can never match a v2 identity


def test_record_refuses_arm_a_export_for_v1_agents_before_any_write(tmp_path):
    import rust_shop_panel as rsp
    blank = {"model": "m", "identity": {"flags": {}}, "rows": [], "events": [], "hand_events": [], "blinds": [], "hands": [],
             "game_end": [], "af_changes": [], "af_sales": [], "ao_log": []}
    res = [{"agent": "shop04c_s1+ov2", "arm": "AO", **blank}, {"agent": "shop04c_s1", "arm": "A", **blank}]
    out = tmp_path / "data"
    with pytest.raises(SystemExit, match="ov2 agents only"):
        rsp.record(res, {}, "", out=out, export_a=True)
    assert not out.exists()                                    # refused before the first folder was written


@need_models
def test_lh2_arm_needs_an_ov2_agent():
    import rust_shop_panel as rsp
    with pytest.raises(SystemExit, match="LH2 needs an obs v2 agent"):
        rsp.run_job(("shop04c_s1", "LH2", 1, 909995, {}))


def test_digest_is_stable_and_covers_constants(monkeypatch):
    import public_view as pv
    d = pv.digest()
    assert d == pv.digest() and len(d) == 64
    monkeypatch.setattr(pv, "S9_SEED", pv.S9_SEED + 1)
    assert pv.digest() != d


# ------------------------------------------------------------------------------------------------ exposure, H7
def _play(env, deal: int, steps: int = 250, ended: list | None = None):
    obs, _ = env.reset(seed=deal)
    out = [{k: np.asarray(v).tobytes() for k, v in obs.items()}]
    if ended is not None:
        ended.append(False)
    rng = np.random.default_rng(deal)
    for _ in range(steps):
        m = env.action_masks()
        if not m.any():
            break
        obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(m))))
        out.append({k: np.asarray(v).tobytes() for k, v in obs.items()})
        if term or trunc:
            if ended is not None:
                ended[0] = True
            break
    return out


@pytest.mark.parametrize("deal", [909910, 909911, 909912])
def test_shadow_on_off_identical_v2_trajectory(deal):
    from obs_exposure import ExposureWrapper
    plain = _play(make_env(seed_prefix="S9V", **FLAGS, obs_version="v2"), deal)
    wrapped = ExposureWrapper(make_env(seed_prefix="S9V", **FLAGS, obs_version="v2"))
    ended: list = []
    shadowed = _play(wrapped, deal, ended=ended)
    assert plain == shadowed
    c = wrapped.game_fields()
    assert c["exposure_decisions"] == len(shadowed) - int(ended[0])   # every non-terminal observation (Sol code r1.6)
    assert c["exposure_diff_core"] <= c["exposure_diff_any"] <= c["exposure_decisions"]


def test_shadow_v1_equals_v1_stack_on_the_same_state():
    """The shadow is the v1 observation: on a clean state (no gate, no Stone) with an 8-card table it equals the v1
    stack's own observation of the same state (same memo, same table)."""
    import shop09_support as S
    from obs_exposure import ExposureWrapper
    from shop09_support import SELECT, Fixture
    r1, r2 = S.PyRoute("v1"), S.PyRoute("v2")
    fx = Fixture("p", 909920, [("step", SELECT), ("step", S.PLAY)])
    o1 = S.member(r1, fx, "a")["obs"]
    S.member(r2, fx, "a")
    shadow = ExposureWrapper(r2.env).shadow_v1()
    for k in o1:
        if k in ("menu_discard", "menu_discard_ratio"):
            continue
        assert np.asarray(o1[k]).tobytes() == np.asarray(shadow[k]).tobytes(), k


@pytest.mark.parametrize("name,cond,core", [("L3_wheel_exchange", 1, 1), ("L2_acorn_order", 1, 1)])
def test_exposure_counts_on_a_gated_state(name, cond, core):
    """Positive controls (Sol code r1.6): a gate-F and a gate-J state count one condition and one core difference;
    the clean state counts neither."""
    import shop09_support as S
    import test_shop09_h1 as H
    from obs_exposure import ExposureWrapper
    r = S.PyRoute("v2")
    obs = S.member(r, H.fixtures()[name], "a")["obs"]
    w = ExposureWrapper(r.env)
    w._count(obs)  # noqa: SLF001
    c = w.game_fields()
    assert (c["exposure_decisions"], c["exposure_conditions"], c["exposure_diff_core"]) == (1, cond, core), c


def test_exposure_counts_on_a_clean_state():
    import shop09_support as S
    from obs_exposure import ExposureWrapper
    from shop09_support import SELECT, Fixture
    r = S.PyRoute("v2")
    obs = S.member(r, Fixture("p", 909920, [("step", SELECT), ("step", S.PLAY)]), "a")["obs"]
    w = ExposureWrapper(r.env)
    w._count(obs)  # noqa: SLF001
    c = w.game_fields()
    assert (c["exposure_decisions"], c["exposure_conditions"], c["exposure_diff_core"]) == (1, 0, 0), c


def test_shop01c_primary_refuses_a_cross_version_pair(tmp_path):
    """Sol code r1.3: the generic primary reader (no identity input) refuses +ov2 against v1 with full panel coverage;
    v2 against v2 still runs. Fabricated rows, never panel games."""
    import subprocess
    csv = tmp_path / "per_seed.csv"
    lines = ["agent,mode,seed,blinds"]
    for k in (1, 2, 3):
        for agent in (f"shop04c_s{k}+ov2+shopAO", f"shop04c_s{k}+shopAO", f"shop04c_s{k}+ov2+shopLH2"):
            lines += [f"{agent},greedy,{s},{(s + k) % 9}" for s in range(100000, 100300)]
    csv.write_text("\n".join(lines) + "\n")
    run = lambda *x: subprocess.run([sys.executable, str(ROOT / "logs" / "shop01c_primary.py"), *x, "--data", str(csv)],  # noqa: E731
                                    capture_output=True, text=True)
    bad = run("--arm", "shop04c", "--suffix", "+ov2+shopAO", "--base", "shop04c", "--base-suffix", "+shopAO")
    assert bad.returncode != 0 and "shop09_check.py verdict" in bad.stderr and "VERDICT" not in bad.stdout
    bad = run("--arm", "shop04c", "--suffix", "+shopAO", "--base", "shop04c", "--base-suffix", "+ov2+shopAO")
    assert bad.returncode != 0
    ok = run("--arm", "shop04c", "--suffix", "+ov2+shopLH2", "--base", "shop04c", "--base-suffix", "+ov2+shopAO")
    assert ok.returncode == 0 and "VERDICT" in ok.stdout, ok.stderr


def _fake_results(tmp_path, agents, arms, offset=909000, n=3):
    res = [{"agent": a, "arm": m, "rows": [{"seed": offset + i, "blinds": i} for i in range(n)]} for a in agents for m in arms]
    p = tmp_path / "results.json"
    p.write_text(json.dumps({"thresholds": {"t": 1}, "seed_offset": offset, "n": n, "results": res}))
    return p


def test_record_from_reads_without_rewriting(tmp_path):
    """Sol freeze r1.1: --record-from records an already validated results.json; its bytes (the sha256 validity
    examined) never change, and a file that is not exactly agents x arms over the deals is refused."""
    import hashlib
    import rust_shop_panel as rsp
    agents, arms = ["shop04c_s1+ov2", "shop04c_s2+ov2"], ["A", "AO"]
    p = _fake_results(tmp_path, agents, arms)
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    th, res = rsp.load_results_for_record(str(p), agents, arms, 3, 909000)
    assert th == {"t": 1} and len(res) == 4
    assert hashlib.sha256(p.read_bytes()).hexdigest() == before
    for bad in ((agents[:1], arms, 3, 909000), (agents, ["A"], 3, 909000), (agents, arms, 4, 909000), (agents, arms, 3, 1)):
        with pytest.raises(SystemExit):
            rsp.load_results_for_record(str(p), *bad)
    d = json.loads(p.read_text())
    d["results"][0]["rows"][1]["seed"] = 909000                     # a duplicate deal
    p.write_text(json.dumps(d))
    with pytest.raises(SystemExit, match="once each"):
        rsp.load_results_for_record(str(p), agents, arms, 3, 909000)
