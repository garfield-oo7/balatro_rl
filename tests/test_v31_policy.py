"""V31Policy (notes/decisions/v3/v31/build_plan.md section 3; checks P1 and P2).

Until the native hand_cap option lands (Track N), the inputs are real obs v3 observations of the native env turned into
the hand_cap 32 contract by tests/v31_obs.py (hand_card padded to 32 rows, hand_refs from slot_head.layout_tables).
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
from shop_head import NEG  # noqa: E402
from slot_head import N_CARDS, slot_features, slot_layout  # noqa: E402
from v3_policy import MENU_KEYS, REF_KEYS  # noqa: E402
from v31_obs import CAP, hand_cap32, play, refs_of, v31_space  # noqa: E402
from v31_policy import SETS, V31Policy, slot_features_n  # noqa: E402

th.set_num_threads(1)
HAND, SHOP, PACK = 1, 3, 4                      # obs["global"] phase indices


@pytest.fixture(scope="module")
def real():
    """600 decisions of real play (hand play, shops, packs) at hand_cap 32, their masks and the space."""
    from native_vec_env import NativeVecEnv
    from v3_shapes import ACTIONS_V3
    env = NativeVecEnv(["V31SP"], honest_menu=True, discard_menu=True, actions=ACTIONS_V3, max_steps=1000, threads=1,
                       shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)
    v3_space = env.observation_space
    env.close()
    obs, masks = play(600)
    g = obs["global"]
    assert (g[:, HAND] > 0.5).sum() > 100 and (g[:, SHOP] > 0.5).sum() > 20 and (g[:, PACK] > 0.5).sum() > 0
    return {"v3_space": v3_space, "space": v31_space(v3_space), "obs8": obs, "obs": hand_cap32(obs), "masks": masks}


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


@pytest.mark.parametrize("rows", [8, 16, CAP])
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
    hh = pol.hand_head
    assert (hh["inp"].in_features, hh["enc"].in_features, hh["out"].in_features) == (65 + 2 + 5, 64, 64) and "mid" not in hh
    assert pol.shop_head["inp"].in_features == 107 + 32 and "mid" in pol.shop_head
    for side in (pol.pi_features_extractor, pol.vf_features_extractor):
        assert sorted(side.sets) == ["consumable", "hand_card", "joker", "shop_item"]       # pack_card shares hand_card's
        assert all(isinstance(m[-1], th.nn.LayerNorm) and m[-1].normalized_shape == (64,) for m in side.sets.values())
    obs = {k: v[:40] for k, v in real["obs"].items()}
    obs["hand_card"] = obs["hand_card"][:, :rows]
    obs["hand_refs"] = np.minimum(obs["hand_refs"], rows)
    logits, values = outputs(pol, tensors(obs))
    assert logits.shape == (40, 2304) and values.shape == (40, 1) and th.isfinite(values).all()


def wake_queries(pol: V31Policy) -> None:
    """The attention queries start at zero (a plain mean): give them values so the score path is exercised."""
    with th.no_grad():
        for side in (pol.pi_features_extractor, pol.vf_features_extractor):
            side.queries.normal_()


def test_p1_padded_entity_rows_change_nothing(real):
    """Rows at or past entity_counts, in every set (hand rows 9-32 included), filled with noise: logits and values bit
    for bit."""
    pol = policy(real["space"])
    wake_queries(pol)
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
    live["hand_card"] = th.where((th.arange(CAP) < counts[:, :1]).unsqueeze(-1), obs["hand_card"] + 1, obs["hand_card"])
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


def raw_logits(pol: V31Policy, obs: dict) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """(logits before masking, action_net output, menu bias), all (B, A)."""
    with th.no_grad():
        pol._menu = pol._bias_inputs(obs)                    # what forward / evaluate_actions / get_distribution stash
        latent = pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0])
        bias = pol._menu @ pol.menu_weights
        return pol._logits_from_latent(latent), pol.action_net(latent), bias


def test_p1_logits_by_kind_on_a_mixed_batch(real):
    """One batch of hand-play, shop, pack and blind-select decisions, fresh heads: a play/discard row's logit is exactly
    the menu bias and does not move when action_net's output does; every other hand-play index (a legal in-hand
    consumable or joker index included) and every blind-select index is action_net + menu bias; a shop or pack
    decision has its populated shop_refs rows scored by the head, unmoved by action_net, and NEG everywhere else."""
    pol = policy(real["space"])
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    g = obs["global"]
    hand, select = g[:, HAND] > 0.5, g[:, 0] > 0.5
    shop = (g[:, SHOP] > 0.5) | (g[:, PACK] > 0.5)
    assert hand.any() and select.any() and (g[:, SHOP] > 0.5).any() and (g[:, PACK] > 0.5).any()
    slot = th.nn.functional.pad(obs["hand_refs"][..., 0] > 0, (0, masks.shape[1] - 436)) & hand.unsqueeze(1)
    other = hand.unsqueeze(1) & ~slot
    assert (other & masks).any(), "no legal non-slot index in hand play"
    refs = (obs["shop_refs"][..., 0] > 0) & shop.unsqueeze(1)
    logits, base, bias = raw_logits(pol, obs)
    assert th.equal(logits[slot], bias[slot])
    assert th.equal(logits[other], (base + bias)[other]) and th.equal(logits[select], (base + bias)[select])
    assert (logits[shop.unsqueeze(1) & ~refs] == NEG).all() and (logits[refs] > NEG).all()
    with th.no_grad():
        pol.action_net.bias.add_(th.randn(pol.action_net.bias.shape))
    moved, base2, _ = raw_logits(pol, obs)
    assert not th.equal(base2, base)
    assert th.equal(moved[slot], logits[slot]) and th.equal(moved[refs], logits[refs])
    assert th.equal(moved[other], (base2 + bias)[other]) and th.equal(moved[select], (base2 + bias)[select])


def one_update(pol: V31Policy, obs: dict, masks: th.Tensor, seed: int = 0) -> None:
    g = np.random.default_rng(seed)
    actions = th.as_tensor([g.choice(np.flatnonzero(m)) for m in masks.numpy()])
    values, log_prob, _ = pol.evaluate_actions(obs, actions, action_masks=masks)
    adv = th.as_tensor(g.normal(size=len(actions)), dtype=th.float32)
    loss = -(log_prob * adv).mean() + ((values.squeeze(1) - adv) ** 2).mean()
    pol.optimizer.zero_grad()
    loss.backward()
    pol.optimizer.step()


def test_p1_forward_evaluate_and_get_distribution_agree_after_an_update(real):
    pol = policy(real["space"])
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    one_update(pol, obs, masks)
    with th.no_grad():
        actions, v_fwd, lp_fwd = pol.forward(obs, action_masks=masks)
        v_eval, lp_eval, _ = pol.evaluate_actions(obs, actions, action_masks=masks)
        dist = pol.get_distribution(obs, masks)
        lp_dist, v_pred = dist.log_prob(actions), pol.predict_values(obs)
    assert masks[th.arange(len(actions)), actions].all()
    assert th.equal(lp_fwd, lp_eval) and th.equal(lp_fwd, lp_dist)
    assert th.equal(v_fwd, v_eval) and th.equal(v_fwd, v_pred)
    assert (dist.distribution.probs[~masks] == 0).all()


def test_p1_empty_partial_and_full_sets_give_finite_values_and_gradients(real):
    """Neon B2 (a): one batch whose sets are empty, partial or full (count = cap) by decision; values, log-probs and
    every parameter's gradient finite (the masked softmax and max must not leak NaN through the unselected branch)."""
    pol = policy(real["space"])
    wake_queries(pol)
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    caps = th.tensor([s.shape[0] for s in (real["space"][k] for k in SETS)], dtype=th.float32)
    kind = th.arange(len(masks)) % 3                          # 0 empty, 1 as played (partial or empty), 2 full
    obs["entity_counts"] = th.where((kind == 0).unsqueeze(1), 0.0, th.where((kind == 2).unsqueeze(1), caps, obs["entity_counts"]))
    obs["hand_refs"] = th.where((kind == 0).view(-1, 1, 1), 0.0, obs["hand_refs"])   # no hand, no slot
    full = obs["entity_counts"] == caps
    assert full.all(1).any() and (obs["entity_counts"] == 0).all(1).any()
    assert ((obs["entity_counts"] > 0) & ~full).any()
    feats = pol.extract_features(obs)
    assert all(th.isfinite(f).all() for f in feats)
    values, log_prob, _ = pol.evaluate_actions(obs, masks.float().argmax(1), action_masks=masks)
    (values.sum() + log_prob.sum()).backward()
    assert th.isfinite(values).all() and th.isfinite(log_prob).all()
    missing = [n for n, p in pol.named_parameters() if p.grad is None]
    assert missing == [], missing
    bad = [n for n, p in pol.named_parameters() if not th.isfinite(p.grad).all()]
    assert bad == [], bad


