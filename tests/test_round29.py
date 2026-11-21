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
def route_state(boss: str, deal: int = 909451, ante: int = 4, chips: int | None = 400, edit=None, pre=()):
    """A forced boss at `ante` after SelectBlind on the shop09 fixture route (seeded S9H deal; a few steps only);
    `pre`: engine `add` specs applied before the blind's first draw."""
    import shop09_support as S
    r = S.PyRoute("v2")
    r.reset(deal)
    r.game._g.apply_setup(json.dumps({"op": "force_boss", "key": boss}))  # noqa: SLF001
    for spec in pre:
        r.game._g.apply_setup(json.dumps({"op": "add", **spec}))  # noqa: SLF001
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


# ------------------------------------------------------------------------------------------------ H1, H2 (sections 3.6, 4)
def short_round(s: dict) -> dict:
    """Fewer hands and discards: a cheaper search on the same rule."""
    s["current_round"].update(hands_left=2, discards_left=1)
    return s


@pytest.fixture
def scorer_inputs(monkeypatch):
    """Every board snapshot the dict scorer imports (rust_score.Scorer._edited_dict's result), in order."""
    import rust_score as rs
    got: list[dict] = []
    orig = rs.Scorer._edited_dict

    def rec(self, g, hand):
        d = orig(self, g, hand)
        got.append(copy.deepcopy(d))
        return d
    monkeypatch.setattr(rs.Scorer, "_edited_dict", rec)
    return got


def lhf_decide(r, m_ids=(), guard_mark=True, guard_order=True, k=3, boards=None):
    """One LHF decision on the route's live state with the tracker preset; the game and every generator unchanged."""
    import shop09_support as S
    d = snapshot(r)
    p = L.LHFHand(8, 2, 4, False, 8)
    p.start(1)
    p.k = k
    p.tracker.m, p.tracker.pareidolia, p.tracker.dna = list(m_ids), not guard_mark, not guard_order
    p.tracker.token = L.Tracker.blind_token(d)
    live0 = r.game._g.snapshot()  # noqa: SLF001
    gen0 = copy.deepcopy(r.base._np_rng.bit_generator.state)  # noqa: SLF001
    np_state = np.random.get_state()[1].copy()
    n0 = len(boards) if boards is not None else 0
    table = r.base._action_table  # noqa: SLF001
    a = p.choose(r.rw, d, table, r.mask())
    assert r.game._g.snapshot() == live0 and r.base._np_rng.bit_generator.state == gen0  # noqa: SLF001
    assert (np.random.get_state()[1] == np_state).all()
    row = None
    if a is not None:
        p.note(963000, 10, k, d, table, a, a, 1.0)
        row = {x: v for x, v in p.log[-1].items() if x != "seconds"}
    return {"action": None if a is None else S.fa_tuple(table[a]), "pub": None if p.last_pub is None else
            L.public_json(p.last_pub), "row": row, "f": p.last_f, "k": p.k,
            "boards": None if boards is None else [json.dumps(b, sort_keys=True) for b in boards[n0:]], "player": p}


def pi_ids(s: dict, m_ids) -> list[int]:
    hand = s["areas"]["hand"]
    return ids(s["areas"]["deck"]) + [int(c["sort_id"]) for c in hand if c["facing"] == "back"] + list(m_ids)


