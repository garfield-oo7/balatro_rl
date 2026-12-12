"""V3Policy on reference-stored shop rows (build plan 2.2, 2.6; acceptance check A1 and the compute requirement).

The env keys (S1) are not in this checkout's module yet, so everything but the last test runs on synthetic observations
with exactly the shapes and semantics of build plan 2.2: shop_base (64, 63), shop_cards (32, 15), shop_refs (2304, 4).
The packed policy is checked against a straightforward dense implementation that rebuilds every row.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest
import torch as th

pytest.importorskip("jackdaw")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import shop_head as sh  # noqa: E402
from shop_view import KEY, NCARDS, VALID  # noqa: E402
from slot_head import SlotHeadPolicy  # noqa: E402
import v3_shapes as V  # noqa: E402
from v3_policy import EMB, MENU_KEYS, REF_KEYS, VF_ROW, V3Policy, shop_rows  # noqa: E402

th.set_num_threads(1)
A, N_BASE, N_CARDS = 2304, 64, 32
BUYUSE = 62
HAND, SHOP, PACK = 1, 3, 4                      # obs["global"] phase indices


def box(*s):
    return gym.spaces.Box(-np.inf, np.inf, s, np.float32)


def ref_space(actions: int = A) -> gym.spaces.Dict:
    sp = {"global": box(235), "hand_card": box(8, 15), "joker": box(8, 15), "consumable": box(4, 7),
          "shop_item": box(10, 9), "pack_card": box(5, 15), "hand_summary": box(61), "v3": box(V.D_V3),
          "shop_base": box(N_BASE, 63), "shop_cards": box(N_CARDS, 15), "shop_refs": box(actions, 4),
          "entity_counts": gym.spaces.Box(0, np.array([8, 8, 4, 10, 5], np.float32), (5,), np.float32)}
    sp.update({k: box(actions) for k in MENU_KEYS})
    return gym.spaces.Dict(sp)


def decision(g: np.random.Generator, space: gym.spaces.Dict, phase: int, n_refs: int, actions: int = A) -> dict:
    """One observation. In shop/pack phases n_refs action indices get a ref: a random base row (some BuyAndUse, no
    targets), 0 to 3 distinct targets in hand order; n_refs = 0 is an empty shop phase. Hand play gets no refs."""
    o = {k: g.normal(size=s.shape).astype(np.float32) for k, s in space.spaces.items()}
    o["global"][:10] = 0.0
    o["global"][phase] = 1.0
    o["entity_counts"][:] = [g.integers(0, 9), g.integers(0, 9), g.integers(0, 5), g.integers(0, 11), g.integers(0, 6)]
    o["joker"][:, 0] = g.integers(0, 300, size=8) / 299.0
    o["shop_item"][:, 0] = g.integers(0, 300, size=10) / 299.0
    n_base, n_cards = int(g.integers(1, N_BASE + 1)), int(g.integers(1, 9))
    o["shop_base"][:, KEY] = g.integers(0, 300, size=N_BASE)
    o["shop_base"][:, NCARDS] = 0.0
    o["shop_base"][:, BUYUSE] = (g.random(N_BASE) < 0.2).astype(np.float32)
    o["shop_base"][n_base:] = 0.0
    o["shop_cards"][n_cards:] = 0.0
    refs = np.zeros((actions, 4), np.float32)
    for i in g.choice(actions, size=n_refs, replace=False):
        base = int(g.integers(1, n_base + 1))
        k = 0 if o["shop_base"][base - 1, BUYUSE] else int(g.integers(0, 4))
        refs[i] = [base, *sorted(g.choice(np.arange(1, n_cards + 1), size=min(k, n_cards), replace=False)), *[0] * (3 - min(k, n_cards))]
    o["shop_refs"] = refs
    return o


def batch(seed: int = 0, n: int = 24, actions: int = A, space=None) -> dict:
    """A mix of hand play, shop and pack decisions, with empty shops, a big pack and every target count."""
    g = np.random.default_rng(seed)
    space = space or ref_space(actions)
    plan = [(HAND, 0), (SHOP, 0), (PACK, 0), (SHOP, 1), (PACK, min(500, actions))] + [
        (int(g.choice([HAND, SHOP, PACK])), int(g.integers(0, 60))) for _ in range(n - 5)]
    obs = [decision(g, space, ph, refs if ph != HAND else 0, actions) for ph, refs in plan]
    out = {k: th.as_tensor(np.stack([o[k] for o in obs])) for k in obs[0]}
    out["shop_refs"][0, :3, 0] = 0.0                                 # hand play: no refs (zero by contract)
    return out


def randomize(pol: V3Policy, seed: int = 1) -> V3Policy:
    """Non-zero output layers, so the head and the slot head are not trivially zero."""
    th.manual_seed(seed)
    with th.no_grad():
        for p in [*pol.shop_out.parameters(), *pol.slot_head[-1].parameters()]:
            p.normal_(0.0, 0.5)
    return pol


def policy(actions: int = A) -> V3Policy:
    th.manual_seed(0)
    return randomize(V3Policy(ref_space(actions), gym.spaces.Discrete(actions), lambda _: 3e-4))


def raw_logits(pol: V3Policy, obs: dict) -> th.Tensor:
    """The actor's logits before masking (the path every distribution takes)."""
    latent = pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0])
    pol._menu = pol._bias_inputs(obs)
    return pol._logits_from_latent(latent)


