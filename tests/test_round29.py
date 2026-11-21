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


# ------------------------------------------------------------------------------------------------ the tracker (H3-H5)
def step_exact(r, t: int, targets=None, entity=None):
    """Step the action of type `t` with exactly these card targets (and entity), legal under the mask."""
    import shop09_support as S
    return r.step_type(t, lambda e: (targets is None or e[2] == list(targets)) and (entity is None or e[1] == entity))


def drive(r, tr, t: int, targets=None, entity=None):
    """One live step under the tracker, as the play loop drives it: observe the state, `before` the action, step."""
    d = snapshot(r)
    tr.observe(d)
    tr.before(d, t, targets)
    step_exact(r, t, targets, entity)
    d2 = snapshot(r)
    tr.observe(d2)
    return d2


def ids(cards) -> list[int]:
    return [int(c["sort_id"]) for c in cards]


def test_h3_memory_after_face_down_and_face_up_discards_reveal_and_removal():
    """The House: discarding face-down cards records their opaque ids (M), a face-up discard and a revealed play do
    not; Pi = draw pile + face-down hand + M; after both face-down discards remove every hidden hand card, the F
    decision is valid with no hidden hand slot and M non-empty (the hidden path); an M id leaving the pile drops."""
    import shop09_support as S
    r = route_state("bl_house")
    tr = L.Tracker()
    d0 = snapshot(r)
    tr.observe(d0)
    assert tr.token is not None and tr.m == [] and tr.guard_mark and tr.guard_order
    down0 = ids(d0["areas"]["hand"])
    d1 = drive(r, tr, S.DISCARD, [0, 1, 2, 3, 4])
    assert tr.m == down0[:5] and all(i in ids(d1["areas"]["discard"]) for i in tr.m)
    hand = d1["areas"]["hand"]
    assert [c["facing"] for c in hand].count("back") == 3           # The House: later draws are face up
    pub = L.project(d1, tr.live_m(), tr.guard_mark, tr.guard_order, None)
    assert pub["m_size"] == 5 and pub["n_face_down"] == 3 and len(pub["pool"]) == len(d1["areas"]["deck"]) + 8
    up = [i for i, c in enumerate(hand) if c["facing"] == "front"]
    d2 = drive(r, tr, S.DISCARD, [up[0]])                              # a face-up discard: M unchanged
    assert tr.m == down0[:5]
    pub2 = L.project(d2, tr.live_m(), True, True, None)
    assert pub2["m_size"] == 5 and len(pub2["known"]) == 1
    down = [i for i, c in enumerate(d2["areas"]["hand"]) if c["facing"] == "back"]
    d3 = drive(r, tr, S.DISCARD, down)                                  # the last face-down hand cards
    assert len(tr.m) == 8
    pub3 = L.project(d3, tr.live_m(), True, True, None)
    assert pub3["n_face_down"] == 0 and pub3["m_size"] == 8           # anonymous discards only: the hidden path
    d4 = drive(r, tr, S.PLAY, [0])                                      # a revealed play goes to known out-of-draw
    pub4 = L.project(d4, tr.live_m(), True, True, None)
    assert pub4["m_size"] == 8 and len(pub4["known"]) == len(d4["areas"]["discard"]) - 8
    d5 = copy.deepcopy(d4)                                              # an M card removed from the pile
    d5["areas"]["discard"] = [c for c in d5["areas"]["discard"] if int(c["sort_id"]) != tr.m[0]]
    tr.observe(d5)
    assert len(tr.m) == 7


def test_h3_disable_and_new_blind_reset_memory():
    import shop09_support as S
    r = route_state("bl_house")
    tr = L.Tracker()
    drive(r, tr, S.DISCARD, [0, 1])
    assert len(tr.m) == 2
    d = copy.deepcopy(snapshot(r))
    d["blind"]["disabled"] = True                                       # Chicot / Luchador: Pi = draw pile, M ignored
    for c in d["areas"]["hand"]:
        c["facing"] = "front"
    tr.observe(d)
    assert tr.live_m() == [] and tr.disabled
    pub = L.project(d, [999999], True, True, None)                      # M is ignored when disabled
    assert pub["m_size"] == 0 and len(pub["pool"]) == len(d["areas"]["deck"]) and pub["disabled"]
    d2 = copy.deepcopy(snapshot(r))
    d2["game"]["round"] = int(d2["game"]["round"]) + 3                  # another blind: everything resets
    tr.observe(d2)
    assert tr.m == [] and not tr.disabled and tr.guard_mark and tr.guard_order
    d3 = copy.deepcopy(d2)
    d3["blind"]["key"] = "bl_club"                                      # out of scope: idle
    tr.observe(d3)
    assert tr.token is None and tr.m == []


