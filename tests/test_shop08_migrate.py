"""shop08 model migration (scripts/shop08_migrate.py; notes/decisions/shop08_plan.md 3.5, gate A2 M0; amendment AM1,
notes/decisions/advisor/rust_port/shop08_a3_escalation_sol_r1.md finding 5).

Synthetic tests (torch and SB3 only, no model files): the column map as a function, the refusals (strict: exactly one
new key, `shop_swap_bias`), the optimizer map by parameter name and identity with a changed registration order, the
scalar's fresh Adam state (bitwise equal to torch's lazy state after an update) and single group membership, the
whole-zip diff and its allowlist. Real-model tests migrate the Mac's shop04c_s1/final.zip with a nonzero scalar into
tmp_path and skip cleanly where it is absent (Linux CI has no models) or jackdaw is missing: verify, flag-on loading,
untrunk, determinism, save/reload of the scalar, and a finite gradient and Adam update of the scalar through
`policy.evaluate_actions` on a real shop state with a legal SWAP row.
"""
from __future__ import annotations

import copy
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
B = -3.25                       # a nonzero scalar, exact in float32
BIAS = sm.BIAS


# ------------------------------------------------------------------------------------------------ column map
def test_constants_follow_shop_view():
    assert sm.NEW_COL == 61 and sm.OLD_SHAPE == (64, 69) and sm.NEW_SHAPE == (64, 70) and BIAS == "shop_swap_bias"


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


# ------------------------------------------------------------------------------------------------ state dict and refusals
def _sd():
    return OrderedDict([("a.weight", th.randn(3, 2)), (sm.ROW, th.randn(64, 69)), ("b.bias", th.randn(4))])


def _shapes():
    return {"a.weight": (3, 2), BIAS: (), sm.ROW: (64, 70), "b.bias": (4,)}


def test_state_dict_map_ok():
    sd = _sd()
    out = sm.migrate_state_dict(sd, _shapes(), swap_bias=B)
    assert list(out) == list(_shapes())                       # the new policy's order, the scalar inserted
    assert out["a.weight"] is sd["a.weight"] and out["b.bias"] is sd["b.bias"]
    assert th.equal(out[sm.ROW], sm.map_columns(sd[sm.ROW]))
    assert out[BIAS].dtype == th.float32 and out[BIAS].shape == () and float(out[BIAS]) == B


def test_state_dict_bias_is_float32_of_request():
    out = sm.migrate_state_dict(_sd(), _shapes(), swap_bias=-0.1)
    assert sm.f32_hex(float(out[BIAS])) == sm.f32_hex(-0.1) and float(out[BIAS]) != -0.1   # rounded to float32


@pytest.mark.parametrize("change", ["missing", "unexpected", "other_new_key", "other_shape", "row_new_shape",
                                    "row_old_shape", "no_bias", "bias_shape", "src_has_bias", "order", "nonfinite"])
def test_state_dict_refusals(change):
    sd, shapes, b = _sd(), _shapes(), 0.0
    if change == "missing":
        shapes["c.weight"] = (1,)
        sd.pop("b.bias")
    elif change == "unexpected":
        sd["c.weight"] = th.zeros(1)
    elif change == "other_new_key":
        shapes["c.weight"] = (1,)
    elif change == "other_shape":
        shapes["a.weight"] = (3, 3)
    elif change == "row_new_shape":
        shapes[sm.ROW] = (64, 71)
    elif change == "row_old_shape":
        sd[sm.ROW] = th.randn(64, 68)
    elif change == "no_bias":
        shapes.pop(BIAS)
    elif change == "bias_shape":
        shapes[BIAS] = (1,)
    elif change == "src_has_bias":
        sd[BIAS] = th.zeros(())
    elif change == "order":
        shapes = {"b.bias": (4,), BIAS: (), sm.ROW: (64, 70), "a.weight": (3, 2)}
    else:
        b = float("inf")
    with pytest.raises(sm.MigrationError):
        sm.migrate_state_dict(sd, shapes, swap_bias=b)