def vary(s: dict, kind: str, m_ids, mark: bool, order: bool, seed: int = 0):
    """H1's hidden-state changes with the public view fixed: (a) `swap` exchanges hidden identities between a hidden
    hand place and a deck card fitting its run (and between an M place and a deck card), (b) `deck` permutes the draw
    pile, (c) `relabel` permutes Pi's opaque ids by a bijection, M remapped."""
    s = copy.deepcopy(s)
    rng = np.random.default_rng(seed)
    hand, deck, disc = s["areas"]["hand"], s["areas"]["deck"], s["areas"]["discard"]
    m = list(m_ids)
    elig = L.is_face_key if mark else (lambda k: True)
    if kind == "deck":
        s["areas"]["deck"] = [deck[i] for i in rng.permutation(len(deck))]
    elif kind == "swap":
        slots = [None if c["facing"] == "back" else L.public_key(c) for c in hand]
        places = {p.index: p for p in L.build_places(slots, 0, order)}
        done = 0
        for i, p in places.items():
            k0 = L.public_key(hand[i])
            js = [j for j, c in enumerate(deck) if L.public_key(c) != k0 and elig(L.public_key(c))
                  and p.lo <= L.rank_key(L.public_key(c)) <= p.hi]
            if js:
                j = js[int(rng.integers(len(js)))]
                hand[i], deck[j] = {**deck[j], "facing": "back"}, {**hand[i], "facing": "front"}
                done += 1
                break
        for x, c in enumerate(disc):
            if int(c["sort_id"]) in m:
                js = [j for j, e in enumerate(deck) if L.public_key(e) != L.public_key(c) and elig(L.public_key(e))]
                if js:
                    j = js[0]
                    m[m.index(int(c["sort_id"]))] = int(deck[j]["sort_id"])
                    disc[x], deck[j] = deck[j], c
                    done += 1
                break
        assert done
    elif kind == "relabel":
        old = pi_ids(s, m)
        new = [old[i] for i in rng.permutation(len(old))]
        mp = dict(zip(old, new))
        for area in ("deck", "hand", "discard"):
            for c in s["areas"][area]:
                if int(c["sort_id"]) in mp and (area != "hand" or c["facing"] == "back") and \
                        (area != "discard" or int(c["sort_id"]) in m_ids):
                    c["sort_id"] = mp[int(c["sort_id"])]
        m = [mp[i] for i in m]
    return s, m


def h1_fixture(name: str):
    """(route, M ids, guard_mark, guard_order, mark active) for the H1 fixtures of the four bosses."""
    import shop09_support as S
    if name == "house_all_face_down":
        return route_state("bl_house", chips=300, edit=short_round), [], True, True, False
    if name == "mark_m_nonempty":
        r = route_state("bl_mark", chips=300, edit=lambda s: s)
        tr = L.Tracker()
        down = [i for i, c in enumerate(snapshot(r)["areas"]["hand"]) if c["facing"] == "back"]
        drive(r, tr, S.DISCARD, down[:1])
        r.inject(json.dumps(short_round(r.snap())))
        return r, tr.live_m(), True, True, True
    if name == "mark_pareidolia":
        r = route_state("bl_mark", chips=300, edit=short_round, pre=[{"key": "j_pareidolia"}])
        assert all(c["facing"] == "back" for c in snapshot(r)["areas"]["hand"])
        return r, [], False, True, False
    if name == "wheel_runs":
        return route_state("bl_wheel", chips=300, edit=short_round), [], True, True, False
    if name == "fish_after_play":
        r = route_state("bl_fish", chips=5000)
        r.step_type(S.PLAY)
        s = r.snap()
        s["blind"]["chips"] = int(s["game"]["chips"]) + 300
        r.inject(json.dumps(short_round(s)))
        return r, [], True, True, False
    raise KeyError(name)


H1_FIXTURES = ["house_all_face_down", "mark_m_nonempty", "mark_pareidolia", "wheel_runs", "fish_after_play"]


@pytest.mark.parametrize("name", H1_FIXTURES)
def test_h1_invariance_under_hidden_changes(name, scorer_inputs):
    """H1: with the public view, Mark constraint, guards and network proposal fixed, exchanging hidden identities,
    permuting the deck and relabelling Pi's opaque ids leave the public inputs, every sampled board, the action and
    the decision row byte-identical."""
    r, m, gm, go, mark = h1_fixture(name)
    s0 = r.snap()
    base = lhf_decide(r, m, gm, go, boards=scorer_inputs)
    assert base["f"]["path"] == "hidden" and base["row"]["lhf"] == 1 and len(base["boards"]) >= L.S
    assert json.loads(base["pub"])["mark"] is mark
    if name == "mark_pareidolia":
        assert json.loads(base["pub"])["guard_mark"] is False
    if name == "mark_m_nonempty":
        assert base["row"]["m_size"] == 1
    for kind in ("swap", "deck", "relabel"):
        s, m2 = vary(s0, kind, m, mark, go)
        assert s != s0
        r.inject(json.dumps(s))
        got = lhf_decide(r, m2, gm, go, boards=scorer_inputs)
        for part in ("pub", "action", "row", "boards", "k"):
            assert got[part] == base[part], f"{name} {kind}: {part} differs"
        assert got["f"].get("values") == base["f"].get("values")        # H4: the candidate values too
        r.inject(json.dumps(s0))


