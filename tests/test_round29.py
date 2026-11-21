"""Round 29 (round29_plan.md section 11, Tests): rule LHF (scripts/lhf_rule.py), arm LHF2RR78AOa4, its play-loop
hooks, the Round 29 permission table and routes, list finalization, boss_list and round29_check.

Fixtures are engine states built on the shop09 fixture route (`tests/shop09_support.PyRoute`, seed prefix S9H, deals
909400-909699: a forced boss, a set ante, SelectBlind and snapshot edits; never a whole game). Whole games, where a test
plays one, use only the spent test deals 963000-963059 and admit LHF in-process (monkeypatched admission): no CLI
route reaches LHF on those deals."""
from __future__ import annotations

import copy
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("jackdaw._core")

import lhf_rule as L  # noqa: E402
import lookahead_hand_rule as lhr  # noqa: E402

CTRL, TREAT = "LH2RR78AOa4", "LHF2RR78AOa4"


def key(rank: int, suit: str = "Spades", center: str = "c_base", edition: str = "", seal: str = "", debuff=False,
        bonus: float = 0.0) -> tuple:
    if center == "m_stone":
        return (-1, "", "m_stone", edition, seal, debuff, float(bonus or 50.0))
    return (rank, suit, center, edition, seal, debuff, float(bonus))


STONE = key(0, center="m_stone")


# ------------------------------------------------------------------------------------------------ matching (3.3, H5)
def brute(places, members) -> bool:
    for perm in itertools.permutations(range(len(members)), len(places)):
        if all(lo <= members[i] <= hi for (lo, hi), i in zip(places, perm)):
            return True
    return False


def test_matching_agrees_with_brute_force_on_small_instances_with_repeated_keys():
    rng = np.random.default_rng(29)
    alphabet = [(0, 0, 0), (1, 3, 2), (1, 11, 1), (1, 11, 2), (1, 12, 4), (1, 14, 3)]
    bounds = [L.NEG, L.POS, *alphabet]
    n_true = 0
    for _ in range(3000):
        members = [alphabet[i] for i in rng.integers(len(alphabet), size=int(rng.integers(0, 6)))]
        places = []
        for _ in range(int(rng.integers(0, 5))):
            a, b = sorted((bounds[int(rng.integers(len(bounds)))], bounds[int(rng.integers(len(bounds)))]))
            places.append((a, b))
        want = brute(places, members) if len(places) <= len(members) else False
        assert L.feasible(places, members) == want, (places, members)
        n_true += want
    assert 300 < n_true < 2700                      # both outcomes exercised


def full_hand(slots, hidden):
    return [hidden[i] if v is None else v for i, v in enumerate(slots)]


def run_samples(slots, pool, m_size=0, mark=False, order=True, n=200):
    places = L.build_places(slots, m_size, order)
    out = []
    for s in range(n):
        picks, rest = L.sample_assignment(pool, places, mark, np.random.default_rng([7, s]))
        hidden, m = L.hand_and_m(slots, places, picks)
        out.append((full_hand(slots, hidden), m, rest))
    return out


def descending(hand) -> bool:
    ks = [L.rank_key(k) for k in hand]
    return all(ks[i] >= ks[i + 1] for i in range(len(ks) - 1))


def test_h5_runs_between_face_up_cards_are_sorted_and_complete():
    """Face-down runs between face-up cards: every sample's hand is in descending key order; equal keys at run ends
    are allowed; the unused members are D_s in key order."""
    kq, k9, k5 = key(12, "Hearts"), key(9, "Clubs"), key(5, "Spades")
    slots = [None, kq, None, None, k9, None, k5, None]
    pool = [key(13), key(12, "Hearts"), key(12, "Diamonds"), key(10), key(9, "Clubs"), key(8), key(6), key(5, "Diamonds"),
            key(3), key(2), key(14, "Hearts"), STONE]
    for hand, _, rest in run_samples(slots, pool):
        assert descending(hand), hand
        assert rest == sorted(rest) and len(rest) == len(pool) - 5
    ends = {tuple(h[2:4]) for h, _, _ in run_samples(slots, pool)}
    assert any(kq in pair for pair in ends)          # a key equal to the upper visible key fills the run's top


def test_h5_two_runs_competing_for_one_endpoint_key():
    """Sol r3: a visible Jack of Clubs between two hidden slots, pool {J of Diamonds, J of Clubs}: the upper slot can
    take only the Club (rank-sort order, not public-key order), so the lower must get the Diamond, in every sample."""
    jc, jd = key(11, "Clubs"), key(11, "Diamonds")
    for hand, _, rest in run_samples([None, jc, None], [jd, jc]):
        assert hand == [jc, jc, jd] and rest == []


def test_h5_actually_infeasible_input_raises():
    with pytest.raises(L.Infeasible):
        run_samples([None, key(9), None], [key(10), key(11)], n=1)       # nothing fits below the visible 9
    with pytest.raises(L.Infeasible):
        run_samples([None, None], [key(5), key(13)], mark=True, n=1)    # The Mark: only one face card


def test_h5_slot_between_a_three_and_a_stone_and_one_below_the_stone():
    """Opus r2 N1: a face-down slot between a face-up 3 and a face-up Stone and one below that Stone, with one Stone
    left in Pi: the slot below must take the Stone, so the slot above never does; always filled."""
    slots = [key(9), key(3), None, STONE, None]
    pool = [key(3, "Diamonds"), key(2), STONE, key(13), key(7)]
    seen = set()
    for hand, _, _ in run_samples(slots, pool, n=300):
        assert hand[4] == STONE and hand[2] != STONE and descending(hand), hand
        seen.add(hand[2])
    assert seen == {key(3, "Diamonds"), key(2)}       # both fitting members drawn (uniform among kept members)