# ------------------------------------------------------------------------------------------------ optimizer by name
class _Old(th.nn.Module):
    def __init__(self):
        super().__init__()
        self.a = th.nn.Linear(3, 2)
        self.shop_row = th.nn.Linear(69, 64)
        self.frozen = th.nn.Linear(2, 2)            # never gets a gradient: no Adam state
        self.optimizer = th.optim.Adam(self.parameters(), lr=1e-3, eps=1e-5)


class _New(th.nn.Module):
    """Same inherited names in a different registration order, plus the root-level scalar (index 0, as in the real
    policy where it lands at index 1): a positional map would mismatch every entry."""

    def __init__(self):
        super().__init__()
        self.shop_row = th.nn.Linear(70, 64)
        self.frozen = th.nn.Linear(2, 2)
        self.a = th.nn.Linear(3, 2)
        self.shop_swap_bias = th.nn.Parameter(th.zeros(()))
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


def _migrated_new(old=None):
    old = old or _trained_old()
    new = _New()
    shapes = {n: tuple(p.shape) for n, p in new.named_parameters()}
    opt = sm.migrate_optimizer(old.optimizer.state_dict(), sm.optimizer_names(old), sm.optimizer_names(new), shapes,
                               sm.optimizer_groups(new))
    new.optimizer.load_state_dict(opt)
    return old, new, opt


def test_optimizer_names_by_identity():
    m = _New()
    assert sm.optimizer_names(m) == [BIAS, "shop_row.weight", "shop_row.bias", "frozen.weight", "frozen.bias", "a.weight", "a.bias"]
    assert sm.optimizer_groups(m) == [sm.optimizer_names(m)]


def test_optimizer_map_by_name():
    old, new, opt = _migrated_new()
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
    assert {k: v for k, v in opt["param_groups"][0].items() if k != "params"} == \
           {k: v for k, v in old.optimizer.state_dict()["param_groups"][0].items() if k != "params"}


def test_optimizer_bias_fresh_and_member_once():
    old, new, opt = _migrated_new()
    bias = new.shop_swap_bias
    st = new.optimizer.state[bias]
    assert sm.is_fresh_state(st) and list(st) == list(sm.ADAM_FIELDS)
    assert st["step"].dtype == old.optimizer.state[old.a.weight]["step"].dtype      # not a copied 3.0 step
    assert sum(p is bias for g in new.optimizer.param_groups for p in g["params"]) == 1
    assert len(opt["param_groups"][0]["params"]) == len(old.optimizer.state_dict()["param_groups"][0]["params"]) + 1


def test_fresh_state_equals_lazy_after_an_update():
    """One Adam update from the explicit fresh state is bitwise the update from torch's lazy (absent) state."""
    old = _trained_old()
    _, explicit, opt = _migrated_new(old)
    _, lazy, _ = _migrated_new(old)
    # deep copies: torch's load_state_dict keeps same-dtype tensors, so the two optimizers would share moments
    opt_lazy = copy.deepcopy({"state": {i: s for i, s in opt["state"].items() if sm.optimizer_names(lazy)[i] != BIAS},
                              "param_groups": opt["param_groups"]})
    explicit.optimizer.load_state_dict(copy.deepcopy(opt))
    lazy.optimizer.load_state_dict(opt_lazy)
    assert not lazy.optimizer.state.get(lazy.shop_swap_bias)
    with th.no_grad():
        for p, q in zip(lazy.parameters(), explicit.parameters()):
            p.copy_(q)
    for m in (explicit, lazy):
        g = th.Generator().manual_seed(7)
        x = th.randn(5, 70, generator=g)
        m.optimizer.zero_grad()
        ((m.shop_row(x).sum() + 3.0) * m.shop_swap_bias + m.a(th.randn(5, 3, generator=g)).sum()).backward()
        m.optimizer.step()
    for (n, p), (_, q) in zip(explicit.named_parameters(), lazy.named_parameters()):
        assert th.equal(p, q), n
    se, sl = explicit.optimizer.state[explicit.shop_swap_bias], lazy.optimizer.state[lazy.shop_swap_bias]
    assert list(se) == list(sl) and all(th.equal(se[f], sl[f]) and se[f].dtype == sl[f].dtype for f in se)
    assert float(se["step"]) == 1.0 and float(explicit.shop_swap_bias) != 0.0