def dense_rows(obs: dict) -> tuple[th.Tensor, th.Tensor]:
    """Every action index's 108-wide row (B, A, 108) and whether it is populated in a shop phase (B, A)."""
    refs = th.round(obs["shop_refs"]).long()
    pad = lambda x: th.cat([th.zeros_like(x[:, :1]), x], 1)  # noqa: E731
    bi = th.arange(refs.shape[0])[:, None]
    base = pad(obs["shop_base"])[bi, refs[..., 0]].clone()
    base[..., NCARDS] = (refs[..., 1:] > 0).sum(-1).to(base.dtype) / 5
    cards = [pad(obs["shop_cards"])[bi, refs[..., j]] for j in (1, 2, 3)]
    g = obs["global"]
    shop = (g[:, SHOP] > 0.5) | (g[:, PACK] > 0.5)
    return th.cat([base, *cards], -1), (refs[..., 0] > 0) & shop[:, None]


def dense_logits(pol: V3Policy, obs: dict) -> th.Tensor:
    latent = pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0])
    pol._menu = pol._bias_inputs(obs)
    pol._shop_obs = None
    base = SlotHeadPolicy._logits_from_latent(pol, latent)
    rows, pop = dense_rows(obs)
    z = pol.score_rows(rows, pol.shop_context(obs, latent).unsqueeze(1))
    g = obs["global"]
    shop = ((g[:, SHOP] > 0.5) | (g[:, PACK] > 0.5))[:, None]
    return th.where(pop, z, th.where(shop, th.full_like(z, sh.NEG), base))


# --------------------------------------------------------------------------- actor

def test_packed_rows_equal_the_dense_rebuild():
    obs = batch()
    b, a, rows = shop_rows(obs)
    full, pop = dense_rows(obs)
    assert th.equal(th.stack(th.nonzero(pop, as_tuple=True)), th.stack([b, a]))
    assert th.equal(rows, full[b, a]) and rows.shape[1] == 108
    n = th.round(obs["shop_refs"][b, a, 1:]) > 0
    assert set(n.sum(1).tolist()) == {0, 1, 2, 3}                  # every target count occurs
    assert ((rows[:, BUYUSE] > 0.5) & (n.sum(1) == 0)).any()        # BuyAndUse rows, no targets
    assert th.equal(rows[:, NCARDS], n.sum(1).float() / 5)
    absent = ~n[:, 2]                                               # an absent third target is a zero block
    assert (rows[absent, 63 + 30:] == 0).all()


def test_packed_logits_equal_the_dense_reference():
    pol, obs = policy(), batch()
    with th.no_grad():
        got, want = raw_logits(pol, obs), dense_logits(pol, obs)
    _, pop = dense_rows(obs)
    g = obs["global"]
    shop = (g[:, SHOP] > 0.5) | (g[:, PACK] > 0.5)
    assert th.allclose(got[pop], want[pop], rtol=0, atol=1e-6)
    assert (got[pop].abs() > 1e-3).any()                            # the head is not trivially zero
    off = shop[:, None] & ~pop
    assert (got[off] == sh.NEG).all()                               # every unpopulated index of a shop phase
    assert th.equal(got[~shop], want[~shop])                        # outside the shop: SlotHeadPolicy's logits, bit for bit
    assert shop.any() and (~shop).any() and (shop & ~pop.any(1)).any()   # the batch has empty shop phases too


