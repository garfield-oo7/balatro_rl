"""V31Policy on the real `hand_cap=32` env (build plan sections 2-3): the policy tests in test_v31_policy.py feed it
8-row observations padded by tests/v31_obs.py, so they never show it a real hand above 8 cards. Here the space and
observations come from the native env: natural play (hand play, shops, packs), an injected Turtle Bean hand of 13
cards, an injected 17-card hand (every card visible) and a drawn 33-card hand whose `hand_refs` carry the sentinel
33 (Track N's helpers in test_v31_hand_cap.py). The policy's hand head is woken (its output layer starts at zero,
which would make every slot logit the menu bias alone).

Deals: 1095000-1095099 (this file's block).
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import torch as th  # noqa: E402

import shop09_support as S  # noqa: E402  (puts scripts/ on the path)
from slot_head import G_HAND_SIZE, slot_layout  # noqa: E402
from test_v3_actions import add, to_hand  # noqa: E402
from test_v31_hand_cap import HAND_SETUPS, ROWS, SENTINEL, V31_FLAGS, pair31  # noqa: E402
from test_v31_policy import HAND, PACK, SHOP, outputs, policy, raw_logits  # noqa: E402
from v31_obs import refs_of  # noqa: E402
from v31_policy import slot_features_n  # noqa: E402

th.set_num_threads(1)
N_REFS = 436
STATES = {"turtle_bean_13": (1095010, HAND_SETUPS["turtle_bean_13"][0], 13),
          "drawn_17": (1095011, ["j_turtle_bean", "j_juggler", "j_juggler", "j_troubadour"], 17),
          "drawn_33": (1095012, ["j_turtle_bean"] * 5, 33)}


@pytest.fixture(scope="module")
def natural():
    """400 decisions of one native hand_cap 32 env (v3 reward, visit cap 30) under the seeded menu driver, its masks
    and the env's own observation space."""
    from native_vec_env import NativeVecEnv
    ve = NativeVecEnv(["V31R"], threads=1, reward_mode="v3", shop_visit_cap=30, max_steps=1000, **V31_FLAGS)
    ve.seed(1095000)
    o, rng, rows, masks = ve.reset(), np.random.default_rng(0), [], []
    for _ in range(400):
        rows.append({k: v[0].copy() for k, v in o.items()})
        masks.append(ve.action_masks()[0])
        o, _, _, _ = ve.step(np.array([S.menu_driver(rng, masks[-1], [list(x) for x in ve.table_of(0)], rows[-1])]))
    space = ve.observation_space
    ve.close()
    return space, {k: np.stack([r[k] for r in rows]) for k in rows[0]}, np.stack(masks)


def woken(space) -> "th.nn.Module":
    pol = policy(space)
    with th.no_grad():
        pol.hand_head["out"].weight.normal_()
    return pol


def state(name: str):
    """The injected state on both routes (Track N's Pair), in hand play; returns the pair and the batch of one."""
    deal, jokers, cards = STATES[name]
    p = pair31(deal)
    p.inject(add(p.snap(), jokers))
    to_hand(p)
    assert len(p.snap()["areas"]["hand"]) == cards
    return p, {k: th.as_tensor(v[None]) for k, v in p.obs.items()}


def head(pol, obs: dict, latent: th.Tensor, menu: th.Tensor) -> tuple[th.Tensor, th.Tensor]:
    """(slot indices, hand-head logits) of obs's populated slots under a given latent (a fixed trunk output)."""
    with th.no_grad():
        _, a, z = pol.hand_logits(obs, latent, menu)
    return a, z


def latent_menu(pol, obs: dict) -> tuple[th.Tensor, th.Tensor]:
    with th.no_grad():
        menu = pol._bias_inputs(obs)  # noqa: SLF001
        pol._obs = None  # noqa: SLF001
        return pol.mlp_extractor.forward_actor(pol.extract_features(obs)[0]), menu


def test_real_space_and_natural_play(natural):
    space, obs, masks = natural
    g = obs["global"]
    assert (g[:, HAND] > 0.5).sum() > 100 and (g[:, SHOP] > 0.5).sum() > 20 and (g[:, PACK] > 0.5).sum() > 0
    pol = woken(space)
    t, m = {k: th.as_tensor(v) for k, v in obs.items()}, th.as_tensor(masks)
    logits, values = outputs(pol, t, m)
    probs = pol.get_distribution(t, m).distribution.probs
    assert th.isfinite(values).all() and th.isfinite(logits[m]).all() and (probs[~m] == 0).all()
    with th.no_grad():
        actions = pol.forward(t, action_masks=m)[0]
    assert m[th.arange(len(actions)), actions].all()