@pytest.mark.parametrize("change", ["other_name", "no_bias", "extra_name", "bias_in_old", "bias_twice_groups"])
def test_optimizer_map_refusals(change):
    old, new = _trained_old(), _New()
    old_names, names, groups = sm.optimizer_names(old), sm.optimizer_names(new), None
    if change == "other_name":
        names[-1] = "zzz.bias"
    elif change == "no_bias":
        names = [n for n in names if n != BIAS]
    elif change == "extra_name":
        names = names + ["zzz.bias"]
    elif change == "bias_in_old":
        old_names = [BIAS if n == "a.bias" else n for n in old_names]
    else:
        groups = [names[:1], names]
    with pytest.raises(sm.MigrationError):
        sm.migrate_optimizer(old.optimizer.state_dict(), old_names, names, {n: tuple(p.shape) for n, p in new.named_parameters()}, groups)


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


OLD_NAMES = ["a.weight", sm.ROW]
NEW_NAMES = [BIAS, "a.weight", sm.ROW]           # the scalar at index 0: every inherited index moves


def _pair():
    w = th.randn(64, 69)
    sd = OrderedDict([("a.weight", th.randn(2, 2)), (sm.ROW, w)])
    st = {0: {"step": th.tensor(3.0), "exp_avg": th.randn(2, 2), "exp_avg_sq": th.rand(2, 2)},
          1: {"step": th.tensor(3.0), "exp_avg": th.randn(64, 69), "exp_avg_sq": th.rand(64, 69)}}
    opt = {"state": st, "param_groups": [{"lr": 1e-4, "params": [0, 1]}]}
    sd2 = OrderedDict([(BIAS, th.tensor(B)), ("a.weight", sd["a.weight"]), (sm.ROW, sm.map_columns(w))])
    st2 = {1: dict(st[0]), 2: {"step": st[1]["step"], **{f: sm.map_columns(st[1][f]) for f in sm.MOMENTS}},
           0: sm.fresh_adam_state(st[0]["step"])}
    return {"num_timesteps": 5, "_n_updates": 2}, sd, opt, sd2, {"state": st2, "param_groups": [{"lr": 1e-4, "params": [0, 1, 2]}]}


def test_zip_diff_expected_only(tmp_path):
    data, sd, opt, sd2, opt2 = _pair()
    _fake_zip(tmp_path / "a.zip", data, sd, opt)
    _fake_zip(tmp_path / "b.zip", data, sd2, opt2)
    rep = sm.zip_diff(tmp_path / "a.zip", tmp_path / "b.zip", OLD_NAMES, NEW_NAMES, swap_bias=B)
    assert rep["unexpected"] == []
    fields = sorted(d["field"] for d in rep["differences"])
    assert fields == sorted(["<keys>", sm.ROW, BIAS, "param_groups[0].params", "state indices",
                             f"state[{sm.ROW}].exp_avg", f"state[{sm.ROW}].exp_avg_sq", f"state[{BIAS}]"])
    assert set(rep["identical_members"]) == {"data", "pytorch_variables.pth", "_stable_baselines3_version", "system_info.txt"}


def test_zip_diff_accepts_lazy_bias_state(tmp_path):
    data, sd, opt, sd2, opt2 = _pair()
    del opt2["state"][0]
    _fake_zip(tmp_path / "a.zip", data, sd, opt)
    _fake_zip(tmp_path / "b.zip", data, sd2, opt2)
    assert sm.zip_diff(tmp_path / "a.zip", tmp_path / "b.zip", OLD_NAMES, NEW_NAMES, swap_bias=B)["unexpected"] == []


@pytest.mark.parametrize("plant", ["data", "tensor", "moment", "step", "groups", "member", "row_not_mapped",
                                   "bias_value", "bias_dtype", "bias_not_fresh", "extra_key", "positional_state",
                                   "bias_not_in_group", "other_new_state", "missing_state"])
