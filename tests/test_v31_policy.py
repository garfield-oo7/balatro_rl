"""V31Policy (notes/decisions/v3/v31/build_plan.md section 3; checks P1 and P2).

Until the native hand_cap option lands (Track N), the inputs are real obs v3 observations of the native env turned into
the hand_cap 12 contract by tests/v31_obs.py (hand_card padded to 12 rows, hand_refs from slot_head.layout_tables).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import gymnasium as gym  # noqa: E402
import torch as th  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from slot_head import N_CARDS, slot_features, slot_layout  # noqa: E402
from v3_policy import MENU_KEYS, REF_KEYS  # noqa: E402
from v31_obs import hand_cap12, play, refs_of, v31_space  # noqa: E402
from v31_policy import SETS, V31Policy, slot_features_n  # noqa: E402

th.set_num_threads(1)
HAND, SHOP, PACK = 1, 3, 4                      # obs["global"] phase indices


@pytest.fixture(scope="module")
def real():
    """600 decisions of real play (hand play, shops, packs) at hand_cap 12, their masks and the space."""
    from native_vec_env import NativeVecEnv
    from v3_shapes import ACTIONS_V3
    env = NativeVecEnv(["V31SP"], honest_menu=True, discard_menu=True, actions=ACTIONS_V3, max_steps=1000, threads=1,
                       shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)
    v3_space = env.observation_space
    env.close()
    obs, masks = play(600)
    g = obs["global"]
    assert (g[:, HAND] > 0.5).sum() > 100 and (g[:, SHOP] > 0.5).sum() > 20 and (g[:, PACK] > 0.5).sum() > 0
    return {"v3_space": v3_space, "space": v31_space(v3_space), "obs8": obs, "obs": hand_cap12(obs), "masks": masks}


def tensors(obs: dict, idx=slice(None)) -> dict:
    return {k: th.as_tensor(v[idx]) for k, v in obs.items()}


def policy(space, seed: int = 0) -> V31Policy:
    th.manual_seed(seed)
    return V31Policy(space, gym.spaces.Discrete(space["menu"].shape[0]), lambda _: 3e-4)


def outputs(pol: V31Policy, obs: dict, masks=None) -> tuple[th.Tensor, th.Tensor]:
    with th.no_grad():
        return pol.get_distribution(obs, masks).distribution.logits, pol.predict_values(obs)


def test_space_refusals(real):
    sp = dict(real["space"].spaces)
    with pytest.raises(ValueError, match="needs the hand_refs key"):
        policy(real["v3_space"])
    with pytest.raises(ValueError, match="unknown"):
        policy(gym.spaces.Dict({**sp, "extra": sp["global"]}))
    dense = {k: v for k, v in sp.items() if k not in REF_KEYS}
    dense["shop_actions"] = gym.spaces.Box(-np.inf, np.inf, (192, 93), np.float32)
    with pytest.raises(ValueError):
        policy(gym.spaces.Dict(dense))


@pytest.mark.parametrize("rows", [8, 12])
def test_layers_and_any_hand_row_count(real, rows):
    space = v31_space(real["v3_space"], rows)
    pol = policy(space)
    assert pol.pi_features_extractor is not pol.vf_features_extractor and not pol.share_features_extractor
    pi, vf = pol.mlp_extractor.policy_net, pol.mlp_extractor.value_net
    assert isinstance(pi[0], th.nn.LayerNorm) and isinstance(vf[0], th.nn.LayerNorm)
    assert [m.out_features for m in pi if isinstance(m, th.nn.Linear)] == [256, 256] == \
        [m.out_features for m in vf if isinstance(m, th.nn.Linear)]
    flat = 235 + 185 + 61 + 5
    assert pol.features_dim == flat + 5 * 192 and pol.vf_features_extractor.features_dim == flat + 5 * 192 + 128
    assert pol.hand_head["inp"].in_features == 65 + 64 + 2 + 5 and pol.shop_head["inp"].in_features == 107 + 32
    obs = {k: v[:40] for k, v in real["obs"].items()}
    obs["hand_card"] = obs["hand_card"][:, :rows]
    obs["hand_refs"] = np.minimum(obs["hand_refs"], rows)
    logits, values = outputs(pol, tensors(obs))
    assert logits.shape == (40, 2304) and values.shape == (40, 1) and th.isfinite(values).all()


def test_p1_padded_entity_rows_change_nothing(real):
    """Rows at or past entity_counts, in every set (hand rows 9-12 included), filled with noise: logits and values bit
    for bit."""
    pol = policy(real["space"])
    obs = tensors(real["obs"])
    g = th.Generator().manual_seed(1)
    junk = dict(obs)
    counts = th.round(obs["entity_counts"]).long()
    for j, k in enumerate(SETS):
        pad = (th.arange(obs[k].shape[1]) >= counts[:, j:j + 1]).unsqueeze(-1)
        assert pad.any(), k
        junk[k] = th.where(pad, th.randn(obs[k].shape, generator=g) * 5, obs[k])
    for a, b in zip(outputs(pol, obs, real["masks"]), outputs(pol, junk, real["masks"])):
        assert th.equal(a, b)
    live = dict(obs)                                         # not vacuous: a populated row moves the value
    live["hand_card"] = th.where((th.arange(12) < counts[:, :1]).unsqueeze(-1), obs["hand_card"] + 1, obs["hand_card"])
    assert not th.equal(outputs(pol, obs)[1], outputs(pol, live)[1])


def test_p1_menu_shop_row_and_hand_refs_keys_never_reach_a_trunk(real):
    """Menus, hand_refs and the shop-row keys change the logits, never the actor's trunk input; the critic's input
    sees the pooled shop rows only (contract: critic extra)."""
    pol = policy(real["space"])
    obs = tensors(real["obs"])
    with th.no_grad():
        for p in (pol.hand_head["out"].weight, pol.shop_head["out"].weight):    # heads off at init: wake them
            p.normal_()
    moved = dict(obs)
    for k in (*MENU_KEYS, "hand_refs"):
        moved[k] = obs[k] + 1.0
    with th.no_grad():
        (pi0, vf0), (pi1, vf1) = pol.extract_features(obs), pol.extract_features(moved)
        assert th.equal(pi0, pi1) and th.equal(vf0, vf1)
        shop = {**obs, "shop_base": obs["shop_base"] + 1.0, "shop_cards": obs["shop_cards"] + 1.0}
        pi2, vf2 = pol.extract_features(shop)
        assert th.equal(pi0, pi2) and not th.equal(vf0, vf2)
    assert not th.equal(outputs(pol, obs)[0], outputs(pol, moved)[0])
    assert not th.equal(outputs(pol, obs)[0], outputs(pol, shop)[0])


def test_logits_by_phase_at_init(real):
    """At init (both heads' last layers zero): a populated hand slot's logit is the menu bias alone (the head replaces
    the action_net term), every other hand-play index is action_net + menu bias, and a shop or pack decision gets NEG
    everywhere but its populated shop_refs rows."""
    pol = policy(real["space"])
    obs = tensors(real["obs"])
    with th.no_grad():
        logits = outputs(pol, obs)[0]
        base = pol.action_net(pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0]))
        bias = th.stack([obs[k] for k in pol.menu_keys], -1) @ pol.menu_weights
    raw = logits - th.logsumexp(logits, 1, keepdim=True)        # Categorical normalises; compare normalised
    hand = obs["global"][:, HAND] > 0.5
    slot = th.nn.functional.pad(obs["hand_refs"][..., 0] > 0, (0, 2304 - 436)) & hand.unsqueeze(1)
    want = th.where(slot, bias, base + bias)
    want = want - th.logsumexp(want, 1, keepdim=True)
    assert th.allclose(raw[hand], want[hand], atol=1e-5)
    shop = (obs["global"][:, SHOP] > 0.5) | (obs["global"][:, PACK] > 0.5)
    refs = obs["shop_refs"][..., 0] > 0
    assert (logits[shop][~refs[shop]] < -1e7).all() and (logits[shop][refs[shop]] > -1e7).all()


def test_p1_one_update_changes_actor_encoder_heads_and_critic(real):
    pol = policy(real["space"])
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    g = np.random.default_rng(0)
    actions = th.as_tensor([g.choice(np.flatnonzero(m)) for m in real["masks"]])
    before = {k: v.clone() for k, v in pol.state_dict().items()}
    values, log_prob, _ = pol.evaluate_actions(obs, actions, action_masks=masks)
    adv = th.as_tensor(g.normal(size=len(actions)), dtype=th.float32)
    loss = -(log_prob * adv).mean() + ((values.squeeze(1) - adv) ** 2).mean()
    pol.optimizer.zero_grad()
    loss.backward()
    pol.optimizer.step()
    changed = {k for k, v in pol.state_dict().items() if not th.equal(v, before[k])}
    for name in ("pi_features_extractor.sets.hand_card.0.weight", "pi_features_extractor.sets.joker.0.weight",
                 "pi_features_extractor.key_emb.weight", "pi_features_extractor.queries", "hand_head.out.weight",
                 "shop_head.out.weight", "menu_weights", "action_net.weight", "mlp_extractor.policy_net.1.weight",
                 "vf_features_extractor.sets.hand_card.0.weight", "vf_features_extractor.shop_row.weight",
                 "vf_features_extractor.key_emb.weight", "mlp_extractor.value_net.1.weight", "value_net.weight"):
        assert name in changed, name


def test_critic_sends_no_gradient_to_the_actor(real):
    pol = policy(real["space"])
    pol.predict_values(tensors(real["obs"])).sum().backward()
    actor = [n for n, p in pol.named_parameters() if not n.startswith(("vf_features_extractor", "mlp_extractor.value_net",
                                                                      "value_net")) and p.grad is not None]
    assert actor == []


class _Space(gym.Env):
    """Only a space for MaskablePPO to build and save a V31Policy model."""

    def __init__(self, space: gym.spaces.Dict) -> None:
        self.observation_space, self.action_space = space, gym.spaces.Discrete(space["menu"].shape[0])

    def reset(self, *, seed=None, options=None):
        return self.observation_space.sample(), {}


def test_save_load_reproduces_actions_and_values(real, tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    model = MaskablePPO(V31Policy, DummyVecEnv([lambda: _Space(real["space"])]), n_steps=64, batch_size=64, seed=3,
                        device="cpu")
    with th.no_grad():                                       # trained-looking heads, so the check is not vacuous
        for p in (model.policy.hand_head["out"].weight, model.policy.shop_head["out"].weight):
            p.normal_()
    model.save(tmp_path / "m")
    obs, masks = real["obs"], real["masks"]
    want, _ = model.predict(obs, action_masks=masks, deterministic=True)
    again = MaskablePPO.load(tmp_path / "m.zip", device="cpu")
    got, _ = again.predict(obs, action_masks=masks, deterministic=True)
    assert np.array_equal(want, got)
    assert th.equal(model.policy.predict_values(tensors(obs)), again.policy.predict_values(tensors(obs)))
    hand = obs["global"][:, HAND] > 0.5
    assert (obs["hand_refs"][hand, :, 0][np.arange(hand.sum()), want[hand]] > 0).mean() > 0.5   # mostly hand slots
    np.savez(tmp_path / "obs.npz", masks=masks, **obs)
    load = ("import sys; import numpy as np; sys.path.insert(0, sys.argv[1]); from sb3_contrib import MaskablePPO; "
            "m = MaskablePPO.load(sys.argv[2], device='cpu'); z = np.load(sys.argv[3]); "
            "obs = {k: z[k] for k in z.files if k != 'masks'}; "
            "print(type(m.policy).__name__, ' '.join(map(str, m.predict(obs, action_masks=z['masks'], deterministic=True)[0])))")
    out = subprocess.run([sys.executable, "-c", load, str(ROOT / "scripts"), str(tmp_path / "m.zip"),
                          str(tmp_path / "obs.npz")], capture_output=True, text=True, check=True).stdout.split()
    assert out[0] == "V31Policy" and [int(a) for a in out[1:]] == want.tolist()   # a fresh process: scripts/ only


# ------------------------------------------------------------------------------------------ P2: the hand head inputs

def test_p2_generalised_slot_features_equal_slot_head_on_live_hands(real):
    """For hands of at most 8 cards, slot_features_n over each populated hand_refs row equals slot_features over the
    same selection (slot_head.layout_tables), on the real decisions."""
    obs8 = tensors(real["obs8"])
    kind, sel, on = slot_layout(obs8)
    idx = th.nonzero(on).squeeze(1)
    assert len(idx) > 100
    in_hand = (th.arange(N_CARDS) < th.round(obs8["entity_counts"][idx, 0]).unsqueeze(1)).float()
    old = slot_features(obs8["hand_card"][idx], sel[idx], in_hand)                # (D, 436, 65)
    refs = th.as_tensor(real["obs"]["hand_refs"])
    b, a = th.nonzero(refs[..., 0] > 0, as_tuple=True)
    assert set(b.tolist()) == set(idx.tolist())
    assert th.equal(th.round(refs[b, a, 0]).long(), kind[b, a])
    hc12 = th.as_tensor(real["obs"]["hand_card"])
    new = slot_features_n(hc12, th.round(obs8["entity_counts"][:, 0]), b, th.round(refs[b, a, 1:]).long())
    pos = th.searchsorted(idx, b)
    assert th.allclose(new, old[pos, a], rtol=0, atol=1e-6)
    assert th.equal(new[:, 30:], old[pos, a][:, 30:])          # counts and card numbers exactly


def test_p2_on_synthetic_hands_with_face_down_and_five_card_selections():
    """Every hand length 1..8, every slot, random card rows with face-down cards and noise past the hand."""
    g = th.Generator().manual_seed(4)
    from slot_head import layout_tables
    sel_t, kind_t = layout_tables()
    for h in range(1, N_CARDS + 1):
        lay = h * 4 + 3                                      # plays and discards
        hc = th.rand(1, N_CARDS, 15, generator=g)
        hc[..., 0] = th.randint(0, 15, (1, N_CARDS), generator=g) / 14
        hc[..., 1] = th.randint(0, 4, (1, N_CARDS), generator=g) / 3
        hc[..., 7] = (th.rand(1, N_CARDS, generator=g) < 0.2).float()
        sel, kind = sel_t[lay][None], kind_t[lay][None]
        old = slot_features(hc, sel, (th.arange(N_CARDS) < h).float()[None])
        refs = refs_of({"global": _hand_global(), "entity_counts": th.tensor([[h, 0, 0, 0, 0]], dtype=th.float32).numpy(),
                        "v3": th.zeros(1, 185).numpy()})
        refs = th.as_tensor(refs)
        b, a = th.nonzero(refs[..., 0] > 0, as_tuple=True)
        assert th.equal(a, th.nonzero(kind[0] > 0).squeeze(1))
        new = slot_features_n(th.cat([hc, th.randn(1, 4, 15, generator=g)], 1), th.tensor([float(h)]), b,
                              th.round(refs[b, a, 1:]).long())
        assert th.allclose(new, old[b, a], rtol=0, atol=1e-6) and th.equal(new[:, 30:], old[b, a][:, 30:]), h


def _hand_global() -> np.ndarray:
    g = np.zeros((1, 235), np.float32)
    g[0, HAND] = 1.0
    g[0, 13] = g[0, 14] = 1.0                                # hands and discards left
    g[0, 15] = 8 / 15                                        # hand-size setting 8
    return g
