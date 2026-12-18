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


