"""shop08 model migration (scripts/shop08_migrate.py; notes/decisions/shop08_plan.md 3.5, gate A2 M0).

Synthetic tests (torch and SB3 only, no model files): the column map as a function, the refusals, the optimizer map by
parameter name and identity, the whole-zip diff. Real-model tests migrate the Mac's shop04c_s1/final.zip into
tmp_path and skip cleanly where it is absent (Linux CI has no models) or jackdaw is missing.
"""
from __future__ import annotations

import io
import json
import os
import sys
import zipfile
from collections import OrderedDict
from pathlib import Path

import pytest

th = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
pytest.importorskip("sb3_contrib")

import shop08_migrate as sm  # noqa: E402

SRC = Path(os.environ.get("SHOP04C_S1_ZIP", Path.home() / "jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s1/final.zip"))
START_S1 = 3_003_392


# ------------------------------------------------------------------------------------------------ column map
def test_constants_follow_shop_view():
    assert sm.NEW_COL == 61 and sm.OLD_SHAPE == (64, 69) and sm.NEW_SHAPE == (64, 70)


def test_column_map_layout():
    w = th.randn(64, 69)
    w2 = sm.map_columns(w)
    assert w2.shape == (64, 70)
    assert th.equal(w2[:, :61], w[:, :61]) and th.equal(w2[:, 62:], w[:, 61:])
    assert th.all(w2[:, 61] == 0)


@pytest.mark.parametrize("swap", [0.0, 1.0, 3.7])
def test_column_map_preserves_function(swap):
    """The new layer on a 70-wide input equals the old layer on the 69-wide input whatever the SWAP value."""
    g = th.Generator().manual_seed(0)
    old = th.nn.Linear(69, 64)
    new = th.nn.Linear(70, 64)
    with th.no_grad():
        new.weight.copy_(sm.map_columns(old.weight))
        new.bias.copy_(old.bias)
    x = th.randn(32, 69, generator=g)
    x2 = th.cat([x[:, :61], th.full((32, 1), swap), x[:, 61:]], 1)
    assert th.allclose(old(x), new(x2), atol=1e-6, rtol=0)


# ------------------------------------------------------------------------------------------------ refusals
def _sd():
    return OrderedDict([("a.weight", th.randn(3, 2)), (sm.ROW, th.randn(64, 69)), ("b.bias", th.randn(4))])


def _shapes():
    return {"a.weight": (3, 2), sm.ROW: (64, 70), "b.bias": (4,)}


def test_state_dict_map_ok():
    sd = _sd()
    out = sm.migrate_state_dict(sd, _shapes())
    assert list(out) == list(sd)
    assert out["a.weight"] is sd["a.weight"] and out["b.bias"] is sd["b.bias"]
    assert th.equal(out[sm.ROW], sm.map_columns(sd[sm.ROW]))


@pytest.mark.parametrize("change", ["missing", "unexpected", "other_shape", "row_new_shape", "row_old_shape"])
def test_state_dict_refusals(change):
    sd, shapes = _sd(), _shapes()
    if change == "missing":
        shapes["c.weight"] = (1,)
    elif change == "unexpected":
        sd["c.weight"] = th.zeros(1)
    elif change == "other_shape":
        shapes["a.weight"] = (3, 3)
    elif change == "row_new_shape":
        shapes[sm.ROW] = (64, 71)
    else:
        sd[sm.ROW] = th.randn(64, 68)
    with pytest.raises(sm.MigrationError):
        sm.migrate_state_dict(sd, shapes)


# ------------------------------------------------------------------------------------------------ optimizer by name
class _Old(th.nn.Module):
    def __init__(self):
        super().__init__()
        self.a = th.nn.Linear(3, 2)
        self.shop_row = th.nn.Linear(69, 64)
        self.frozen = th.nn.Linear(2, 2)            # never gets a gradient: no Adam state
        self.optimizer = th.optim.Adam(self.parameters(), lr=1e-3, eps=1e-5)


class _New(th.nn.Module):
    """Same names, different registration order: a positional map would mismatch."""

    def __init__(self):
        super().__init__()
        self.shop_row = th.nn.Linear(70, 64)
        self.frozen = th.nn.Linear(2, 2)
        self.a = th.nn.Linear(3, 2)
        self.optimizer = th.optim.Adam(self.parameters(), lr=1e-3, eps=1e-5)