@pytest.mark.parametrize("name", list(STATES))
def test_big_real_hand_outputs_and_card_count(natural, name):
    """Finite logits on every legal play/discard and a value; mass only on legal actions; each slot's card count (hand
    head input, column 64) is its table entry's, a card past row 32 (sentinel 33) included; dropping the sentinel from
    hand_refs moves exactly the sentinel slots' head logits."""
    p, obs = state(name)
    pol = woken(natural[0])
    m = th.as_tensor(p.mask()[None])
    refs, table = p.obs["hand_refs"], p.table()
    slot = (refs[:, 0] > 0) & p.mask()[:N_REFS]
    assert slot.sum() > 100
    logits, values = outputs(pol, obs, m)
    probs = pol.get_distribution(obs, m).distribution.probs
    assert th.isfinite(values).all() and th.isfinite(logits[0, :N_REFS][th.as_tensor(slot)]).all()
    assert (probs[~m] == 0).all() and th.isclose(probs.sum(), th.tensor(1.0))
    idx = np.flatnonzero(slot)
    f = slot_features_n(obs["hand_card"], th.round(obs["entity_counts"][:, 0]), th.zeros(len(idx), dtype=th.long),
                        th.round(obs["hand_refs"][0, idx, 1:]).long())
    want = [len(table[i][2]) for i in idx]
    assert f[:, 64].tolist() == want == np.count_nonzero(refs[idx, 1:], axis=1).tolist()
    sentinel = (refs[:, 1:] == SENTINEL).any(1)
    assert sentinel.any() == (STATES[name][2] > ROWS)
    latent, menu = latent_menu(pol, obs)
    a, z = head(pol, obs, latent, menu)
    assert th.isfinite(z).all()
    dropped = {**obs, "hand_refs": th.where(obs["hand_refs"] == SENTINEL, 0.0, obs["hand_refs"])}
    a2, z2 = head(pol, dropped, latent, menu)
    assert th.equal(a, a2) and th.equal(z != z2, th.as_tensor(sentinel)[a])


def test_card_13_moves_the_plays_that_select_it(natural):
    """Card 13 of the real Turtle Bean hand gets new non-rank, non-suit features (columns 2-6). With the trunk's latent
    held fixed, every slot that selects card 13 changes its head logit and every other slot keeps it bit for bit (no
    other slot reads card 13's encoder row; rank, suit and face-down, which enter the kept-card counts of every slot,
    are untouched). Through the whole policy (the trunk sees the pooled hand rows) the legal plays of card 13 move."""
    p, obs = state("turtle_bean_13")
    pol = woken(natural[0])
    moved = {**obs, "hand_card": obs["hand_card"].clone()}
    moved["hand_card"][0, 12, 2:7] += 0.5
    latent, menu = latent_menu(pol, obs)
    a, z = head(pol, obs, latent, menu)
    _, z2 = head(pol, moved, latent, menu)
    refs = th.as_tensor(p.obs["hand_refs"])
    sel = (refs[a, 1:] == 13).any(1)
    plays = th.as_tensor(p.mask()[:N_REFS])[a] & (refs[a, 0] == 1)
    assert (sel & plays).sum() > 10 and (~sel & plays).sum() > 10
    assert (z2 != z)[sel].all() and th.equal(z2[~sel], z[~sel])
    full, full2 = raw_logits(pol, obs)[0], raw_logits(pol, moved)[0]
    assert (full2[0, a[sel & plays]] != full[0, a[sel & plays]]).all()


def test_fixture_refs_are_the_real_hand_refs(natural):
    """tests/v31_obs.refs_of (the fixture test_v31_policy.py uses) equals the real hand_refs wherever it claims to:
    hand play with 1-8 cards and a hand-size setting of at most 8 (slot_head's gate), and zero outside hand play.
    Hand-play states with a setting above 8 (where refs_of is zero by design) are left out."""
    _, obs, _ = natural
    g, h = obs["global"], np.round(obs["entity_counts"][:, 0])
    on = slot_layout({k: th.as_tensor(obs[k]) for k in ("global", "entity_counts", "v3")})[2].numpy()
    hand = g[:, HAND] > 0.5
    small = hand & (h > 0) & (h <= 8) & (np.round(g[:, G_HAND_SIZE] * 15) <= 8)
    assert np.array_equal(on, small) and small.sum() > 100
    keep = small | ~hand
    assert np.array_equal(obs["hand_refs"][keep], refs_of(obs)[keep])
    assert (obs["hand_refs"][small, :, 0] > 0).any(1).all() and not obs["hand_refs"][~hand].any()