def test_h1_plain_path_after_disable_ignores_m_and_hidden_order(scorer_inputs):
    """The plain path (a disabled blind with anonymous discards: M ignored, Pi = the draw pile): deck order and opaque
    ids varied, the same canonical snapshot, boards and action (T1's H1 on the plain path)."""
    import shop09_support as S
    r = route_state("bl_house", chips=300)
    tr = L.Tracker()
    drive(r, tr, S.DISCARD, [0, 1])
    s = short_round(r.snap())
    s["blind"]["disabled"] = True
    for c in s["areas"]["hand"]:
        c["facing"] = "front"
    r.inject(json.dumps(s))
    s0 = r.snap()
    base = lhf_decide(r, tr.live_m(), boards=scorer_inputs)
    assert base["f"]["path"] == "plain" and base["row"]["m_size"] == 0 and base["row"]["path"] == "plain"
    assert base["boards"]
    for kind in ("deck", "relabel"):
        s1, _ = vary(s0, kind, [], False, True)
        r.inject(json.dumps(s1))
        got = lhf_decide(r, tr.live_m(), boards=scorer_inputs)
        for part in ("pub", "action", "row", "boards"):
            assert got[part] == base[part], f"plain {kind}: {part} differs"


@pytest.mark.parametrize("name", ["house_all_face_down", "mark_m_nonempty"])
def test_h2_provenance_of_every_scored_board(name, monkeypatch):
    """H2: on the root and every descendant, every card dict is a face-up card's own scrubbed dict or a factory
    stand-in (object identity), keys canonical, ids synthetic (>= the live counter) for every reconstructed card,
    unique, each card exactly once; the deck is the node pool in key order (never live pile order); no live hidden id
    reaches a board; each imported board's counter is above its largest id and the live counter is unchanged; a
    depth-two node holds a card drawn at the first level that the next level discarded or played."""
    r, m, gm, go, _ = h1_fixture(name)
    d = snapshot(r)
    nid = int(d["sim"]["next_sort_id"])
    hidden_ids = set(pi_ids(d, m))
    worlds: list = []
    orig = L.World.__init__

    def init(self, *a, **kw):
        orig(self, *a, **kw)
        self.capture = []
        worlds.append(self)
    monkeypatch.setattr(L.World, "__init__", init)
    out = lhf_decide(r, m, gm, go)
    assert out["f"]["path"] == "hidden" and len(worlds) == L.S
    pub = out["player"].last_pub
    up = {id(s["card"]) for s in pub["slots"] if not s["down"]}
    assert json.loads(r.game._g.snapshot())["sim"]["next_sort_id"] == nid  # noqa: SLF001
    drawn_then_removed = 0
    for w in worlds:
        assert w.capture, "every sample world built boards"
        reg = {id(c) for c in w.registry.values()}
        universe = {int(c.sort_id) for c in w.hand0 + w.deck0} | {int(c["sort_id"]) for c in w.out}
        deck0 = {int(c.sort_id) for c in w.deck0}
        for cap in w.capture:
            cards = cap["hand"] + cap["deck"] + cap["discard"]
            assert all(id(c) in reg for c in cards)
            got = [int(c["sort_id"]) for c in cards]
            assert len(got) == len(set(got)) and set(got) == universe
            assert not (set(got) & hidden_ids)
            for c in cards:
                if id(c) not in up:
                    assert int(c["sort_id"]) >= nid and c["facing"] == "front"
                    assert L.public_key(c) == L.public_key(L.stand_in(L.public_key(c), int(c["sort_id"])))
            assert [L.public_key(c) for c in cap["deck"]] == sorted(L.public_key(c) for c in cap["deck"])
            b = cap["board"]
            assert b["sim"]["next_sort_id"] > max(int(c["sort_id"]) for a in L.PLAYING for c in b["areas"][a])
            hand_ids = {int(c["sort_id"]) for c in cap["hand"]}
            removed = {int(c["sort_id"]) for c in cap["discard"]} - {int(c["sort_id"]) for c in w.out}
            drawn_then_removed += bool(removed & deck0) and not (hand_ids <= {int(c.sort_id) for c in w.hand0})
    assert drawn_then_removed > 0


