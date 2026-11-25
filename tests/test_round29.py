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


PRIVATE_TARGETS = ({"idol_card": {"suit": "Clubs", "rank": "7", "id": 7}, "mail_card": {"rank": "King", "id": 13},
                    "castle_card": {"suit": "Hearts"}, "ancient_card": {"suit": "Clubs"}},
                   {"idol_card": {"suit": "Diamonds", "rank": "Queen", "id": 12}, "mail_card": {"rank": "2", "id": 2},
                    "castle_card": {"suit": "Clubs"}, "ancient_card": {"suit": "Hearts"}})


def plain_fixture():
    """A disabled House with every hand card face up: the plain path."""
    r = route_state("bl_house", chips=300)
    s = short_round(r.snap())
    s["blind"]["disabled"] = True
    for c in s["areas"]["hand"]:
        c["facing"] = "front"
    r.inject(json.dumps(s))
    return r


@pytest.mark.parametrize("path", ["hidden", "plain"])
def test_h1_private_round_targets_never_reach_the_boards(path, scorer_inputs):
    """Must-fix 1: the engine picks The Idol's, Mail-In Rebate's and Castle's targets among the real cards by sort id
    (Ancient Joker's from the RNG). With none of those jokers held, two states differing only in those targets give
    byte-identical public inputs, scorer boards, action, decision row and seed count on both paths."""
    r = h1_fixture("house_all_face_down")[0] if path == "hidden" else plain_fixture()
    s0 = r.snap()
    assert not s0["areas"]["jokers"]
    got = []
    for targets in PRIVATE_TARGETS:
        s = copy.deepcopy(s0)
        s["current_round"].update(copy.deepcopy(targets))
        r.inject(json.dumps(s))
        got.append(lhf_decide(r, boards=scorer_inputs))
    assert got[0]["f"]["path"] == path and got[0]["boards"]
    for part in ("pub", "action", "row", "boards", "k"):
        assert got[1][part] == got[0][part], f"{path}: {part} depends on a private round target"
    assert got[1]["player"].seeds_used == got[0]["player"].seeds_used
    cr = json.loads(got[0]["pub"])["base"]["current_round"]
    assert {f: cr[f] for f in L.ROUND_TARGETS} == {f: c for f, (_, c) in L.ROUND_TARGETS.items()}


def test_held_idol_and_ancient_targets_stay_public_and_scored():
    """The Idol's and Ancient Joker's targets are public while the joker is held (vanilla card.lua:840, :891, their
    tooltips) and reach the boards; Mail-In Rebate's and Castle's never do (read on discards only)."""
    r = route_state("bl_house", chips=300, edit=short_round,
                    pre=[{"key": "j_idol"}, {"key": "j_ancient"}, {"key": "j_mail"}, {"key": "j_castle"}])
    s = r.snap()
    s["current_round"].update(copy.deepcopy(PRIVATE_TARGETS[0]))
    r.inject(json.dumps(s))
    cr = json.loads(lhf_decide(r)["pub"])["base"]["current_round"]
    assert cr["idol_card"] == PRIVATE_TARGETS[0]["idol_card"] and cr["ancient_card"] == PRIVATE_TARGETS[0]["ancient_card"]
    assert cr["mail_card"] == {"rank": "Ace", "id": 14} and cr["castle_card"] == {"suit": "Spades"}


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


@pytest.mark.parametrize("path", ["hidden", "plain"])
def test_live_h2_check_on_and_off_play_the_same(path, monkeypatch):
    """The smoke's live H2 check (LHF_H2_CHECK=1) checks the final board of every Scorer build (the row's `h2_boards`
    equals its `seeds`; 0 with the check off) and changes nothing else in play."""
    r = route_state("bl_mark", chips=300, edit=short_round) if path == "hidden" else plain_fixture()
    off = lhf_decide(r)
    monkeypatch.setenv(L.H2_ENV, "1")
    on = lhf_decide(r)
    assert L._H2["forbidden"] is None and L._H2["active"] is None and on["f"]["path"] == path
    assert off["row"]["h2_boards"] == 0 and on["row"]["h2_boards"] == on["row"]["seeds"] > 0
    for part in ("pub", "action", "k"):
        assert on[part] == off[part]
    assert {k: v for k, v in on["row"].items() if k != "h2_boards"} == {k: v for k, v in off["row"].items()
                                                                         if k != "h2_boards"}


def test_live_h2_check_catches_a_bad_plain_swap_descendant(monkeypatch):
    """Must-fix 2: the plain path's root is valid but a later swap-model node carries a live draw-pile card (in its
    discard pile; the board still imports); the live check on the scorer's own imports stops the decision."""
    import rust_baselines as rb
    r = plain_fixture()
    raw = snapshot(r)["areas"]["deck"][0]                        # a live hidden card (its sort id is a live id)
    orig, calls = rb.DecisionLive.node, []

    def node(self, hand):
        h = orig(self, hand)
        calls.append(1)
        if len(calls) > 1:
            d = h.game._d
            d["areas"]["discard"] = list(d["areas"]["discard"]) + [copy.deepcopy(raw)]
        return h
    monkeypatch.setattr(rb.DecisionLive, "node", node)
    monkeypatch.setenv(L.H2_ENV, "1")
    with pytest.raises(AssertionError, match="live H2"):
        lhf_decide(r)
    assert len(calls) > 1


def _omit(d):
    d["areas"]["deck"] = d["areas"]["deck"][1:]


def _move(d):
    d["areas"]["discard"] = list(d["areas"]["discard"]) + [d["areas"]["deck"][0]]
    d["areas"]["deck"] = d["areas"]["deck"][1:]


def _reorder(d):
    d["areas"]["deck"] = [d["areas"]["deck"][1], d["areas"]["deck"][0]] + d["areas"]["deck"][2:]


@pytest.mark.parametrize("path", ["hidden", "plain"])
@pytest.mark.parametrize("fault", [_omit, _move, _reorder], ids=["omit", "move", "reorder"])
def test_live_h2_check_catches_a_missing_moved_or_reordered_card_after_the_swap(path, fault, monkeypatch):
    """Review r2 A: the second board the real dict scorer imports (its `_edited_dict` result, after the swap) loses a
    model card, moves one to another area or reorders two (ids stay unique and registered); the live check compares
    each area's ordered ids with the board model's for that node and stops the decision."""
    import rust_score as rs
    r = route_state("bl_mark", chips=300, edit=short_round) if path == "hidden" else plain_fixture()
    orig, calls = rs.Scorer._edited_dict, []

    def faulty(self, g, hand):
        d = orig(self, g, hand)
        calls.append(1)
        if len(calls) == 2:
            fault(d)
        return d
    monkeypatch.setattr(rs.Scorer, "_edited_dict", faulty)
    monkeypatch.setenv(L.H2_ENV, "1")
    with pytest.raises(AssertionError, match="live H2"):
        lhf_decide(r)
    assert len(calls) == 2


def test_live_h2_check_passes_plain_short_nodes(monkeypatch):
    """Review r2 A (no false positive): a plain decision whose draw pile runs dry in the lookahead scores nodes shorter
    than the canonical hand (DecisionLive.node's short-node convention); the expected layouts match every import."""
    import rust_score as rs
    r = route_state("bl_house", chips=300)
    s = short_round(r.snap())
    s["blind"]["disabled"] = True
    for c in s["areas"]["hand"]:
        c["facing"] = "front"
    s["areas"]["discard"] = list(s["areas"]["discard"]) + s["areas"]["deck"][2:]
    s["areas"]["deck"] = s["areas"]["deck"][:2]
    r.inject(json.dumps(s))
    n_hand, short = len(s["areas"]["hand"]), []
    orig = rs.Scorer._edited_dict

    def rec(self, g, hand):
        short.append(hand is not None and len(hand) < n_hand)
        return orig(self, g, hand)
    monkeypatch.setattr(rs.Scorer, "_edited_dict", rec)
    monkeypatch.setenv(L.H2_ENV, "1")
    out = lhf_decide(r)
    assert out["f"]["path"] == "plain" and any(short) and out["row"]["h2_boards"] == out["row"]["seeds"] > 0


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
    assert [a for a, v in rss.ARMS.items() if v.get("lhf")] == [TREAT, "LHF2RR78DCAOa4", "LHF2RR78LDAOa4",
                                                                 "LHF2RR78LDsAOa4"] and rss.lhf_arm(TREAT) \
        and not rss.lhf_arm(CTRL)              # Round 30's DC and Round 31's LD arms are LHF2RR78AOa4 plus `dc` / `ld`
    import closed_round_digest as crd               # obs v2: frozen 7d6e2895, or shop26 Stage C's exact c700a58e
    assert pv.digest() == crd.approved_v2() and rao.rr_config()["digest"].startswith("c0a5989a")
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
    assert rsp.arm_streams(TREAT) == (*rsp.arm_streams(CTRL), "lhf_exec")    # review r2 B: the executed F actions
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
        lhf = arm in (TREAT, "LHF2RR78DCAOa4", "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4")   # Round 30 DC, Round 31 LD
        assert c.lhf == lhf
        assert (type(c.lh_player).__name__ == ("LDHand" if rss.ld_arm(arm) else "LHFHand")) == lhf


# ------------------------------------------------------------------------------------------------ permissions (section 10)
import hashlib  # noqa: E402

AGENTS3 = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")
S1, S2 = AGENTS3[0], AGENTS3[1]


def clear_env(monkeypatch):
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    for k in (rss.ROUND27_PRODUCTION_ENV, rss.SHOP25_PRODUCTION_ENV, rss.ROUND28_ADMISSION_ENV, rss.ROUND29_ADMISSION_ENV,
              L.H2_ENV, *rsp.SCORER_OVERRIDES):
        monkeypatch.setenv(k, "")
        monkeypatch.delenv(k)


def admit(monkeypatch, route, pairs):
    import rust_scripted_shop as rss
    monkeypatch.setenv(rss.ROUND29_ADMISSION_ENV, json.dumps({"route": route, "pairs": pairs}))


def admit_test_deals(monkeypatch, pairs):
    """Whole-game tests only: LHF on the spent test deals 963000-963059, admitted in-process (no CLI route)."""
    import rust_scripted_shop as rss
    monkeypatch.setitem(rss.ROUND29_ROUTES, "test", ((963000, 963059),))
    monkeypatch.setitem(rss.ROUND29_ROUTE_ARMS, "test", rss.ROUND29_ARMS)
    admit(monkeypatch, "test", pairs)


def refused(fn) -> bool:
    try:
        fn()
    except SystemExit:
        return True
    return False


def test_permission_table_at_the_worker(monkeypatch):
    """Section 10 row by row at worker entry (check_deal with the named copy): LHF refused everywhere without the
    Round 29 admission; the reserved 980000-982499 refused for every arm without route B; each route admits exactly
    its arms, listed copies and deals; smoke and A bypass the shop25 / Round 27 refusals for their pairs only."""
    import rust_scripted_shop as rss
    clear_env(monkeypatch)
    cd = rss.check_deal
    for deal in (963000, 964000, 966000, 970000, 100000, 980000):
        assert refused(lambda: cd(deal, TREAT, S1)), deal
    assert refused(lambda: cd(980000, CTRL, S1)) and refused(lambda: cd(966000, CTRL, S1))
    assert not refused(lambda: cd(100000, CTRL, S1)) and not refused(lambda: cd(970000, CTRL, S1))
    admit(monkeypatch, "smoke", {TREAT: {S1: [964000, 965001]}})
    assert not refused(lambda: cd(964000, TREAT, S1)) and refused(lambda: cd(964000, TREAT, S2))
    assert refused(lambda: cd(964001, TREAT, S1)) and refused(lambda: cd(964000, CTRL, S1))
    admit(monkeypatch, "A", {TREAT: {S1: [966000]}, CTRL: {S2: [966005]}})
    assert not refused(lambda: cd(966000, TREAT, S1)) and not refused(lambda: cd(966005, CTRL, S2))
    assert refused(lambda: cd(966005, CTRL, S1)) and refused(lambda: cd(966600, TREAT, S1))
    assert refused(lambda: cd(966000, TREAT, None))           # worker entry always names the copy
    admit(monkeypatch, "B", {CTRL: {a: list(range(980000, 980050)) for a in AGENTS3}})
    assert not refused(lambda: cd(980049, CTRL, S2)) and refused(lambda: cd(980050, CTRL, S2))
    assert refused(lambda: cd(980000, TREAT, S1)) and refused(lambda: cd(980000, "LH2RRAOa4", S1))
    admit(monkeypatch, "panel", {TREAT: {a: list(range(100000, 100300)) for a in AGENTS3}})
    assert not refused(lambda: cd(100123, TREAT, S2)) and refused(lambda: cd(980000, TREAT, S2))
    admit(monkeypatch, "stage1", {TREAT: {S1: [964000]}})     # another round's admission never admits LHF
    assert refused(lambda: cd(964000, TREAT, S1))
    admit_test_deals(monkeypatch, {TREAT: {S1: [963009]}})
    assert not refused(lambda: cd(963009, TREAT, S1)) and refused(lambda: cd(963010, TREAT, S1))


class Reached(Exception):
    pass


class NoPool:
    def __init__(self, *a, **kw):
        raise Reached


@pytest.fixture
def cli(monkeypatch, tmp_path):
    import rust_shop_panel as rsp
    if not (ROOT / rsp.agent_row(S1)[0]).exists():
        pytest.skip("model absent (the manifest hashes it)")
    monkeypatch.setattr(rsp, "ProcessPoolExecutor", NoPool)
    monkeypatch.setattr(rsp, "git_state", lambda: ("a" * 40, []))
    monkeypatch.setattr(rsp, "record_results", lambda *a, **k: (_ for _ in ()).throw(Reached()))
    machine = {"now": "mac"}
    monkeypatch.setattr(rsp, "round28_machine", lambda: machine["now"])
    import shop22_check as c22                                          # the machine's pinned wheel (review r2 G)
    monkeypatch.setattr(rsp, "round29_engine", lambda: dict(c22.PLATFORM_ENGINES[machine["now"]]))

    def run(*argv, agents=(S1,), on="mac", env=None):
        clear_env(monkeypatch)
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
        machine["now"] = on
        monkeypatch.setattr(sys, "argv", ["rust_shop_panel.py", "--agents", *agents, *map(str, argv)])
        try:
            rsp.main()
        except Reached:
            return "ok"
        except SystemExit as e:
            return str(e)
        return "returned"
    run.tmp = tmp_path
    return run


def _list(tmp_path, name, pairs):
    p = tmp_path / name
    p.write_text("".join(f"{a} {d}\n" for a, d in pairs))
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def _doc(tmp_path, name, doc):
    p = tmp_path / name
    p.write_text(json.dumps(doc))
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def frozen(name: str):
    """A committed Round 29 list (rust_shop_panel.ROUND29_LISTS) and its sha256."""
    p = ROOT / "notes/decisions/rust_port/round29/lists" / name
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def receipt(tmp_path, gate, head="a" * 40, status="PASS", **binds):
    return _doc(tmp_path, f"r_{gate}_{len(list(tmp_path.iterdir()))}.json",
                {"tool": "round29_check receipt", "gate": gate, "status": status, "build_head": head, "binds": binds})


def sizing(tmp_path, n=600, head="a" * 40, **stops):
    st = {s: False for s in ("S1", "S2", "S3", "S4", "S5")}
    st.update(stops)
    return _doc(tmp_path, f"sz_{n}_{len(list(tmp_path.iterdir()))}.json",
                {"tool": "round29_check sizing", "status": "PASS", "go": not any(st.values()), "build_head": head,
                 "N": n, "stop_rules": st})