def _trained_old():
    th.manual_seed(1)
    m = _Old()
    for p in m.frozen.parameters():
        p.requires_grad_(False)
    for _ in range(3):
        m.optimizer.zero_grad()
        (m.a(th.randn(5, 3)).sum() + m.shop_row(th.randn(5, 69)).pow(2).sum()).backward()
        m.optimizer.step()
    return m


def test_optimizer_names_by_identity():
    m = _New()
    assert sm.optimizer_names(m) == ["shop_row.weight", "shop_row.bias", "frozen.weight", "frozen.bias", "a.weight", "a.bias"]


def test_optimizer_map_by_name():
    old, new = _trained_old(), _New()
    shapes = {n: tuple(p.shape) for n, p in new.named_parameters()}
    opt = sm.migrate_optimizer(old.optimizer.state_dict(), sm.optimizer_names(old), sm.optimizer_names(new), shapes)
    new.optimizer.load_state_dict(opt)
    po, pn = dict(old.named_parameters()), dict(new.named_parameters())
    for n in po:
        so, sn = old.optimizer.state.get(po[n], {}), new.optimizer.state.get(pn[n], {})
        assert list(so) == list(sn), n
        for f in so:
            want = sm.map_columns(so[f]) if (n == sm.ROW and f in sm.MOMENTS) else so[f]
            assert th.equal(want, sn[f]), (n, f)
    assert not new.optimizer.state.get(pn["frozen.weight"])        # no state stays no state
    assert float(new.optimizer.state[pn[sm.ROW]]["step"]) == 3.0
    for f in sm.MOMENTS:
        assert th.all(new.optimizer.state[pn[sm.ROW]][f][:, 61] == 0)
    assert new.optimizer.param_groups[0]["lr"] == old.optimizer.param_groups[0]["lr"]


def test_optimizer_map_refuses_other_names():
    old, new = _trained_old(), _New()
    names = sm.optimizer_names(new)
    names[-1] = "zzz.bias"
    with pytest.raises(sm.MigrationError):
        sm.migrate_optimizer(old.optimizer.state_dict(), sm.optimizer_names(old), names, {})


# ------------------------------------------------------------------------------------------------ whole-zip diff
def _blob(obj) -> bytes:
    buf = io.BytesIO()
    th.save(obj, buf)
    return buf.getvalue()


def _fake_zip(path: Path, data: dict, sd: dict, opt: dict, version: bytes = b"2.9.0") -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data", json.dumps(data, indent=4))
        z.writestr("pytorch_variables.pth", _blob({}))
        z.writestr("policy.pth", _blob(sd))
        z.writestr("policy.optimizer.pth", _blob(opt))
        z.writestr("_stable_baselines3_version", version)
        z.writestr("system_info.txt", b"x")


def _pair():
    w = th.randn(64, 69)
    sd = OrderedDict([("a.weight", th.randn(2, 2)), (sm.ROW, w)])
    st = {0: {"step": th.tensor(3.0), "exp_avg": th.randn(2, 2), "exp_avg_sq": th.rand(2, 2)},
          1: {"step": th.tensor(3.0), "exp_avg": th.randn(64, 69), "exp_avg_sq": th.rand(64, 69)}}
    opt = {"state": st, "param_groups": [{"lr": 1e-4, "params": [0, 1]}]}
    sd2 = OrderedDict([("a.weight", sd["a.weight"]), (sm.ROW, sm.map_columns(w))])
    st2 = {0: dict(st[0]), 1: {"step": st[1]["step"], **{f: sm.map_columns(st[1][f]) for f in sm.MOMENTS}}}
    return {"num_timesteps": 5, "_n_updates": 2}, sd, opt, sd2, {"state": st2, "param_groups": [{"lr": 1e-4, "params": [0, 1]}]}