# ------------------------------------------------------------------------------------------------ the rule (3.4), terminal rule
class FakeWorld:
    """A world whose every node scores `per_card` chips per card of the best (whole-hand) combo; counts scorer calls."""

    def __init__(self, per_card: int = 1) -> None:
        self.calls, self.per_card = 0, per_card

    def best(self, hand, deck, combos):
        self.calls += 1
        c = tuple(range(min(len(hand), 5)))
        return c, self.per_card * len(c)


def test_terminal_rule_all_slot_play_with_exhausted_pile_and_greedy_hand_exhaustion():
    """3.4 step 5: a node with positive need and an empty hand (an all-slot root play, the draw pile exhausted, another
    hand left) is 0 with no scorer call; need met is 1 with no call; a greedy playout that exhausts its hand stops at
    0 before scoring the empty hand."""
    from rust_shop_state import card
    a, b, c, e = (card(L.stand_in(key(r), 1000 + r)) for r in (9, 5, 7, 3))
    w = FakeWorld()
    look = L.LHFLook(1, 1, world=w)
    look.rng = np.random.default_rng(1)
    assert look.value(None, [], [], 2, 1, 10, 1) == 0.0 and w.calls == 0
    assert look.value(None, [a], [], 2, 1, 0, 1) == 1.0 and w.calls == 0
    assert look.value(None, [a], [], 0, 1, 5, 1) == 0.0 and w.calls == 0
    assert look.greedy_playout(None, [a, b], [], 3, 100) == 0.0 and w.calls == 1   # played both, then empty
    w2 = FakeWorld()
    look2 = L.LHFLook(1, 1, world=w2)
    look2.rng = np.random.default_rng(1)
    assert look2.greedy_playout(None, [a, b], [c, e], 3, 3) == 1.0 and w2.calls == 2


def test_root_value_last_hand_short_pile_and_batch_prefix():
    """3.4 step 4: a play that misses need with the last hand is 0 (no continuation); with the pile shorter than the
    removed slots the batch is the whole pile, taken by the sample's permutation prefix."""
    from rust_shop_state import card
    r = route_state("bl_house", chips=300)
    pub = L.project(snapshot(r), [], True, True, None)
    pub["deck_size"] = 2
    pub["pool"] = pub["pool"][:10]                   # 8 hidden + a 2-card pile
    w, perm, s = L.worlds(pub, 0, r.game)[0]
    assert len(w.deck0) == 2 and sorted(perm.tolist()) == [0, 1]
    assert L.root_value(w, perm, 0, s, True, (0,), 5, 10, 1, 1) == 0.0 and w.n_boards == 0
    assert L.root_value(w, perm, 0, s, True, (0,), 12, 10, 1, 1) == 1.0 and w.n_boards == 0
    v = L.root_value(w, perm, 0, s, False, (0, 1, 2, 3, 4), 0, 10**9, 2, 1)
    assert v == 0.0 and w.n_boards > 0                # 5 removed, both pile cards drawn, the rest searched


def offered_of(r):
    import lhf_rule as LL
    return LL.offered(r.base._action_table, r.mask(), None)  # noqa: SLF001


