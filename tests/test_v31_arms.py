"""V31Policy's two test options (notes/decisions/v3/v31_tests/hypothesis.md): latent_norm (arm L) and shop_direct (arm
S). Off, the policy equals the module the v3.1 job ran (commit 50fa836c) bit for bit, on fresh weights and on the job's
saved model. On, each builds, runs forward and backward on real hand_cap 32 observations, and trains its new layers.
The trainer side (flags, manifest, save and load, resume) is in test_v3_trainer.py.

Deals: the natural fixture of test_v31_policy_real.py (1095000).
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import gymnasium as gym  # noqa: E402
import torch as th  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from test_v31_policy_real import natural  # noqa: E402,F401  (fixture)
from v31_policy import V31Policy  # noqa: E402

th.set_num_threads(1)
BASE_COMMIT = "50fa836c"          # the code jobs/v31 ran (launch_log.tsv B7)
FINAL = Path.home() / "personal_projects/balatro_rl/jobs/v31/run/runs/jackdaw_0.2.3/v3_1_s1/final.zip"
SHOP, PACK = 3, 4


@pytest.fixture(scope="module")
def base_module(tmp_path_factory):
    """scripts/v31_policy.py as of BASE_COMMIT, imported under another name."""
    src = subprocess.run(["git", "show", f"{BASE_COMMIT}:scripts/v31_policy.py"], cwd=ROOT, capture_output=True, text=True,
                         check=True).stdout
    path = tmp_path_factory.mktemp("base") / "v31_policy_base.py"
    path.write_text(src)
    spec = importlib.util.spec_from_file_location("v31_policy_base", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(cls, space, seed: int = 0, **kw):
    th.manual_seed(seed)
    return cls(space, gym.spaces.Discrete(space["menu"].shape[0]), lambda _: 3e-4, **kw)


def batch(natural):
    space, obs, masks = natural
    return {k: th.as_tensor(v) for k, v in obs.items()}, th.as_tensor(masks)


def outputs(pol, obs, m):
    with th.no_grad():
        return pol.get_distribution(obs, m).distribution.logits, pol.predict_values(obs)


def wake(pol):
    """The heads' output layers start at zero, which hides everything behind them; give them weights."""
    with th.no_grad():
        pol.hand_head["out"].weight.normal_()
        pol.shop_head["out"].weight.normal_()
    return pol


def test_off_is_the_base_policy_bit_for_bit(natural, base_module):
    """Built with the options off (absent or False), the policy draws the same initial weights as the base module, has
    the same parameter names, and gives the same logits and values on the same weights."""
    obs, m = batch(natural)
    base = wake(build(base_module.V31Policy, natural[0]))
    for kw in ({}, {"latent_norm": False, "shop_direct": False}):
        new = build(V31Policy, natural[0], **kw)
        assert list(new.state_dict()) == list(base.state_dict())
        ref = build(base_module.V31Policy, natural[0])
        assert all(th.equal(a, b) for a, b in zip(new.state_dict().values(), ref.state_dict().values()))
        new.load_state_dict(base.state_dict())
        for a, b in zip(outputs(new, obs, m), outputs(base, obs, m)):
            assert th.equal(a, b)


@pytest.mark.skipif(not FINAL.exists(), reason=f"no {FINAL}")
def test_the_v31_final_loads_with_the_same_logits(natural, base_module):
    from sb3_contrib import MaskablePPO
    obs, m = batch(natural)
    model = MaskablePPO.load(str(FINAL), device="cpu")
    assert (model.policy.latent_norm, model.policy.shop_direct) == (False, False)
    base = build(base_module.V31Policy, model.observation_space)
    base.load_state_dict(model.policy.state_dict())
    for a, b in zip(outputs(model.policy, obs, m), outputs(base, obs, m)):
        assert th.equal(a, b)


@pytest.mark.parametrize("kw, new", [({"latent_norm": True}, ["latent_ln"]), ({"shop_direct": True}, ["shop_offer"])])
def test_on_builds_runs_and_trains_its_new_layers(natural, kw, new):
    """Forward and backward on 400 real decisions (hand play, shops, packs): finite logits on every legal action, mass
    only on legal actions, and a gradient into every new layer and into the shop head's ctx."""
    obs, m = batch(natural)
    pol = wake(build(V31Policy, natural[0], **kw))
    dist = pol.get_distribution(obs, m).distribution
    logits = dist.logits
    assert th.isfinite(logits[m]).all() and (dist.probs[~m] == 0).all()
    (logits[m].sum() + pol.predict_values(obs).sum()).backward()
    for name in new + ["shop_head.ctx"]:
        grads = [p.grad for n, p in pol.named_parameters() if n.startswith(name)]
        assert grads and all(g is not None and g.abs().sum() > 0 for g in grads), name


def test_shop_direct_reads_the_board_beside_the_latent(natural):
    """With the latent held fixed, a held joker row changes the shop logits only when shop_direct is on."""
    obs, m = batch(natural)
    space = natural[0]
    g = obs["global"]
    idx = th.nonzero(((g[:, SHOP] > 0.5) | (g[:, PACK] > 0.5)) & (obs["entity_counts"][:, 1] > 0)).squeeze(1)[:20]
    assert len(idx) > 0
    sub = {k: v[idx] for k, v in obs.items()}
    moved = {**sub, "joker": sub["joker"].clone()}
    moved["joker"][:, 0, 1:] += 0.5
    for on in (True, False):
        pol = wake(build(V31Policy, space, shop_direct=on))
        latent = th.randn(len(idx), pol.mlp_extractor.latent_dim_pi)
        z = []
        with th.no_grad():
            for o in (sub, moved):
                pol._menu = pol._bias_inputs(o)  # noqa: SLF001  (as get_distribution stashes it)
                z.append(pol._logits_from_latent(latent))  # noqa: SLF001
        assert (not th.equal(z[0], z[1])) == on
