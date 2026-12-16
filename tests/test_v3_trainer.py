"""v3.0 trainer and policy (notes/decisions/v3/build_plan.md 2.6, 2.7; acceptance checks N4 and A1).

N4 runs twice: on the module's own `set_episode_count` (skipped until the S0 native build is in this checkout) and on
a test-only stand-in that moves the counter forward with unseeded resets (exact under obs v2: every reset reseeds the
table RNG with the S9 constant), so the resume logic is proved before S0 lands. Single-threaded, 2 envs, seconds each.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import gymnasium as gym  # noqa: E402
import torch as th  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import joker_order_rule as jor  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
import v3_train as v3t  # noqa: E402
from native_vec_env import NativeVecEnv  # noqa: E402
import v3_shapes as V  # noqa: E402
from v3_policy import EMB, MENU_KEYS, VF_ROW, V3Policy  # noqa: E402

th.set_num_threads(1)
ENV = dict(honest_menu=True, discard_menu=True, actions=640, max_steps=1000, threads=1, shop_actions=True, obs_version="v2")
BASE = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v2", "--actions", "640",
        "--max-steps", "1000", "--n-envs", "2", "--batch-size", "64", "--n-epochs", "2", "--gamma", "0.998",
        "--gae-lambda", "0.98", "--lr-schedule", "linear", "--lr-final", "3e-5", "--ent-coef", "0.03", "--ent-schedule",
        "linear", "--ent-final", "0.005", "--schedule-steps", "2048", "--norm-reward", "--joker-layer", "ao1",
        "--seed-in-prefix", "--seed", "7", "--torch-threads", "1", "--native-threads", "1", "--ckpt-updates", "1"]
HAS_SETTER = hasattr(NativeVecEnv, "set_episode_count")


def env_of(version: str) -> dict:
    """ENV at an obs version; v3 takes the v3 action count (v3_shapes.ACTIONS_V3)."""
    from v3_shapes import ACTIONS_V3
    return {**ENV, "obs_version": version, **({"actions": ACTIONS_V3} if version == "v3" else {})}


def has_obs_v3() -> bool:
    try:
        NativeVecEnv(["V3PROBE"], **env_of("v3")).close()
        return True
    except ValueError as e:
        if str(e).startswith("obs_version must be one of"):     # a module from before S0
            return False
        raise                                   # a v3 module that refuses these settings is a failure, not a skip


@pytest.fixture(params=["v2", "v3"])
def obs(request):
    """The obs version the env-level tests run on: v3 once the S0 module builds it (JokerOrderLayer must then accept
    v3 shop rows too, build plan 2.8)."""
    if request.param == "v3" and not has_obs_v3():
        pytest.skip("this balatro_native has no obs v3 (S0, build plan 4.1)")
    env = env_of(request.param)
    argv = [a if a != "v2" else request.param for a in BASE]
    argv[argv.index("--actions") + 1] = str(env["actions"])
    return {"env": env, "argv": argv}


def emulated_set_episode_count(self, i: int, n: int) -> None:
    """Test-only stand-in for S0's setter on a fresh vector: unseeded resets until the counter is n."""
    c = self._vec.episode_count(i)
    if c > n:
        raise RuntimeError(f"the stand-in only moves the counter forward ({c} > {n})")
    for _ in range(n - c):
        self._vec.reset_one(i, None)


@pytest.fixture(params=["native", "emulated"])
def episode_setter(request, monkeypatch):
    if request.param == "native":
        if not HAS_SETTER:
            pytest.skip("NativeVecEnv.set_episode_count is S0's (build plan 4.1); run after merging S0")
    else:
        monkeypatch.setattr(NativeVecEnv, "set_episode_count", emulated_set_episode_count, raising=False)
    return request.param


def run_main(monkeypatch, cwd: Path, argv: list[str]) -> None:
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(sys, "argv", ["train_ppo_baseline.py", *argv])
    tpb.main()


def run_folder(cwd: Path, name: str) -> Path:
    (d,) = list((cwd / "runs").glob(f"*/{name}"))
    return d