def test_rule_candidates_values_and_selection_on_a_fixture_where_samples_disagree(monkeypatch):
    """3.4 steps 1-4 and 7: the samples' best plays differ; candidates are exact legal table entries (each sample's
    best play plus its keep-set complements with an exact legal entry; a masked complement is omitted); the chosen
    entry maximizes its own across-sample mean value (ties: play, then lower index); no legal discards gives the
    clear-fraction shortcut."""
    r = route_state("bl_house", chips=260, edit=short_round)
    d = snapshot(r)
    pub = L.project(d, [], True, True, None)
    play, disc = offered_of(r)
    seen = {}
    orig = L.pv.keep_sets_v2

    def ks(hand, best):
        out = orig(hand, best)
        seen.setdefault("comps", []).append([tuple(i for i in range(len(hand)) if i not in k) for k in out])
        return out
    monkeypatch.setattr(L.pv, "keep_sets_v2", ks)
    masked = None
    import rust_score as rs
    with rs.rng_context("independent", 5 * 10**9):
        out, info = L.decide_hidden(pub, 7, r.game, play, disc)
    comps = {c for cs in seen["comps"] for c in cs}
    legal_comps = {disc[c] for c in comps if c in disc}
    assert info["n_cand"] >= 3 and info["shortcut"] == ""
    vals = {int(j): v for j, v in info["values"].items()}
    assert set(vals) - set(play.values()) <= legal_comps
    best = max(vals, key=lambda j: (vals[j], j in set(play.values()), -j))
    assert out == best and info["best_value"] == vals[out]
    masked = next(iter(sorted(legal_comps)))       # mask one complement out: it is never a candidate
    disc2 = {t: j for t, j in disc.items() if j != masked}
    seen.clear()
    with rs.rng_context("independent", 5 * 10**9):
        out2, info2 = L.decide_hidden(pub, 7, r.game, play, disc2)
    assert str(masked) not in info2["values"]
    plays = set()
    for w, _, _ in L.worlds(pub, 7, r.game):
        with rs.rng_context("independent", 6 * 10**9):
            sc = rs.Scorer(w.holder(w.hand0, w.deck0), w.hand0, view="honest")
            row = {j: sc.total(t) for t, j in play.items()}
        plays.add(max(row, key=lambda j: (row[j], -j)))
    assert len(plays) >= 2                           # the samples favor different root moves
    with rs.rng_context("independent", 5 * 10**9):
        out3, info3 = L.decide_hidden(pub, 7, r.game, play, {})
    assert info3["shortcut"] == "no_discard" and out3 in play.values()


def test_t1_plain_path_equals_lh_v2_procedure_on_the_same_canonical_fixture():
    """T1: on a non-F state, LHF's plain path (canonical snapshot, synthetic ids, terminal rule) picks the table entry
    LH v2 picks, with the same option values, at the same k."""
    import rust_score as rs
    r = route_state("bl_club", chips=300)
    d = snapshot(r)
    v2 = lhr.LookaheadHandV2Var(8, 2, 4, False, 8)
    v2.start(1)
    v2.k = 5
    a_v2 = v2.choose(r.rw, d, r.base._action_table, r.mask())  # noqa: SLF001
    assert a_v2 is not None and v2.last_options
    pub = L.project(d, [], True, True, None)
    play, disc = offered_of(r)
    with rs.rng_context("independent", lhr.seed_base(lhr.LH_SEED, 5)):
        a_pl, info = L.decide_plain(pub, 5, r.game, play, disc, 8, 2)
    assert a_pl == a_v2
    assert info["best_value"] == round(max(v for _, v in v2.last_options), 6)


def test_t1_non_f_decisions_are_lh_v2s_own():
    """T1: outside F blinds LHF is LH v2 itself: the same action, k, log row and draw counters over two decisions of
    one blind (the second checks the first's draw)."""
    import shop09_support as S
    rows = {}
    for cls in ("v2", "lhf"):
        r = route_state("bl_club", chips=900)
        p = lhr.LookaheadHandV2Var(8, 2, 4, False, 8) if cls == "v2" else L.LHFHand(8, 2, 4, False, 8)
        p.start(1)
        out = []
        for step in range(2):
            d = snapshot(r)
            table = r.base._action_table  # noqa: SLF001
            k0 = p.k
            a = p.choose(r.rw, d, table, r.mask())
            p.note(963000, step, k0, d, table, a, a, 0.0)
            out.append(S.fa_tuple(table[a]))
            r.env.step(a)
        rows[cls] = (out, p.k, [{x: v for x, v in row.items() if x != "seconds"} for row in p.log],
                     {x: v for x, v in p.row_fields().items() if x.startswith("lh_")})
    assert rows["v2"] == rows["lhf"]
    assert rows["lhf"][3]["lh_draw_checked"] == 1