def test_p1_masked_max_is_the_max_over_valid_rows_when_all_are_negative():
    """Neon B2 (b): with every valid activation negative and 0 < count < cap, the max is the valid rows' own max (no
    zero from the padding), and an empty set gives 0."""
    from v31_policy import pool
    g = th.Generator().manual_seed(8)
    h = -th.rand(6, 5, 64, generator=g) - 0.1
    count = th.tensor([1, 2, 3, 4, 0, 5])
    valid = (th.arange(5) < count.unsqueeze(1)).unsqueeze(-1)
    total, top, att = pool(h, valid, th.randn(64, generator=g))
    for i, n in enumerate(count.tolist()):
        want = h[i, :n].amax(0) if n else th.zeros(64)
        assert th.equal(top[i], want), i
        assert (top[i] < 0).all() == (n > 0)
    assert th.equal(total[4], th.zeros(64)) and th.equal(att[4], th.zeros(64))


def test_consumable_slot_position_is_an_input(real):
    """Swapping two held consumables changes the pooled representation (and the value), so in-hand UseConsumable
    indices, scored by index, keep a link to the slot they act on."""
    pol = policy(real["space"])
    obs = tensors(real["obs"])
    obs["entity_counts"] = obs["entity_counts"].clone()
    obs["entity_counts"][:, 2] = 2.0
    obs["consumable"] = obs["consumable"].clone()
    obs["consumable"][:, :2] = th.tensor([[10 / 299, 0.2, 0.1, 1, 0, 0, 0], [40 / 299, 0.4, 0.3, 0, 1, 0.2, 0.2]])
    swapped = {**obs, "consumable": obs["consumable"][:, [1, 0, 2, 3]]}
    with th.no_grad():
        (pi0, vf0), (pi1, vf1) = pol.extract_features(obs), pol.extract_features(swapped)
    assert not th.equal(pi0, pi1) and not th.equal(vf0, vf1)
    assert pol.pi_features_extractor.sets["consumable"][0].in_features == 7 - 1 + 32 + 1