def zip_params(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        pol = th.load(io.BytesIO(z.read("policy.pth")), map_location="cpu", weights_only=True)
        opt = th.load(io.BytesIO(z.read("policy.optimizer.pth")), map_location="cpu", weights_only=True)
        data = json.loads(z.read("data"))
    return {"policy": pol, "optimizer": opt, "ent_coef": data["ent_coef"], "num_timesteps": data["num_timesteps"]}


def assert_tensors_equal(a, b, where=""):
    if isinstance(a, th.Tensor):
        assert th.equal(a, b), where
    elif isinstance(a, dict):
        assert a.keys() == b.keys(), where
        for k in a:
            assert_tensors_equal(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), where
        for k, (x, y) in enumerate(zip(a, b)):
            assert_tensors_equal(x, y, f"{where}[{k}]")
    else:
        assert a == b, where


# --------------------------------------------------------------------------- policy

def v3_space() -> gym.spaces.Dict:
    """The build plan 2.1 shapes (S0's obs v3) as a synthetic space."""
    box = lambda *s: gym.spaces.Box(-np.inf, np.inf, s, np.float32)  # noqa: E731
    sp = {"global": box(235), "hand_card": box(8, 15), "joker": box(8, 15), "consumable": box(4, 7),
          "shop_item": box(10, 9), "pack_card": box(5, 15), "hand_summary": box(61), "shop_actions": box(192, 93),
          "v3": box(V.D_V3), "entity_counts": gym.spaces.Box(0, np.array([8, 8, 4, 10, 5], np.float32), (5,), np.float32)}
    sp.update({k: box(640) for k in MENU_KEYS})
    return gym.spaces.Dict(sp)


def shop_obs(space: gym.spaces.Dict, n: int, seed: int = 0) -> dict:
    """n shop-phase observations: two valid shop rows with real key ids, three held jokers, the rest noise."""
    g = np.random.default_rng(seed)
    obs = {k: g.normal(size=(n, *s.shape)).astype(np.float32) for k, s in space.spaces.items()}
    obs["global"][:, :10] = 0.0
    obs["global"][:, 3] = 1.0
    obs["entity_counts"][:] = [5, 3, 1, 4, 0]
    sa = obs["shop_actions"]
    sa[..., 61] = 0.0
    sa[:, :2, 61] = 1.0
    sa[..., 58] = g.integers(1, 100, size=sa.shape[:2])
    obs["joker"][..., 0] = g.integers(1, 100, size=obs["joker"].shape[:2]) / 300.0
    return {k: th.as_tensor(v) for k, v in obs.items()}


def test_v3_policy_reads_widths_from_the_v3_space():
    space = v3_space()
    pol = V3Policy(space, gym.spaces.Discrete(640), lambda _: 3e-4)
    flat = sum(int(np.prod(s.shape)) for k, s in space.spaces.items() if k not in MENU_KEYS and k != "shop_actions")
    assert pol.vf_features_extractor.features_dim == flat + 2 * VF_ROW + EMB
    assert pol.n_rows == 192 and pol.shop_row.in_features == 92 + EMB and pol.offers
    assert pol.vf_features_extractor.vf_shop_row.in_features == 92 + EMB
    assert isinstance(pol.mlp_extractor.policy_net[0], th.nn.LayerNorm)
    assert [m.out_features for m in pol.mlp_extractor.policy_net if isinstance(m, th.nn.Linear)] == [128, 128]
    assert isinstance(pol.mlp_extractor.value_net[2], th.nn.SiLU)
    obs = shop_obs(space, 4)
    mask = th.ones(4, 640, dtype=th.bool)
    with th.no_grad():
        _, v_fwd, _ = pol.forward(obs, action_masks=mask)
        v_eval, _, _ = pol.evaluate_actions(obs, th.zeros(4), action_masks=mask)
        v_pred = pol.predict_values(obs)
        logits = pol.get_distribution(obs, mask).distribution.logits
    assert th.allclose(v_fwd, v_pred) and th.allclose(v_eval, v_pred)
    assert (logits[:, 192:] < -1e7).all()                   # shop phase: only the head's rows


def test_critic_pools_only_valid_rows_and_sends_no_gradient_to_the_actor():
    space = v3_space()
    pol = V3Policy(space, gym.spaces.Discrete(640), lambda _: 3e-4)
    obs = shop_obs(space, 3)
    v0 = pol.predict_values(obs).detach()
    junk = {**obs, "shop_actions": obs["shop_actions"].clone()}
    junk["shop_actions"][:, 5:, :58] += 7.0                 # invalid rows: no effect
    assert th.equal(pol.predict_values(junk).detach(), v0)
    for k in MENU_KEYS:                                      # menus are not critic inputs
        junk[k] = junk[k] + 3.0
    assert th.equal(pol.predict_values(junk).detach(), v0)
    moved = {**obs, "shop_actions": obs["shop_actions"].clone()}
    moved["shop_actions"][:, 0, :58] += 1.0                 # a valid row: an effect
    assert not th.equal(pol.predict_values(moved).detach(), v0)
    none = {**obs, "shop_actions": obs["shop_actions"].clone()}
    none["shop_actions"][..., 61] = 0.0
    feats = pol.vf_features_extractor(none)
    assert th.equal(feats[:, -(2 * VF_ROW + EMB):-EMB], th.zeros(3, 2 * VF_ROW))   # no valid row: sum and max are 0
    pol.zero_grad()
    pol.predict_values(obs).sum().backward()
    assert pol.key_emb.weight.grad is None and pol.mlp_extractor.policy_net[1].weight.grad is None
    assert pol.vf_features_extractor.vf_key_emb.weight.grad.abs().sum() > 0


# --------------------------------------------------------------------------- flags and fail-loud checks

def parse(argv: list[str]):
    p = tpb.build_parser()
    args = p.parse_args(argv)
    tpb.check_args(p, args)
    return args


def test_old_argument_lists_gain_no_keys():
    args = tpb.build_parser().parse_args(["--native", "--discard-menu", "--shop-actions", "--obs-version", "v2"])
    assert not {"policy", "gae_lambda", "lr_schedule", "norm_reward", "reward", "shop_visit_cap", "stop_at",
                "ckpt_updates", "schedule_steps"} & set(vars(args))


@pytest.mark.parametrize("change, match", [
    (["--n-envs", "3", "--n-steps", "512", "--batch-size", "1024"], "not a multiple of --batch-size"),
    (["--lr-schedule", "linear"], "--lr-final goes with"),
    (["--stop-at", "7:30"], "HH:MM"),
    (["--resume-lr", "1e-4", "--resume", "x.zip"], "not combined with --resume-lr"),
    (["--resume-new-schedule"], "--resume-new-schedule changes the schedule of a run already on disk"),
    (["--am-rule"], "not combined with --am-rule"),
    (["--obs-version", "v1"], "--obs-version v2 or v3"),
])
def test_v3_refusals(change, match, capsys):
    argv = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--seed-in-prefix", "--obs-version", "v2",
            "--n-envs", "2", "--n-steps", "64", "--batch-size", "64", *change]
    with pytest.raises(SystemExit):
        parse(argv)
    assert match in capsys.readouterr().err


@pytest.mark.parametrize("argv, match", [
    (["--native", "--discard-menu", "--norm-reward"], "need --policy v3"),
    (["--native", "--discard-menu", "--gae-lambda", "0.9", "--resume", "x.zip"], "the zip's value would win"),
    (["--policy", "v3", "--native", "--discard-menu", "--obs-version", "v2"], "--shop-actions"),
    (["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v2"], "--seed-in-prefix"),
    (["--discard-menu", "--reward", "v3"], "need --native"),
    (["--native", "--discard-menu", "--resume-new-schedule", "--resume", "x.zip"], "need --policy v3"),
])
def test_flag_dependencies(argv, match, capsys):
    with pytest.raises(SystemExit):
        parse(argv)
    assert match in capsys.readouterr().err


@pytest.mark.skipif("reward_mode" in __import__("inspect").signature(NativeVecEnv.__init__).parameters,
                    reason="this NativeVecEnv has reward_mode (S0 merged)")
def test_reward_flag_refused_loudly_without_the_native_argument():
    args = parse([*BASE, "--n-steps", "32", "--reward", "v3"])
    with pytest.raises(SystemExit, match="no reward_mode argument"):
        tpb.native_vec_env(args, "X")


RECIPE = ["--policy", "v3", "--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304",
          "--max-steps", "1000", "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "8", "--n-steps", "1024",
          "--batch-size", "2048", "--n-epochs", "5", "--gamma", "0.998", "--gae-lambda", "0.98", "--lr", "3e-4",
          "--lr-schedule", "linear", "--lr-final", "3e-5", "--ent-coef", "0.03", "--ent-schedule", "linear",
          "--ent-final", "0.005", "--schedule-steps", "30000000", "--timesteps", "30000000", "--norm-reward",
          "--joker-layer", "ao1", "--seed-in-prefix", "--seed", "1", "--keep-ckpt", "2", "--stop-at", "07:40",
          "--torch-threads", "2", "--native-threads", "3", "--run-name", "v3_0_s1"]