def test_h2_both_paths_import_synthetic_ids_above_the_live_counter(scorer_inputs, monkeypatch):
    """R3-B1 (H2, both F paths): every imported board has reconstructed ids at or above the live sim.next_sort_id and
    its own counter above its largest id, and the live counter is unchanged; on the hidden path the scorer imports
    exactly the areas World.board prepared (no swap edit)."""
    import shop09_support as S
    prepared: list = []
    orig = L.World.board

    def board(self, hand, deck):
        b = orig(self, hand, deck)
        prepared.append(json.dumps({a: [int(c["sort_id"]) for c in b["areas"][a]] for a in L.PLAYING}))
        return b
    monkeypatch.setattr(L.World, "board", board)
    r = route_state("bl_wheel", chips=300, edit=short_round)
    nid = int(snapshot(r)["sim"]["next_sort_id"])
    up = {int(c["sort_id"]) for c in snapshot(r)["areas"]["hand"] if c["facing"] == "front"}
    n_a = len(scorer_inputs)
    out = lhf_decide(r, boards=scorer_inputs)
    mine = scorer_inputs[n_a:]
    assert out["f"]["path"] == "hidden" and len(mine) == len(prepared)
    imported = [json.dumps({a: [int(c["sort_id"]) for c in b["areas"][a]] for a in L.PLAYING}) for b in mine]
    assert imported == prepared
    r2 = route_state("bl_house", chips=300)
    tr = L.Tracker()
    drive(r2, tr, S.DISCARD, [0, 1])
    s = short_round(r2.snap())
    s["blind"]["disabled"] = True
    for c in s["areas"]["hand"]:
        c["facing"] = "front"
    r2.inject(json.dumps(s))
    up2 = {int(c["sort_id"]) for c in snapshot(r2)["areas"]["hand"]}
    nid2 = int(snapshot(r2)["sim"]["next_sort_id"])
    n0 = len(scorer_inputs)
    out2 = lhf_decide(r2, tr.live_m(), boards=scorer_inputs)
    assert out2["f"]["path"] == "plain" and len(scorer_inputs) > n0
    for b, live_nid, faceup in [(b, nid, up) for b in mine] + [(b, nid2, up2) for b in scorer_inputs[n0:]]:
        got = [int(c["sort_id"]) for a in L.PLAYING for c in b["areas"][a]]
        assert b["sim"]["next_sort_id"] > max(got) and len(got) == len(set(got))
        assert all(i >= live_nid for i in set(got) - faceup)
        assert any(i >= live_nid for i in got)
    assert int(snapshot(r2)["sim"]["next_sort_id"]) == nid2 and int(snapshot(r)["sim"]["next_sort_id"]) == nid


def test_live_h2_check_on_and_off_play_the_same(monkeypatch):
    """The smoke's live H2 check (LHF_H2_CHECK=1) checks every board and changes nothing in play."""
    r = route_state("bl_mark", chips=300, edit=short_round)
    off = lhf_decide(r)
    monkeypatch.setenv(L.H2_ENV, "1")
    n0 = L._H2["checked"]
    on = lhf_decide(r)
    assert L._H2["checked"] > n0 and L._H2["forbidden"] is None
    for part in ("pub", "action", "row", "k"):
        assert on[part] == off[part]


