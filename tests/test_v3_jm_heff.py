"""The joker-moves entropy bonus H_eff = (1 - p_M) * H_real (21 Dec 2026, replaces Fix A's unweighted H_real).

p_M is the probability of the legal MoveJoker actions on a top-level row and H_real the entropy of the policy
renormalised over the legal real (committing) actions. Fix A gave the move logit no entropy gradient at all, so a
policy could push p_M to 1 while flattening the real logits for free bonus. H_eff = H_full - H_2(p_M) shrinks as p_M
grows, so the bonus itself pushes p_M down.

1. Float64 gradcheck and the closed-form gradients at p_M in {0, 0.2, 0.95, 0.999999}, p_M == 1, NaN, and a sub-step
   whose logits sit below -88 (finite zero gradient; the Neon perf review's NaN bug).
2. CPU vs native Metal (FP32 fused and unfused, NA) on high and saturated p_M, `tanh` and `silu`; a NaN or +Inf move
   logit stops the Metal step with a non-finite entropy loss and no weight change.
3. Pure-entropy ablation (zero advantage, no value loss, 5 steps): H_eff lowers p_M on a synthetic high-p_M policy
   and on the `jm_tanh` s1 checkpoint from the 21 Dec sweep (skipped when that file is absent).
4. The manifest records the mode and a --resume of a Fix A run is refused.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import test_v3_joker_moves as tjm  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_policy  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

needs_metal = pytest.mark.skipif(not v3_metal_train.metal_train_available(check_env=False), reason="requires Metal 4 trainer")

HOME = Path.home() / "personal_projects/balatro_rl"
JM_TANH_S1 = [HOME / "archive/v3_act_jm_sweep/runs/jackdaw_1.3.0/v3_actjm_jm_tanh_s1/ckpt",
              HOME / "jobs/v3_act_jm_sweep/run/runs/jackdaw_1.3.0/v3_actjm_jm_tanh_s1/ckpt"]


# ------------------------------------------------------------------------------------------------ 1. math and edges
def _row(pm: float, dtype=th.float64) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """One row: 8 legal real actions, 1 legal move (index 8), 3 illegal; the move logit set so P(move) == pm."""
    g = th.Generator().manual_seed(int(pm * 1e6) + 3)
    z = th.randn(1, 12, generator=g, dtype=dtype)
    legal = th.zeros(1, 12, dtype=th.bool)
    legal[0, :9] = True
    real = legal.clone()
    real[0, 8] = False
    if pm == 0.0:
        legal = real.clone()
    else:
        z[0, 8] = th.logsumexp(z[0, :8], 0) + math.log(pm) - math.log1p(-pm)
    return z, legal, real


@pytest.mark.parametrize("pm", [0.0, 0.2, 0.95, 0.999999])
def test_heff_gradcheck_and_closed_form(pm: float):
    z, legal, real = _row(pm)
    z.requires_grad_(True)
    f = lambda x: v3_policy._jm_effective_entropy(x, legal, real)  # noqa: E731
    assert th.autograd.gradcheck(f, (z,))
    h = f(z)
    h.sum().backward()
    with th.no_grad():
        p = th.softmax(z.masked_fill(~legal, -float("inf")), -1)[0]
        p_m = float(p[8]) if pm > 0 else 0.0
        q = th.softmax(z[0, :8], 0)
        h_real = float(-(q * q.log()).sum())
        assert math.isclose(float(h), (1 - p_m) * h_real, rel_tol=1e-12, abs_tol=1e-15)
        g_real = -p[:8] * (q.log() + (1 - p_m) * h_real)
        assert th.allclose(z.grad[0, :8], g_real, rtol=1e-10, atol=1e-18)
        tol = max(1e-10, 8 * 2.0**-52 / (1 - p_m))                     # 1 - p_m loses digits near 1; varies by CPU
        assert math.isclose(float(z.grad[0, 8]), -p_m * (1 - p_m) * h_real, rel_tol=tol, abs_tol=1e-18)
        assert abs(float(z.grad.sum())) < 1e-12                        # softmax gradients sum to zero
        assert float(z.grad[0, 9:].abs().max()) == 0.0                # illegal entries
    if pm == 0.0:                                                     # no legal move: exactly H_real, Fix A's value
        assert th.equal(h, v3_policy._masked_real_entropy(z, real))


@pytest.mark.parametrize("dtype", [th.float32, th.float64])
def test_heff_saturated_move_is_zero_not_nan(dtype):
    z, legal, real = _row(0.5, dtype)
    z = z.detach().clone()
    z[0, 8] = 2000.0                                                  # 1 - p_M underflows to exactly 0
    z.requires_grad_(True)
    h = v3_policy._jm_effective_entropy(z, legal, real)
    h.sum().backward()
    assert float(h.detach()) == 0.0
    assert th.isfinite(z.grad).all() and float(z.grad.abs().max()) == 0.0


def test_heff_nan_logit_stays_nan_and_substep_rows_are_zero():
    z, legal, real = _row(0.5, th.float32)
    z[0, 2] = float("nan")
    assert th.isnan(v3_policy._jm_effective_entropy(z, legal, real)).all()
    z, legal, _ = _row(0.5, th.float32)                               # a sub-step: no real action is legal
    z.requires_grad_(True)
    h = v3_policy._jm_effective_entropy(z, legal, th.zeros_like(legal))
    h.sum().backward()
    assert float(h.detach()) == 0.0 and float(z.grad.abs().max()) == 0.0


@pytest.mark.parametrize("low", [-100.0, -1e4])
def test_heff_substep_with_very_low_logits_has_finite_zero_grad(low):
    """Found by the Neon perf review (21 Dec): exp(lse_real - lse_legal) overflowed on a sub-step row whose legal
    logits all sit below -88, and where()'s zero upstream gradient times inf made the whole row's gradient NaN."""
    z = th.full((1, 12), low, requires_grad=True)
    legal = th.ones(1, 12, dtype=th.bool)
    h = v3_policy._jm_effective_entropy(z, legal, th.zeros_like(legal))
    h.sum().backward()
    assert float(h.detach()) == 0.0
    assert th.isfinite(z.grad).all() and float(z.grad.abs().max()) == 0.0


# --------------------------------------------------------------------------------------------- shared rollout helpers
def _swap_flat(buf):
    for k in ("actions", "values", "log_probs", "advantages", "returns"):
        arr = getattr(buf, k)
        setattr(buf, k, np.ascontiguousarray(arr.swapaxes(0, 1).reshape(-1)))
    return buf


@pytest.fixture(scope="module")
def rollout():
    buf, obs, masks = tjm._collect_diverse_rollout(n_steps=48, n_envs=2)
    return _swap_flat(buf), obs, masks


def _jm_policy(act: str, seed: int, move_bias: float, lr: float = 3e-4):
    env = tjm._make_env(joker_moves=True)
    try:
        model = MaskablePPO(v3_policy.V3Policy, env, learning_rate=lr, n_steps=64, batch_size=32, seed=seed,
                            device="cpu", policy_kwargs={"slot_act": act})
    finally:
        env.close()
    pol = model.policy
    with th.no_grad():
        pol.slot_head[2].weight.normal_(0.0, 0.2)
        pol.move_out.weight.normal_(0.0, 0.2)
        pol.move_out.bias.fill_(move_bias)
    return pol


def _top_move_batch(obs_list, mask_list):
    idx = [i for i, o in enumerate(obs_list) if o["pending"][0] > 0.5 and (o["move_refs"][:, 0] > 0.5).any()]
    assert len(idx) >= 4
    obs = {k: th.from_numpy(np.stack([obs_list[i][k] for i in idx])).float() for k in obs_list[0]}
    mk = th.from_numpy(np.stack([mask_list[i] for i in idx])).bool()
    rows, refs = (obs["move_refs"][:, :, 0] > 0.5).nonzero(as_tuple=True)
    move = th.zeros_like(mk)
    move[rows, obs["move_refs"][rows, refs, 1].round().long()] = True
    return obs, mk, move & mk


def _mean_pm(pol, obs, mk, move) -> float:
    with th.no_grad():
        p = pol.get_distribution(obs, action_masks=mk).distribution.probs
    return float((p * move).sum(-1).mean())


# ---------------------------------------------------------------------------------------- 2. CPU vs Metal parity
@needs_metal
@pytest.mark.parametrize("act", ["tanh", "silu"])
@pytest.mark.parametrize("move_bias", [8.0, 200.0])
@pytest.mark.parametrize("target_kl", [None, 1e9])
def test_heff_metal_fp32_and_na_match_cpu_at_high_pm(rollout, act, move_bias, target_kl):
    """Fused (target_kl None) and unfused (a target_kl that never stops) Metal kernels against the CPU policy, two
    Adam epochs, at high p_M (bias 8) and saturated (bias 200: 1 - p_M underflows to 0 in float32), plus FP32 vs NA."""
    buf, obs_list, mask_list = rollout
    obs, mk, move = _top_move_batch(obs_list, mask_list)
    pol_cpu = _jm_policy(act, 31, move_bias)
    assert _mean_pm(pol_cpu, obs, mk, move) > 0.5
    pol_mtl = copy.deepcopy(pol_cpu)
    pol_na = copy.deepcopy(pol_cpu)
    total = buf.buffer_size * buf.n_envs
    np.random.seed(4242)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(2)]
    kw = dict(clip_range=0.2, ent_coef=0.05, vf_coef=0.5, max_grad_norm=0.5)
    cpu_stats = tjm._run_cpu_ppo_epochs(pol_cpu, buf, perms, batch_size=32, **kw)
    res = {}
    for name, pol, na in (("fp32", pol_mtl, False), ("na", pol_na, True)):
        tr = v3_metal_train.V3MetalTrainer(pol, fast_tanh=na, metal_na=na)
        np.random.seed(4242)
        res[name] = tr.train_epochs(buf, batch_size=32, n_epochs=2, clip_range_vf=None, normalize_advantage=True,
                                    target_kl=target_kl, **kw)
        tr.sync_weights_to_cpu()
    for i, cs in enumerate(cpu_stats):
        for key, ck in (("entropy_losses", "ent_loss"), ("pg_losses", "pg_loss"), ("value_losses", "vf_loss")):
            assert math.isclose(res["fp32"][key][i], cs[ck], rel_tol=1e-5, abs_tol=1e-5), (key, i)
    for (n, pc), (_, pm), (_, pn) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters(), pol_na.named_parameters()):
        assert th.isfinite(pm).all() and th.isfinite(pn).all(), n
        d = float((pc.detach() - pm.detach()).abs().max())
        assert d < 1e-5, f"{act} bias={move_bias} tkl={target_kl}: CPU vs Metal FP32 {n} {d}"
        d_na = float((pm.detach() - pn.detach()).abs().max())
        assert d_na < 8e-5, f"{act} bias={move_bias} tkl={target_kl}: FP32 vs NA {n} {d_na}"


@needs_metal
@pytest.mark.parametrize("path", ["fp32_fused", "fp32_unfused", "na_fused"])
@pytest.mark.parametrize("move_bias", [1.0, 8.0])
def test_heff_pure_entropy_metal_matches_cpu(rollout, path, move_bias):
    """The entropy gradient alone, CPU vs Metal: zero advantages, no value loss, entropy coefficient 1, no clipping,
    3 single-minibatch Adam steps at lr 1e-3. Adam moves every parameter that gets any gradient by about lr per step,
    so a missing or wrong H_eff term (for example no gradient into the move head) shows up as a 1e-3 weight gap, far
    above the 1e-5 (FP32) and move-head 1e-4 (NA) tolerances. The mixed-loss parity tests above cannot see that."""
    buf, obs_list, mask_list = rollout
    b = copy.deepcopy(buf)
    b.advantages[...] = 0.0
    obs, mk, move = _top_move_batch(obs_list, mask_list)
    pol_cpu = _jm_policy("tanh", 71, move_bias, lr=1e-3)
    pm = _mean_pm(pol_cpu, obs, mk, move)
    assert 0.05 < pm < 0.999, pm
    pol_mtl = copy.deepcopy(pol_cpu)
    total = b.buffer_size * b.n_envs
    np.random.seed(515)
    perms = [np.random.permutation(total).astype(np.int32) for _ in range(3)]
    kw = dict(clip_range=0.2, ent_coef=1.0, vf_coef=0.0, max_grad_norm=1e9)
    cpu = tjm._run_cpu_ppo_epochs(pol_cpu, b, perms, batch_size=total, **kw)
    na = path.startswith("na")
    tr = v3_metal_train.V3MetalTrainer(pol_mtl, fast_tanh=na, metal_na=na)
    np.random.seed(515)
    res = tr.train_epochs(b, batch_size=total, n_epochs=3, clip_range_vf=None, normalize_advantage=True,
                          target_kl=1e9 if path == "fp32_unfused" else None, **kw)
    tr.sync_weights_to_cpu()
    assert len(res["entropy_losses"]) == len(cpu) == 3
    for i, cs in enumerate(cpu):
        assert math.isclose(res["entropy_losses"][i], cs["ent_loss"], rel_tol=1e-4 if na else 1e-5, abs_tol=1e-6), i
    moved = 0.0
    for (n, pc), (_, pm_) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
        d = float((pc.detach() - pm_.detach()).abs().max())
        # NA multiplies in FP16/BF16; under Adam with entropy-only gradients its trunk drifts up to 1.2e-3 from the
        # CPU, the same as from Metal FP32 (measured 21 Dec 2026), while the move head stays within 2e-5.
        tol = 1e-5 if not na else (1e-4 if n.startswith(("move_out", "move_mid", "move_row")) else 3e-3)
        assert d < tol, f"{path} bias={move_bias}: {n} differs by {d}"
        if n.startswith("move_out"):
            moved = max(moved, float(pc.detach().abs().max()))
    assert moved > 0.0


@needs_metal
@pytest.mark.parametrize("target_kl", [None, 1e9])
@pytest.mark.parametrize("poison", [float("nan"), float("inf")])
def test_heff_metal_non_finite_move_logit_stops_the_step(rollout, target_kl, poison):
    """A NaN or +Inf move logit makes H_eff NaN on Metal, as on the CPU, so the trainer reports a non-finite entropy
    loss, skips every Adam step and raises. Before the single-pass kernel (21 Dec) +Inf gave a finite entropy there."""
    buf, _, _ = rollout
    pol = _jm_policy("tanh", 31, 1.0, lr=1e-3)
    with th.no_grad():
        pol.move_out.bias.fill_(poison)
    z, legal, real = _row(0.5, th.float32)                            # the CPU bonus on such a row is NaN too
    z[0, 8] = poison
    assert th.isnan(v3_policy._jm_effective_entropy(z, legal, real)).all()
    tr = v3_metal_train.V3MetalTrainer(pol)
    before = tr._param_buf.copy()
    np.random.seed(77)
    with pytest.raises(FloatingPointError, match="non-finite pg_loss, ent_loss"):
        tr.train_epochs(buf, batch_size=32, n_epochs=2, clip_range=0.2, clip_range_vf=None, ent_coef=0.05, vf_coef=0.5,
                        max_grad_norm=0.5, normalize_advantage=True, target_kl=target_kl)
    assert np.array_equal(tr._param_buf, before, equal_nan=True)     # no Adam step reached the GPU weights
    with pytest.raises(RuntimeError, match="invalidated"):             # and the poisoned trainer refuses to sync
        tr.sync_weights_to_cpu()


# --------------------------------------------------------------------------------------- 3. pure-entropy ablation
def _entropy_only_steps(pol, obs, mk, entropy_fn, steps: int = 5, lr: float = 1e-3) -> None:
    """`steps` Adam steps on -entropy alone (no policy-gradient or value term) through evaluate_actions."""
    opt = th.optim.Adam(pol.parameters(), lr=lr)
    act = th.tensor([int(np.flatnonzero(m)[0]) for m in mk.numpy()], dtype=th.long)
    saved = v3_policy._jm_effective_entropy
    v3_policy._jm_effective_entropy = entropy_fn
    try:
        for _ in range(steps):
            opt.zero_grad(set_to_none=True)
            _, _, ent = pol.evaluate_actions(obs, act, action_masks=mk)
            (-ent.mean()).backward()
            opt.step()
    finally:
        v3_policy._jm_effective_entropy = saved


def _fix_a(logits, legal, real):
    return v3_policy._masked_real_entropy(logits, real)


def _ablate(pol, obs, mk, move) -> dict[str, float]:
    out = {"before": _mean_pm(pol, obs, mk, move)}
    for name, fn in (("heff", v3_policy._jm_effective_entropy), ("fix_a", _fix_a)):
        p = copy.deepcopy(pol)
        _entropy_only_steps(p, obs, mk, fn)
        out[name] = _mean_pm(p, obs, mk, move)
    return out


def test_pure_entropy_ablation_heff_lowers_pm_synthetic(rollout):
    _, obs_list, mask_list = rollout
    obs, mk, move = _top_move_batch(obs_list, mask_list)
    r = _ablate(_jm_policy("tanh", 57, 8.0), obs, mk, move)
    print(f"\nsynthetic P(MoveJoker): before {r['before']:.6f}, 5 steps H_eff {r['heff']:.6f}, Fix A {r['fix_a']:.6f}")
    assert r["before"] > 0.5
    assert r["heff"] < r["before"] - 1e-3


@needs_metal
def test_pure_entropy_ablation_heff_lowers_pm_on_metal(rollout):
    """The same ablation through the native Metal trainer: zero advantages, no value loss, 5 single-minibatch steps."""
    buf, obs_list, mask_list = rollout
    obs, mk, move = _top_move_batch(obs_list, mask_list)
    pol = _jm_policy("tanh", 58, 8.0, lr=1e-3)
    before = _mean_pm(pol, obs, mk, move)
    assert before > 0.5
    b = copy.deepcopy(buf)
    b.advantages[...] = 0.0
    tr = v3_metal_train.V3MetalTrainer(pol, fast_tanh=False, metal_na=False)
    total = b.buffer_size * b.n_envs
    tr.train_epochs(b, batch_size=total, n_epochs=5, clip_range=0.2, clip_range_vf=None, ent_coef=1.0, vf_coef=0.0,
                    max_grad_norm=1e9, normalize_advantage=False, target_kl=None)
    tr.sync_weights_to_cpu()
    after = _mean_pm(pol, obs, mk, move)
    print(f"\nMetal P(MoveJoker): before {before:.6f}, after 5 H_eff steps {after:.6f}")
    assert after < before - 1e-3


def _latest_ckpt() -> Path | None:
    for d in JM_TANH_S1:
        zips = sorted(d.glob("ppo_*_steps.zip"), key=lambda p: int(p.stem.split("_")[1])) if d.is_dir() else []
        if zips:
            return zips[-1]
    return None


def test_pure_entropy_ablation_heff_lowers_pm_on_jm_tanh_checkpoint(rollout):
    ckpt = _latest_ckpt()
    if ckpt is None:
        pytest.skip(f"jm_tanh s1 checkpoint not present under {[str(p) for p in JM_TANH_S1]}")
    _, obs_list, mask_list = rollout
    obs, mk, move = _top_move_batch(obs_list, mask_list)
    pol = MaskablePPO.load(str(ckpt), device="cpu").policy
    r = _ablate(pol, obs, mk, move)
    print(f"\n{ckpt.name} P(MoveJoker): before {r['before']:.6f}, 5 steps H_eff {r['heff']:.6f}, Fix A {r['fix_a']:.6f}")
    assert r["heff"] < r["before"]


# ------------------------------------------------------------------------------------------------- 4. manifest
def test_manifest_records_mode_and_resume_refuses_fix_a(monkeypatch, tmp_path, capsys):
    """A fresh --joker-moves run records the mode in manifest v3 and effective v3; resuming it works; resuming the same
    run with a Fix A manifest (`joker_moves_ent_mask` and no mode) or a pre-Fix A one is refused before training."""
    base = ["train_ppo_baseline.py", "--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version",
            "v3", "--actions", "2304", "--max-steps", "1000", "--reward", "v3", "--shop-visit-cap", "30", "--n-envs", "2",
            "--n-steps", "32", "--batch-size", "64", "--n-epochs", "1", "--seed-in-prefix", "--seed", "7",
            "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1", "--joker-moves", "--run-name", "jm"]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BALATRO_MPS_HYBRID", "0")
    monkeypatch.setattr(sys, "argv", [*base, "--timesteps", "64"])
    tpb.main()
    (out,) = list((tmp_path / "runs").glob("*/jm"))
    man_path = out / "manifest.json"
    man = json.loads(man_path.read_text())
    assert man["v3"]["joker_moves_ent_mode"] == "weighted_real" == v3_policy.JM_ENT_MODE
    assert man["effective"]["v3"]["joker_moves_ent_mode"] == "weighted_real"
    (ckpt,) = list((out / "ckpt").glob("ppo_*_steps.zip"))
    monkeypatch.setattr(sys, "argv", [*base, "--timesteps", "128", "--resume", str(ckpt)])
    tpb.main()

    for drop in ({"joker_moves_ent_mode"}, {"joker_moves_ent_mode", "joker_moves_ent_mask"}):
        old = json.loads(man_path.read_text())
        old["v3"] = {k: v for k, v in old["v3"].items() if k not in drop}
        man_path.write_text(json.dumps(old))
        monkeypatch.setattr(sys, "argv", [*base, "--timesteps", "192", "--resume", str(ckpt)])
        with pytest.raises(SystemExit):
            tpb.main()
        assert "entropy mode" in capsys.readouterr().err
        man_path.write_text(json.dumps(man))

    # A checkpoint another run saved is refused before its manifest could be checked against the wrong one (Astra
    # review, 21 Dec): the zip must be a row of this run's artifacts.jsonl.
    monkeypatch.setattr(sys, "argv", [*base[:-2], "--run-name", "jm2", "--timesteps", "64"])
    tpb.main()
    (other,) = list((tmp_path / "runs").glob("*/jm2/ckpt/ppo_*_steps.zip"))
    monkeypatch.setattr(sys, "argv", [*base, "--timesteps", "192", "--resume", str(other)])
    with pytest.raises(SystemExit):
        tpb.main()
    assert "is not a checkpoint run jm saved" in capsys.readouterr().err

    p = tpb.build_parser()
    tpb.check_resume_jm_ent_mode(p, p.parse_args(["--policy", "v3"]), {"v3": {}})       # No-AO runs are untouched


def test_torn_ledger_tail_recovers_cleanly(tmp_path):
    """A crash leaving a torn artifacts.jsonl tail (without newline) or a non-dict JSON line must not corrupt
    subsequent record_artifact() writes, check_resume_ckpt_in_ledger(), or panel_valid._ledger_sha()."""
    import panel_valid as pv
    run_dir = tmp_path / "torn_run"
    (run_dir / "ckpt").mkdir(parents=True)
    f1 = run_dir / "ckpt/ppo_64_steps.zip"
    b1 = run_dir / "ckpt/ppo_64_steps.resume.pkl"
    f2 = run_dir / "final.zip"
    f1.write_bytes(b"zip1")
    b1.write_bytes(b"pkl1")
    f2.write_bytes(b"final")
    tpb.record_artifact(run_dir, "ckpt/ppo_64_steps.zip", "torn_run")
    tpb.record_artifact(run_dir, "ckpt/ppo_64_steps.resume.pkl", "torn_run")
    # Append a non-dict JSON line and a torn tail without trailing newline
    with open(run_dir / tpb.ARTIFACT_LEDGER, "ab") as f:
        f.write(b"123\n")
        f.write(b'{"file": "ckpt/ppo_96_steps.zip", "run": "torn_r')
    # record_artifact must start on a fresh line so final.zip is never glued onto the torn tail
    tpb.record_artifact(run_dir, "final.zip", "torn_run")
    tpb.check_resume_ckpt_in_ledger(tpb.build_parser(), run_dir, str(f1))
    assert pv._ledger_sha(run_dir, "final.zip") == tpb.zip_sha256(f2)