ABLATION_A = [{"0.998": "0.99", "0.98": "0.95", "v3_0_s1": "v3_0_myopic_s1"}.get(a, a) for a in RECIPE]
ABLATION_A[ABLATION_A.index("--reward") + 1] = "legacy"
ABLATION_A2 = [{"0.998": "0.99", "0.98": "0.95", "v3_0_s1": "v3_0_short_s1"}.get(a, a) for a in RECIPE]   # v3 reward


def test_recipe_command_lines_parse():
    v3, a = parse(RECIPE), parse(ABLATION_A)
    assert (v3.gamma, v3.gae_lambda, v3.reward, a.gamma, a.gae_lambda, a.reward) == (0.998, 0.98, "v3", 0.99, 0.95, "legacy")
    assert v3.n_envs * v3.n_steps % v3.batch_size == 0 and v3.schedule_steps == 30_000_000
    assert {k for k in vars(v3) if vars(v3)[k] != vars(a)[k]} == {"gamma", "gae_lambda", "reward", "run_name"}
    a2 = parse(ABLATION_A2)
    assert (a2.gamma, a2.gae_lambda, a2.reward, a2.run_name) == (0.99, 0.95, "v3", "v3_0_short_s1")
    assert {k for k in vars(v3) if vars(v3)[k] != vars(a2)[k]} == {"gamma", "gae_lambda", "run_name"}


V31 = [*ABLATION_A2, "--hand-cap", "32"]                                 # v3.1 build plan 4: A2 + v31 + hand_cap 32
V31[V31.index("--policy") + 1] = "v31"
V31[V31.index("v3_0_short_s1")] = "v3_1_s1"


def test_v31_recipe_is_a2_with_the_policy_and_hand_cap():
    a2, v31 = vars(parse(ABLATION_A2)), vars(parse(V31))
    assert (v31["policy"], v31["hand_cap"], v31["run_name"]) == ("v31", 32, "v3_1_s1")
    assert {k for k in a2.keys() | v31.keys() if a2.get(k) != v31.get(k)} == {"policy", "hand_cap", "run_name"}


# v3.1 tests L and S (notes/decisions/v3/v31_tests/hypothesis.md): V31 plus one flag, run v3_1L_sK / v3_1S_sK
V31L = [{"v3_1_s1": "v3_1L_s1"}.get(a, a) for a in V31] + ["--v31-latent-norm"]
V31S = [{"v3_1_s1": "v3_1S_s1"}.get(a, a) for a in V31] + ["--v31-shop-direct"]


@pytest.mark.parametrize("arm, flag, run", [(V31L, "v31_latent_norm", "v3_1L_s1"), (V31S, "v31_shop_direct", "v3_1S_s1")])
def test_v31_arm_recipes_are_v31_with_one_flag(arm, flag, run):
    v31, a = vars(parse(V31)), vars(parse(arm))
    assert (a[flag], a["run_name"]) == (True, run)
    assert {k for k in v31.keys() | a.keys() if v31.get(k) != a.get(k)} == {flag, "run_name"}
    assert tpb.policy_kwargs_of(parse(arm)) == {tpb.V31_OPTIONS[flag]: True}


@pytest.mark.parametrize("flag", ["--v31-latent-norm", "--v31-shop-direct"])
@pytest.mark.parametrize("policy", [[], ["--policy", "v3"]])
def test_v31_arm_flags_need_policy_v31(flag, policy, capsys):
    base = ["--native", "--discard-menu", "--shop-actions", "--seed-in-prefix", "--obs-version", "v3", "--actions", "2304",
            "--n-envs", "2", "--n-steps", "64", "--batch-size", "64"]
    with pytest.raises(SystemExit):
        parse([*base, *policy, flag])
    assert f"{flag} need --policy v31" in capsys.readouterr().err


@pytest.mark.parametrize("argv, match", [
    (["--policy", "v31"], "--policy v31 reads obs v3 with --hand-cap 32"),
    (["--policy", "v31", "--hand-cap", "8"], "--policy v31 reads obs v3 with --hand-cap 32"),
    (["--policy", "v31", "--hand-cap", "32", "--obs-version", "v2"], "--policy v31 reads obs v3 with --hand-cap 32"),
    (["--policy", "v3", "--hand-cap", "32"], "--policy v3 reads obs v3 with --hand-cap 8"),
    (["--hand-cap", "32"], "need --policy v3"),
    (["--policy", "v31", "--hand-cap", "16"], "invalid choice: '16' (choose from '8', '32')"),
])
def test_hand_cap_refusals(argv, match, capsys):
    base = ["--native", "--discard-menu", "--shop-actions", "--seed-in-prefix", "--obs-version", "v3", "--actions", "2304",
            "--n-envs", "2", "--n-steps", "64", "--batch-size", "64"]
    with pytest.raises(SystemExit):
        parse([*base, *argv])
    assert match in capsys.readouterr().err


HAS_HAND_CAP = "hand_cap" in __import__("inspect").signature(NativeVecEnv.__init__).parameters
NEEDS_HAND_CAP = pytest.mark.skipif(not HAS_HAND_CAP, reason="NativeVecEnv has no hand_cap (v3.1 Track N not merged)")


def v31_argv() -> list[str]:
    """BASE on obs v3 with --policy v31 --hand-cap 32 (the short-run flags of the v3 tests)."""
    argv = [a if a != "v2" else "v3" for a in BASE]
    argv[argv.index("--actions") + 1] = str(V.ACTIONS_V3)
    argv[argv.index("--policy") + 1] = "v31"
    return [*argv, "--hand-cap", "32"]


@pytest.mark.skipif(HAS_HAND_CAP, reason="this NativeVecEnv has hand_cap (Track N merged)")
def test_hand_cap_refused_loudly_without_the_native_argument():
    with pytest.raises(SystemExit, match="no hand_cap argument"):
        tpb.native_vec_env(parse([*v31_argv(), "--n-steps", "32"]), "X")