def test_tracker_fails_closed_when_the_hooks_did_not_observe_the_blind():
    r = route_state("bl_house", chips=300)
    d = snapshot(r)
    p = L.LHFHand(8, 2, 4, False, 8)
    p.start(1)
    with pytest.raises(AssertionError, match="tracker did not observe"):
        p.choose(r.rw, d, r.base._action_table, r.mask())  # noqa: SLF001
    p.tracker.observe(d)
    assert p.choose(r.rw, d, r.base._action_table, r.mask()) is not None  # noqa: SLF001


# ------------------------------------------------------------------------------------------------ arm, identity, inertness (3.7, 11)
LH_BLOCK_SHA = "a23fe4a22c2e1f35c0c52d441bc8e6ee71a83737190400a9e8ee3c9a7246ebf8"   # Round 27's recorded LH2RR78AOa4 lh


def test_arm_identity_block_and_baseline_digests(monkeypatch):
    """LHF2RR78AOa4 = LH2RR78AOa4 + `lhf`; its identity is the control's plus one `lhf` block binding the module's
    sha256; obs v2 7d6e2895, RR c0a5989a, RR78 8c0bc928 and the control's lh block (Round 27's recorded bytes) hold."""
    import hashlib
    import public_view as pv
    import replacement_rule as rao
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    assert rss.ARMS[TREAT] == {**rss.ARMS[CTRL], "lhf": True}
    assert [a for a, v in rss.ARMS.items() if v.get("lhf")] == [TREAT] and rss.lhf_arm(TREAT) and not rss.lhf_arm(CTRL)
    assert pv.digest().startswith("7d6e2895") and rao.rr_config()["digest"].startswith("c0a5989a")
    assert rao.rr78_config()["digest"].startswith("8c0bc928")
    assert hashlib.sha256(json.dumps(rss.lh_config(CTRL), sort_keys=True).encode()).hexdigest() == LH_BLOCK_SHA
    assert rss.lh_config(TREAT) == rss.lh_config(CTRL)
    monkeypatch.setattr(rsp, "check_trained_version", lambda p: None)
    path, flags = "tests/test_round29.py", {"actions": 640}
    x, y = rsp.identity(path, flags, CTRL), rsp.identity(path, flags, TREAT)
    assert {k: v for k, v in y.items() if k != "lhf"} == x and "lhf" not in x
    b = y["lhf"]
    assert b == L.config(8, 2) and b["module_sha256"] == hashlib.sha256((ROOT / "scripts/lhf_rule.py").read_bytes()).hexdigest()
    assert (b["version"], b["S"], b["pool"], b["mark_constraint"], b["order_channel"], b["streams"],
            b["continuation_draws"]) == (1, 8, "remaining_view_v1", "guarded", "guarded", 29, 1)
    assert b["plain_path"] == {"look": "wrapped", "draws": 8, "depth": 2}
    assert rsp.arm_streams(TREAT) == rsp.arm_streams(CTRL)
    assert lhr.DECISION_COLUMNS[-1] == "seconds" and len(lhr.DECISION_COLUMNS) == 17


def test_lhf_rule_is_never_imported_for_the_control():
    """Section 11: lhf_rule is imported only for an `lhf` arm (a fresh interpreter builds the control's controller
    and identity)."""
    import subprocess
    code = ("import sys; sys.path.insert(0, 'scripts'); import rust_scripted_shop as rss, rust_shop_panel as rsp; "
            "rsp.check_trained_version = lambda p: None; c = rss.ShopController('LH2RR78AOa4'); "
            "rsp.identity('tests/test_round29.py', {'actions': 640}, 'LH2RR78AOa4'); "
            "assert type(c.lh_player).__name__ == 'LookaheadHandV2Var' and not c.lhf; "
            "assert 'lhf_rule' not in sys.modules, 'imported'; "
            "c2 = rss.ShopController('LHF2RR78AOa4'); assert 'lhf_rule' in sys.modules and c2.lhf; print('ok')")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr[-2000:]


def test_hooks_are_inert_for_every_other_arm():
    import rust_scripted_shop as rss
    for arm in rss.ARMS:
        c = rss.ShopController(arm)
        assert c.lhf == (arm == TREAT)
        assert (type(c.lh_player).__name__ == "LHFHand") == (arm == TREAT)