def test_h5_order_off_visits_slots_in_order_unbounded():
    slots = [key(2), None, key(14)]                   # out of order: the guard would be off
    out = run_samples(slots, [key(13), key(3)], order=False, n=100)
    assert {h[1] for h, _, _ in out} == {key(13), key(3)}


def test_mark_constrains_hand_and_m_places_to_face_keys():
    pool = [key(11), key(12, "Hearts"), key(13, "Clubs"), key(5), key(10), STONE]
    for hand, m, rest in run_samples([None, key(9), None], pool, m_size=1, mark=True, order=False, n=100):
        assert L.is_face_key(hand[0]) and L.is_face_key(hand[2]) and all(L.is_face_key(k) for k in m)
        assert sorted(rest) == rest and len(rest) == 3


def test_sampler_pick_is_one_integers_call_per_place_over_kept_members():
    """3.3: rng.integers(len(keep)) once per place, even when only one member is kept."""
    calls = []

    class R:
        def integers(self, n):
            calls.append(int(n))
            return 0
    places = L.build_places([None, key(11, "Clubs"), None], 1, True)
    picks, rest = L.sample_assignment([key(11, "Diamonds"), key(11, "Clubs"), key(4)], places, False, R())
    assert calls == [1, 2, 1] and picks == [key(11, "Clubs"), key(4), key(11, "Diamonds")] and rest == []


# ------------------------------------------------------------------------------------------------ stand-ins (3.6)
def route_state(boss: str, deal: int = 909451, ante: int = 4, chips: int | None = 400, edit=None):
    """A forced boss at `ante` after SelectBlind on the shop09 fixture route (seeded S9H deal; a few steps only)."""
    import shop09_support as S
    r = S.PyRoute("v2")
    r.reset(deal)
    r.game._g.apply_setup(json.dumps({"op": "force_boss", "key": boss}))  # noqa: SLF001
    r.game._g.debug_set("ante", float(ante))  # noqa: SLF001
    r.step_type(S.SELECT)
    if chips is not None or edit is not None:
        s = r.snap()
        if chips is not None:
            s["blind"]["chips"] = chips
        if edit is not None:
            s = edit(s) or s
        r.inject(json.dumps(s))
    return r


def snapshot(r) -> dict:
    import rust_shop_state as rs3
    return rs3.snapshot_of(r.rw.cache).d


def test_stand_in_is_a_function_of_the_public_key_alone():
    """Two cards with the same key but different non-key fields (sort id, hands_played_at_create, the bonus /
    perma_bonus split, times_played, original-suit metadata, facing) give the same stand-in."""
    r = route_state("bl_club", chips=None)
    c = copy.deepcopy(snapshot(r)["areas"]["hand"][0])
    a, b = copy.deepcopy(c), copy.deepcopy(c)
    b.update(sort_id=c["sort_id"] + 7, facing="back")
    b["ability"].update(hands_played_at_create=3, bonus=5, perma_bonus=float(a["ability"]["perma_bonus"]) - 5)
    b["base"].update(times_played=4, suit_nominal_original=0.123)
    assert L.public_key(a) == L.public_key(b)
    assert L.stand_in(L.public_key(a), 99) == L.stand_in(L.public_key(b), 99)
    s = L.stand_in(L.public_key(b), 99, forced=True)
    assert s["facing"] == "front" and s["sort_id"] == 99 and s["ability"]["forced_selection"] is True


def test_stand_in_scores_as_the_real_card_with_its_key():
    """Glass, Steel held, Bonus plus perma_bonus (Hiker), Stone, an edition, a seal, a debuffed card: every combo of a
    hand of real engine cards scores the same as the hand of their stand-ins (same ids, same board)."""
    import rust_score as rs
    from rust_baselines import _NodeLive
    from rust_shop_state import card
    r = route_state("bl_club", chips=None)
    g = r.game._g  # noqa: SLF001
    for spec in ({"key": "H_A", "enhancement": "m_glass"}, {"key": "S_K", "enhancement": "m_steel"},
                 {"key": "D_9", "enhancement": "m_bonus"}, {"key": "C_5", "enhancement": "m_stone"},
                 {"key": "H_Q", "edition": "polychrome", "seal": "Red"}, {"key": "S_7", "edition": "holo"},
                 {"key": "C_7", "enhancement": "m_mult", "edition": "foil"}):
        g.apply_setup(json.dumps({"op": "add", **spec}))
    s = r.snap()
    hand = s["areas"]["hand"][-7:]
    hand[2]["ability"]["perma_bonus"] = 12           # Hiker's chips on the Bonus card
    hand[6]["debuff"] = True
    s["areas"]["hand"] = hand
    r.inject(json.dumps(s))
    d = snapshot(r)
    real = d["areas"]["hand"]
    standins = [L.stand_in(L.public_key(c), int(c["sort_id"])) for c in real]
    combos = [c for n in (1, 2, 3, 5) for c in itertools.combinations(range(7), n)][:80]

    def totals(cards):
        b = copy.deepcopy(d)
        b["areas"]["hand"] = copy.deepcopy(cards)
        with rs.rng_context("independent", 77 * 10**7):
            sc = rs.Scorer(_NodeLive(r.game, b, dict_only=True), [card(c) for c in cards], view="honest")
            return [int(sc.total(t)) for t in combos]
    assert totals(real) == totals(standins)
    assert len(set(totals(real))) > 10