def test_p1_one_update_changes_actor_encoder_heads_and_critic(real):
    pol = policy(real["space"])
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    before = {k: v.clone() for k, v in pol.state_dict().items()}
    one_update(pol, obs, masks)
    changed = {k for k, v in pol.state_dict().items() if not th.equal(v, before[k])}
    for name in ("pi_features_extractor.sets.hand_card.0.weight", "pi_features_extractor.sets.joker.0.weight",
                 "pi_features_extractor.key_emb.weight", "pi_features_extractor.queries", "hand_head.out.weight",
                 "shop_head.out.weight", "menu_weights", "action_net.weight", "mlp_extractor.policy_net.1.weight",
                 "vf_features_extractor.sets.hand_card.0.weight", "vf_features_extractor.shop_row.weight",
                 "vf_features_extractor.key_emb.weight", "mlp_extractor.value_net.1.weight", "value_net.weight"):
        assert name in changed, name


CRITIC = ("vf_features_extractor", "mlp_extractor.value_net", "value_net")


def test_value_and_policy_losses_reach_only_their_own_side(real):
    """Neon B2 (d): a value-only backward leaves every actor parameter without a gradient, a policy-only backward
    every critic parameter."""
    pol = policy(real["space"])
    obs, masks = tensors(real["obs"]), th.as_tensor(real["masks"])
    pol.predict_values(obs).sum().backward()
    assert [n for n, p in pol.named_parameters() if not n.startswith(CRITIC) and p.grad is not None] == []
    assert all(p.grad is not None for n, p in pol.named_parameters() if n.startswith(CRITIC))
    pol.zero_grad(set_to_none=True)
    pol.get_distribution(obs, masks).log_prob(masks.float().argmax(1)).sum().backward()
    assert [n for n, p in pol.named_parameters() if n.startswith(CRITIC) and p.grad is not None] == []
    assert pol.hand_head["out"].weight.grad is not None and pol.action_net.weight.grad is not None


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
    slot = np.pad(obs["hand_refs"][..., 0], ((0, 0), (0, masks.shape[1] - 436))) > 0
    assert slot[hand][np.arange(hand.sum()), want[hand]].mean() > 0.5        # mostly hand slots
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
    hc32 = th.as_tensor(real["obs"]["hand_card"])
    new = slot_features_n(hc32, th.round(obs8["entity_counts"][:, 0]), b, th.round(refs[b, a, 1:]).long())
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


def _cards(g: th.Generator, n: int, rows: int) -> th.Tensor:
    """(1, rows, 15) random card rows: visible ranks 2-14 and suits, some face down."""
    hc = th.rand(1, rows, 15, generator=g)
    hc[..., 0] = th.randint(2, 15, (1, rows), generator=g) / 14
    hc[..., 1] = th.randint(0, 4, (1, rows), generator=g) / 3
    hc[..., 7] = (th.rand(1, rows, generator=g) < 0.2).float()
    return hc