@NEEDS_HAND_CAP
def test_a1_fresh_v31_trains_saves_and_reloads(monkeypatch, tmp_path):
    """T1: a fresh --policy v31 --hand-cap 32 run builds V31Policy on the hand_cap 32 env, records both in the
    manifest and its effective check, and its final.zip loads in a fresh process with only scripts/ on sys.path."""
    run_main(monkeypatch, tmp_path, [*v31_argv(), "--n-steps", "64", "--timesteps", "128", "--run-name", "v31a1"])
    out = run_folder(tmp_path, "v31a1")
    man = json.loads((out / "manifest.json").read_text())
    eff = man["effective"]["v3"]
    assert (eff["policy"], eff["hand_cap"], eff["net_arch"]) == ("V31Policy", 32, {"pi": [256, 256], "vf": [256, 256]})
    assert (man["args"]["policy"], man["args"]["hand_cap"], man["v3"]["policy"]) == ("v31", 32, "V31Policy")
    assert set(man["v3"]["module_sha256"]) == {"v3_policy", "v31_policy", "v3_train"}
    load = ("import sys; sys.path.insert(0, sys.argv[1]); from sb3_contrib import MaskablePPO; "
            "m = MaskablePPO.load(sys.argv[2], device='cpu'); "
            "print(type(m.policy).__name__, m.observation_space['hand_card'].shape[0], 'hand_refs' in m.observation_space.spaces)")
    got = subprocess.run([sys.executable, "-c", load, str(ROOT / "scripts"), str(out / "final.zip")], capture_output=True,
                         text=True, check=True).stdout.split()
    assert got[-3:] == ["V31Policy", "32", "True"]


@NEEDS_HAND_CAP
def test_resume_of_a_v31_run_as_a_v3_run_is_refused_before_any_write(monkeypatch, tmp_path, capsys):
    run_main(monkeypatch, tmp_path, [*v31_argv(), "--n-steps", "32", "--timesteps", "64", "--run-name", "v31r"])
    out = run_folder(tmp_path, "v31r")
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    argv = [*v31_argv(), "--n-steps", "32", "--timesteps", "128", "--run-name", "v31r", "--resume",
            str(out / "ckpt/ppo_64_steps.zip")]
    cap = argv.index("--hand-cap")                           # by position: "32" is also --n-steps' value
    argv = [{"v31": "v3"}.get(a, a) for a in argv[:cap] + argv[cap + 2:]]
    with pytest.raises(SystemExit):                          # --policy v3, hand_cap 8 by absence: V3Policy's recipe
        run_main(monkeypatch, tmp_path, argv)
    err = capsys.readouterr().err
    assert "flags differ from the first launch" in err and "'hand_cap': (32, None)" in err and "'policy': ('v31', 'v3')" in err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


@NEEDS_HAND_CAP
@pytest.mark.parametrize("flag, kwarg", [("--v31-latent-norm", "latent_norm"), ("--v31-shop-direct", "shop_direct")])
def test_v31_arm_trains_records_reloads_and_refuses_a_flagless_resume(monkeypatch, tmp_path, capsys, flag, kwarg):
    """Arms L and S: the flag reaches V31Policy, the manifest's args and effective check; final.zip loads in a fresh
    process with the option on (its kwargs are saved in the zip); a --resume without the flag is refused before any
    write."""
    run_main(monkeypatch, tmp_path, [*v31_argv(), flag, "--n-steps", "32", "--timesteps", "64", "--run-name", "arm"])
    out = run_folder(tmp_path, "arm")
    man = json.loads((out / "manifest.json").read_text())
    other = ({"latent_norm", "shop_direct"} - {kwarg}).pop()
    assert man["args"][flag[2:].replace("-", "_")] is True
    assert (man["effective"]["v3"][kwarg], man["effective"]["v3"][other]) == (True, False)
    load = ("import sys; sys.path.insert(0, sys.argv[1]); from sb3_contrib import MaskablePPO; "
            "m = MaskablePPO.load(sys.argv[2], device='cpu'); "
            f"print(type(m.policy).__name__, m.policy.{kwarg}, m.policy.{other}, m.policy_kwargs)")
    got = subprocess.run([sys.executable, "-c", load, str(ROOT / "scripts"), str(out / "final.zip")], capture_output=True,
                         text=True, check=True).stdout
    assert got.split()[:3] == ["V31Policy", "True", "False"]
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [*v31_argv(), "--n-steps", "32", "--timesteps", "128", "--run-name", "arm",
                                         "--resume", str(out / "ckpt/ppo_64_steps.zip")])
    assert f"'{flag[2:].replace('-', '_')}': (True, None)" in capsys.readouterr().err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


def test_resume_of_a_v3_run_without_policy_v3_is_refused(monkeypatch, tmp_path, capsys):
    run_main(monkeypatch, tmp_path, [*BASE, "--n-steps", "32", "--timesteps", "64", "--run-name", "nv"])
    out = run_folder(tmp_path, "nv")
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, ["--native", "--discard-menu", "--shop-actions", "--obs-version", "v2", "--actions",
                                         "640", "--n-envs", "2", "--seed-in-prefix", "--seed", "7", "--joker-layer", "ao1",
                                         "--run-name", "nv", "--timesteps", "128", "--resume",
                                         str(out / "ckpt/ppo_64_steps.zip")])
    assert "launched with --policy v3" in capsys.readouterr().err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


def test_schedules_follow_num_timesteps():
    s = v3t.Schedules(lr=3e-4, lr_kind="linear", lr_final=3e-5, ent=0.03, ent_kind="linear", ent_final=0.005, steps=1000)
    assert [s.lr_at(t) for t in (0, 500, 1000, 5000)] == pytest.approx([3e-4, 1.65e-4, 3e-5, 3e-5])
    assert s.ent_at(500) == pytest.approx(0.0175)
    c = v3t.Schedules(lr=1.0, lr_kind="cosine", lr_final=0.0, ent=0.1, ent_kind="constant", ent_final=None, steps=100)
    assert (c.lr_at(0), c.lr_at(50), c.lr_at(100), c.ent_at(70)) == pytest.approx((1.0, 0.5, 0.0, 0.1))


def test_stop_deadline_is_the_next_occurrence():
    from datetime import datetime
    now = datetime(2026, 12, 20, 23, 5)
    assert datetime.fromtimestamp(v3t.stop_deadline("07:30", now)) == datetime(2026, 12, 21, 7, 30)
    assert datetime.fromtimestamp(v3t.stop_deadline("23:30", now)) == datetime(2026, 12, 20, 23, 30)


def test_effective_mismatch_stops():
    from sb3_contrib import MaskablePPO
    args = parse([*BASE, "--n-steps", "32"])
    rec = v3t.RecordingNativeVecEnv(["EFF0", "EFF1"], **ENV)
    try:
        model = MaskablePPO(V3Policy, rec, n_steps=32, batch_size=64, n_epochs=2, gamma=0.99, gae_lambda=0.98, device="cpu")
        with pytest.raises(SystemExit, match="gamma"):
            tpb.check_effective_v3(model, args, v3t.schedules_of(args))
    finally:
        rec.close()