def test_zip_diff_catches_unexpected(tmp_path, plant):
    data, sd, opt, sd2, opt2 = _pair()
    data2, version = dict(data), b"2.9.0"
    if plant == "data":
        data2["_n_updates"] = 3
    elif plant == "tensor":
        sd2["a.weight"] = sd2["a.weight"] + 1
    elif plant == "moment":
        opt2["state"][1]["exp_avg"] = opt2["state"][1]["exp_avg"] + 1
    elif plant == "step":
        opt2["state"][2]["step"] = th.tensor(4.0)
    elif plant == "groups":
        opt2["param_groups"] = [{"lr": 2e-4, "params": [0, 1, 2]}]
    elif plant == "member":
        version = b"2.9.1"
    elif plant == "row_not_mapped":
        sd2[sm.ROW] = th.zeros(64, 70)
    elif plant == "bias_value":
        sd2[BIAS] = th.tensor(B + 1)
    elif plant == "bias_dtype":
        sd2[BIAS] = th.tensor(B, dtype=th.float64)
    elif plant == "bias_not_fresh":
        opt2["state"][0] = {"step": th.tensor(3.0), "exp_avg": th.zeros(()), "exp_avg_sq": th.zeros(())}
    elif plant == "extra_key":
        sd2["c.weight"] = th.zeros(1)
    elif plant == "positional_state":                 # the old indices copied without the by-name remap
        opt2["state"] = {0: dict(opt["state"][0]), 1: dict(opt["state"][1])}
    elif plant == "bias_not_in_group":
        opt2["param_groups"] = [{"lr": 1e-4, "params": [1, 2]}]
    elif plant == "other_new_state":
        sd2 = OrderedDict([(BIAS, th.tensor(B)), ("a.weight", sd["a.weight"]), (sm.ROW, sm.map_columns(sd[sm.ROW]))])
        opt2["state"][3] = sm.fresh_adam_state()
    else:
        del opt2["state"][1]
    _fake_zip(tmp_path / "a.zip", data, sd, opt)
    _fake_zip(tmp_path / "b.zip", data2, sd2, opt2, version)
    names = NEW_NAMES + (["zzz"] if plant == "other_new_state" else [])
    if plant == "other_new_state":
        opt2["param_groups"] = [{"lr": 1e-4, "params": [0, 1, 2, 3]}]
        _fake_zip(tmp_path / "b.zip", data2, sd2, opt2, version)
    assert sm.zip_diff(tmp_path / "a.zip", tmp_path / "b.zip", OLD_NAMES, names, swap_bias=B)["unexpected"], plant


# ------------------------------------------------------------------------------------------------ real model (Mac)
@pytest.fixture(scope="module")
def migrated(tmp_path_factory):
    if not SRC.exists():
        pytest.skip(f"needs {SRC}")
    pytest.importorskip("jackdaw")
    out = tmp_path_factory.mktemp("mig") / "shop08r_init_s1.zip"
    summary = sm.migrate(SRC, out, swap_bias=B)          # verify runs inside and raises on any failure
    return out, summary


def test_real_migration_verifies(migrated):
    out, s = migrated
    v = s["verify"]
    assert v["ok"] and s["num_timesteps"] == START_S1 == v["num_timesteps"]
    assert s["shop_actions"] == [[32, 62], [32, 63]] and s[sm.ROW] == [[64, 69], [64, 70]]
    assert s[BIAS]["float32"] == B == v[BIAS]["value"] and v[BIAS]["adam_state"] == {"step": 0.0, "exp_avg": 0.0, "exp_avg_sq": 0.0}
    assert v["zip_diff"]["unexpected"] == []
    got = {(d["member"], d["field"]) for d in v["zip_diff"]["differences"]}
    assert got == {("data", "observation_space.shop_actions"), ("policy.pth", "<keys>"), ("policy.pth", sm.ROW),
                   ("policy.pth", BIAS), ("policy.optimizer.pth", "param_groups[0].params"),
                   ("policy.optimizer.pth", "state indices"), ("policy.optimizer.pth", f"state[{sm.ROW}].exp_avg"),
                   ("policy.optimizer.pth", f"state[{sm.ROW}].exp_avg_sq"), ("policy.optimizer.pth", f"state[{BIAS}]")}
    assert set(v["zip_diff"]["identical_members"]) == {"pytorch_variables.pth", "_stable_baselines3_version", "system_info.txt"}
    assert v["group_sizes"] == [[27], [28]] and v["n_params"] == [27, 28]