def test_p2_hands_of_9_to_32_cards():
    """Selections that reach positions 9-32 (the v3.1 path): slot_features_n equals slot_features at N = 32."""
    g = th.Generator().manual_seed(5)
    for h in range(9, CAP + 1):
        hc = _cards(g, h, CAP)
        combos = [th.randperm(h, generator=g)[:int(th.randint(1, 6, (), generator=g))].sort().values for _ in range(300)]
        cards = th.stack([th.nn.functional.pad(c + 1, (0, 5 - len(c))) for c in combos])
        sel = th.zeros(1, len(combos), CAP)
        for s, c in enumerate(combos):
            sel[0, s, c] = 1.0
        assert any((c >= 8).any() for c in combos)
        old = slot_features(hc, sel, (th.arange(CAP) < h).float()[None])[0]
        new = slot_features_n(hc, th.tensor([float(h)]), th.zeros(len(combos), dtype=th.long), cards)
        assert th.allclose(new, old, rtol=0, atol=1e-6) and th.equal(new[:, 30:], old[:, 30:]), h


@pytest.mark.parametrize("h", [10, 13, 16, 24, CAP])
def test_a_card_at_positions_9_to_32_moves_its_plays_and_the_value(real, h):
    """Neon B2 (e): in an h-card hand, changing the card at position p (9..h) changes the logit of every play that
    selects it and the critic's value; junk past the count changes nothing."""
    pol = policy(real["space"])
    with th.no_grad():
        pol.hand_head["out"].weight.normal_()
    i = int(np.flatnonzero(real["obs"]["hand_refs"][:, :, 0].max(1) > 0)[0])
    obs = tensors(real["obs"], slice(i, i + 1))
    g = th.Generator().manual_seed(h)
    obs["hand_card"] = th.cat([_cards(g, h, h), th.zeros(1, CAP - h, 15)], 1)
    obs["entity_counts"] = obs["entity_counts"].clone()
    obs["entity_counts"][0, 0] = float(h)
    refs = th.zeros_like(obs["hand_refs"])
    for s_, p in enumerate(range(1, h + 1)):                   # slot s: play card p alone; then a play of cards 9..h
        refs[0, s_] = th.tensor([1.0, p, 0, 0, 0, 0])
    refs[0, h] = th.tensor([1.0, *range(9, min(h, 13) + 1), *[0] * (5 - (min(h, 13) - 8))])
    obs["hand_refs"] = refs
    logits, values = outputs(pol, obs)
    for p in range(9, h + 1):
        moved = {**obs, "hand_card": obs["hand_card"].clone()}
        moved["hand_card"][0, p - 1, 2:7] += 0.5
        got, v = outputs(pol, moved)
        selects = (refs[0, :h + 1, 1:] == p).any(1)
        assert (got[0, :h + 1][selects] != logits[0, :h + 1][selects]).all(), p
        assert not th.equal(v, values), p
    if h < CAP:
        junk = {**obs, "hand_card": obs["hand_card"].clone()}
        junk["hand_card"][0, h:] = th.randn(CAP - h, 15, generator=g) * 5
        assert all(th.equal(a, b) for a, b in zip(outputs(pol, junk), (logits, values)))


def test_a_selected_card_past_row_32_counts_as_a_zero_row(real):
    """hand_refs value 33 (a selected card at a hand position above 32, no visible row): the slot counts it as a card,
    its features and encoder output are a zero row, and nothing indexes out of range."""
    g = th.Generator().manual_seed(7)
    hc = _cards(g, CAP, CAP)
    b = th.zeros(3, dtype=th.long)
    cards = th.tensor([[1, CAP + 1, 0, 0, 0], [1, 0, 0, 0, 0], [1, CAP, CAP + 1, 0, 0]])
    f = slot_features_n(hc, th.tensor([float(CAP)]), b, cards)
    assert f[0, 64] == 2 and f[1, 64] == 1 and f[2, 64] == 3                       # the card count
    assert th.equal(f[0, :64], f[1, :64])                                         # otherwise as if only card 1
    from v31_policy import gather_sum
    enc = th.randn(1, CAP, 64, generator=g)
    assert th.equal(gather_sum(enc, b, cards)[0], enc[0, 0]) and th.equal(gather_sum(enc, b, cards)[2], enc[0, 0] + enc[0, CAP - 1])
    pol = policy(real["space"])
    with th.no_grad():
        pol.hand_head["out"].weight.normal_()
    i = int(np.flatnonzero(real["obs"]["hand_refs"][:, :, 0].max(1) > 0)[0])
    obs = tensors(real["obs"], slice(i, i + 1))
    obs["hand_card"] = _cards(g, CAP, CAP)
    obs["entity_counts"] = obs["entity_counts"].clone()
    obs["entity_counts"][0, 0] = float(CAP)
    obs["hand_refs"] = obs["hand_refs"].clone()
    obs["hand_refs"][0, 0] = th.tensor([1.0, 2, CAP, CAP + 1, 0, 0])
    logits, values = outputs(pol, obs)
    assert th.isfinite(logits[0, 0]) and th.isfinite(values).all()