# --------------------------------------------------------------------------- the recorder's replay, AO1 swaps included

def test_replay_restores_a_game_with_scripted_swaps(episode_setter, obs):
    """A greedy scripted player (best menu hand, buys shop jokers) until a shop holding two jokers; one scripted
    SwapJokersLeft there (what AO1 plays), a few more moves, then a fresh vector replays the record exactly."""
    import joker_order_layer as jol
    rec = v3t.RecordingNativeVecEnv(["AOP0"], **obs["env"])
    o = rec.reset()
    swapped = False
    while not swapped:
        assert rec._vec.episode_count(0) <= 20, "no shop with two jokers in 20 greedy games"
        m, types = rec.action_masks()[0], rec._vec.table_types_one(0)
        a = None
        if rec.phase_of(0) == "shop":
            d = jol.snapshot_of(rec, 0)
            if len(d["areas"]["jokers"]) >= 2:
                (idx,) = [x for x, (t, e, _) in enumerate(rec.table_of(0)) if t == jor.SWAP_LEFT and e == 1]
                rec.step_one_scripted(0, idx, int(d["areas"]["jokers"][1]["sort_id"]))
                swapped = True
                continue
            a = next((int(i) for i in np.flatnonzero(m) if types[i] == 8
                      and str(d["areas"]["shop_jokers"][rec.table_of(0)[i][1]]["center"]).startswith("j_")), None)
        if a is None:
            legal = np.flatnonzero(m)
            a = int(legal[np.argmax(o["menu"][0][legal])])
        o, _r, done, _ = rec.step(np.array([a]))
    deal = rec.game_seed_of(0)
    for _ in range(3):
        legal = np.flatnonzero(rec.action_masks()[0])
        o, _r, done, _ = rec.step(np.array([int(legal[0])]))
    assert not done[0] and rec.game_seed_of(0) == deal
    record = rec.env_record(0)
    assert sum(isinstance(m, list) for m in record["moves"]) == 1 and len(record["moves"]) > 10
    fresh = v3t.RecordingNativeVecEnv(["AOP0"], **obs["env"])
    got = fresh.replay(0, record)
    assert fresh.env_record(0) == record
    assert v3t.digest(got) == v3t.digest({k: v[0] for k, v in o.items()})
    with pytest.raises(SystemExit, match="hash"):
        v3t.RecordingNativeVecEnv(["AOP0"], **obs["env"]).replay(0, {**record, "hash": "0"})
    rec.close()
    fresh.close()