def test_stray_refs_outside_the_shop_phases_are_ignored():
    pol, obs = policy(), batch()
    hand = obs["global"][:, HAND] > 0.5
    stray = {**obs, "shop_refs": obs["shop_refs"].clone()}
    stray["shop_refs"][hand, :5] = th.tensor([1.0, 1.0, 0.0, 0.0])
    with th.no_grad():
        assert th.equal(raw_logits(pol, stray), raw_logits(pol, obs))
        assert th.equal(pol.predict_values(stray), pol.predict_values(obs))


def test_the_actor_trunk_and_the_critic_do_not_flatten_the_shop_row_keys():
    pol = policy()
    sp = ref_space().spaces
    flat_pi = sum(int(np.prod(s.shape)) for k, s in sp.items() if k not in REF_KEYS)
    assert pol.features_dim == flat_pi
    flat_vf = sum(int(np.prod(s.shape)) for k, s in sp.items() if k not in REF_KEYS and k not in MENU_KEYS)
    assert pol.vf_features_extractor.features_dim == flat_vf + 2 * VF_ROW + EMB
    assert pol.reference and not pol.swaps and pol.shop_row.in_features == 107 + EMB
    assert pol.vf_features_extractor.vf_shop_row.in_features == 107 + EMB


def test_extract_features_preprocesses_once_for_both_extractors(monkeypatch):
    pol, obs = policy(), batch(n=6)
    seen = []
    for ext in (pol.pi_features_extractor, pol.vf_features_extractor):
        fwd = ext.forward
        monkeypatch.setattr(ext, "forward", lambda o, fwd=fwd: (seen.append(o), fwd(o))[1])
    import v3_policy
    calls = []
    real = v3_policy.preprocess_obs
    monkeypatch.setattr(v3_policy, "preprocess_obs", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    with th.no_grad():
        pol.forward(obs)
    assert len(calls) == 1 and len(seen) == 2 and seen[0] is seen[1]
    assert seen[0]["shop_refs"] is obs["shop_refs"]                 # float32: SB3's preprocessing copies nothing


# --------------------------------------------------------------------------- critic

def test_critic_pooling_equals_dense_masked_pooling():
    pol, obs = policy(), batch()
    ext = pol.vf_features_extractor.double()
    o = {k: v.double() for k, v in obs.items()}
    got = ext(o)
    rows, pop = dense_rows(o)
    key = th.round(rows[..., KEY]).long().clamp(0, ext.n_keys)
    h = th.nn.functional.silu(ext.vf_shop_row(th.cat([rows[..., :KEY], rows[..., KEY + 1:], ext.vf_key_emb(key)], -1)))
    m = pop.unsqueeze(-1)
    total = (h * m).sum(1)
    top = th.where(m.any(1), h.masked_fill(~m, -th.inf).amax(1), 0.0)
    pooled = got[:, -(2 * VF_ROW + EMB):-EMB]
    assert th.allclose(pooled, th.cat([total, top], 1), rtol=0, atol=1e-10)
    empty = ~pop.any(1)
    assert empty.any() and (pooled[empty] == 0).all()


def test_gradients_reach_the_actor_head_the_critic_and_both_embeddings():
    pol, obs = policy(), batch()
    b, a, _ = shop_rows(obs)
    actions = th.zeros(len(obs["global"]), dtype=th.long)
    actions[b] = a                                                   # a populated action in every non-empty shop phase
    mask = th.ones(len(actions), A, dtype=th.bool)
    values, logp, _ = pol.evaluate_actions(obs, actions, action_masks=mask)
    (values.sum() + logp.sum()).backward()
    vf = pol.vf_features_extractor
    for name, p in [("shop_row", pol.shop_row.weight), ("shop_ctx", pol.shop_ctx.weight), ("shop_mid", pol.shop_mid.weight),
                    ("shop_out", pol.shop_out.weight), ("key_emb", pol.key_emb.weight), ("shop_offer", pol.shop_offer.weight),
                    ("vf_shop_row", vf.vf_shop_row.weight), ("vf_key_emb", vf.vf_key_emb.weight),
                    ("value_net", pol.mlp_extractor.value_net[1].weight), ("trunk", pol.mlp_extractor.policy_net[1].weight)]:
        assert p.grad is not None and p.grad.abs().sum() > 0, name
    pol.zero_grad(set_to_none=True)
    pol.predict_values(obs).sum().backward()                         # the critic sends nothing to the actor
    assert pol.key_emb.weight.grad is None
    assert pol.shop_row.weight.grad is None and pol.mlp_extractor.policy_net[1].weight.grad is None


# --------------------------------------------------------------------------- MaskablePPO

class RefEnv(gym.Env):
    """Synthetic env with the reference keys: hand play legal on the first 40 indices, shop/pack legal exactly on the
    populated refs (NextRound always among them), random phases, short episodes."""

    def __init__(self, seed: int = 0, actions: int = A):
        self.actions = actions
        self.observation_space = ref_space(actions)
        self.action_space = gym.spaces.Discrete(actions)
        self.g = np.random.default_rng(seed)
        self.t = 0

    def _obs(self):
        ph = int(self.g.choice([HAND, SHOP, PACK], p=[0.6, 0.3, 0.1]))
        self.o = decision(self.g, self.observation_space, ph, int(self.g.integers(1, 40)) if ph != HAND else 0, self.actions)
        return self.o

    def action_masks(self) -> np.ndarray:
        if self.o["global"][HAND] > 0.5:
            m = np.zeros(self.actions, bool)
            m[:40] = True
            return m
        return self.o["shop_refs"][:, 0] > 0

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.t = 0
        return self._obs(), {}

    def step(self, action):
        assert self.action_masks()[action]
        self.t += 1
        r = float(action % 7 == 0)
        return self._obs(), r, self.t >= 20, False, {}


def tiny_model(seed: int = 0):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    env = DummyVecEnv([lambda i=i: RefEnv(seed + i) for i in range(2)])
    return MaskablePPO(V3Policy, env, n_steps=32, batch_size=32, n_epochs=1, seed=seed, device="cpu", verbose=0)


def test_a1_fresh_maskable_ppo_learns_and_round_trips(tmp_path):
    from sb3_contrib import MaskablePPO
    model = tiny_model()
    randomize(model.policy)
    before = {k: v.clone() for k, v in model.policy.state_dict().items()}
    model.learn(64)
    after = model.policy.state_dict()
    for name in ("shop_row.weight", "shop_mid.weight", "shop_out.weight", "key_emb.weight", "slot_head.0.weight",
                 "vf_features_extractor.vf_shop_row.weight", "vf_features_extractor.vf_key_emb.weight",
                 "mlp_extractor.policy_net.1.weight", "mlp_extractor.value_net.1.weight", "value_net.weight"):
        assert not th.equal(before[name], after[name]), name
    env = RefEnv(99)
    obs = [env.reset()[0]] + [env._obs() for _ in range(15)]
    masks = []
    for o in obs:
        env.o = o
        masks.append(env.action_masks())
    o = {k: np.stack([x[k] for x in obs]) for k in obs[0]}
    m = np.stack(masks)
    want, _ = model.predict(o, action_masks=m, deterministic=True)
    model.save(tmp_path / "m.zip")
    loaded = MaskablePPO.load(tmp_path / "m.zip", device="cpu")
    got, _ = loaded.predict(o, action_masks=m, deterministic=True)
    assert np.array_equal(want, got) and m[np.arange(len(m)), got].all()
    assert type(loaded.policy) is V3Policy and loaded.policy.reference
    for k, v in model.policy.state_dict().items():
        assert th.equal(v, loaded.policy.state_dict()[k]), k


# --------------------------------------------------------------------------- old models

def _base_shop_head():
    """scripts/shop_head.py at the v3-build base (69fc2b143), before the S5 hooks."""
    try:
        src = subprocess.run(["git", "-C", str(ROOT), "show", "69fc2b143:scripts/shop_head.py"], capture_output=True,
                             text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("commit 69fc2b143 is not in this clone")
    path = Path(__file__).parent / "_shop_head_base_tmp.py"
    spec = importlib.util.spec_from_loader("shop_head_base", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


@pytest.mark.parametrize("width", [62, 63])
def test_shop_head_policy_is_byte_identical_on_v2_obs(width):
    old = _base_shop_head()
    sp = {"global": box(235), "hand_card": box(8, 15), "joker": box(5, 15), "consumable": box(2, 7), "shop_item": box(10, 9),
          "pack_card": box(5, 15), "hand_summary": box(61), "shop_actions": box(32, width),
          "entity_counts": gym.spaces.Box(0, np.array([8, 5, 2, 10, 5], np.float32), (5,), np.float32)}
    sp.update({k: box(640) for k in MENU_KEYS})
    space = gym.spaces.Dict(sp)
    pols = []
    for cls in (old.ShopHeadPolicy, sh.ShopHeadPolicy):
        th.manual_seed(0)
        pols.append(cls(space, gym.spaces.Discrete(640), lambda _: 3e-4, offers=True))
    a, b = pols
    assert list(a.state_dict()) == list(b.state_dict())
    for k, v in a.state_dict().items():
        assert th.equal(v, b.state_dict()[k]), k
    randomize(a)
    b.load_state_dict(a.state_dict())
    g = np.random.default_rng(5)
    obs = {k: th.as_tensor(g.normal(size=(16, *s.shape)).astype(np.float32)) for k, s in space.spaces.items()}
    obs["global"][:, :10] = 0.0
    obs["global"][np.arange(16), [HAND, SHOP, PACK, 0] * 4] = 1.0
    obs["shop_actions"][..., VALID] = (th.rand(16, 32) < 0.5).float()
    obs["shop_actions"][..., KEY] = th.randint(0, 300, (16, 32)).float()
    obs["entity_counts"][:] = th.tensor([5.0, 3, 1, 4, 2])
    if width == 63:
        with th.no_grad():
            a.shop_swap_bias.fill_(0.7)
            b.shop_swap_bias.fill_(0.7)
        obs["shop_actions"][..., 62] = (th.rand(16, 32) < 0.3).float()
    with th.no_grad():
        for pol in pols:
            pol.sell_rule = None
        la = a.get_distribution(obs).distribution.logits
        lb = b.get_distribution(obs).distribution.logits
        latent = a.extract_latent(obs)
        assert th.equal(a.shop_logits(obs, latent), b.shop_logits(obs, latent))
    assert th.equal(la, lb)


# --------------------------------------------------------------------------- the native env (after S1)

def test_native_v3_env_rows_and_logits_match_the_dense_reference():
    """Natural games on the native v3 env (deals 1097300-1097301): every legal shop/pack action has a populated ref
    (no NEG on a legal move), and packed logits equal the dense reference on real observations."""
    pytest.importorskip("balatro_native")
    from native_vec_env import NativeVecEnv
    from v3_shapes import ACTIONS_V3
    env = NativeVecEnv(["1097300", "1097301"], honest_menu=True, discard_menu=True, actions=ACTIONS_V3, max_steps=1000,
                       threads=1, shop_actions=True, obs_version="v3")
    if "shop_refs" not in env.observation_space.spaces:
        env.close()
        pytest.skip("this balatro_native does not emit shop_refs under obs v3 yet (S1)")
    th.manual_seed(0)
    pol = randomize(V3Policy(env.observation_space, env.action_space, lambda _: 3e-4))
    obs, n_shop = env.reset(), 0
    try:
        for _ in range(400):
            masks = env.action_masks()
            t = {k: th.as_tensor(v) for k, v in obs.items()}
            with th.no_grad():
                got, want = raw_logits(pol, t), dense_logits(pol, t)
                act = pol.get_distribution(t, action_masks=masks).get_actions()
            m = th.as_tensor(masks)
            assert not (got[m] == sh.NEG).any()
            _, pop = dense_rows(t)
            assert th.allclose(got[pop], want[pop], rtol=0, atol=1e-5)
            n_shop += int(pop.any(1).sum())
            obs, _, _, _ = env.step(act.numpy())
    finally:
        env.close()
    assert n_shop > 0