def test_zip_diff_expected_only(tmp_path):
    data, sd, opt, sd2, opt2 = _pair()
    _fake_zip(tmp_path / "a.zip", data, sd, opt)
    _fake_zip(tmp_path / "b.zip", data, sd2, opt2)
    rep = sm.zip_diff(tmp_path / "a.zip", tmp_path / "b.zip")
    assert rep["unexpected"] == []
    fields = sorted(d["field"] for d in rep["differences"])
    assert fields == [sm.ROW, "state[1].exp_avg", "state[1].exp_avg_sq"]
    assert set(rep["identical_members"]) == {"data", "pytorch_variables.pth", "_stable_baselines3_version", "system_info.txt"}


@pytest.mark.parametrize("plant", ["data", "tensor", "moment", "step", "groups", "member", "row_not_mapped"])
def test_zip_diff_catches_unexpected(tmp_path, plant):
    data, sd, opt, sd2, opt2 = _pair()
    data2, version = dict(data), b"2.9.0"
    if plant == "data":
        data2["_n_updates"] = 3
    elif plant == "tensor":
        sd2["a.weight"] = sd2["a.weight"] + 1
    elif plant == "moment":
        opt2["state"][0]["exp_avg"] = opt2["state"][0]["exp_avg"] + 1
    elif plant == "step":
        opt2["state"][1]["step"] = th.tensor(4.0)
    elif plant == "groups":
        opt2["param_groups"] = [{"lr": 2e-4, "params": [0, 1]}]
    elif plant == "member":
        version = b"2.9.1"
    else:
        sd2[sm.ROW] = th.zeros(64, 70)
    _fake_zip(tmp_path / "a.zip", data, sd, opt)
    _fake_zip(tmp_path / "b.zip", data2, sd2, opt2, version)
    assert sm.zip_diff(tmp_path / "a.zip", tmp_path / "b.zip")["unexpected"], plant


# ------------------------------------------------------------------------------------------------ real model (Mac)
@pytest.fixture(scope="module")
def migrated(tmp_path_factory):
    if not SRC.exists():
        pytest.skip(f"needs {SRC}")
    pytest.importorskip("jackdaw")
    out = tmp_path_factory.mktemp("mig") / "shop08r_init_s1.zip"
    summary = sm.migrate(SRC, out)                      # verify runs inside and raises on any failure
    return out, summary


def test_real_migration_verifies(migrated):
    out, s = migrated
    v = s["verify"]
    assert v["ok"] and s["num_timesteps"] == START_S1 == v["num_timesteps"]
    assert s["shop_actions"] == [[32, 62], [32, 63]] and s[sm.ROW] == [[64, 69], [64, 70]]
    assert v["zip_diff"]["unexpected"] == []
    expected = {(d["member"], d["field"]) for d in v["zip_diff"]["differences"]}
    i = v["optimizer_index_of_shop_row"][0]
    assert expected == {("data", "observation_space.shop_actions"), ("policy.pth", sm.ROW),
                        ("policy.optimizer.pth", f"state[{i}].exp_avg"), ("policy.optimizer.pth", f"state[{i}].exp_avg_sq")}
    assert set(v["zip_diff"]["identical_members"]) == {"pytorch_variables.pth", "_stable_baselines3_version", "system_info.txt"}


def test_real_loads_flag_on_only(migrated):
    from sb3_contrib import MaskablePPO
    out, _ = migrated
    m = MaskablePPO.load(str(out), env=sm.flag_env(True), device="cpu")
    assert m._last_obs is None and m.num_timesteps == START_S1      # noqa: SLF001 (force_reset drops the parent's 62-wide _last_obs)
    with pytest.raises(ValueError):
        MaskablePPO.load(str(out), env=sm.flag_env(False), device="cpu")
    with pytest.raises(ValueError):                                 # and the parent refuses the flag-on env
        MaskablePPO.load(str(SRC), env=sm.flag_env(True), device="cpu")


def test_real_untrunk_loads_both(migrated):
    import shop02_checks
    out, _ = migrated
    ok, info = shop02_checks.untrunk(str(SRC), str(out))
    assert info["moved_trunk"] == [] and info["trunk_tensors"] > 0 and ok is False   # nothing outside the head moved


def test_real_migration_deterministic(migrated, tmp_path):
    out, s = migrated
    again = sm.migrate(SRC, tmp_path / "again.zip", verify_env=False)
    assert again["out_sha256"] == s["out_sha256"]