def test_replay_restores_the_v3_episode_rules_mid_shop():
    """The v3 recipe's episode rules (v3 reward, visit cap 30): a greedy player beats blinds into a shop and takes
    three shop moves; a fresh vector replays the record with the credited slot, the visit counter and the table RNG
    equal, and both then pay the same rewards move for move (fix round 1: N4's short run never reaches a shop)."""
    if not (HAS_SETTER and has_obs_v3()):
        pytest.skip("needs S0's obs v3 module with set_episode_count")
    env = {**env_of("v3"), "reward_mode": "v3", "shop_visit_cap": 30}
    rec = v3t.RecordingNativeVecEnv(["V3RP"], **env)
    o = rec.reset()
    shop_moves = 0
    run = lambda e: json.loads(e._vec.wrapper_state_json(0))["wrapper"]["run"]   # noqa: E731
    while shop_moves < 3:
        assert rec._vec.episode_count(0) <= 20, "no shop in 20 greedy games"
        m, types = rec.action_masks()[0], rec._vec.table_types_one(0)
        legal = np.flatnonzero(m)
        if rec.phase_of(0) == "shop":
            stay = [int(i) for i in legal if types[i] != 6]      # anything but NextRound
            a = stay[0] if stay else int(legal[0])
            shop_moves += bool(stay)
        else:
            a = int(legal[np.argmax(o["menu"][0][legal])])
        o, _r, done, _ = rec.step(np.array([a]))
    r0 = run(rec)
    assert r0["credited_slot"] > 0 and r0["visit_actions"] >= 3, r0
    record = rec.env_record(0)
    fresh = v3t.RecordingNativeVecEnv(["V3RP"], **env)
    got = fresh.replay(0, record)
    assert fresh.env_record(0) == record and run(fresh) == r0
    assert v3t.digest(got) == v3t.digest({k: v[0] for k, v in o.items()})
    for _ in range(40):
        legal = np.flatnonzero(rec.action_masks()[0])
        assert np.array_equal(legal, np.flatnonzero(fresh.action_masks()[0]))
        a = np.array([int(legal[len(legal) // 2])])
        (_, r1, d1, _), (_, r2, d2, _) = rec.step(a), fresh.step(a)
        assert (r1[0], d1[0]) == (r2[0], d2[0]) and run(rec) == run(fresh)
    rec.close()
    fresh.close()


# --------------------------------------------------------------------------- A1: fresh training builds and updates V3Policy

def test_a1_fresh_v3_trains_saves_and_reloads(monkeypatch, tmp_path, obs):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import VecNormalize

    import joker_order_layer as jol
    run_main(monkeypatch, tmp_path, [*obs["argv"], "--n-steps", "64", "--timesteps", "128", "--run-name", "a1"])
    out = run_folder(tmp_path, "a1")
    man = json.loads((out / "manifest.json").read_text())
    eff = man["effective"]["v3"]
    assert eff["policy"] == "V3Policy" and eff["gae_lambda"] == 0.98 and eff["gamma"] == 0.998
    assert eff["joker_layer"] == "ao1" and eff["norm_reward"] == [False, True, 10.0, 0.998]
    assert [json.loads(r)["deal"] for r in open(out / "deals.jsonl")][:2] == ["TRAIN7x0_0", "TRAIN7x1_0"]
    load = ("import sys; sys.path.insert(0, sys.argv[1]); from sb3_contrib import MaskablePPO; "
            "print(type(MaskablePPO.load(sys.argv[2], device='cpu').policy).__name__)")
    got = subprocess.run([sys.executable, "-c", load, str(ROOT / "scripts"), str(out / "final.zip")], capture_output=True,
                         text=True, check=True).stdout.split()
    assert got[-1] == "V3Policy"                             # a fresh process: only scripts/ on sys.path

    # one update on the trainer's stack changes the actor, the shop head and the critic
    rec = v3t.RecordingNativeVecEnv(["A1X0", "A1X1"], **obs["env"])
    env = VecNormalize(jol.JokerOrderLayer(rec, "ao1"), norm_obs=False, norm_reward=True, clip_reward=10.0, gamma=0.998)
    model = MaskablePPO(V3Policy, env, n_steps=128, batch_size=64, n_epochs=2, gamma=0.998, gae_lambda=0.98, seed=3,
                        device="cpu")
    rec._reset_seeds()
    before = {k: v.clone() for k, v in model.policy.state_dict().items()}
    model.learn(256)
    g = model.rollout_buffer.observations["global"].reshape(-1, 235)
    assert ((g[:, 3] > 0.5) | (g[:, 4] > 0.5)).any(), "the rollout needs shop steps for the shop-head check"
    after = model.policy.state_dict()
    changed = {k for k in before if not th.equal(before[k], after[k])}
    for name in ("mlp_extractor.policy_net.1.weight", "action_net.weight", "shop_out.weight", "shop_row.weight",
                 "mlp_extractor.value_net.1.weight", "value_net.weight", "vf_features_extractor.vf_shop_row.weight"):
        assert name in changed, name
    model.save(tmp_path / "a1x")
    again = MaskablePPO.load(tmp_path / "a1x.zip", device="cpu")
    fixed = {k: th.as_tensor(v[:16]) for k, v in model.rollout_buffer.observations.items()}   # flattened by train()
    masks = th.as_tensor(model.rollout_buffer.action_masks[:16]).bool()
    with th.no_grad():
        for pol in (model.policy, again.policy):
            pol.set_training_mode(False)
        a1 = model.policy._predict(fixed, deterministic=True, action_masks=masks)
        a2 = again.policy._predict(fixed, deterministic=True, action_masks=masks)
        assert th.equal(a1, a2) and th.equal(model.policy.predict_values(fixed), again.policy.predict_values(fixed))
    env.close()


def test_resume_with_a_changed_fixed_flag_is_refused_before_any_write(monkeypatch, tmp_path, capsys):
    run_main(monkeypatch, tmp_path, [*BASE, "--n-steps", "32", "--timesteps", "64", "--run-name", "fx"])
    out = run_folder(tmp_path, "fx")
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    (ckpt,) = list((out / "ckpt").glob("ppo_64_steps.zip"))
    argv = [*BASE, "--n-steps", "32", "--timesteps", "128", "--run-name", "fx", "--resume", str(ckpt)]
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [a if a != "0.998" else "0.99" for a in argv])
    err = capsys.readouterr().err
    assert "flags differ from the first launch" in err and "'gamma': (0.998, 0.99)" in err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


# --------------------------------------------------------------------------- N4: interrupted + resumed == straight

def deal_rows(out: Path) -> list[tuple]:
    return [(r["env"], r["deal"]) for r in map(json.loads, open(out / "deals.jsonl")) if r["event"] != "resume"]


def test_n4_stop_and_resume_equals_straight(monkeypatch, tmp_path, episode_setter, obs):
    n4_stop_and_resume(monkeypatch, tmp_path, obs["argv"])


S3_ARGS = ["--reward", "v3", "--shop-visit-cap", "30"]


def test_n4_with_the_v3_episode_rules(monkeypatch, tmp_path):
    """N4 with the S3 flags of the v3.0 recipe (v3 reward, visit cap 30, max_steps 1000; fix round 1, non-blocker 5).
    Its live games are still in Ante 1's first blind at the stop (credited slot and visit counter 0, measured), so
    test_replay_restores_the_v3_episode_rules_mid_shop checks those fields through a replay."""
    if not (HAS_SETTER and has_obs_v3()):
        pytest.skip("needs S0's obs v3 module with set_episode_count")
    argv = [a if a != "v2" else "v3" for a in BASE]
    argv[argv.index("--actions") + 1] = str(env_of("v3")["actions"])
    B = n4_stop_and_resume(monkeypatch, tmp_path, [*argv, *S3_ARGS])
    eff = json.loads((B / "manifest.json").read_text())["recoveries"][-1]["effective"]["v3"]
    assert eff["reward_mode"] == ["v3", "v3"] and eff["shop_visit_cap"] == [30, 30] and eff["max_steps"] == [1000, 1000]


@NEEDS_HAND_CAP
def test_n4_v31_with_the_v3_episode_rules(monkeypatch, tmp_path):
    """T1: N4 (interrupted + resumed == straight) for --policy v31 --hand-cap 32 with the recipe's episode rules."""
    if not HAS_SETTER:
        pytest.skip("needs S0's obs v3 module with set_episode_count")
    B = n4_stop_and_resume(monkeypatch, tmp_path, [*v31_argv(), *S3_ARGS])
    eff = json.loads((B / "manifest.json").read_text())["recoveries"][-1]["effective"]["v3"]
    assert (eff["policy"], eff["hand_cap"]) == ("V31Policy", 32)


def n4_stop_and_resume(monkeypatch, tmp_path, argv: list[str]) -> Path:
    """Run A straight through 768 steps; run B stops at the 512 boundary and resumes: bundles, deals, weights and live
    games equal. Returns B's run folder."""
    obs = {"argv": argv}
    n = ["--n-steps", "128"]                                       # rollout 256, 4 gradient steps per update
    run_main(monkeypatch, tmp_path, [*obs["argv"], *n, "--timesteps", "768", "--run-name", "A"])
    calls = []
    monkeypatch.setattr(v3t, "deadline_passed", lambda d: calls.append(d) or len(calls) >= 3)   # boundary 512
    run_main(monkeypatch, tmp_path, [*obs["argv"], *n, "--timesteps", "768", "--run-name", "B", "--stop-at", "07:30"])
    A, B = run_folder(tmp_path, "A"), run_folder(tmp_path, "B")
    assert not (B / "final.zip").exists() and (B / "ckpt/ppo_512_steps.zip").exists()
    assert not (B / "ckpt/ppo_768_steps.zip").exists()
    rows_b1 = deal_rows(B)

    # the boundary at 512: the straight run's bundle equals the stopped run's
    a, b = (v3t.load_bundle(d / "ckpt/ppo_512_steps.zip") for d in (A, B))
    assert a["envs"] == b["envs"] and any(e["moves"] for e in a["envs"])            # live games, mid-game
    for k in ("obs_sha256", "masks_sha256", "num_timesteps", "lr", "ent_coef", "schedules"):
        assert a[k] == b[k], k
    assert np.array_equal(a["last_episode_starts"], b["last_episode_starts"])
    assert np.array_equal(a["vecnorm"]["returns"], b["vecnorm"]["returns"])
    # not vacuous: rewards reached the statistics (the v3 reward pays 0 per step, so its live returns may all be 0)
    v3_reward = "--reward" in argv and argv[argv.index("--reward") + 1] == "v3"
    assert a["vecnorm"]["returns"].any() or (v3_reward and np.any(a["vecnorm"]["ret_rms"].var > 0))
    assert (a["vecnorm"]["ret_rms"].mean, a["vecnorm"]["ret_rms"].var, a["vecnorm"]["ret_rms"].count) == \
           (b["vecnorm"]["ret_rms"].mean, b["vecnorm"]["ret_rms"].var, b["vecnorm"]["ret_rms"].count)
    assert th.equal(a["rng"]["torch"], b["rng"]["torch"]) and str(a["rng"]["numpy"]) == str(b["rng"]["numpy"])
    assert a["joker_layer"] == b["joker_layer"]
    assert_tensors_equal(zip_params(A / "ckpt/ppo_512_steps.zip"), zip_params(B / "ckpt/ppo_512_steps.zip"), "512")

    monkeypatch.setattr(v3t, "deadline_passed", lambda d: False)
    run_main(monkeypatch, tmp_path, [*obs["argv"], *n, "--timesteps", "768", "--run-name", "B", "--resume",
                                     str(B / "ckpt/ppo_512_steps.zip")])
    resumed = [r for r in map(json.loads, open(B / "deals.jsonl")) if r["event"] == "resume"]
    assert [(r["env"], r["deal"]) for r in resumed] == [(i, e["deal"]) for i, e in enumerate(b["envs"])]
    rows_b = deal_rows(B)
    assert len(rows_b) > len(rows_b1) > 2, "each segment must start at least one new deal"
    assert rows_b == deal_rows(A)
    assert len({d for _, d in rows_b}) == len(rows_b), "a deal was played twice"

    # after update 3: identical weights, optimizer (lr included), ent_coef, VecNormalize and live games
    assert_tensors_equal(zip_params(A / "final.zip"), zip_params(B / "final.zip"), "final")
    fa, fb = (v3t.load_bundle(d / "ckpt/ppo_768_steps.zip") for d in (A, B))
    assert fa["envs"] == fb["envs"] and fa["obs_sha256"] == fb["obs_sha256"]
    assert np.array_equal(fa["vecnorm"]["returns"], fb["vecnorm"]["returns"])
    assert fa["vecnorm"]["ret_rms"].var == fb["vecnorm"]["ret_rms"].var
    man = json.loads((B / "manifest.json").read_text())
    assert man["recoveries"][-1]["effective"]["v3"]["num_timesteps"] == 512
    return B


# --------------------------------------------------------------------------- the Mac speed gate's number (fix1, 6)
def test_windowed_throughput_logged_every_rollout_after_the_first():
    """time/steps_per_second_window (steps since the previous rollout end / seconds) is logged at every rollout end
    after the process's first, whether or not an episode ended; time/steps_per_second is cumulative from the process
    start and, after a resume, counts the earlier segments' steps, so the A6 gate reads the windowed one."""
    import time
    from types import SimpleNamespace
    logged: list[dict] = []
    cb = tpb.stats_callback()
    cb.model = SimpleNamespace(logger=SimpleNamespace(record=lambda k, v: logged[-1].__setitem__(k, v)),
                               policy=SimpleNamespace(), num_timesteps=0)
    for k, steps in enumerate((512_000, 520_192, 528_384)):      # a resumed run: num_timesteps starts high
        logged.append({})
        cb.num_timesteps = steps
        time.sleep(0.01)
        cb._on_rollout_end()  # noqa: SLF001
    assert "time/steps_per_second_window" not in logged[0]
    for row in logged[1:]:
        assert 0 < row["time/steps_per_second_window"] < 8192 / 0.01
        assert row["time/steps_per_second"] > row["time/steps_per_second_window"]


# ------------------------------------------- --resume-new-schedule (notes/decisions/v3/resume_new_schedule.md)

def const_argv(lr: str, ent: str) -> list[str]:
    """BASE with constant lr and entropy schedules at these values, so the lr a post-resume update used is a literal."""
    drop = {"--lr", "--lr-schedule", "--lr-final", "--ent-coef", "--ent-schedule", "--ent-final", "--schedule-steps"}
    out, it = [], iter(BASE)
    for a in it:
        if a in drop:
            next(it)                                         # each dropped flag takes exactly one value
            continue
        out.append(a)
    return [*out, "--lr", lr, "--ent-coef", ent]


def optimizer_lr(zip_path: Path) -> float:
    """The lr the last train() wrote into the optimizer (SB3 sets it from lr_schedule at every update)."""
    return zip_params(zip_path)["optimizer"]["param_groups"][0]["lr"]


def test_resume_new_schedule_trains_with_the_new_lr_and_records_it(monkeypatch, tmp_path, episode_setter, capsys):
    """A run trained at lr 3e-4 / ent 0.03, stopped, then resumed with --resume-new-schedule at lr 1e-4 / ent 0.005:
    the post-resume update runs at the new values, the manifest records the change, and the next night's plain
    --resume of the same flags continues without a second entry."""
    old, new = const_argv("3e-4", "0.03"), const_argv("1e-4", "0.005")
    n = ["--n-steps", "128"]                                 # rollout 2 x 128 = 256: one update per 256 steps
    run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "512", "--run-name", "ns"])
    out = run_folder(tmp_path, "ns")
    ckpt = out / "ckpt/ppo_512_steps.zip"
    assert optimizer_lr(ckpt) == pytest.approx(3e-4) and zip_params(ckpt)["ent_coef"] == pytest.approx(0.03)

    run_main(monkeypatch, tmp_path, [*new, *n, "--timesteps", "768", "--run-name", "ns", "--resume", str(ckpt),
                                     "--resume-new-schedule"])
    assert "--resume-new-schedule at step 512: lr 0.0003 -> 0.0001, ent 0.03 -> 0.005" in capsys.readouterr().out
    final = zip_params(out / "final.zip")
    assert final["num_timesteps"] == 768
    assert final["optimizer"]["param_groups"][0]["lr"] == pytest.approx(1e-4)
    assert final["ent_coef"] == pytest.approx(0.005)
    man = json.loads((out / "manifest.json").read_text())
    (change,) = man["schedule_changes"]
    assert change["at_step"] == 512 and change["checkpoint"] == str(ckpt)
    assert (change["from"]["lr"], change["from"]["ent"]) == pytest.approx((3e-4, 0.03))
    assert (change["to"]["lr"], change["to"]["ent"]) == pytest.approx((1e-4, 0.005))
    assert "--resume-new-schedule" in change["command"] and change["utc"].endswith("Z")
    eff = man["recoveries"][-1]["effective"]["v3"]           # the checked values, after the schedules are applied
    assert (eff["learning_rate"], eff["ent_coef"]) == pytest.approx((1e-4, 0.005))
    assert man["args"]["lr"] == pytest.approx(3e-4), "the first launch's record is kept as it was"

    # the old flags no longer resume this run: after a change the bundle, not the first launch, is the reference
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "1024", "--run-name", "ns",
                                         "--resume", str(out / "ckpt/ppo_768_steps.zip")])
    assert "are not this command's" in capsys.readouterr().err

    # the night after: a plain --resume with the new flags continues against the bundle, and records no second change
    run_main(monkeypatch, tmp_path, [*new, *n, "--timesteps", "1024", "--run-name", "ns",
                                     "--resume", str(out / "ckpt/ppo_768_steps.zip")])
    man = json.loads((out / "manifest.json").read_text())
    assert len(man["schedule_changes"]) == 1
    assert zip_params(out / "final.zip")["num_timesteps"] == 1024
    assert optimizer_lr(out / "final.zip") == pytest.approx(1e-4)