def schedule(tmp_path, n=600, machines=None):
    rows = ["chunk\tstart\tmachine"] + [f"{i}\t{980000 + 50 * i}\t{(machines or {}).get(i, 'mac')}"
                                        for i in range(n // 50)]
    p = tmp_path / f"chunks_{n}_{len(list(tmp_path.iterdir()))}.tsv"
    p.write_text("\n".join(rows) + "\n")
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def reassign(tmp_path, schedule_sha, start, head="a" * 40, sizing_sha="", frm="mac", to="linux", **over):
    """A Stage B reassignment record (rust_shop_panel.round29_host) moving unstarted chunk `start` from `frm` to `to`."""
    return _doc(tmp_path, f"re_{start}_{len(list(tmp_path.iterdir()))}.json",
                {"tool": "round29 reassignment", "schedule_sha256": schedule_sha, "build_head": head,
                 "sizing_sha256": sizing_sha, "chunk_start": start, "from": frm, "to": to, "unstarted": True,
                 "prior_launches": [], "logged": "2026-11-22 03:10 SGT, Mac on battery, owner silent", **over})


def test_cli_permission_table_and_refusals(cli):
    """Section 10 at the CLI: each route accepted with its hashes and receipts, and refused before any game for a
    missing or stopped sizing record, N above 1,800 without approval, a wrong arm or copy, a stale chunk receipt, a
    chunk on the wrong machine, a non-HELPS verdict, another round's flag, a pre-set admission and the H2 debug flag
    off the smoke."""
    import rust_scripted_shop as rss
    import shop22_check as c22
    t, H = cli.tmp, "a" * 40
    head = ("--round29-head", H)
    rc = lambda r: ("--round29-receipt", r[0], "--round29-receipt-sha256", r[1])  # noqa: E731
    li = lambda p: ("--lh-deal-list", p[0], "--list-sha256", p[1])  # noqa: E731
    sm, la, lr = (frozen(n) for n in ("smoke.txt", "stageA_treatment.txt", "stageA_rerun.txt"))
    ctl = _list(t, "ctl.txt", [(a, d) for a in AGENTS3 for d in range(980000, 980050)])
    trt = _list(t, "trt.txt", [(S1, 980003), (S1, 980040)])
    sz = sizing(t)
    sch = schedule(t)
    szc = ("--round29-sizing", sz[0], "--round29-sizing-sha256", sz[1], "--round29-schedule", sch[0],
           "--round29-schedule-sha256", sch[1])
    r_smoke = receipt(t, "smoke", list_sha256=sm[1])
    sx = frozen("smoke_ext.txt")
    r_ext = receipt(t, "smoke-extension", list_sha256=sm[1], extension_sha256=sx[1], initial_results=["1" * 64])
    wheel = c22.PLATFORM_ENGINES["mac"]["wheel_sha256"]                 # the mocked machine's pinned wheel
    r_chunk = receipt(t, "chunk-control", chunk_start=980000, machine="mac", wheel_sha256=wheel, sizing_sha256=sz[1],
                      schedule_sha256=sch[1], approval_sha256="", reassignment_sha256="", list_sha256=trt[1],
                      control_results_sha256="c" * 64)
    r_chunk_old_schedule = receipt(t, "chunk-control", chunk_start=980000, machine="mac", wheel_sha256=wheel,
                                   sizing_sha256=sz[1], schedule_sha256="7" * 64, approval_sha256="",
                                   list_sha256=trt[1], control_results_sha256="c" * 64)
    v = _doc(t, "v.json", {"tool": "round29_check stageB", "verdict": "HELPS", "build_head": H})
    r_helps = receipt(t, "helps", verdict_sha256=v[1])
    pan = ("--round29-verdict", v[0], "--round29-verdict-sha256", v[1], *rc(r_helps), "--arms", TREAT,
           "--seed-offset", 100000, "--seeds", 300)
    ok = [(("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "o1", *head), AGENTS3),
          (("--round29-production", "smoke", *li(sx), "--arms", TREAT, "--out", t / "o1x", *head, *rc(r_ext)),
           AGENTS3),
          (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "o2", *head, *rc(r_smoke)), AGENTS3),
          (("--round29-production", "A", *li(lr), "--arms", CTRL, "--out", t / "o3", *head, *rc(r_smoke)), AGENTS3),
          (("--round29-production", "B", *szc, *li(ctl), "--arms", CTRL, "--out", t / "o4", *head), AGENTS3),
          (("--round29-production", "B", *szc, *li(trt), "--arms", TREAT, "--out", t / "o5", *head, *rc(r_chunk)),
           (S1,)),
          ((*pan, "--out", t / "o6", *head), AGENTS3),
          (("--arms", CTRL, "--seed-offset", 100000, "--seeds", 300), (S1,))]
    for argv, agents in ok:
        env = {L.H2_ENV: "1"} if "smoke" in argv else None              # the smoke runs with the live H2 check
        assert cli(*argv, agents=agents, env=env) == "ok", argv
    bad = {
        "lhf_without_route": (("--arms", TREAT, "--seed-offset", 963000, "--seeds", 2), (S1,), {}),
        "smoke_control": (("--round29-production", "smoke", *li(sm), "--arms", CTRL, "--out", t / "b1", *head),
                          AGENTS3, {}),
        "smoke_list_hash": (("--round29-production", "smoke", "--lh-deal-list", sm[0], "--list-sha256", "0" * 64,
                             "--arms", TREAT, "--out", t / "b2", *head), (S1,), {}),
        "smoke_no_head": (("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "b3"), AGENTS3, {}),
        "A_without_smoke_receipt": (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "b4", *head),
                                    AGENTS3, {}),
        "A_stale_receipt": (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "b5", *head,
                             *rc(receipt(t, "smoke", head="b" * 40, list_sha256=sm[1]))), AGENTS3, {}),
        "A_failed_receipt": (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "b6", *head,
                              *rc(receipt(t, "smoke", status="FAIL", list_sha256=sm[1]))), AGENTS3, {}),
        "A_receipt_of_another_list": (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "b24",
                                       *head, *rc(receipt(t, "smoke", list_sha256="9" * 64))), AGENTS3, {}),
        "smoke_wrong_list_own_hash": (("--round29-production", "smoke", *li(_list(t, "sm2.txt", [(S1, 964000),
                                                                                                (S1, 965010)])),
                                       "--arms", TREAT, "--out", t / "b25", *head), (S1,), {"env": {L.H2_ENV: "1"}}),
        "A_rerun_list_for_the_treatment": (("--round29-production", "A", *li(lr), "--arms", TREAT, "--out", t / "b26",
                                            *head, *rc(r_smoke)), AGENTS3, {}),
        "B_missing_sizing": (("--round29-production", "B", "--round29-schedule", sch[0], "--round29-schedule-sha256",
                              sch[1], *li(ctl), "--arms", CTRL, "--out", t / "b7", *head), AGENTS3, {}),
        "B_stopped_sizing": (("--round29-production", "B", "--round29-sizing", sizing(t, S3=True)[0],
                              "--round29-sizing-sha256", sizing(t, S3=True)[1], "--round29-schedule", sch[0],
                              "--round29-schedule-sha256", sch[1], *li(ctl), "--arms", CTRL, "--out", t / "b8", *head),
                             AGENTS3, {}),
        "B_control_one_copy": (("--round29-production", "B", *szc, *li(_list(t, "c1.txt", [(S1, d) for d in
                                                                                         range(980000, 980050)])),
                                "--arms", CTRL, "--out", t / "b9", *head), AGENTS3, {}),
        "B_treatment_stale_chunk_receipt": (("--round29-production", "B", *szc, *li(trt), "--arms", TREAT, "--out",
                                             t / "b10", *head, *rc(receipt(
                                                 t, "chunk-control", chunk_start=980050, machine="mac",
                                                 wheel_sha256=wheel, sizing_sha256=sz[1], schedule_sha256=sch[1],
                                                 approval_sha256="", list_sha256=trt[1],
                                                 control_results_sha256="c" * 64))), (S1,), {}),
        "B_treatment_no_control_output": (("--round29-production", "B", *szc, *li(trt), "--arms", TREAT, "--out",
                                           t / "b11", *head, *rc(receipt(
                                               t, "chunk-control", chunk_start=980000, machine="mac",
                                               wheel_sha256=wheel, sizing_sha256=sz[1], schedule_sha256=sch[1],
                                               approval_sha256="", list_sha256=trt[1]))),
                                          (S1,), {}),
        "B_treatment_receipt_of_another_schedule": (("--round29-production", "B", *szc, *li(trt), "--arms", TREAT,
                                                     "--out", t / "b27", *head, *rc(r_chunk_old_schedule)), (S1,), {}),
        "B_beyond_N": (("--round29-production", "B", *szc, *li(_list(t, "far.txt", [(S1, 980600)])), "--arms", TREAT,
                        "--out", t / "b12", *head, *rc(r_chunk)), (S1,), {}),
        "B_wrong_machine": (("--round29-production", "B", *szc, *li(ctl), "--arms", CTRL, "--out", t / "b13", *head),
                            AGENTS3, {"on": "linux"}),
        "B_two_arms": (("--round29-production", "B", *szc, *li(ctl), "--arms", CTRL, TREAT, "--out", t / "b14", *head),
                       AGENTS3, {}),
        "panel_not_helps": (("--round29-verdict", _doc(t, "vn.json", {"tool": "round29_check stageB", "verdict": "NMR",
                                                                       "build_head": H})[0],
                             "--round29-verdict-sha256", _doc(t, "vn.json", {"tool": "round29_check stageB",
                                                                              "verdict": "NMR", "build_head": H})[1],
                             *rc(r_helps), "--arms", TREAT, "--seed-offset", 100000, "--seeds", 300, "--out", t / "b15",
                             *head), AGENTS3, {}),
        "panel_no_receipt": (("--round29-verdict", v[0], "--round29-verdict-sha256", v[1], "--arms", TREAT,
                              "--seed-offset", 100000, "--seeds", 300, "--out", t / "b16", *head), AGENTS3, {}),
        "with_round27_flag": (("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "b17", *head,
                               "--round27-production", "A"), AGENTS3, {}),
        "with_round28_flag": (("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "b18", *head,
                               "--round28-head", H), AGENTS3, {}),
        "h2_off_smoke": (("--round29-production", "A", *li(la), "--arms", TREAT, "--out", t / "b19", *head,
                          *rc(r_smoke)), AGENTS3, {"env": {L.H2_ENV: "1"}}),
        "empty_list": (("--round29-production", "B", *szc, *li(_list(t, "empty.txt", [])), "--arms", TREAT, "--out",
                        t / "b20", *head, *rc(r_chunk)), (S1,), {}),
        "unfrozen_copy": (("--round29-production", "smoke", *li(_list(t, "uf.txt", [("shop13c_s1", 964000)])),
                           "--arms", TREAT, "--out", t / "b21", *head), ("shop13c_s1",), {}),
        "smoke_without_h2": (("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "b23", *head),
                             AGENTS3, {}),
        "ext_without_admission": (("--round29-production", "smoke", *li(sx), "--arms", TREAT, "--out", t / "b28",
                                   *head), AGENTS3, {"env": {L.H2_ENV: "1"}}),
        "ext_with_the_smoke_receipt": (("--round29-production", "smoke", *li(sx), "--arms", TREAT, "--out", t / "b29",
                                        *head, *rc(r_smoke)), AGENTS3, {"env": {L.H2_ENV: "1"}}),
        "ext_admission_of_another_build": (("--round29-production", "smoke", *li(sx), "--arms", TREAT, "--out",
                                            t / "b30", *head, *rc(receipt(t, "smoke-extension", head="b" * 40,
                                                                          list_sha256=sm[1], extension_sha256=sx[1],
                                                                          initial_results=["1" * 64]))),
                                           AGENTS3, {"env": {L.H2_ENV: "1"}}),
        "initial_with_a_receipt": (("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "b31",
                                    *head, *rc(r_ext)), AGENTS3, {"env": {L.H2_ENV: "1"}}),
    }
    WHY = {"lhf_without_route": "plays only on a Round 29 route", "smoke_control": "arms ('LHF2RR78AOa4',) only",
           "smoke_list_hash": "sha256", "smoke_no_head": "--round29-head", "A_without_smoke_receipt": "smoke receipt",
           "A_stale_receipt": "not a PASS smoke receipt", "A_failed_receipt": "not a PASS smoke receipt",
           "B_missing_sizing": "sizing record", "B_stopped_sizing": "S1-S5 clear",
           "B_control_one_copy": "all three copies", "B_treatment_stale_chunk_receipt": "chunk-control receipt",
           "B_treatment_no_control_output": "chunk-control receipt", "B_beyond_N": "aligned 50-deal chunk",
           "B_wrong_machine": "not linux", "B_two_arms": "one arm per launch", "panel_not_helps": "verdict HELPS",
           "panel_no_receipt": "helps receipt", "with_round27_flag": "round27_production",
           "with_round28_flag": "round28_head", "h2_off_smoke": "runs in the smoke and only there",
           "empty_list": "no deals", "unfrozen_copy": "frozen copies", "smoke_without_h2": "runs in the smoke and only there",
           "A_receipt_of_another_list": "not a PASS smoke receipt", "smoke_wrong_list_own_hash": "not the frozen",
           "A_rerun_list_for_the_treatment": "not the frozen stageA_treatment.txt",
           "B_treatment_receipt_of_another_schedule": "chunk-control receipt",
           "ext_without_admission": "smoke-extension receipt", "ext_with_the_smoke_receipt": "smoke-extension receipt",
           "ext_admission_of_another_build": "smoke-extension receipt",
           "initial_with_a_receipt": "launches without a receipt"}
    for name, (argv, agents, kw) in bad.items():
        got = cli(*argv, agents=agents, **kw)
        assert WHY[name] in got, (name, got)
    assert cli("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "o8", *head, agents=AGENTS3,
               env={rss.ROUND29_ADMISSION_ENV: "{}", L.H2_ENV: "1"}) != "ok"    # a pre-set admission
    big, sbig = sizing(t, n=1850)
    sch2 = schedule(t, n=1850)
    c2 = ("--round29-production", "B", "--round29-sizing", big, "--round29-sizing-sha256", sbig, "--round29-schedule",
          sch2[0], "--round29-schedule-sha256", sch2[1], *li(ctl), "--arms", CTRL)
    assert cli(*c2, "--out", t / "b22", *head, agents=AGENTS3) != "ok"         # N > 1,800 needs the council
    ap = _doc(t, "ap.json", {"round29_stageB_N": 1850, "sizing_sha256": sbig})
    assert cli(*c2, "--round29-approval", ap[0], "--round29-approval-sha256", ap[1], "--out", t / "o9", *head,
               agents=AGENTS3) == "ok"
    # review r3 blocker 2: chunk 1 (980050, scheduled on the Mac) moved to Linux by its reassignment record
    lw = c22.PLATFORM_ENGINES["linux"]["wheel_sha256"]
    ctl1 = _list(t, "ctl1.txt", [(a, d) for a in AGENTS3 for d in range(980050, 980100)])
    trt1 = _list(t, "trt1.txt", [(S1, 980060)])
    re1 = reassign(t, sch[1], 980050, sizing_sha=sz[1])
    rea = lambda r: ("--round29-reassignment", r[0], "--round29-reassignment-sha256", r[1])  # noqa: E731
    rc1 = lambda moved, **kw: rc(receipt(t, "chunk-control", **{  # noqa: E731
        "chunk_start": 980050, "machine": "linux", "wheel_sha256": lw, "sizing_sha256": sz[1],
        "schedule_sha256": sch[1], "approval_sha256": "", "reassignment_sha256": moved, "list_sha256": trt1[1],
        "control_results_sha256": "c" * 64, **kw}))
    B1 = lambda o, lst, arm, *x, on="linux", agents=AGENTS3: cli(  # noqa: E731
        "--round29-production", "B", *szc, *li(lst), "--arms", arm, "--out", t / o, *head, *x, agents=agents, on=on)
    assert B1("m1", ctl1, CTRL, *rea(re1)) == "ok"
    assert B1("m2", trt1, TREAT, *rea(re1), *rc1(re1[1]), agents=(S1,)) == "ok"
    man = json.loads((t / "m2" / "manifest.json").read_text())
    assert man["inputs"]["reassignment_sha256"] == re1[1] and man["inputs"]["schedule_sha256"] == sch[1]
    moved_bad = {
        "linux_without_record": (B1("n1", ctl1, CTRL), "scheduled on mac, not linux"),
        "mac_with_record": (B1("n2", ctl1, CTRL, *rea(re1), on="mac"), "(reassigned), not mac"),
        "another_schedule": (B1("n3", ctl1, CTRL, *rea(reassign(t, "7" * 64, 980050, sizing_sha=sz[1]))), "schedule"),
        "another_chunk": (B1("n4", ctl1, CTRL, *rea(reassign(t, sch[1], 980000, sizing_sha=sz[1]))), "chunk_start"),
        "another_build": (B1("n5", ctl1, CTRL, *rea(reassign(t, sch[1], 980050, head="b" * 40, sizing_sha=sz[1]))),
                          "build_head"),
        "another_sizing": (B1("n6", ctl1, CTRL, *rea(reassign(t, sch[1], 980050, sizing_sha="5" * 64))),
                           "sizing_sha256"),
        "a_prior_launch": (B1("n7", ctl1, CTRL, *rea(reassign(t, sch[1], 980050, sizing_sha=sz[1],
                                                              prior_launches=["control on mac"]))), "prior_launches"),
        "record_hash": (B1("n8", ctl1, CTRL, "--round29-reassignment", re1[0], "--round29-reassignment-sha256",
                           "0" * 64), "sha256"),
        "treatment_receipt_unmoved": (B1("n9", trt1, TREAT, *rea(re1), *rc1(""), agents=(S1,)),
                                      "chunk-control receipt"),
        "smoke_with_record": (cli("--round29-production", "smoke", *li(sm), "--arms", TREAT, "--out", t / "n10",
                                  *head, *rea(re1), agents=AGENTS3, env={L.H2_ENV: "1"}), "do not belong"),
    }
    for name, (got, why) in moved_bad.items():
        assert why in got and not (t / f"n{list(moved_bad).index(name) + 1}" / "manifest.json").exists(), (name, got)


def test_cli_manifest_admission_and_record_from_receipt(cli, monkeypatch):
    """The strict manifest carries the route, the admission's sha256 and the input hashes; the admission names exactly
    the listed (arm, copy, deal) set; --record-from needs the PASS panel receipt binding the results and verdict."""
    import rust_scripted_shop as rss
    t, H = cli.tmp, "a" * 40
    sm = frozen("smoke.txt")
    seen = {}
    import rust_shop_panel as rsp
    real = rsp.round29_manifest

    def spy(out, args, lists):
        seen["adm"] = json.loads(os.environ[rss.ROUND29_ADMISSION_ENV])
        real(out, args, lists)
    import os
    monkeypatch.setattr(rsp, "round29_manifest", spy)
    assert cli("--round29-production", "smoke", "--lh-deal-list", sm[0], "--list-sha256", sm[1], "--arms", TREAT,
               "--out", t / "o1", "--round29-head", H, env={L.H2_ENV: "1"}, agents=AGENTS3) == "ok"
    man = json.loads((t / "o1" / "manifest.json").read_text())
    assert man["round29"] == "smoke" and man["inputs"]["list_sha256"] == sm[1] and man["git"] == H
    assert man["inputs"]["h2_check"] == "1" and rsp.ROUND29_H2_ENV == L.H2_ENV
    assert man["admission_sha256"] == hashlib.sha256(json.dumps(seen["adm"], sort_keys=True).encode()).hexdigest()
    want = {}
    for line in sm[0].read_text().splitlines():
        a, d = line.split()
        want.setdefault(a, []).append(int(d))
    assert seen["adm"] == {"route": "smoke", "pairs": {TREAT: want}}
    import round29_check as C                                          # the manifest the checker reads (the contract)
    o = {"path": "o1", "manifest": man, "doc": {"results": []}}
    assert C.manifest_failures([o], H, "smoke", {"list_sha256": sm[1]}) == []
    bad_adm = {**o, "manifest": {**man, "admission_sha256": "0" * 64}}           # an arbitrary non-empty digest
    assert any("admission" in x for x in C.manifest_failures([bad_adm], H, "smoke", {"list_sha256": sm[1]}))
    assert C.manifest_failures([o], H, "A") and C.manifest_failures([o], "b" * 40, "smoke")
    res = t / "results.json"
    res.write_text(json.dumps({"seed_offset": 100000, "n": 300, "thresholds": {}, "results": [
        {"agent": a, "arm": TREAT, "rows": [{"seed": s} for s in range(100000, 100300)]} for a in AGENTS3]}))
    v = _doc(t, "v.json", {"tool": "round29_check stageB", "verdict": "HELPS", "build_head": H})
    good = receipt(t, "panel", verdict_sha256=v[1], results_sha256=hashlib.sha256(res.read_bytes()).hexdigest())
    stale = receipt(t, "panel", verdict_sha256=v[1], results_sha256="0" * 64)
    base = ("--record-from", res, "--record", "--round29-head", H, "--round29-verdict", v[0], "--round29-verdict-sha256",
            v[1], "--arms", TREAT, "--seed-offset", 100000, "--seeds", 300)
    assert cli(*base, "--round29-receipt", good[0], "--round29-receipt-sha256", good[1], agents=AGENTS3) == "ok"
    assert cli(*base, "--round29-receipt", stale[0], "--round29-receipt-sha256", stale[1], agents=AGENTS3) != "ok"


def test_cli_launch_pins_host_and_out_state_before_any_worker(cli, monkeypatch):
    """Review r2 F and G, at the worker-pool boundary: Stage A on Linux, an unpinned wheel, a substituted model, other
    thresholds (each varied alone) refuse; an out with checkpoints and no manifest, or with a stale manifest, refuses;
    the matching manifest resumes; the matching inputs pass."""
    import round28_check as r28
    import rust_shop_panel as rsp
    import shop20_check as s20
    t, H = cli.tmp, "a" * 40
    la = frozen("stageA_treatment.txt")
    r_smoke = receipt(t, "smoke", list_sha256=frozen("smoke.txt")[1])
    A = lambda o, **kw: cli("--round29-production", "A", "--lh-deal-list", la[0], "--list-sha256", la[1],  # noqa: E731
                            "--arms", TREAT, "--out", t / o, "--round29-head", H, "--round29-receipt", r_smoke[0],
                            "--round29-receipt-sha256", r_smoke[1], agents=AGENTS3, **kw)
    assert A("ok1") == "ok"
    assert "runs on the mac" in A("lin", on="linux")
    with monkeypatch.context() as m:
        m.setattr(rsp, "round29_engine", lambda: {"version": "0.2.3", "wheel": "jackdaw-0.2.3-local.whl",
                                                  "wheel_sha256": "0" * 64})
        assert "pinned mac wheel" in A("wheel")
    with monkeypatch.context() as m:
        m.setitem(s20.PINS, 2, "0" * 64)
        assert "model sha256" in A("model")
    with monkeypatch.context() as m:
        real = r28.recorded_identity
        m.setattr(r28, "recorded_identity", lambda k: {**real(k), "thresholds": {**real(k)["thresholds"], "x": 1}})
        assert "thresholds" in A("th")
    (t / "orphan" / "ckpt").mkdir(parents=True)
    (t / "orphan" / "ckpt" / f"{S1}_{TREAT}.jsonl").write_text("{}\n")
    assert "no manifest" in A("orphan") and not (t / "orphan" / "manifest.json").exists()
    m0 = json.loads((t / "ok1" / "manifest.json").read_text())
    (t / "stale" / "ckpt").mkdir(parents=True)
    (t / "stale" / "manifest.json").write_text(json.dumps({**m0, "inputs": {**m0["inputs"], "receipt_sha256": "0" * 64}}))
    assert "differs from the pinned manifest" in A("stale")
    (t / "ok1" / "ckpt").mkdir(exist_ok=True)
    (t / "ok1" / "ckpt" / f"{S1}_{TREAT}.jsonl").write_text("")
    assert A("ok1") == "ok"                                             # the matching manifest resumes
    sz, sch = sizing(t), schedule(t)                                   # a Stage B control (the review's second case)
    ctl = _list(t, "ctlB.txt", [(a, d) for a in AGENTS3 for d in range(980000, 980050)])
    B = lambda o: cli("--round29-production", "B", "--round29-sizing", sz[0], "--round29-sizing-sha256", sz[1],  # noqa: E731
                      "--round29-schedule", sch[0], "--round29-schedule-sha256", sch[1], "--lh-deal-list", ctl[0],
                      "--list-sha256", ctl[1], "--arms", CTRL, "--out", t / o, "--round29-head", H, agents=AGENTS3)
    assert B("bok") == "ok"
    with monkeypatch.context() as m:
        m.setattr(rsp, "round29_engine", lambda: {"version": "0.2.3", "wheel": "jackdaw-0.2.3-local.whl",
                                                  "wheel_sha256": "0" * 64})
        assert "pinned mac wheel" in B("bwheel")
    with monkeypatch.context() as m:
        m.setitem(s20.PINS, 3, "0" * 64)
        assert "model sha256" in B("bmodel")
    sm = frozen("smoke.txt")                                           # review r3 blocker 1: a repeated copy
    S = lambda o, agents: cli("--round29-production", "smoke", "--lh-deal-list", sm[0], "--list-sha256",  # noqa: E731
                              sm[1], "--arms", TREAT, "--out", t / o, "--round29-head", H, agents=agents, on="linux",
                              env={L.H2_ENV: "1"})
    import os

    import rust_scripted_shop as rss
    got = S("dup", (*AGENTS3, S1))
    assert "repeated" in got and not (t / "dup").exists() and rss.ROUND29_ADMISSION_ENV not in os.environ, got
    assert S("uniq", AGENTS3) == "ok"                                   # the unique three-copy launch reaches the pool


# ------------------------------------------------------------------------------------------------ finalization (section 10)
def list_out(tmp_path, lists, rows=None, ck=None, arm=TREAT, tag=None):
    """A list output folder: pinned manifest (`tag`: e.g. {"round29": "smoke"}), results.json and checkpoints (rows
    default to the lists)."""
    import rust_shop_panel as rsp
    out = tmp_path / "out"
    (out / "ckpt").mkdir(parents=True)
    lf = tmp_path / "list.txt"
    lf.write_text("".join(f"{a} {d}\n" for a, v in lists.items() for d in v))
    sha = rsp.deal_list_sha(lists)
    (out / "manifest.json").write_text(json.dumps({"deals": {"lists": lists, "list_sha256": sha, "file_sha256":
                                                             hashlib.sha256(lf.read_bytes()).hexdigest()},
                                                   "arms": [arm], **(tag or {})}))
    rows = rows if rows is not None else {a: list(v) for a, v in lists.items() if v}
    ck = ck if ck is not None else rows
    (out / "results.json").write_text(json.dumps({"seed_offset": None, "n": sum(len(v) for v in lists.values()),
                                                  "deal_list_sha256": sha, "results": [
        {"agent": a, "arm": arm, "rows": [{"seed": s} for s in v], "ao_log": [{"changed": 1}]}   # AO rule: one reorder
        for a, v in rows.items()]}))
    for a, v in ck.items():
        (out / "ckpt" / f"{a}_{arm}.jsonl").write_text("".join(json.dumps({"row": {"seed": s}}) + "\n" for s in v))
    return out, lf


def test_list_finalization_checks_pairs_multiplicity_hash_and_reads_back(tmp_path):
    import finalize_panel as fp
    from raw_files import read_bytes
    lists = {S1: [964000, 965010], S2: [], AGENTS3[2]: [964500]}           # an empty copy entry: no job
    out, lf = list_out(tmp_path / "a", lists)
    rec = fp.finalize(out, lf)
    assert set(rec) == {"results.json", f"ckpt/{S1}_{TREAT}.jsonl", f"ckpt/{AGENTS3[2]}_{TREAT}.jsonl", fp.LIST_KEY}
    assert not (out / "results.json").exists() and json.loads(read_bytes(out / "results.json"))["n"] == 3
    fp.finalize(out, lf)                                                    # idempotent on the compressed folder
    cases = {"missing": dict(rows={S1: [964000], AGENTS3[2]: [964500]}),
             "duplicate": dict(rows={S1: [964000, 964000, 965010], AGENTS3[2]: [964500]}),
             "extra": dict(rows={S1: [964000, 965010, 964001], AGENTS3[2]: [964500]}),
             "ckpt": dict(ck={S1: [964000, 965010, 965010], AGENTS3[2]: [964500]})}
    for name, kw in cases.items():
        o, f = list_out(tmp_path / name, lists, **kw)
        with pytest.raises(SystemExit):
            fp.finalize(o, f)
    o, f = list_out(tmp_path / "file", lists)
    f.write_text(f"{S1} 964000\n")
    with pytest.raises(SystemExit):
        fp.finalize(o, f)
    o, f = list_out(tmp_path / "hash", lists)
    m = json.loads((o / "manifest.json").read_text())
    m["deals"]["list_sha256"] = "0" * 64
    (o / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(SystemExit):
        fp.finalize(o, f)
    rng = tmp_path / "range"                                                # the contiguous-range path is unchanged
    (rng / "ckpt").mkdir(parents=True)
    (rng / "results.json").write_text(json.dumps({"seed_offset": 5, "n": 2, "results": [
        {"agent": S1, "arm": CTRL, "rows": [{"seed": 5}, {"seed": 6}], "ao_log": [{"changed": 1}]}]}))
    assert "results.json" in fp.finalize(rng)


# ------------------------------------------------------------------------------------------------ boss list (section 6)
def test_boss_list_matches_every_recorded_boss_on_the_stage_a_world():
    """Both no-play methods agree on 966000-966599 and match all 3,785 recorded (deal, ante) Boss rows (fixture: the
    committed Round 27 Stage B blinds)."""
    import boss_list as bl
    files = sorted((ROOT / "data/round27_rr78_966000/shop_baseline").glob("*/blinds.csv*"))
    if not files:
        pytest.skip("Round 27 Stage B blinds not present")
    lists = {d: bl.boss_list(d) for d in range(966000, 966600)}
    got = bl.agreement(lists, bl.recorded_bosses(files))
    assert got == {"pairs": 3785, "agree": 3785, "disagree": 0, "multi": 0, "unlisted": 0}
    assert sum(any(v[a - 1] in bl.GATED for a in range(4, 8)) for v in lists.values()) == 343


# ------------------------------------------------------------------------------------------------ whole games (sections 5, 11)
CONTROL_ARCHIVE = Path.home() / "personal_projects/balatro_rl/archive/round28/out/smoke1/results.json"
GAME_STREAMS = ("lh_log", "events", "hand_events", "blinds", "hands", "ao_log", "rr_log", "rr_track", "af_changes",
                "af_sales", "offers", "game_end")


def norm(x):
    """Timing fields out (they differ run to run), NaN made comparable."""
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items() if "seconds" not in k}
    if isinstance(x, list):
        return [norm(v) for v in x]
    if isinstance(x, float) and x != x:
        return "nan"
    return x


def test_whole_lhf_games_against_the_recorded_control(monkeypatch, tmp_path):
    """Two spent test deals played by the LHF arm (copy s1), admitted in-process, against the archived Round 28 smoke
    control (LH2RR78AOa4 s1, the same identity as today's control):
    - 963001 (no F boss): every stream and every row field equal to the control (timing and the lhf_* zeros aside);
    - 963014 (The Mark at Ante 4, unchanged; The Fish later, where LHF diverges, with face-down discards in M): the
      checker's section 5 prefix gate, honesty, accounting and pins pass on the real streams; independently,
      everything before the first F decision equals the control; every F decision passed the live counts check; each
      F row's m_size equals an independent count of the face-down cards discarded in that blind so far (and some are
      non-zero), and each F row's step is a step the wrapper executed;
    - the hand-event step counter: on under the admission, reset per game, equal to the play loop's steps."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    import rust_shop_state as rs3
    from dataclasses import asdict
    if not CONTROL_ARCHIVE.exists():
        pytest.skip("archived Round 28 smoke control absent")
    if not (ROOT / rsp.agent_row(S1)[0]).exists():
        pytest.skip("model absent")
    clear_env(monkeypatch)
    deals = (963001, 963014)
    admit_test_deals(monkeypatch, {TREAT: {S1: list(deals)}})
    seen = {"record_step": [], "end_steps": {}, "fd_before": {}}
    real_step = rsp.HandEventWrapper.step

    def step(self, action):
        from balatro_wrappers import run_wrapper_of
        seen["record_step"].append(self.record_step)
        rw = run_wrapper_of(self.env)
        d = None
        if Tracker_scope(rw):
            d = rs3.snapshot_of(rw.cache).d
            tok = L.Tracker.blind_token(d)
            cnt = seen.setdefault("cnt", {})
            if cnt.get("tok") != tok:
                cnt.update(tok=tok, n=0)
            seen["fd_before"][(self.seed, self.n_steps)] = cnt["n"]
            fa = rw.action_table[int(action)]
            if int(fa.action_type) == L.DISCARD:
                hand = d["areas"]["hand"]
                cnt["n"] += sum(hand[i].get("facing") == "back" for i in (fa.card_target or ()))
        out = real_step(self, action)
        seen["end_steps"][self.seed] = self.n_steps
        return out

    def Tracker_scope(rw):  # noqa: N802
        return L.Tracker.live_scope(rw, rw._phase())  # noqa: SLF001
    monkeypatch.setattr(rsp.HandEventWrapper, "step", step)
    res = rsp.run_job((S1, TREAT, len(deals), deals, asdict(rss.THRESHOLDS)), ckpt=str(tmp_path / "ck"))
    rec = json.loads(CONTROL_ARCHIVE.read_text())
    ctl = next(x for x in rec["results"] if x["agent"] == S1 and x["arm"] == CTRL)
    import closed_round_digest as crd               # the archive holds the frozen v2 digest; live holds the approved one
    assert crd.with_live_v2(ctl["identity"]) == rsp.identity(*rsp.agent_row(S1), CTRL)
    assert set(seen["record_step"]) == {True}
    of = lambda src, k, s: [e for e in src.get(k, []) if e.get("seed") == s]  # noqa: E731
    lhf_fields = {"lhf_decisions", "lhf_hidden", "lhf_plain", "lhf_asides", "lhf_live_checks"}
    for s in deals:
        row = next(r for r in res["rows"] if r["seed"] == s)
        assert seen["end_steps"][s] == row["steps"]                   # the hand-event step counts the play loop's steps
        assert lhf_fields <= set(row)
    # 963001: no F boss, the whole game equal to the control
    s = 963001
    row, crow = (next(r for r in src["rows"] if r["seed"] == s) for src in (res, ctl))
    assert row["lhf_decisions"] == row["lhf_asides"] == 0
    assert norm({k: v for k, v in row.items() if k not in lhf_fields}) == norm(crow)
    for k in GAME_STREAMS:
        assert norm(of(res, k, s)) == norm(of(ctl, k, s)), k
    # 963014: The Mark (unchanged), then The Fish (changed, M non-empty)
    import round29_check as C
    _want = C.want_identity                         # the checker stays strict; only the test's expectation moves
    monkeypatch.setattr(C, "want_identity", lambda k, arm: crd.with_live_v2(_want(k, arm)))
    s = 963014
    row = next(r for r in res["rows"] if r["seed"] == s)
    f_rows = [r for r in of(res, "lh_log", s) if r.get("lhf") == 1]
    assert {r["blind_key"] for r in f_rows} == {"bl_mark", "bl_fish"} and row["lhf_decisions"] == len(f_rows)
    assert row["lhf_live_checks"] == row["lhf_hidden"] + row["lhf_plain"] == len(f_rows) and row["lhf_plain"] >= 1
    for r in f_rows:
        assert r["m_size"] == seen["fd_before"][(s, r["step"])], r
    assert any(r["m_size"] > 0 for r in f_rows)
    games = {}
    for src, arm in ((res, TREAT), (ctl, CTRL)):
        r0 = next(r for r in src["rows"] if r["seed"] == s)
        games[arm] = {"row": r0, **{k: of(src, k, s) for k in GAME_STREAMS}, "arm": arm, "file": arm,
                      "identity": src["identity"]}
    t, c = games[TREAT], games[CTRL]
    t["lhf_exec"] = of(res, "lhf_exec", s)                            # review r2 B: the recorder's executed F actions
    assert {e["step"] for e in t["lhf_exec"]} >= {r["step"] for r in f_rows} and of(res, "lhf_exec", 963001) == []
    assert C.eligible(c) and C.first_f(c)["blind_key"] == "bl_mark" and C.s_star(t) > max(
        r["step"] for r in f_rows if r["blind_key"] == "bl_mark")
    assert C.prefix_failures("963014", c, t, True) == ([], True)
    assert C.honesty_failures("t", t) == [] and C.honesty_failures("c", c) == []    # incl. the F rows' executed binding
    assert C.f_log_failures("t", t) == [] and C.hand_step_failures("t", t) == []
    assert all(r["h2_boards"] == 0 for r in f_rows)                    # the live H2 check off
    assert C.game_failures("t", t, 1, s) == [] and C.game_failures("c", c, 1, s) == []
    beaten = [b for b in t["blinds"] if b["outcome"] == "beaten"]      # review r2 H on the real game
    for edit in ("loss_then_more", "overlap"):
        x = _copy.deepcopy(t)
        if edit == "loss_then_more":                                   # an earlier loss, the beaten count adjusted
            next(b for b in x["blinds"] if b["blind_no"] == beaten[-1]["blind_no"])["outcome"] = "lost"
            x["row"] = {**x["row"], "blinds": x["row"]["blinds"] - 1}
            assert C.r28.termination_failures("t", x) == []           # the inherited gate alone accepts it
        else:
            x["blinds"][1] = {**x["blinds"][1], "entry_step": x["blinds"][0]["end_step"] - 1}
        assert C.game_failures("t", x, 1, s), edit
    assert C.pin_failures({(1, s): t}, lambda f: "linux", lambda f: asdict(rss.THRESHOLDS)) == []
    first = min(r["step"] for r in f_rows)
    for k in ("lh_log", "hands", "ao_log", "rr_log"):
        pre = lambda src: [e for e in of(src, k, s) if e.get("step", -1) < first]  # noqa: E731
        assert norm(pre(res)) == norm(pre(ctl)), k
    mark = next(b for b in of(res, "blinds", s) if b["blind_key"] == "bl_mark")["blind_no"]
    bl = lambda src: [b for b in of(src, "blinds", s) if b["blind_no"] <= mark]  # noqa: E731
    assert norm(bl(res)) == norm(bl(ctl))                              # the unchanged Mark fight is identical
    g1 = [{"row": next(r for r in src["rows"] if r["seed"] == 963001), **{k: of(src, k, 963001) for k in GAME_STREAMS},
           "identity": src["identity"], "arm": arm, "file": arm} for src, arm in ((ctl, CTRL), (res, TREAT))]
    gates, stats = C.new_gates(), collections.Counter()
    C.pair_gates(gates, {(1, 963001): g1[0]}, {(1, 963001): g1[1]}, [(1, 963001)], True, stats)
    assert not any(gates.values()) and stats == {"skip_checked": 1}  # the skip check on a real LHF row (lhf_* zeros)


def test_hand_event_step_off_by_default_and_counts_every_step():
    """Section 5: a hand event carries its pre-action engine step only when the Round 29 route turns it on (run_job sets
    `record_step` from the admission); the counter counts every step since reset, hand phase or not."""
    import types
    import rust_shop_panel as rsp
    from balatro_wrappers import RunWrapper

    class Stub(RunWrapper):
        def __init__(self):  # noqa: D107 (no engine: the wrapper reads only phase, table and game)
            self.phase = "shop"
            fa = types.SimpleNamespace(action_type=rsp.USE_CONSUMABLE, entity_target=0, card_target=None)
            self.table = [fa]
            self.cache = types.SimpleNamespace(game=types.SimpleNamespace(
                consumables=[types.SimpleNamespace(key="c_strength", edition="")], jokers=[], ante=4, dollars=7,
                blind=types.SimpleNamespace(boss=True)))

        @property
        def action_table(self):
            return self.table

        def _phase(self):
            return self.phase

        def step(self, action):
            return None, 0.0, False, False, {}

        def reset(self, **kw):
            return None, {}
    for on in (False, True):
        stub = Stub()
        env = rsp.HandEventWrapper(stub)
        assert env.record_step is False
        env.record_step = on
        env.reset(seed=963009)
        env.step(0)                                    # a shop step: counted, no event
        env.step(0)
        stub.phase = "selecting_hand"
        env.step(0)                                    # the hand-phase consumable at step 2
        assert env.n_steps == 3 and len(env.events) == 1
        e = env.events[0]
        assert e["action"] == "UseConsumable" and e["key"] == "c_strength" and e["boss"] is True
        assert ("step" in e) is on and (not on or e["step"] == 2)
        env.reset(seed=963010)
        assert env.n_steps == 0


# ------------------------------------------------------------------------------------------------ the checker (sections 5-8, 11)
import collections  # noqa: E402
import copy as _copy  # noqa: E402
import math  # noqa: E402


def _blinds(f_ante=4, f_key="bl_house", n=None, lost_at=None):
    """Blind rows 1..n in the full progression; the Ante f_ante Boss is f_key; the game is lost at blind lost_at."""
    n = n or 3 * f_ante
    lost_at = lost_at or n
    out = []
    for i in range(1, n + 1):
        ante, slot = (i - 1) // 3 + 1, ("Small", "Big", "Boss")[(i - 1) % 3]
        key = {"Small": "bl_small", "Big": "bl_big"}.get(slot, f_key if ante == f_ante else "bl_hook")
        out.append({"seed": 1, "blind_no": i, "ante": ante, "slot": slot, "blind_index": i, "blind_key": key,
                    "boss": slot == "Boss", "target": 100 * i, "entry_step": 10 * i, "entry_dollars": i,
                    "entry_hands_left": 4, "entry_discards_left": 4, "n_jokers_entry": 2, "entry_board": "[]",
                    "end_step": 10 * i + 9, "outcome": "lost" if i == lost_at else "beaten", "chips": 50 * i})
    return out


def _lh(step, ante, key, changed=0, f=False, **kw):
    r = {"seed": 1, "step": step, "k": 0, "ante": ante, "blind_key": key, "net_type": 0, "net_targets": "0 1",
         "lh_type": 0, "lh_targets": "0 1" if not changed else "2 3", "changed": changed, "need": 100, "hands_left": 4,
         "discards_left": 4, "n_face_down": 0, "n_hand": 8, "seeds": 1, "seconds": 0.01, "best_value": -1.0,
         "best_score": 10.0}
    if f:
        r.update(lhf=1, path="hidden", pool_size=40, m_size=0, n_cand=5, guard_mark=1, guard_order=1, mark=0,
                 v_gap=0.1, shortcut="", n_face_down=3, h2_boards=0)
    r.update(kw)
    return r


def _ex(step, typ, targets=""):
    return {"seed": 1, "step": step, "type": typ, "targets": targets}


def pair_fixture(f_ante=4):
    """A control game (an F Boss at Ante f_ante, blind 3 x f_ante, lost there) and a treatment copy with two F rows in
    that Boss: a common play at step B+1 (changed 0) and the divergence S* = B+2 (changed 1), B = the Boss's entry."""
    import round29_check as C
    bl = _blinds(f_ante)
    boss = bl[-1]
    boss.update(hands_played=2, discards_used=0)                       # the treatment's two F plays (control: the network)
    B = boss["entry_step"]
    c = {"row": {"seed": 1, "blinds": len(bl) - 1, "won": 0, "steps": B + 9, "lh_decisions": 1, "lh_replaced": 1,
                 "lh_changed": 0, "lh_face_down": 0, "lh_stepped_aside": 2, "lh_draw_checked": 0, "lh_draw_back": 0,
                 "lh_draw_front": 0, "seconds": 3.0},
         "blinds": bl, "lh_log": [_lh(B - 5, f_ante, "bl_big")],
         "hands": [{"seed": 1, "blind_no": len(bl) - 1, "step": B - 4, "total": 50},
                   {"seed": 1, "blind_no": len(bl), "step": B + 2, "total": 60},
                   {"seed": 1, "blind_no": len(bl), "step": B + 3, "total": 70}],
         "events": [{"seed": 1, "ante": a, "phase": "shop", "action": "BuyCard", "key": f"j_{a}", "rule": ""}
                    for a in range(1, f_ante + 1)],
         "hand_events": [{"seed": 1, "ante": f_ante, "boss": False, "action": "UseConsumable", "key": "c_moon"},
                         {"seed": 1, "ante": f_ante, "boss": True, "action": "UseConsumable", "key": "c_star"},
                         {"seed": 1, "ante": f_ante, "boss": True, "action": "SellJoker", "key": "j_x"}],
         "ao_log": [], "rr_log": [], "rr_track": [], "game_end": [], "af_changes": [], "af_sales": [], "offers": [],
         "arm": C.CTRL, "identity": {"flags": {}}, "file": "c"}
    t = _copy.deepcopy(c)
    t["arm"] = C.TREAT
    for e, st in zip(t["hand_events"], (B - 8, B, B + 3)):            # a new game's pre-action steps (the Big blind, Boss)
        e["step"] = st
    t["lh_log"] += [_lh(B + 1, f_ante, boss["blind_key"], 0, True, k=1), _lh(B + 2, f_ante, boss["blind_key"], 1, True, k=2)]
    t["lhf_exec"] = [_ex(B, C.rsp.USE_CONSUMABLE), _ex(B + 1, C.PLAY, "0 1"), _ex(B + 2, C.PLAY, "2 3"),
                     _ex(B + 3, C.rsp.SELL_JOKER)]                     # the recorder's executed actions in the F Boss
    t["row"].update(lh_decisions=3, lh_replaced=3, lh_changed=1, lh_face_down=2, lh_stepped_aside=0,
                    lhf_decisions=2, lhf_hidden=2, lhf_plain=0, lhf_asides=0, lhf_live_checks=2)
    return c, t, B


def test_checker_divergence_and_prefix_cut():
    """Section 5 / 11: S* is the first changed F row; a cut after a common play and before the next action keeps the
    hand score row the common play wrote (post-action step <= S*) and drops what follows; the F rows' changed flags
    must match their entries; the first F entry must match."""
    import round29_check as C
    c, t, B = pair_fixture()
    assert C.s_star(t) == B + 2 and C.exposed(t) and C.eligible(c) and not C.exposed(c)
    assert C.prefix_failures("p", c, t, True) == ([], True)
    t2 = _copy.deepcopy(t)
    t2["hands"][2]["total"] = 999                      # after the cut: free
    t2["hands"].append({"seed": 1, "blind_no": 12, "step": B + 5, "total": 1})
    assert C.prefix_failures("p", c, t2, True)[0] == []
    t3 = _copy.deepcopy(t)
    t3["hands"][1]["total"] = 999                      # the common play's row (post-action step S*): in the prefix
    assert any("hand score rows" in x for x in C.prefix_failures("p", c, t3, True)[0])
    t4 = _copy.deepcopy(t)
    t4["lh_log"][-1]["changed"] = 0                    # the flag disagrees with the entries
    t4["lh_log"][-2]["changed"] = 1
    assert any("has changed" in x for x in C.prefix_failures("p", c, t4, True)[0])
    t5 = _copy.deepcopy(t)
    t5["blinds"][-1]["entry_dollars"] = 99             # the divergence (and first F) blind's entry differs
    bad = C.prefix_failures("p", c, t5, True)[0]
    assert any("first F fight's entry" in x for x in bad) and any("entry fields differ" in x for x in bad)
    t6 = _copy.deepcopy(t)
    t6["lh_log"][0]["lh_targets"] = "4"                # a non-F LH row before S*
    assert any("non-F LH rows" in x for x in C.prefix_failures("p", c, t6, True)[0])


def test_rows_without_a_step_never_drop_out_of_the_prefix_cut():
    """Sweep (class d): a treatment ao_log, rr_log, rr_track, hands or lh_log row with a missing or non-integer step
    used to fall outside every `step < S*` cut (the default was the cut itself); each now fails the prefix gate."""
    import round29_check as C
    c, t, B = pair_fixture()
    assert C.prefix_failures("p", c, t, True)[0] == []
    for name in C.STEP_STREAMS:
        x = _copy.deepcopy(t)
        x[name] = list(x.get(name, [])) + [{"seed": 1, "ante": 4, "step": None, "key": "extra"}]
        assert any(f"{name} rows without an integer step" in y for y in C.prefix_failures("p", c, x, True)[0]), name


def test_checker_rr_buy_retained_past_the_cut():
    """An RR acquisition before S* whose removal lands after the cut compares as retained in both arms; a removal
    before the cut is part of the prefix."""
    import round29_check as C
    c, t, B = pair_fixture()
    row = {"seed": 1, "swap_no": 1, "first": 1, "ante": 3, "visit": 7, "step": 40, "blinds_done": 8, "next_blind_no": 9,
           "sold_key": "j_a", "sold_sid": 5, "bought_key": "j_b", "bought_sid": 9, "cost": 4, "sell_value": 2, "a": 1,
           "dollars_before": 9, "r": 0.1, "lb": 1.0, "removed_by": "", "removed_phase": "", "removed_visit": "",
           "removed_step": "", "removed_blinds_done": "", "end_blinds_done": 11, "bought_back": 0,
           "bought_back_step": "", "picked_back": 0, "picked_back_step": "", "k": 0}
    c["rr_track"] = [dict(row, removed_by="agent", removed_phase="shop", removed_visit=13, removed_step=B + 30,
                          removed_blinds_done=12, end_blinds_done=12)]
    t["rr_track"] = [dict(row, end_blinds_done=11)]    # kept to the end in the treatment
    assert C.prefix_failures("p", c, t, True)[0] == []
    t["rr_track"] = [dict(row, removed_by="agent", removed_phase="shop", removed_visit=9, removed_step=60,
                          removed_blinds_done=9)]
    assert any("rr_track" in x for x in C.prefix_failures("p", c, t, True)[0])


def test_checker_eligibility_includes_a_disabled_boss():
    """Eligibility reads the control's Boss rows: GATED key at Antes 4-7, disabled or not (a disabled boss keeps its
    row and key); other bosses, Ante 3 and Ante 8 are not eligible."""
    import round29_check as C
    for f_ante, key, want in ((4, "bl_house", True), (7, "bl_fish", True), (5, "bl_mark", True), (6, "bl_wheel", True),
                              (4, "bl_wall", False), (3, "bl_house", False), (8, "bl_house", False)):
        g = {"blinds": _blinds(f_ante, key)}
        assert C.eligible(g) is want, (f_ante, key)
    g = {"blinds": _blinds(4, "bl_house")}
    g["blinds"][11]["disabled"] = True                 # a recorder never drops a disabled boss's row
    assert C.eligible(g)


def test_checker_no_change_pair_strips_only_the_named_fields():
    """Section 5: with no changed F row the whole game must equal the control after stripping timing, F and aside
    rows, the four LH counts, the three draw diagnostics, the lhf_* fields and (archive) the hand-event step;
    lh_changed and everything else stay in the comparison."""
    import round29_check as C
    c, t, B = pair_fixture()
    for r in t["lh_log"]:
        if r.get("lhf"):
            r["changed"], r["lh_targets"] = 0, r["net_targets"]
    t["lh_log"].append({"row": "lhf_aside", "seed": 1, "step": B + 4, "k": 3, "ante": 4, "blind_key": "bl_house",
                        "reason": "gate_j", "n_face_down": 2, "n_hand": 8, "net_type": 1})
    t["lhf_exec"][2]["targets"] = "0 1"                                # the executed actions follow
    t["lhf_exec"].append(_ex(B + 4, C.DISCARD, "0 1"))
    for g in (c, t):
        g["blinds"][-1]["discards_used"] = 1                           # the network's discard at the aside
    t["row"].update(lh_changed=0, lh_draw_checked=5, lh_draw_back=4, lh_draw_front=1, seconds=9.9, lhf_asides=1)
    assert C.s_star(t) is None
    assert C.prefix_failures("p", c, t, True) == ([], False)
    assert C.prefix_failures("p", c, t, False)[0]                      # a fresh control keeps the step
    t2 = _copy.deepcopy(t)
    t2["row"]["lh_changed"] = 1
    assert any("game rows differ" in x for x in C.prefix_failures("p", c, t2, True)[0])
    t3 = _copy.deepcopy(t)
    t3["row"]["score_checks"] = 7
    assert C.prefix_failures("p", c, t3, True)[0]                      # not on the strip list


def test_checker_shop_and_hand_event_prefix():
    """Ante 6 shop mismatch before an Ante 6 F Boss; a Boss hand event before S* (archive: the ordered partial check;
    fresh control: step < S*); one after S* in a fresh control is free."""
    import round29_check as C
    c, t, B = pair_fixture(6)
    s = C.s_star(t)
    assert C.prefix_failures("p", c, t, True)[0] == []
    t1 = _copy.deepcopy(t)
    t1["events"][-1]["key"] = "j_other"                                # the Ante 6 shop before the Boss
    assert any("shop and pack events through Ante 6" in x for x in C.prefix_failures("p", c, t1, True)[0])
    t2 = _copy.deepcopy(t)
    t2["events"].append({"seed": 1, "ante": 7, "phase": "shop", "action": "BuyCard", "key": "j_late", "rule": ""})
    assert C.prefix_failures("p", c, t2, True)[0] == []                # the Boss's cash-out shop is the next ante
    t3 = _copy.deepcopy(t)                                             # archive: one Boss event before S*, changed
    t3["hand_events"] = t3["hand_events"][:2]
    t3["lhf_exec"] = [e for e in t3["lhf_exec"] if e["type"] != C.rsp.SELL_JOKER]
    t3["hand_events"][1]["key"] = "c_sun"
    assert any("ordered partial" in x for x in C.prefix_failures("p", c, t3, True)[0])
    t3["hand_events"][1]["key"] = "c_star"
    assert C.prefix_failures("p", c, t3, True)[0] == []
    c4, t4 = _copy.deepcopy(c), _copy.deepcopy(t)                      # fresh control: steps on both arms
    for g in (c4, t4):
        for i, e in enumerate(g["hand_events"]):
            e["step"] = (s - 10, s - 2, s + 1)[i]
    t4["hand_events"][2]["key"] = "j_y"                                # after S*: free
    assert C.prefix_failures("p", c4, t4, False)[0] == []
    t4["hand_events"][1]["key"] = "c_sun"                              # before S*
    assert any("hand events before S*" in x for x in C.prefix_failures("p", c4, t4, False)[0])


def test_checker_skip_check_progression_and_lists():
    """A skip-check mismatch fails end to end; a skipped blind, an ante decrease or a glyph fails accounting; Stage B
    lists keep eligible pairs and the hash-sampled 15+ skip pairs, an empty copy list is allowed, and a missing or
    extra pair is a completeness failure."""
    import round29_check as C
    c, t, B = pair_fixture()
    c["blinds"] = t["blinds"] = _blinds(4, "bl_wall")
    assert C.end_to_end_failures("s", c, _copy.deepcopy(c), True) == []
    t2 = _copy.deepcopy(c)
    t2["events"][0]["key"] = "j_z"
    assert C.end_to_end_failures("s", c, t2, True)
    t1 = _copy.deepcopy(c)                                             # a real LHF row without an F boss: lhf_* zeros
    t1["arm"] = C.TREAT
    t1["row"].update(dict.fromkeys(C.LHF_FIELDS, 0))
    gates, stats = C.new_gates(), collections.Counter()
    C.pair_gates(gates, {(1, 1): c}, {(1, 1): t1}, [(1, 1)], True, stats)
    assert not any(gates.values()) and stats == {"skip_checked": 1}
    t1["row"]["lh_changed"] = 5
    C.pair_gates(gates, {(1, 1): c}, {(1, 1): t1}, [(1, 1)], True, stats)
    assert gates["end_to_end"]
    g = {"blinds": _blinds(4), "events": []}
    assert C.progression_failures("g", g) == []
    g1 = {"blinds": [b for b in _blinds(4) if b["blind_no"] != 2], "events": []}
    assert any("complete progression" in x for x in C.progression_failures("g", g1))
    g2 = {"blinds": _blinds(4), "events": [{"ante": 3}, {"ante": 2}]}
    assert any("ante falls" in x for x in C.progression_failures("g", g2))
    g3 = {"blinds": _blinds(4), "events": [{"ante": 3, "key": "v_petroglyph"}]}
    assert any("glyph" in x for x in C.progression_failures("g", g3))
    deals = range(980000, 980050)
    ctrl = {}
    for k in C.COPIES:
        for d in deals:
            el = k == 1 and d % 5 == 0
            ctrl[(k, d)] = {"blinds": _blinds(4, "bl_house" if el else "bl_wall"),
                            "row": {"blinds": 16 if k == 3 else 9}}
    lists = C.stage_b_list(ctrl, C.COPIES, deals)
    assert lists[1] == [d for d in deals if d % 5 == 0] and lists[2] == []
    assert lists[3] == [d for d in deals if int(C.h("r29skipB", 3, d), 16) % 10 == 0]
    assert "shop13c_s2" not in C.list_text(lists)
    want = C.keyset(lists)
    assert C.set_failures("x", want, want) == []
    assert C.set_failures("x", want, want - {(1, 980000)}) and C.set_failures("x", want, want | {(2, 980001)})


def test_checker_measures_sizing_stops_and_verdict():
    """The plan's sizing examples (s_A 0.77 -> N 1,600; 1.109 -> 3,250), the 600 floor, the HELPS exposure floor,
    Δ1 by its formula, S1-S5 and the verdict order."""
    import round29_check as C
    assert C.sizing_n(0.77)["N"] == 1600 and C.sizing_n(1.109)["N"] == 3250 and C.sizing_n(0.1)["N"] == 600
    assert C.exposure_floor(100, 1600) == 134 and C.exposure_floor(90, 600) == 45
    won, lost = {"outcome": "beaten"}, {"outcome": "lost"}

    def g(out, eligible=True):
        b = _blinds(4, "bl_house" if eligible else "bl_wall")
        b[-1]["outcome"] = out["outcome"]
        return {"blinds": b, "row": {"blinds": 11, "won": 0}}
    ref = {(1, 1): g(lost), (2, 1): g(lost), (1, 2): g(won), (2, 2): g(won, False), (1, 3): g(lost, False),
           (2, 3): g(lost, False)}
    world = dict(ref)
    world[(1, 1)], world[(1, 2)] = g(won), g(lost)
    D = C.delta1(ref, world, (1, 2), [1, 2, 3])
    Y, m = np.array([-1.0, 1.0, 0.0]), np.array([2.0, 1.0, 0.0])
    d1 = Y.sum() / m.sum()
    assert D["delta1"] == pytest.approx(d1) and D["pairs"] == 3
    assert D["half_width"] == pytest.approx(1.96 * math.sqrt(3 * np.var(Y - d1 * m, ddof=1)) / m.sum())
    M = {"exposure": {"1": {"eligible": 10, "exposed": 6}, "2": {"eligible": 10, "exposed": 5}},
         "P": {"upper": 0.2}, "delta1": {"delta1": -0.02}}
    secs = {"c": 100.0, "t": 200.0, "u": 100.0}
    r = C.stop_rules(M, 600, secs, 1.0, 0.01)
    assert not any(x["fired"] for x in r.values())
    assert r["S5"]["hours"] == pytest.approx(600 * (300 + 200 + 1) * 1.42 / 43200)
    M2 = {**M, "exposure": {"1": {"eligible": 10, "exposed": 6}, "2": {"eligible": 10, "exposed": 3}}}
    assert C.stop_rules(M2, 600, secs, 1.0, 0.01)["S1"]["fired"]
    assert C.stop_rules({**M, "P": {"upper": -0.01}}, 600, secs, 1.0, 0.01)["S2"]["fired"]
    assert C.stop_rules({**M, "delta1": {"delta1": -0.01}}, 600, secs, 1.0, 0.01)["S3"]["fired"]
    assert C.stop_rules({**M, "P": {"upper": 0.029}}, 600, secs, 1.0, 0.01)["S4"]["fired"]
    assert C.stop_rules(M, 2550, secs, 1.0, 0.01)["S5"]["fired"]
    assert C.stop_rules(M, 2000, {"c": 300.0, "t": 300.0, "u": 0.0}, 1.0, 0.0)["S5"]["fired"]   # hours > 40
    assert C.verdict(False, 1, 2, True) == C.INVALID and C.verdict(True, -2, -1, True) == C.HURTS
    assert C.verdict(True, 0.01, 1, True) == C.HELPS and C.verdict(True, 0.01, 1, False) == C.NEX
    assert C.verdict(True, -0.1, 0.1, True) == C.NMR
    assert C.route_of(C.NMR, 0.05) == C.ROUTES["LOW"] and C.route_of(C.NMR, 0.07) == C.ROUTES[C.NMR]


def test_accounting_refuses_a_loss_before_the_last_blind_and_bad_intervals():
    """Review r2 H: every blind before the last is beaten, the last blind's outcome is the run's, blind_index is the
    blind number and the step intervals are integer, non-empty and increasing without overlap (round28's termination
    gate counted beaten rows only)."""
    import round29_check as C
    g = {"row": {"won": 0, "blinds": 12, "steps": 139}, "blinds": _blinds(5, n=13), "game_end": [{"outcome": "lost"}]}
    assert C.blind_row_failures("g", g) == [] and C.r28.termination_failures("g", g) == []
    x = _copy.deepcopy(g)
    x["blinds"][11]["outcome"], x["row"]["blinds"] = "lost", 11      # lost the Ante 4 Boss, then played on
    assert C.r28.termination_failures("g", x) == [] and C.blind_row_failures("g", x)
    for edit in (lambda b: b[3].update(entry_step=b[2]["end_step"] - 1), lambda b: b[4].update(end_step=b[4]["entry_step"]),
                 lambda b: b[5].update(entry_step="x"), lambda b: b[6].update(blind_index=99),
                 lambda b: b[12].update(end_step=500)):                # past the run's recorded steps
        x = _copy.deepcopy(g)
        edit(x["blinds"])
        assert C.blind_row_failures("g", x)


def test_checker_honesty_and_adapted_scope():
    """3.7: undeclared keys, out-of-scope rows, path / face-down disagreement and counter mismatches fail; the
    control carries no LHF trace; the adapted LH scope check accepts F rows with face-down cards, excludes aside rows
    and still rejects a face-down non-F row."""
    import round29_check as C
    c, t, B = pair_fixture()
    assert C.honesty_failures("t", t) == [] and C.honesty_failures("c", c) == []
    assert C.lh_scope_failures("t", t, True) == [] and C.lh_scope_failures("c", c, False) == []
    t1 = _copy.deepcopy(t)
    t1["lh_log"][-1]["sort_id"] = 17
    assert any("undeclared keys" in x for x in C.honesty_failures("t", t1))
    t2 = _copy.deepcopy(t)
    t2["row"]["lhf_live_checks"] = 1
    assert any("lhf counters" in x for x in C.honesty_failures("t", t2))
    t3 = _copy.deepcopy(t)
    t3["lh_log"][-1]["n_face_down"], t3["lh_log"][-1]["path"] = 0, "hidden"
    assert any("path" in x for x in C.honesty_failures("t", t3))
    t4 = _copy.deepcopy(t)
    t4["lh_log"].append({"row": "lhf_aside", "seed": 1, "step": B + 4, "k": 3, "ante": 4, "blind_key": "bl_house",
                         "reason": "gate_j", "n_face_down": 1, "n_hand": 8, "net_type": 1})
    t4["blinds"][-1]["discards_used"] = 1
    t4["lhf_exec"].append(_ex(B + 4, C.DISCARD, "0 1"))
    assert any("lhf counters" in x for x in C.honesty_failures("t", t4))
    t4["row"]["lhf_asides"] = 1
    assert C.honesty_failures("t", t4) == [] and C.lh_scope_failures("t", t4, True) == []
    c1 = _copy.deepcopy(c)
    c1["row"]["lhf_decisions"] = 0
    assert C.honesty_failures("c", c1)
    p = L.LHFHand(8, 2, 4, False, 8)                                  # the producer's own aside row
    p.last_f, p.n_face_down = {"aside": "gate_j", "k": 0}, 2
    p.note_aside(1, B + 4, 3, {"round_resets": {"ante": 4}, "blind": {"key": "bl_house"}, "areas": {"hand": [{}] * 8}}, 1)
    t6 = _copy.deepcopy(t)
    t6["blinds"][-1]["discards_used"] = 1
    t6["lh_log"].append(p.log[-1])
    t6["lhf_exec"].append(_ex(B + 4, C.DISCARD, "0 1"))
    t6["row"].update(lhf_asides=p.row_fields()["lhf_asides"])
    assert C.honesty_failures("t", t6) == [] and C.lh_scope_failures("t", t6, True) == []
    t5 = _copy.deepcopy(t)
    t5["lh_log"][0]["n_face_down"] = 1
    t5["row"]["lh_face_down"] = 3
    assert any("outside an F row" in x for x in C.lh_scope_failures("t", t5, True))


def test_checker_documents_pass_the_route(tmp_path, monkeypatch):
    """The contract both ways: receipts the checker writes pass rust_shop_panel.round29_receipt (smoke, chunk-control
    with all six binds, helps, panel), its sizing record passes round29_n and a fired stop does not."""
    import round29_check as C
    import rust_shop_panel as rsp
    H = "a" * 40
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    o = {"path": "out", "sha256": "f" * 64}
    cases = {"smoke": {"list_sha256": "1" * 64},
             "chunk-control": {"chunk_start": 980050, "machine": "mac", "wheel_sha256": "2" * 64,
                               "sizing_sha256": "3" * 64, "list_sha256": "4" * 64, "control_results_sha256": "5" * 64},
             "helps": {"verdict_sha256": "6" * 64}, "panel": {"verdict_sha256": "6" * 64, "results_sha256": "7" * 64}}
    for gate, binds in cases.items():
        rep = tmp_path / f"{gate}.json"
        rep.write_text("{}")
        rp = C.write_receipt(gate, rep, H, binds, [o], {})
        sha = hashlib.sha256(rp.read_bytes()).hexdigest()
        need = ("control_results_sha256",) if gate == "chunk-control" else ()
        rsp.round29_receipt(str(rp), sha, gate, H, need, **{k: v for k, v in binds.items()
                                                             if k != "control_results_sha256"})
        with pytest.raises(SystemExit):
            rsp.round29_receipt(str(rp), sha, gate, "b" * 40, need)
        with pytest.raises(OSError):
            C.write_receipt(gate, rep, H, binds, [o], {})                 # created once
    M = {"exposure": {"1": {"eligible": 230, "exposed": 150}, "2": {"eligible": 230, "exposed": 140},
                      "3": {"eligible": 237, "exposed": 160}}, "P": {"upper": 0.2}, "delta1": {"delta1": -0.05}}
    sz = C.sizing_n(0.7)
    rules = C.stop_rules(M, sz["N"], {"c": 100.0, "t": 150.0, "u": 100.0}, 697 / 600, 0.01)
    rec = C.sizing_record(M, sz, rules, H, {})
    assert rsp.round29_n(rec, H) == sz["N"] and rec["exposure_floor"] == C.exposure_floor(140, sz["N"])
    rec2 = C.sizing_record({**M, "delta1": {"delta1": 0.0}}, sz, C.stop_rules({**M, "delta1": {"delta1": 0.0}},
                                                                              sz["N"], {"c": 100.0, "t": 150.0,
                                                                                        "u": 100.0}, 1.16, 0.01), H, {})
    assert rec2["go"] is False
    with pytest.raises(SystemExit):
        rsp.round29_n(rec2, H)
    assert (C.RECEIPT_TOOL, C.SIZING_TOOL, C.VERDICT_TOOL) == (rsp.ROUND29_RECEIPT_TOOL, rsp.ROUND29_SIZING_TOOL,
                                                               rsp.ROUND29_VERDICT_TOOL)


def test_checker_reference_worlds_and_lists(tmp_path):
    """Against the pinned Round 27 archive (read only): the Stage A world is 1,800 pairs, each once, provenance equal
    to fill.csv; 697 eligible (310 played, 387 fills) = the committed pairs.tsv; lists 727 / 36; smoke 7 / 7 / 6 plus 4
    LHF-ineligible Round 27 skip pairs (of 30), extension 7 / 7 / 6."""
    import round29_check as C
    if not (C.ARCHIVE / "sha256.txt").exists():
        pytest.skip("Round 27 archive absent")
    pins = tmp_path / "pins.sha256"
    assert C.main(["pin-archive", "--out", str(pins)]) == 0
    world, prov, bad = C.stage_a_world(pins, C.ARCHIVE)                # includes the reference games' own gates
    ref, bad2 = C.smoke_world(pins, C.ARCHIVE)
    assert bad == [] and bad2 == [] and len(world) == 1800
    for g in list(world.values()) + list(ref.values()):               # review r2 H and the sweep on every reference
        assert C.step_field_failures("r", g) == [] and C.blind_row_failures("r", g) == []
    assert C.pairs_tsv_text(world, prov) == C.PAIRS_TSV.read_text()
    treat, rerun, el, skip = C.stage_a_lists(world)
    assert (len(el), sum(prov[x] == "played" for x in el), len(skip)) == (697, 310, 30)
    assert sum(map(len, treat.values())) == 727 and {k: len(v) for k, v in rerun.items()} == {1: 12, 2: 12, 3: 12}
    assert len(ref) == 1178 and len(C.r27_skip_pairs(ref)) == 30
    first, ext = C.smoke_lists(ref)
    sk = {(k, d) for k, v in first.items() for d in v if not C.eligible(ref[(k, d)])}
    assert len(sk) == 4 and sk <= C.r27_skip_pairs(ref)
    assert {k: len(v) for k, v in first.items()} == {k: n + sum(1 for kk, _ in sk if kk == k)
                                                      for k, n in C.SMOKE_SPLIT.items()}
    assert {k: len(v) for k, v in ext.items()} == C.SMOKE_SPLIT and not C.keyset(first) & C.keyset(ext)
    import rust_shop_panel as rsp                                      # the committed frozen lists the CLI pins
    pinned = {**rsp.ROUND29_LISTS["smoke"], **rsp.ROUND29_LISTS["A"]}
    for name, lists in (("smoke.txt", first), ("smoke_ext.txt", ext), ("stageA_treatment.txt", treat),
                        ("stageA_rerun.txt", rerun)):
        f = ROOT / rsp.ROUND29_LIST_DIR / name
        assert f.read_text() == C.list_text(lists) and hashlib.sha256(f.read_bytes()).hexdigest() == pinned[name]
    arm = {(k, d): C.CTRL if prov[(k, d)] == "played" else C.R27_CTRL for k, d in world}       # S5's c, strictly
    secs, bad = C.ckpt_timings(C.archive_ckpt(C.ARCHIVE, [Path(p).parent.as_posix() for p in C.STAGE_A_FILES]),
                               {(k, arm[(k, d)], d) for k, d in world},
                               {(k, arm[(k, d)], d): g for (k, d), g in world.items()}, False)
    assert bad == [] and len(secs) == 1800


def test_checker_stage_b_readout_opens_the_panel_route(tmp_path, monkeypatch):
    """Wiring: stage-b over 12 counted chunks (check_chunk stubbed with synthetic valid chunks: every pair eligible,
    the treatment exposed and one blind better) writes a HELPS readout and a helps receipt that rust_shop_panel's panel
    precheck accepts (round29_doc's tool, verdict and head; round29_receipt binding the readout's sha256)."""
    import round29_check as C
    import rust_shop_panel as rsp
    H = "a" * 40
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    M = {"exposure": {str(k): {"eligible": 230, "exposed": 150} for k in C.COPIES}, "P": {"upper": 0.2},
         "delta1": {"delta1": -0.05}}
    sz = C.sizing_n(0.3)
    assert sz["N"] == 600
    rec = C.sizing_record(M, sz, C.stop_rules(M, sz["N"], {"c": 1.0, "t": 1.0, "u": 1.0}, 1.0, 0.0), H, {})
    szp = tmp_path / "sizing.json"
    szp.write_text(json.dumps(rec))
    sched = tmp_path / "chunks.tsv"
    sched.write_text("chunk\tstart\tmachine\n" + "".join(f"{i}\t{980000 + 50 * i}\tmac\n" for i in range(12)))
    rows = tmp_path / "outs.tsv"
    rows.write_text("chunk\tstart\tmachine\tcontrol_out\ttreatment_out\tlist_file\tlist_sha256\treceipt\treceipt_sha256\t"
                    "status\n" + "".join(f"{i}\t{980000 + 50 * i}\tmac\tc{i}\tt{i}\tl{i}\tx\tr{i}\ty\tdone\n"
                                         for i in range(12)))

    def game(arm, exposed_):
        b = _blinds(4, "bl_house")
        b[-1]["outcome"] = "beaten" if exposed_ else "lost"
        g = {"blinds": b, "row": {"blinds": 12 if exposed_ else 11, "won": 0}, "arm": arm,
             "lh_log": [_lh(121, 4, "bl_house", 1, True)] if exposed_ else []}
        return g

    def chunk(r, head, inputs, stats):
        st = int(r["start"])
        keys = [(k, d) for k in C.COPIES for d in range(st, st + 50)]
        return ({x: game(C.CTRL, False) for x in keys}, {x: game(C.TREAT, True) for x in keys}, C.new_gates(),
                [{"path": f"c{st}", "sha256": "c" * 64}, {"path": f"t{st}", "sha256": "d" * 64}])
    monkeypatch.setattr(C, "check_chunk", chunk)
    out = tmp_path / "readoutB.json"
    sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()  # noqa: E731
    assert C.main(["stage-b", "--chunks", str(rows), "--schedule", str(sched), "--schedule-sha256", sha(sched),
                   "--sizing", str(szp), "--sizing-sha256", sha(szp), "--build-head", H, "--out", str(out)]) == 0
    v = rsp.round29_doc(str(out), sha(out), "the readout")
    assert (v["tool"], v["verdict"], v["build_head"]) == (rsp.ROUND29_VERDICT_TOOL, "HELPS", H)
    rp = C.receipt_path(out)
    rsp.round29_receipt(str(rp), sha(rp), "helps", H, verdict_sha256=sha(out))
    doc = json.loads(rp.read_text())                                   # the readout and receipt bind every chunk's artifacts
    assert len(v["chunks"]) == 12 and v["chunks"][0]["control_results_sha256"] == "c" * 64
    assert len(doc["outs"]) == 24 and doc["inputs"]["chunks"] == v["chunks"]


# ------------------------------------------------------------------------------------------------ review fixes (Sol, build 487a87596)
def smoke_harness(monkeypatch, tmp_path, first, ext):
    """cmd_smoke with the archive, per-game gates and pair checks stubbed (each tested on its own above): the smoke's
    own list, finalization (real gzip checkpoints and results recorded in finalized.json), live H2, extension
    admission and receipt logic over two machines' fake outs, one out per (machine, list file). Returns
    run(lists, games, finalized=True, admission=None, drop_ckpt=0) -> (exit code, the gate of the receipt written or
    None); `admission`: the extension admission file the extension outs launched under (given to the checker)."""
    import gzip

    import round29_check as C
    import rust_shop_panel as rsp
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    monkeypatch.setattr(C, "smoke_world", lambda pins, archive: ({}, []))
    monkeypatch.setattr(C, "smoke_lists", lambda ref: (first, ext))
    monkeypatch.setattr(C, "pair_gates", lambda *a, **k: None)
    monkeypatch.setattr(C, "end_to_end_failures", lambda *a, **k: [])
    monkeypatch.setattr(C, "out_platform", lambda o: o["plat"])
    ext_text = "".join(f"shop13c_s{k}+ov2 {d}\n" for k, v in ext.items() for d in v)   # the harness's frozen extension
    monkeypatch.setitem(rsp.ROUND29_LISTS["smoke"], "smoke_ext.txt", hashlib.sha256(ext_text.encode()).hexdigest())
    tmp_path.mkdir(exist_ok=True)
    pins = tmp_path / "pins.sha256"
    pins.write_text("")
    state = {}
    monkeypatch.setattr(C, "read_out", lambda x: state["outs"][x])
    monkeypatch.setattr(C, "arm_checks", lambda outs, arm, want, head, route, gates, inputs=None, platform=None:
                        {key: g for key, g in state["games"].items() if key in want})
    n = [0]

    def run(lists, games, finalized=True, admission=None, drop_ckpt=0):
        n[0] += 1
        files, state["outs"], side = [], {}, {"mac": [], "linux": []}
        adm = hashlib.sha256(Path(admission).read_bytes()).hexdigest() if admission else ""
        for i, ls in enumerate(lists):
            f = tmp_path / f"run{n[0]}_list{i}.txt"
            f.write_text("".join(f"shop13c_s{k}+ov2 {d}\n" for k, d in ls))
            files.append(f)
            sha = hashlib.sha256(f.read_bytes()).hexdigest()
            per = {f"shop13c_s{k}+ov2": [d for kk, d in ls if kk == k] for k in (1, 2, 3)}
            for m in side:
                o = tmp_path / f"run{n[0]}_{m}_{i}"
                (o / "ckpt").mkdir(parents=True)
                (o / "results.json.gz").write_bytes(f"{m}{i}".encode())
                gz = hashlib.sha256(f"{m}{i}".encode()).hexdigest()
                man = {"deals": {"file_sha256": sha, "list_sha256": rsp.deal_list_sha(per), "lists": per},
                       "arms": [TREAT], "inputs": {"h2_check": "1", "receipt_sha256": adm if i else ""}}
                rec, ck = {"results.json": {"gz_sha256": gz}, "list_file": {
                    "file_sha256": sha, "list_sha256": rsp.deal_list_sha(per), "pairs": len(ls)}}, []
                for ag, ds in per.items():
                    if ds:
                        c = o / "ckpt" / f"{ag}_{TREAT}.jsonl.gz"
                        c.write_bytes(gzip.compress("".join(json.dumps({"row": {"seed": d}}) + "\n"
                                                            for d in ds).encode(), mtime=0))
                        rec[f"ckpt/{ag}_{TREAT}.jsonl"] = {"gz_sha256": hashlib.sha256(c.read_bytes()).hexdigest()}
                        ck.append(str(c))
                for c in ck[:drop_ckpt]:                               # a lost or partial transfer
                    Path(c).unlink()
                if finalized:
                    (o / "finalized.json").write_text(json.dumps(rec))
                state["outs"][str(o)] = {"path": str(o), "sha256": gz, "plat": m, "manifest": man,
                                         "ckpt": ck[drop_ckpt:], "doc": {"results": []}}
                side[m].append(str(o))
        state["games"] = games
        out = tmp_path / f"smoke{n[0]}.json"
        code = C.main(["smoke", "--pins", str(pins), "--list", *map(str, files), "--treatment", *side["mac"],
                       "--other", *side["linux"], "--build-head", "a" * 40, "--out", str(out),
                       *(["--extension-admission", str(admission)] if admission else [])])
        run.last = rp = C.receipt_path(out)
        return code, json.loads(rp.read_text())["gate"] if rp.exists() else None
    return run


def covered_games(keys, h2=True):
    """Treatment games over `keys` whose scored hidden F rows cover the four bosses and M non-empty; `h2`: the rows
    carry the live check's evidence (h2_boards = seeds)."""
    bosses = sorted(L.pv.GATED_BOSSES)
    out = {}
    for i, key in enumerate(sorted(keys)):
        b = bosses[i % len(bosses)]
        out[key] = {"lh_log": [_lh(100, 4, b, 1, True, m_size=int(i == 0), seeds=40, h2_boards=40 if h2 else 0)]}
    return out


def test_smoke_receipt_needs_live_h2_evidence_on_both_machines(monkeypatch, tmp_path):
    """Must-fix 2: otherwise matching, covered outs issue the smoke receipt only when both machines ran with the live
    H2 check on (manifest) and their F rows checked every Scorer build."""
    first = {1: [964001, 964002], 2: [964003], 3: [964004]}
    run = smoke_harness(monkeypatch, tmp_path, first, {1: [964005], 2: [], 3: []})
    pairs = [(k, d) for k, v in first.items() for d in v]
    assert run([pairs], covered_games(pairs)) == (0, "smoke")
    assert run([pairs], covered_games(pairs, h2=False)) == (1, None)
    import round29_check as C                                        # per row: on in the smoke, off elsewhere
    g = {**covered_games(pairs)[(1, 964001)], "arm": C.TREAT, "row": {}}
    assert not any("live H2" in x for x in C.honesty_failures("x", g, True))
    assert any("live H2" in x for x in C.honesty_failures("x", g, False))


def test_smoke_reprices_both_machines_and_both_scoring_paths(monkeypatch, tmp_path):
    """Review r3 should-fix (descriptive measures, plan section 7 "for repricing only"): the smoke readout gives, for
    each machine and each scoring path (hidden, plain), the F decisions' seconds, Scorer builds and |C|, and per game
    the worker seconds, F decisions, builds and F seconds."""
    first = {1: [964001, 964002], 2: [964003], 3: [964004]}
    run = smoke_harness(monkeypatch, tmp_path, first, {1: [964005], 2: [], 3: []})
    pairs = [(k, d) for k, v in first.items() for d in v]
    games = covered_games(pairs)
    games[(2, 964003)]["lh_log"].append(_lh(140, 5, "bl_house", 0, True, path="plain", seeds=8, n_cand=3, seconds=0.5,
                                              h2_boards=8))
    assert run([pairs], games) == (0, "smoke")
    doc = json.loads(run.last.with_name(run.last.name.replace(".receipt", "")).read_text())
    rp = doc["reprice"]
    assert sorted(rp) == ["linux", "mac"] and rp["mac"] == rp["linux"]
    hid, pla = rp["mac"]["per_decision"]["hidden"], rp["mac"]["per_decision"]["plain"]
    assert (hid["builds"]["n"], hid["builds"]["mean"], pla["builds"]["n"], pla["builds"]["mean"]) == (4, 40.0, 1, 8.0)
    assert (pla["candidates"]["mean"], pla["seconds"]["mean"]) == (3.0, 0.5)
    pg = rp["mac"]["per_game"]
    assert pg["games"] == 4 and pg["f_decisions"]["max"] == 2.0 and pg["builds"]["max"] == 48.0


def test_hand_event_steps_are_required_before_any_step_cut():
    """Must-fix 3: a hand-event mismatch before the cut with a missing or malformed step fails on either fresh side
    and on the archival comparison's treatment side (it used to drop out of the cut); archived references keep no step;
    a valid post-cut mismatch still passes."""
    import round29_check as C
    c, t, B = pair_fixture(6)
    s = C.s_star(t)
    fresh_c = _copy.deepcopy(c)
    for e, st in zip(fresh_c["hand_events"], (B - 8, B, B + 3)):
        e["step"] = st
    assert C.prefix_failures("p", fresh_c, t, False)[0] == [] and C.prefix_failures("p", c, t, True)[0] == []
    for bad_step in (None, "x", True, -5, 10 ** 9):
        for side in ("control", "treatment"):
            cc, tt = _copy.deepcopy(fresh_c), _copy.deepcopy(t)
            g = cc if side == "control" else tt
            g["hand_events"][1]["key"] = "c_sun"                       # a Boss event before S* that differs
            if bad_step is None:
                del g["hand_events"][1]["step"]
            else:
                g["hand_events"][1]["step"] = bad_step
            assert C.prefix_failures("p", cc, tt, False)[0], (bad_step, side)
            if side == "treatment":
                assert C.prefix_failures("p", c, tt, True)[0], (bad_step, "archive")
        cc, tt = _copy.deepcopy(fresh_c), _copy.deepcopy(t)            # both fresh sides lose the step
        cc["hand_events"][1]["key"] = "c_sun"
        for g in (cc, tt):
            g["hand_events"][1]["step"] = bad_step
        assert C.prefix_failures("p", cc, tt, False)[0], (bad_step, "both")
    t2 = _copy.deepcopy(t)
    t2["hand_events"][2]["step"] = t2["hand_events"][1]["step"]        # out of order
    assert any("hand event 3" in x for x in C.prefix_failures("p", c, t2, True)[0])
    t3, c3 = _copy.deepcopy(t), _copy.deepcopy(fresh_c)               # a valid mismatch after S*: free
    t3["hand_events"][2]["key"] = "j_after"
    assert s < t3["hand_events"][2]["step"] and C.prefix_failures("p", c3, t3, False)[0] == []


def test_resume_refuses_cached_hand_events_without_steps(monkeypatch, tmp_path):
    """Must-fix 3 at the producer: on a Round 29 route a resumed cell refuses a cached game whose hand events lack a
    valid step (it never reaches the merge)."""
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    from dataclasses import asdict
    if not (ROOT / rsp.agent_row(S1)[0]).exists():
        pytest.skip("model absent")
    clear_env(monkeypatch)
    admit_test_deals(monkeypatch, {TREAT: {S1: [963001]}})
    th = asdict(rss.THRESHOLDS)
    ident = rsp.identity(*rsp.agent_row(S1), TREAT)
    b = {"seed": 963001, "blind_no": 1, "ante": 1, "slot": "Small", "boss": False, "entry_step": 1, "end_step": 9}
    line = {"thresholds": th, "identity": ident, "row": {"seed": 963001}, "seconds": 1.0,
            **{k: [] for k in rsp.arm_streams(TREAT)}, "events": [], "blinds": [b],
            "hand_events": [{"seed": 963001, "ante": 1, "boss": False, "action": "UseConsumable", "key": "c_moon"}]}
    ck = tmp_path / "ck"
    ck.mkdir()
    (ck / f"{S1}_{TREAT}.jsonl").write_text(json.dumps(line) + "\n")
    with pytest.raises(SystemExit, match="step"):
        rsp.run_job((S1, TREAT, 1, [963001], th), ckpt=str(ck))


def test_f_rows_are_bound_to_the_executed_actions():
    """Must-fix 4: impossible F evidence fails the prefix and honesty gates: the divergence moved past its blind's
    end, an impossible target slot, an action type other than PlayHand / Discard, a Discard with none left, a scored
    row and an aside row at one step, and a dropped routed row (the blind row's plays and discards disagree even with
    the lhf_* counters adjusted)."""
    import round29_check as C
    c, t, B = pair_fixture()
    assert C.prefix_failures("p", c, t, True)[0] == [] and C.honesty_failures("t", t) == []

    def broken(edit):
        x = _copy.deepcopy(t)
        edit(x)
        return C.prefix_failures("p", c, x, True)[0], C.honesty_failures("t", x)

    def late(x):
        x["lh_log"][-1]["step"] = B + 50                               # after the Boss's end_step (B + 9)
    def slot99(x):
        x["lh_log"][-1]["lh_targets"] = "2 99"
    def type5(x):
        x["lh_log"][-1]["lh_type"] = 5
    def no_discard_left(x):
        x["lh_log"][-1].update(lh_type=1, discards_left=0)
    def collide(x):
        x["lh_log"].append({"row": "lhf_aside", "seed": 1, "step": B + 2, "k": 3, "ante": 4, "blind_key": "bl_house",
                            "reason": "gate_j", "n_face_down": 1, "n_hand": 8, "net_type": 1})
        x["row"]["lhf_asides"] = 1
    def dropped(x):
        del x["lh_log"][-2]                                            # the common play at B + 1
        x["row"].update(lh_decisions=2, lh_replaced=2, lh_face_down=1, lhf_decisions=1, lhf_hidden=1,
                        lhf_live_checks=1)
    for edit in (late, slot99, type5, no_discard_left, collide, dropped):
        pre, hon = broken(edit)
        assert pre and hon, edit.__name__


def test_f_rows_must_equal_the_recorded_executed_actions():
    """Review r2 B: the F and aside rows reconcile with the recorder's `lhf_exec` stream (the executed table entry at
    every F-blind step): a claimed changed discard on the step the recorder and the hand events log as a joker sale,
    an equivalent but non-canonical target string, changed valid slots the executed play does not have, an executed
    play with no row, and a missing stream all fail both the prefix and the honesty gate."""
    import round29_check as C
    c, t, B = pair_fixture()
    assert C.prefix_failures("p", c, t, True)[0] == [] and C.honesty_failures("t", t) == []

    def broken(edit):
        x = _copy.deepcopy(t)
        edit(x)
        return C.prefix_failures("p", c, x, True)[0], C.honesty_failures("t", x)

    def discard_on_the_sale(x):                                        # one play, one claimed discard (counts adjusted)
        x["lh_log"][-1].update(step=B + 3, lh_type=C.DISCARD)
        x["blinds"][-1].update(hands_played=1, discards_used=1)
        x["hands"] = [h for h in x["hands"] if h["step"] != B + 3]
        x["lhf_exec"] = [e for e in x["lhf_exec"] if e["step"] != B + 2]
    def trailing_space(x):
        x["lh_log"][-1].update(net_targets="2 3", lh_targets="2 3 ")
    def other_valid_slots(x):
        x["lh_log"][-1]["lh_targets"] = "4 5"
    def unrouted_play(x):
        x["lhf_exec"].append(_ex(B + 5, C.PLAY, "0 1"))
    def no_stream(x):
        del x["lhf_exec"]
    for edit in (discard_on_the_sale, trailing_space, other_valid_slots, unrouted_play, no_stream):
        pre, hon = broken(edit)
        assert pre and hon, edit.__name__
    x = _copy.deepcopy(t)                                              # two spellings of one action are not a change
    x["lh_log"][-1].update(lh_targets="0 1", changed=1)
    x["lhf_exec"][2]["targets"] = "0 1"
    assert any("has changed" in y for y in C.prefix_failures("p", c, x, True)[0])


def test_round29_finalization_needs_the_raw_list_and_keeps_its_evidence(tmp_path):
    """Must-fix 5: a Round 29 list output is finalized only with its committed list (missing or changed raw list
    refused); finalized.json keeps the list evidence that round29_check reads back."""
    import finalize_panel as fp
    lists = {S1: [964000, 965010], S2: [], AGENTS3[2]: [964500]}
    o, f = list_out(tmp_path / "none", lists, tag={"round29": "smoke"})
    with pytest.raises(SystemExit, match="--list"):
        fp.finalize(o)
    o, f = list_out(tmp_path / "changed", lists, tag={"round29": "smoke"})
    f.write_text(f.read_text() + f"{S2} 964001\n")
    with pytest.raises(SystemExit):
        fp.finalize(o, f)
    o, f = list_out(tmp_path / "good", lists, tag={"round29": "smoke"})
    rec = fp.finalize(o, f)
    assert rec[fp.LIST_KEY] == {"file_sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                                "list_sha256": json.loads((o / "manifest.json").read_text())["deals"]["list_sha256"],
                                "pairs": 3}
    assert json.loads((o / "finalized.json").read_text())[fp.LIST_KEY] == rec[fp.LIST_KEY]


def test_smoke_lists_are_the_initial_list_or_initial_plus_the_whole_needed_extension(monkeypatch, tmp_path):
    """Must-fix 5 in the checker: the smoke receipt needs exactly the initial list, or the initial list plus the
    entire ranked extension when the initial games lacked coverage; an unsolicited or partial extension, a pair
    repeated across list files and an unfinalized out (no raw-list evidence or read-back) get no receipt."""
    first = {1: [964001, 964002], 2: [964003], 3: [964004]}
    ext = {1: [964005], 2: [964006], 3: []}
    run = smoke_harness(monkeypatch, tmp_path, first, ext)
    p1 = [(k, d) for k, v in first.items() for d in v]
    p2 = [(k, d) for k, v in ext.items() for d in v]
    cov = {**covered_games(p2), **covered_games(p1)}                   # the initial games alone are covered
    assert run([p1], cov) == (0, "smoke")
    assert run([p1], cov, finalized=False) == (1, None)
    assert run([p1, p2], cov) == (1, None)                            # the initial games were covered: unsolicited
    need = _need_extension(p1, p2)
    assert run([p1], need) == (1, "smoke-extension")                  # the initial games alone lack coverage
    adm = run.last
    assert run([p1, p2], need, admission=adm) == (0, "smoke")
    assert run([p1, p2[:1]], need, admission=adm) == (1, None)        # a partial extension
    assert run([p1, p2 + [p1[0]]], need, admission=adm) == (1, None)  # a pair in two list files


def _need_extension(p1, p2):
    bosses = sorted(L.pv.GATED_BOSSES)                                 # coverage only with the extension (M non-empty)
    need = {key: {"lh_log": [_lh(100, 4, bosses[i], 1, True, m_size=0, seeds=40, h2_boards=40)]}
            for i, key in enumerate(p1)}
    need.update({key: {"lh_log": [_lh(100, 4, "bl_mark", 1, True, m_size=1, seeds=40, h2_boards=40)]} for key in p2})
    return need


def test_smoke_extension_needs_the_admission_of_the_uncovered_initial_outs(monkeypatch, tmp_path):
    """Review r2 C: valid initial outs that lack coverage get a distinct `smoke-extension` admission (not the smoke
    receipt) binding the build, the initial and extension list hashes and the initial outs' results; the combined
    readout needs that admission, recomputed from its bytes, issued on these initial outs and named by every extension
    out's manifest (and by no initial out's)."""
    import round29_check as C
    first = {1: [964001, 964002], 2: [964003], 3: [964004]}
    ext = {1: [964005], 2: [964006], 3: []}
    run = smoke_harness(monkeypatch, tmp_path, first, ext)
    p1 = [(k, d) for k, v in first.items() for d in v]
    p2 = [(k, d) for k, v in ext.items() for d in v]
    need = _need_extension(p1, p2)
    assert run([p1], {**covered_games(p2), **covered_games(p1)}) == (0, "smoke")   # covered: no admission
    smoke_receipt = run.last
    assert run([p1], need) == (1, "smoke-extension")
    adm = run.last
    b = json.loads(adm.read_text())["binds"]
    assert b["extension_sha256"] == C.rsp.ROUND29_LISTS["smoke"]["smoke_ext.txt"] and len(b["initial_results"]) == 2
    C.rsp.round29_receipt(str(adm), hashlib.sha256(adm.read_bytes()).hexdigest(), "smoke-extension", "a" * 40,
                          ("initial_results",), list_sha256=b["list_sha256"],
                          extension_sha256=b["extension_sha256"])      # what the extension launch reads
    assert run([p1, p2], need) == (1, None)                           # no admission
    assert run([p1, p2], need, admission=smoke_receipt) == (1, None)   # the smoke receipt is not the admission
    forged = tmp_path / "forged.json"
    doc = json.loads(adm.read_text())
    doc["binds"]["initial_results"] = ["0" * 64, "1" * 64]             # issued on other initial outs
    forged.write_text(json.dumps(doc))
    assert run([p1, p2], need, admission=forged) == (1, None)
    assert run([p1, p2], need, admission=adm) == (0, "smoke")


def test_smoke_receipt_needs_every_finalized_checkpoint(monkeypatch, tmp_path):
    """Review r2 D: the finalized gate reconciles the physical checkpoint files with finalized.json and their parsed
    pairs (with multiplicity) with the pinned manifest: on a real finalized list output one or every checkpoint
    missing fails; through the smoke command a copy with one or all checkpoints lost gets no receipt."""
    import finalize_panel as fp
    import round29_check as C
    lists = {S1: [964000, 965010], S2: [], AGENTS3[2]: [964500]}
    for drop in (0, 1, 2):
        o, f = list_out(tmp_path / f"real{drop}", lists, tag={"round29": "smoke"})
        fp.finalize(o, f)
        for c in sorted((o / "ckpt").glob("*.gz"))[:drop]:
            c.unlink()
        bad = C.finalized_failures(C.read_out(o))
        assert (bad == []) is (drop == 0), (drop, bad)
    first = {1: [964001, 964002], 2: [964003], 3: [964004]}
    run = smoke_harness(monkeypatch, tmp_path / "h", first, {1: [964005], 2: [], 3: []})
    pairs = [(k, d) for k, v in first.items() for d in v]
    assert run([pairs], covered_games(pairs)) == (0, "smoke")
    assert run([pairs], covered_games(pairs), drop_ckpt=1) == (1, None)
    assert run([pairs], covered_games(pairs), drop_ckpt=99) == (1, None)


def test_stage_b_chunk_provenance_binds_list_receipt_control_and_inputs(monkeypatch, tmp_path):
    """Must-fix 6: a chunk counts only with its committed list's bytes, a chunk-control receipt bound to the very
    control results it was derived from, and both jobs' manifests carrying the readout's schedule / sizing / approval
    and their real admission digest; an empty list needs its own list file and receipt and no treatment job."""
    import round29_check as C
    H, start = "a" * 40, 980000
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    monkeypatch.setattr(C, "out_platform", lambda o: "mac")
    monkeypatch.setattr(C, "pair_gates", lambda *a, **k: None)
    keys = [(k, d) for k in C.COPIES for d in range(start, start + 50)]
    elig = {"row": {"blinds": 12}, "blinds": _blinds(4, "bl_house")}
    plain = {"row": {"blinds": 1}, "blinds": []}
    world = {"ctrl": {x: elig if x == (1, start) else plain for x in keys}, "treat": {(1, start): elig}}

    def arm_checks(outs, arm, want, head, route, gates, inputs=None, platform=None):
        gates["pins"] += C.manifest_failures(outs, head, route, {**(inputs or {}), "h2_check": "0"})
        src = world["ctrl"] if arm == C.CTRL else world["treat"]
        return {x: src[x] for x in want if x in src}
    monkeypatch.setattr(C, "arm_checks", arm_checks)
    INP = C.b_inputs("5" * 64, "6" * 64, None)

    def out(name, arm, lists, sha_res, list_sha="", receipt_sha="", **over):
        m = {"round29": "B", "arms": [arm], "agents": list(AGENTS3), "git": H, "scorer_overrides": [], "deps": {},
             "identities": {}, "deals": {"lists": lists, "file_sha256": list_sha},
             "inputs": {**INP, "list_sha256": list_sha, "receipt_sha256": receipt_sha, "h2_check": "0"}}
        m["deals"]["lists"] = over.pop("deals_lists", lists)
        m["admission_sha256"] = C.admission_sha256(m)
        for k, v in over.items():
            (m["inputs"] if k in m["inputs"] else m)[k] = v
        return {"path": name, "sha256": sha_res, "manifest": m, "doc": {"results": []}, "ckpt": []}
    ctl_lists = {a: list(range(start, start + 50)) for a in AGENTS3}

    def chunk(pairs, control_sha="c" * 64, receipt_ctl="c" * 64, row_receipt_sha=None, t_over=None, treatment=True):
        lf = tmp_path / f"list{len(list(tmp_path.iterdir()))}.txt"
        lf.write_text("".join(f"shop13c_s{k}+ov2 {d}\n" for k, d in pairs))
        lsha = hashlib.sha256(lf.read_bytes()).hexdigest()
        binds = {"chunk_start": start, "machine": "mac", "wheel_sha256": C.PLATFORM_ENGINES["mac"]["wheel_sha256"],
                 "list_sha256": lsha, "control_results_sha256": receipt_ctl, **INP}
        rp = tmp_path / f"receipt{len(list(tmp_path.iterdir()))}.json"
        rp.write_text(json.dumps({"tool": C.RECEIPT_TOOL, "gate": "chunk-control", "status": "PASS",
                                  "build_head": H, "binds": binds}))
        rsha = hashlib.sha256(rp.read_bytes()).hexdigest()
        outs = {"co": out("co", C.CTRL, ctl_lists, control_sha),
                "to": out("to", C.TREAT, {S1: [d for _, d in pairs]} if pairs else {}, "d" * 64, lsha, rsha,
                          **(t_over or {}))}
        monkeypatch.setattr(C, "read_out", lambda x: outs[x])
        r = {"start": start, "machine": "mac", "control_out": "co", "treatment_out": "to" if treatment else "-",
             "list_file": str(lf), "list_sha256": lsha, "receipt": str(rp), "receipt_sha256": row_receipt_sha or rsha}
        return [f for v in C.check_chunk(r, H, INP, collections.Counter())[2].values() for f in v]
    assert chunk([(1, start)]) == []
    assert chunk([(1, start)], control_sha="e" * 64)                   # another control yielding the same list
    assert chunk([(1, start)], row_receipt_sha="0" * 64)               # a stale receipt hash
    assert chunk([(1, start)], t_over={"schedule_sha256": "7" * 64})   # a job under an earlier schedule
    assert chunk([(1, start)], t_over={"admission_sha256": "0" * 64})  # an incorrect admission digest
    assert chunk([(1, start)], t_over={"deals_lists": {S1: [start, start]}})   # review r2 E: a duplicated pair
    ctl_lists[S1] = ctl_lists[S1] + [start]                            # the sweep: a repeated pair in the control's
    assert any("repeats pairs" in f for f in chunk([(1, start)]))
    ctl_lists[S1] = ctl_lists[S1][:-1]
    assert chunk([], treatment=False)                                  # the list file is not the rebuilt list
    world["ctrl"] = {x: plain for x in keys}                           # an empty chunk
    assert chunk([], treatment=False) == []
    assert chunk([(1, start)], treatment=False)                        # an unbound list for an empty chunk
    assert chunk([], treatment=False, receipt_ctl="e" * 64)            # its receipt names another control


def test_stage_b_readout_counts_an_unchanged_mac_chunk_and_a_reassigned_linux_chunk(monkeypatch, tmp_path):
    """Review r3 blocker 2, through stage-b with the real chunk, list, manifest and receipt checks (only the per-game
    gates, pair gates and measures stubbed): under the original schedule (all twelve chunks on the Mac) chunk 0 ran on
    the Mac unchanged and chunk 1 ran on Linux under its reassignment record; both count, the schedule's sha256 stays
    the original and the record's sha256 is sealed in the readout and the HELPS receipt. A moved chunk without its
    record, with a stale record, with arms bound to different records, or with a recorded launch on its original
    machine (a chunks.tsv row or the record's own prior_launches) makes the readout INVALID."""
    import round29_check as C
    H = "a" * 40
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    monkeypatch.setattr(C, "out_platform", lambda o: o["plat"])
    monkeypatch.setattr(C, "pair_gates", lambda *a, **k: None)
    M = {"P": {"P": 0.1, "lower": 0.05, "upper": 0.15, "sd": 0.3, "nonzero_deals": 12,
               "copies": [{"copy": k, "P": 0.1} for k in C.COPIES]},
         "exposure": {str(k): {"eligible": 600, "exposed": 600} for k in C.COPIES}, "delta1": {"delta1": -0.05}}
    monkeypatch.setattr(C, "measures", lambda *a: M)
    sz = C.sizing_n(0.3)
    rec = C.sizing_record({**M, "exposure": {str(k): {"eligible": 230, "exposed": 150} for k in C.COPIES},
                           "P": {"upper": 0.2}}, sz, C.stop_rules(M, sz["N"], {"c": 1.0, "t": 1.0, "u": 1.0}, 1.0, 0.0),
                          H, {})
    szp, szs = _doc(tmp_path, "sizing.json", rec)
    sch, schs = schedule(tmp_path)                                     # the original schedule: every chunk on the Mac
    elig = {"row": {"blinds": 12}, "blinds": _blinds(4, "bl_house")}
    plain = {"row": {"blinds": 1}, "blinds": []}
    starts = [980000 + 50 * i for i in range(12)]
    world = {C.CTRL: {(k, d): elig if (k, d) in {(1, st) for st in starts} else plain
                      for k in C.COPIES for d in range(980000, 980600)},
             C.TREAT: {(1, st): elig for st in starts}}

    def arm_checks(outs, arm, want, head, route, gates, inputs=None, platform=None):
        gates["pins"] += C.manifest_failures(outs, head, route, {**(inputs or {}), "h2_check": "0"})
        gates["pins"] += [f"{o['path']}: ran on {o['plat']}" for o in outs if platform and o["plat"] != platform]
        return {x: world[arm][x] for x in want if x in world[arm]}
    monkeypatch.setattr(C, "arm_checks", arm_checks)
    outs = {}
    monkeypatch.setattr(C, "read_out", lambda x: outs[x])

    def out(name, arm, lists, plat, inputs, list_sha="", receipt_sha=""):
        m = {"round29": "B", "arms": [arm], "agents": list(AGENTS3), "git": H, "scorer_overrides": [], "deps": {},
             "identities": {}, "deals": {"lists": lists, "file_sha256": list_sha},
             "inputs": {**inputs, "list_sha256": list_sha, "receipt_sha256": receipt_sha, "h2_check": "0"}}
        m["admission_sha256"] = C.admission_sha256(m)
        outs[name] = {"path": name, "sha256": hashlib.sha256(name.encode()).hexdigest(), "plat": plat, "manifest": m,
                      "doc": {"results": []}, "ckpt": []}

    def chunk_row(v, i, plat, moved="", ctl_moved=None, record=None):
        st, tag = starts[i], f"{v}_{i}"
        lf = tmp_path / f"list_{tag}.txt"
        lf.write_text(f"{S1} {st}\n")
        lsha = hashlib.sha256(lf.read_bytes()).hexdigest()
        inp = {**C.b_inputs(szs, schs, None), "reassignment_sha256": moved}
        out(f"c_{tag}", C.CTRL, {a: list(range(st, st + 50)) for a in AGENTS3}, plat,
            {**inp, "reassignment_sha256": moved if ctl_moved is None else ctl_moved})
        rp, rsha = receipt(tmp_path, "chunk-control", chunk_start=st, machine=plat,
                           wheel_sha256=C.PLATFORM_ENGINES[plat]["wheel_sha256"], list_sha256=lsha,
                           control_results_sha256=outs[f"c_{tag}"]["sha256"], **inp)
        out(f"t_{tag}", C.TREAT, {S1: [st]}, plat, inp, lsha, rsha)
        return [str(i), str(st), plat, f"c_{tag}", f"t_{tag}", str(lf), lsha, str(rp), rsha, "done",
                str(record[0]) if record else "-", moved or "-"]
    good = reassign(tmp_path, schs, 980050, sizing_sha=szs)

    def readout(v, moved_row, extra=()):
        rows = [chunk_row(v, i, "mac") for i in range(12) if i != 1] + [moved_row] + list(extra)
        tsv = tmp_path / f"outs_{v}.tsv"
        tsv.write_text("\t".join(("chunk", "start", "machine", "control_out", "treatment_out", "list_file",
                                  "list_sha256", "receipt", "receipt_sha256", "status", "reassignment",
                                  "reassignment_sha256")) + "\n" + "".join("\t".join(r) + "\n" for r in rows))
        o = tmp_path / f"readout_{v}.json"
        code = C.main(["stage-b", "--chunks", str(tsv), "--schedule", str(sch), "--schedule-sha256", schs,
                       "--sizing", str(szp), "--sizing-sha256", szs, "--build-head", H, "--out", str(o)])
        return code, json.loads(o.read_text())
    code, v = readout("ok", chunk_row("ok", 1, "linux", good[1], record=good))
    assert code == 0 and v["status"] == C.PASS and v["verdict"] == C.HELPS, v["gate_failures"]
    assert v["inputs"]["schedule_sha256"] == schs and v["reassignments"] == {"980050": good[1]}
    assert [(c["machine"], c["reassignment_sha256"]) for c in v["chunks"][:2]] == [("mac", ""), ("linux", good[1])]
    rcpt = json.loads(C.receipt_path(tmp_path / "readout_ok.json").read_text())
    assert rcpt["inputs"]["chunks"] == v["chunks"] and len(rcpt["outs"]) == 24
    stale = reassign(tmp_path, "7" * 64, 980050, sizing_sha=szs)
    launched = reassign(tmp_path, schs, 980050, sizing_sha=szs, prior_launches=["2026-11-22 control on mac"])
    bad = {"missing": chunk_row("missing", 1, "linux"),
           "stale": chunk_row("stale", 1, "linux", stale[1], record=stale),
           "arms": chunk_row("arms", 1, "linux", good[1], ctl_moved="", record=good),
           "record_launch": chunk_row("record_launch", 1, "linux", launched[1], record=launched)}
    for name, row in bad.items():
        code, v = readout(name, row)
        assert code == 1 and v["status"] != C.PASS and v["gates"]["pins"] is False, (name, v["gate_failures"])
    partial = chunk_row("prior", 1, "mac")[:9] + ["partial", "-", "-"]
    code, v = readout("prior", chunk_row("prior", 1, "linux", good[1], record=good), [partial])
    assert code == 1 and any("launches are recorded" in x for x in v["gate_failures"]["pins"]), v["gate_failures"]
    import argparse                                                     # lists-b and chunk: the same host rule

    def host(machine, start=980050, rec=None):
        a = argparse.Namespace(schedule=str(sch), schedule_sha256=schs, deals=[start, 50], build_head=H,
                               sizing_sha256=szs, machine=machine, reassignment=rec and str(rec[0]),
                               reassignment_sha256=rec and rec[1])
        try:
            return C.chunk_host(a, 600)
        except C.Refused as e:
            return "REFUSED " + str(e)
    assert host("linux", rec=good) == good[1] and host("mac", 980000) == ""
    assert all(host(*x).startswith("REFUSED") for x in (("linux",), ("mac", 980050, good), ("linux", 980050, stale),
                                                         ("linux", 980050, launched), ("linux", 980100, good)))


def test_stage_a_world_reports_a_missing_played_reference_instead_of_raising(monkeypatch):
    """Review r3 should-fix (archive diagnostics): a Round 27 listed pair with no played LH2RR78AOa4 game is returned
    as the recorded completeness failure (so the gate result is written), not a KeyError while building the world."""
    import round29_check as C
    c27 = {(k, d): {"row": {"blinds": 3}, "file": "c"} for k in C.COPIES for d in C.STAGE_A}
    t27 = {(1, 966000): {"row": {"blinds": 4}, "file": "t"}}           # (1, 966001) listed but missing
    monkeypatch.setattr(C, "check_repo_pins", lambda pins: None)
    monkeypatch.setattr(C, "load_files", lambda pins, archive, files: ([], {}))
    monkeypatch.setattr(C.r28, "games_of", lambda jobs, arm: (dict(c27 if arm == C.R27_CTRL else t27), []))
    monkeypatch.setattr(C.rc, "pin_failures", lambda *a: [])
    monkeypatch.setattr(C.rc, "expected_treatment", lambda ctrl, copies, deals, stage: {1: [966000, 966001]}
                        if deals.start == 966000 else {})
    world, prov, bad = C.stage_a_world(None, Path("."))
    assert world == {} and any("966001" in x or "(1, 966001)" in x for x in bad), bad


def test_parsed_list_digest_recomputed_and_manifest_lists_bound_to_the_file(monkeypatch, tmp_path):
    """Review r2 E: the parsed-list digest is recomputed from the manifest's lists (matching wrong declarations in the
    manifest and the results fail; Round 27's check compared only the two declarations), and the treatment manifest's
    lists must be the committed file's parse with multiplicity (a duplicated pair fails through check_chunk)."""
    import round29_check as C
    lists = {S1: [964000, 965010], S2: [], AGENTS3[2]: [964500]}
    o, _ = list_out(tmp_path / "a", lists, tag={"round29": "smoke"})
    assert C.out_complete_failures(C.read_out(o)) == []
    man, res = json.loads((o / "manifest.json").read_text()), json.loads((o / "results.json").read_text())
    man["deals"]["list_sha256"] = res["deal_list_sha256"] = "f" * 64
    (o / "manifest.json").write_text(json.dumps(man))
    (o / "results.json").write_text(json.dumps(res))
    assert C.rc.out_complete_failures(C.read_out(o)) == []              # declaration against declaration
    assert any("lists hash" in x for x in C.out_complete_failures(C.read_out(o)))
    lf = tmp_path / "l.txt"
    lf.write_text(f"{S1} 964000\n{S1} 965010\n")
    parsed, sha = C.parse_list(lf)
    good = {"path": "o", "manifest": {"deals": {"file_sha256": sha, "lists": {S1: [964000, 965010]}}}}
    dup = {"path": "o", "manifest": {"deals": {"file_sha256": sha, "lists": {S1: [964000, 965010, 965010]}}}}
    assert C.list_binding_failures([good], {sha: parsed}, "list") == []
    assert C.list_binding_failures([dup], {sha: parsed}, "list")


def test_stage_a_prices_s5_from_complete_mac_checkpoints(monkeypatch, tmp_path):
    """Must-fix 7: Stage A's sizing record comes only from Mac outs with exactly one positive finite checkpoint
    timing per expected game, equal to the checked game; a Linux Stage A, a duplicate checkpoint line, and a missing,
    zero or non-finite seconds value write no sizing record."""
    import round29_check as C
    H = "a" * 40
    monkeypatch.setattr(C, "resolve", lambda p: Path(p))
    monkeypatch.setattr(C, "rel", lambda p: str(p))
    world = {(k, d): {"row": {"seed": d, "blinds": 10}, "identity": {"ref": k}} for k in C.COPIES for d in C.STAGE_A}
    prov = {x: "played" for x in world}
    el, skip, rer = {(1, 966000), (2, 966010)}, {(3, 966020)}, {(1, 966030)}
    lists = lambda ks: {k: sorted(d for kk, d in ks if kk == k) for k in C.COPIES}  # noqa: E731
    monkeypatch.setattr(C, "stage_a_world", lambda pins, archive: (world, prov, []))
    monkeypatch.setattr(C, "pairs_tsv_text", lambda w, p: C.PAIRS_TSV.read_text())
    monkeypatch.setattr(C, "stage_a_lists", lambda w: (lists(el | skip), lists(rer), el, skip))
    monkeypatch.setattr(C, "pair_gates", lambda *a, **k: None)
    monkeypatch.setattr(C, "end_to_end_failures", lambda *a, **k: [])
    monkeypatch.setattr(C, "measures", lambda *a: {
        "P": {"P": 0.05, "sd": 0.7, "lower": 0.0, "upper": 0.1, "copies": []}, "delta1": {"delta1": -0.05,
                                                                                         "half_width": 0.01},
        "exposure": {str(k): {"eligible": 1, "exposed": 1} for k in C.COPIES}})
    games = {C.TREAT: {x: {"row": {"seed": x[1], "blinds": 11}, "identity": {"t": x[0]}} for x in el | skip},
             C.CTRL: {x: world[x] for x in rer}}

    def arm_checks(outs, arm, want, head, route, gates, inputs=None, platform=None):
        gates["pins"] += [f"{o['path']} ran on {o['plat']}" for o in outs if platform is not None and o["plat"] != platform]
        return {x: games[arm][x] for x in want}
    monkeypatch.setattr(C, "arm_checks", arm_checks)
    ref = tmp_path / "ref"
    ref.mkdir()
    for k in C.COPIES:
        (ref / f"shop13c_s{k}+ov2_{C.CTRL}.jsonl").write_text("".join(
            json.dumps({"row": world[(k, d)]["row"], "identity": world[(k, d)]["identity"], "seconds": 100.0}) + "\n"
            for d in C.STAGE_A))
    monkeypatch.setattr(C, "archive_ckpt", lambda archive, folders: sorted(ref.iterdir()))
    lt, lr = tmp_path / "t.txt", tmp_path / "r.txt"
    lt.write_text(C.list_text(lists(el | skip)))
    lr.write_text(C.list_text(lists(rer)))
    (tmp_path / "pins").write_text("")
    n = [0]

    def run(plat="mac", edit=None):
        n[0] += 1
        ck = tmp_path / f"ck{n[0]}"
        ck.mkdir()
        lines = {k: [{"row": games[C.TREAT][(kk, d)]["row"], "identity": games[C.TREAT][(kk, d)]["identity"],
                      "seconds": 150.0} for kk, d in sorted(el | skip) if kk == k] for k in C.COPIES}
        if edit:
            edit(lines)
        for k, v in lines.items():
            (ck / f"shop13c_s{k}+ov2_{C.TREAT}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in v))
        man = lambda f, ks: {"deals": {"file_sha256": hashlib.sha256(f.read_bytes()).hexdigest(),  # noqa: E731
                                        "lists": {f"shop13c_s{k}+ov2": v for k, v in lists(ks).items()}}}
        outs = {"t": {"path": "t", "sha256": "1" * 64, "plat": plat, "manifest": man(lt, el | skip),
                      "doc": {"results": []}, "ckpt": sorted(ck.iterdir())},
                "r": {"path": "r", "sha256": "2" * 64, "plat": plat, "manifest": man(lr, rer), "doc": {"results": []},
                      "ckpt": []}}
        monkeypatch.setattr(C, "read_out", lambda x: outs[x])
        szo = tmp_path / f"sizing{n[0]}.json"
        code = C.main(["stage-a", "--pins", str(tmp_path / "pins"), "--treatment-list", str(lt), "--rerun-list", str(lr),
                       "--treatment", "t", "--rerun", "r", "--build-head", H, "--out", str(tmp_path / f"A{n[0]}.json"),
                       "--sizing-out", str(szo)])
        return code, szo.exists()
    assert run() == (0, True)
    assert json.loads((tmp_path / "sizing1.json").read_text())["s5_inputs"]["t"] == 150.0
    assert run("linux") == (1, False)
    assert run(edit=lambda ls: ls[1].append(ls[1][0])) == (1, False)                       # a duplicate pair
    assert run(edit=lambda ls: ls[1].pop()) == (1, False)                                   # a missing game
    assert run(edit=lambda ls: ls[1][0].update(seconds=0.0)) == (1, False)
    assert run(edit=lambda ls: ls[1][0].update(seconds=float("nan"))) == (1, False)