def test_h3_h4_consumable_on_a_hidden_card_and_cryptid_copy_drop_both_guards():
    """3.2 consumable cases: Strength on a face-down card keeps it hidden and unsorted (its new key joins Pi in place of
    the old one, a loss of the vanilla reveal link) and drops both guards; Cryptid's copies of a face-down card arrive
    face up (visible, outside Pi), Pi unchanged."""
    for spec in ("c_strength", "c_cryptid"):
        r = route_state("bl_house")
        r.game._g.apply_setup(json.dumps({"op": "add", "key": spec}))  # noqa: SLF001
        r.inject(json.dumps(r.snap()))
        tr = L.Tracker()
        d0 = snapshot(r)
        tr.observe(d0)
        assert tr.guard_mark and tr.guard_order
        pool0 = L.project(d0, [], True, True, None)["pool"]
        d1 = drive(r, tr, L.USE_CONSUMABLE, [0], 0)
        assert not tr.guard_mark and not tr.guard_order and tr.consumable
        pub = L.project(d1, tr.live_m(), tr.guard_mark, tr.guard_order, None)
        hand = d1["areas"]["hand"]
        assert pub["mark"] is False and pub["guard_order"] is False and len(pub["pool"]) == len(pool0)
        if spec == "c_strength":
            c = hand[0]
            assert int(c["sort_id"]) == ids(d0["areas"]["hand"])[0] and c["facing"] == "back"
            assert L.public_key(c) != L.public_key(d0["areas"]["hand"][0]) and L.public_key(c) in pub["pool"]
        else:
            new = [c for c in hand if int(c["sort_id"]) not in ids(d0["areas"]["hand"])]
            assert len(new) == 2 and all(c["facing"] == "front" for c in new) and pub["pool"] == pool0


def test_h4_pareidolia_held_or_sold_drops_only_the_mark_guard():
    tr = L.Tracker()
    r = route_state("bl_mark")
    d = snapshot(r)
    tr.observe(d)
    assert tr.guard_mark and tr.guard_order
    pub = L.project(d, [], tr.guard_mark, tr.guard_order, None)
    assert pub["mark"] is True
    d2 = copy.deepcopy(d)
    d2["areas"]["jokers"] = [{**copy.deepcopy(d2["areas"]["jokers"][0] if d2["areas"]["jokers"] else
                                               {"sort_id": 9999, "ability": {}}), "center": "j_pareidolia"}]
    tr.observe(d2)                                    # held at any time in the blind
    tr.observe(d)                                     # then sold (or an Invisible Joker copy gone): stays dropped
    assert not tr.guard_mark and tr.guard_order
    pub = L.project(d, [], tr.guard_mark, tr.guard_order, None)
    assert pub["mark"] is False and pub["guard_order"] is True


def test_h5_dna_play_drops_only_the_order_guard_and_unsorted_face_up_cards_drop_it():
    tr = L.Tracker()
    r = route_state("bl_wheel")
    d = snapshot(r)
    tr.observe(d)
    d2 = copy.deepcopy(d)
    d2["areas"]["jokers"] = [{"sort_id": 9998, "center": "j_dna", "ability": {}}]
    tr.before(d2, L.PLAY, [0])                        # a PlayHand with DNA in the pre-action jokers
    assert not tr.guard_order and tr.guard_mark
    tr2 = L.Tracker()
    tr2.observe(d)
    d3 = copy.deepcopy(d)                             # an unsorted DNA insertion with zero sorting draws
    up = [i for i, c in enumerate(d3["areas"]["hand"]) if c["facing"] == "front"]
    h = d3["areas"]["hand"]
    h[up[0]], h[up[-1]] = h[up[-1]], h[up[0]]
    tr2.observe(d3)
    assert not tr2.guard_order and tr2.guard_mark
    tr3 = L.Tracker()
    d4 = copy.deepcopy(d)
    d4["game"]["hand_sort"] = "suit desc"
    tr3.observe(d4)
    assert not tr3.guard_order and tr3.guard_mark