def test_resume_new_schedule_refusals_happen_before_any_write(monkeypatch, tmp_path, capsys):
    """Without the flag a changed lr is still refused, and with it a command that changes nothing is refused too;
    neither attempt writes a byte into the run folder."""
    run_main(monkeypatch, tmp_path, [*const_argv("3e-4", "0.03"), "--n-steps", "32", "--timesteps", "64",
                                     "--run-name", "nf"])
    out = run_folder(tmp_path, "nf")
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    ckpt = str(out / "ckpt/ppo_64_steps.zip")
    tail = ["--n-steps", "32", "--timesteps", "128", "--run-name", "nf", "--resume", ckpt]

    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [*const_argv("1e-4", "0.03"), *tail])
    err = capsys.readouterr().err
    assert "flags differ from the first launch" in err and "'lr': (0.0003, 0.0001)" in err
    assert "--resume-new-schedule continues under this command's schedule on purpose" in err

    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [*const_argv("3e-4", "0.03"), *tail, "--resume-new-schedule"])
    assert "are already the checkpoint's" in capsys.readouterr().err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


def test_resume_new_schedule_still_refuses_a_changed_gamma(monkeypatch, tmp_path, capsys):
    """The flag relaxes the seven schedule flags and nothing else: gamma is still checked against the first launch."""
    run_main(monkeypatch, tmp_path, [*const_argv("3e-4", "0.03"), "--n-steps", "32", "--timesteps", "64",
                                     "--run-name", "gm"])
    out = run_folder(tmp_path, "gm")
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    argv = [a if a != "0.998" else "0.99" for a in const_argv("1e-4", "0.03")]
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, [*argv, "--n-steps", "32", "--timesteps", "128", "--run-name", "gm",
                                         "--resume", str(out / "ckpt/ppo_64_steps.zip"), "--resume-new-schedule"])
    err = capsys.readouterr().err
    assert "flags differ from the first launch" in err and "'gamma': (0.998, 0.99)" in err
    assert "'lr'" not in err, "the schedule flags are left to the bundle check"
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files


