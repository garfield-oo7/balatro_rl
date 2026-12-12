"""The slot head under obs v3 sees the actual hand length (fix round 1, B1 of `notes/decisions/advisor/v3_build_review_astra_r1.md`).

With more than 8 cards in hand (The Serpent draws 3 after a discard of 1; Juggler-free hand size 8 still shows 8 rows)
jackdaw keeps a random 218 of the play/discard combos, so slot k is no longer the k-th combo of `slot_head.layout_tables`.
v3[184] is the hand length / 16 on both routes (build plan 2.1), and `slot_head.slot_layout` turns the head off above 8.

- The Serpent: discard one card -> 10 cards in hand; both routes emit 10/16 and the head is off.
- Property: whenever the head is on, every play/discard slot selects exactly its table entry's cards and every
  PlayHand/Discard entry has a slot (natural lockstep games, the N1 states, the P0 hand-play extremes).
"""
from __future__ import annotations

import numpy as np
import pytest
import torch as th

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402  (puts scripts/ on the path)
import test_v3_public as P  # noqa: E402
import v3_shapes as V  # noqa: E402
from shop09_support import DISCARD, SELECT, Fixture, run_prefix  # noqa: E402
from slot_head import N_SLOTS, slot_layout  # noqa: E402
from test_v3_actions import JOKERS5, Pair, add, hand_to, to_hand  # noqa: E402

SERPENT = Fixture("serpent", 1097000, [("boss", "bl_serpent"), ("step", SELECT), ("step", DISCARD, P._single)])  # noqa: SLF001
NATURAL_DEALS = range(1097500, 1097504)


def head(obs: dict) -> tuple[bool, np.ndarray, np.ndarray]:
    kind, sel, on = slot_layout({k: th.as_tensor(np.asarray(v)[None]) for k, v in obs.items()})
    return bool(on[0]), kind[0].numpy(), sel[0].numpy()


def check_slots(obs: dict, table: list) -> bool:
    """When the head is on: slot i is a play (kind 1) or discard (kind 2) exactly when table entry i is PlayHand (0) or
    Discard (1), and it selects that entry's cards. Returns whether the head is on."""
    on, kind, sel = head(obs)
    if not on:
        return False
    for i, e in enumerate(table):
        if e[0] <= 1:
            assert i < N_SLOTS and kind[i] == e[0] + 1, (i, e, kind[i] if i < N_SLOTS else None)
            assert sorted(e[2]) == np.flatnonzero(sel[i]).tolist(), (i, e, np.flatnonzero(sel[i]).tolist())
    assert int((kind > 0).sum()) == sum(e[0] <= 1 for e in table)
    return True


def test_v3_hand_length_index():
    assert V.V3_HAND == 184 and V.D_V3 == 185


def test_serpent_discard_turns_the_head_off_on_both_routes():
    """Astra's fixture: The Serpent, discard one, three drawn: 10 cards in hand, the hand-size setting still 8."""
    nat = P._nat()  # noqa: SLF001
    seen = []
    for route in (nat, nat.py):
        obs = run_prefix(route, SERPENT)
        n = len(route.game.hand)
        assert n == 10 and round(float(obs["global"][15]) * 15) == 8
        assert obs["v3"][V.V3_HAND] == np.float32(n / 16)
        on, _, _ = head(obs)
        assert not on
        assert not check_slots(obs, route.table())
        seen.append(np.asarray(obs["v3"]).copy())
    assert np.array_equal(seen[0], seen[1])


def test_v3_policy_slot_term_is_zero_under_the_serpent():
    """The trained policy's view: a V3Policy with a non-zero slot head adds nothing with 10 cards in hand, and adds a
    term when the same state has 8 (v3[184] set back to 8/16)."""
    import gymnasium as gym
    from test_v3_policy_refs import randomize
    from v3_policy import V3Policy
    nat = P._nat()  # noqa: SLF001
    obs = run_prefix(nat, SERPENT)
    pol = randomize(V3Policy(nat.env.observation_space, gym.spaces.Discrete(V.ACTIONS_V3), lambda _: 3e-4))
    t = {k: th.as_tensor(np.asarray(v)[None]) for k, v in obs.items()}
    with th.no_grad():
        latent = pol.extract_latent(t)
        assert not pol.slot_term(t, latent).any()
        t["v3"][0, V.V3_HAND] = 0.5
        assert pol.slot_term(t, latent).any()


def test_hand_length_is_public_on_every_phase_both_routes():
    """v3[184] is len(hand)/16 on both routes: 8 in hand play, 0 at blind select and in the shop."""
    p = Pair(1097400)
    assert p.obs["v3"][V.V3_HAND] == 0
    to_hand(p)
    assert p.obs["v3"][V.V3_HAND] == np.float32(len(p.snap()["areas"]["hand"]) / 16) == 0.5
    s = p.snap()
    p.inject(hand_to(s, 12))
    assert p.obs["v3"][V.V3_HAND] == np.float32(12 / 16) and not head(p.obs)[0]


@pytest.mark.parametrize("deal", NATURAL_DEALS)
def test_head_on_means_slots_match_natural_lockstep(deal):
    p = Pair(deal)
    rng = np.random.default_rng(deal)
    on = 0
    p.done = False
    for _ in range(600):
        on += check_slots(p.obs, p.table())
        if p.done or not p.mask().any():
            break
        p.step(S.menu_driver(rng, p.mask(), p.table(), p.obs))
    assert on > 0


def test_head_on_means_slots_match_n1_states():
    """The N1 states (face-down bosses, discards under gated bosses, conditional jokers, packs, shops)."""
    on = 0
    for name in P.STATES:
        d, _ = P._base(name)  # noqa: SLF001
        for route in (P._py(), P._nat()):  # noqa: SLF001
            m = P._member(route, d)  # noqa: SLF001
            on += check_slots(m["obs"], m["table"])
    assert on >= 10, on


@pytest.mark.parametrize("hand,held,expect_on", [(8, 0, True), (8, 5, True), (9, 0, False), (11, 10, False)])
def test_head_on_means_slots_match_p0_hand_tables(hand, held, expect_on):
    """P0's hand-play extremes (8 cards with held World: 930 entries) and hands above 8 (subsampled combos) with the
    hand-size setting kept at 8, as The Serpent leaves it."""
    p = Pair(1097401)
    to_hand(p)
    s = hand_to(p.snap(), hand)
    s["game"]["hand_size"] = 8
    p.inject(add(add(s, JOKERS5), ["c_world"] * held))
    assert round(float(p.obs["global"][15]) * 15) == 8
    assert check_slots(p.obs, p.table()) is expect_on