def test_real_refuses_wrong_expected_bias(migrated):
    out, _ = migrated
    with pytest.raises(sm.MigrationError):
        sm.verify(SRC, out, swap_bias=B + 1)


def test_real_loads_flag_on_only(migrated):
    from sb3_contrib import MaskablePPO
    out, _ = migrated
    m = MaskablePPO.load(str(out), env=sm.flag_env(True), device="cpu")
    assert m._last_obs is None and m.num_timesteps == START_S1      # noqa: SLF001 (force_reset drops the parent's 62-wide _last_obs)
    assert float(m.policy.shop_swap_bias.detach()) == B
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
    again = sm.migrate(SRC, tmp_path / "again.zip", swap_bias=B, verify_env=False)
    assert again["out_sha256"] == s["out_sha256"]
    other = sm.migrate(SRC, tmp_path / "other.zip", swap_bias=B / 2, verify_env=False)
    assert other["out_sha256"] != s["out_sha256"]


def _swap_state(model, deal=797500, max_steps=600):
    """A shop state (flag-on env, new mask) with a legal type-15 row whose SWAP column is 1, reached by greedy play."""
    import numpy as np
    from balatro_wrappers import run_wrapper_of
    from shop_view import SWAP
    env = sm.flag_env(True)
    rw = run_wrapper_of(env)
    obs, _ = env.reset(seed=deal)
    for _ in range(max_steps):
        m = np.asarray(env.action_masks(), dtype=bool)
        types = [int(fa.action_type) for fa in rw.action_table]
        rows = [i for i, t in enumerate(types[:32]) if t == 15 and m[i] and obs["shop_actions"][i, SWAP] == 1.0]
        if rows:
            return obs, m, rows
        obs, _, te, tr, _ = env.step(int(model.predict(obs, action_masks=m, deterministic=True)[0]))
        assert not (te or tr), "game ended before a swap state"
    raise AssertionError("no swap state reached")


def test_real_scalar_gradient_update_and_resume(migrated, tmp_path):
    """The ordinary PPO path (policy.evaluate_actions -> log-prob) gives the scalar a finite nonzero gradient; one Adam
    update moves it with its own step 1 while shop_row's step is the parent's + 1; save/reload keeps the moved value
    and its optimizer state (crash resume)."""
    from sb3_contrib import MaskablePPO
    out, _ = migrated
    m = MaskablePPO.load(str(out), env=sm.flag_env(True), device="cpu")
    pol = m.policy
    obs, mask, rows = _swap_state(m)
    obs_t, _ = pol.obs_to_tensor(obs)
    row_step = float(pol.optimizer.state[pol.shop_row.weight]["step"])
    pol.set_training_mode(True)
    _, logp, _ = pol.evaluate_actions(obs_t, th.tensor([rows[0]]), action_masks=th.as_tensor(mask)[None])
    pol.optimizer.zero_grad()
    (-logp.mean()).backward()
    g = pol.shop_swap_bias.grad
    assert g is not None and bool(th.isfinite(g)) and float(g) != 0.0
    pol.optimizer.step()
    st = pol.optimizer.state[pol.shop_swap_bias]
    assert float(st["step"]) == 1.0 and float(pol.shop_swap_bias) != B
    assert float(pol.optimizer.state[pol.shop_row.weight]["step"]) == row_step + 1
    saved = tmp_path / "resume.zip"
    m.save(str(saved))
    r = MaskablePPO.load(str(saved), env=sm.flag_env(True), device="cpu")
    assert th.equal(r.policy.shop_swap_bias.data, pol.shop_swap_bias.data)
    rs = r.policy.optimizer.state[r.policy.shop_swap_bias]
    assert all(th.equal(rs[f], st[f]) for f in st)


def test_real_save_reload_keeps_b(migrated, tmp_path):
    from sb3_contrib import MaskablePPO
    out, _ = migrated
    m = MaskablePPO.load(str(out), env=sm.flag_env(True), device="cpu")
    m.save(str(tmp_path / "re.zip"))
    r = MaskablePPO.load(str(tmp_path / "re.zip"), device="cpu")
    assert float(r.policy.shop_swap_bias) == B and sm.is_fresh_state(r.policy.optimizer.state[r.policy.shop_swap_bias])