def test_resume_new_schedule_refuses_a_silent_rewind_to_the_old_schedule(monkeypatch, tmp_path, episode_setter, capsys):
    """After a recorded change, a plain --resume of a checkpoint from BEFORE it, carrying the first launch's schedule
    flags, is refused: it would train the old schedule while schedule_changes claims the new one from that step on.
    The rewind itself stays possible with the flag, and it appends its own entry."""
    old, new = const_argv("3e-4", "0.03"), const_argv("1e-4", "0.005")
    n = ["--n-steps", "128"]
    run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "512", "--run-name", "rw"])
    out = run_folder(tmp_path, "rw")
    ckpt = str(out / "ckpt/ppo_512_steps.zip")
    run_main(monkeypatch, tmp_path, [*new, *n, "--timesteps", "768", "--run-name", "rw", "--resume", ckpt,
                                     "--resume-new-schedule"])
    files = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}

    with pytest.raises(SystemExit):                          # the supervisor's own argument list, from before the change
        run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "1024", "--run-name", "rw", "--resume", ckpt])
    err = capsys.readouterr().err
    assert "the run's schedule changed at step 512" in err and "'lr': 0.0003" in err
    assert "--resume-new-schedule" in err
    assert {p: p.read_bytes() for p in out.rglob("*") if p.is_file()} == files, "refused before anything is written"

    # going back to the old schedule on purpose: accepted with the flag, and recorded as its own change
    run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "768", "--run-name", "rw", "--resume", ckpt,
                                     "--resume-new-schedule"])
    one, two = json.loads((out / "manifest.json").read_text())["schedule_changes"]
    assert (one["at_step"], two["at_step"]) == (512, 512)
    assert (two["from"]["lr"], two["from"]["ent"]) == pytest.approx((1e-4, 0.005))
    assert (two["to"]["lr"], two["to"]["ent"]) == pytest.approx((3e-4, 0.03))
    assert optimizer_lr(out / "final.zip") == pytest.approx(3e-4)


def test_resume_new_schedule_restarts_the_changed_run_without_a_second_entry(monkeypatch, tmp_path, episode_setter,
                                                                            capsys):
    """A crash restart reuses the launch's whole argument list, the flag included (the supervisor's recipe_args). Once
    the change is recorded and the checkpoint carries it, the same command continues the run and records nothing
    more."""
    old, new = const_argv("3e-4", "0.03"), const_argv("1e-4", "0.005")
    n = ["--n-steps", "128"]
    run_main(monkeypatch, tmp_path, [*old, *n, "--timesteps", "512", "--run-name", "rs"])
    out = run_folder(tmp_path, "rs")
    argv = [*new, *n, "--run-name", "rs", "--resume-new-schedule"]
    run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "768", "--resume", str(out / "ckpt/ppo_512_steps.zip")])
    capsys.readouterr()

    run_main(monkeypatch, tmp_path, [*argv, "--timesteps", "1024", "--resume", str(out / "ckpt/ppo_768_steps.zip")])
    assert "already the run's schedule" in capsys.readouterr().out
    man = json.loads((out / "manifest.json").read_text())
    assert len(man["schedule_changes"]) == 1
    assert zip_params(out / "final.zip")["num_timesteps"] == 1024
    assert optimizer_lr(out / "final.zip") == pytest.approx(1e-4)
