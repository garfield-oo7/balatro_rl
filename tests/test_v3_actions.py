"""S1, v3 actions and shop keys (`notes/decisions/v3/build_plan.md` 2.2 at owner decision D-caps, 2.4; check N3).

Every state is installed on both routes (the Python evaluation route and the native training route, `test_v3_parity`'s
`PyV3` / `NatV3`) by `inject_snapshot` with the same table generator, and every observation (the three shop keys
included), table and mask is compared after each injection and each step; each step must also reach the same engine
state hash. In every shop-phase state checked, every legal shop entry has a ref whose targets are its card targets.

- RerollBoss (type 21) at blind_select: legal only with Director's Cut (not yet rerolled) or Retcon and $10; it executes,
  charges $10 and changes the boss. BuyAndUse (type 22) in the shop: one entry per usable consumable, its ref has no
  targets (P0 Q3), its base row is the BuyCard row of the same item with BUYUSE instead of a TYPE column; it charges the
  price and uses that item. v1/v2 tables never hold either type.
- Targets: refs point at the public hand-card rows in hand order; all 56 three-card refs of a suit Tarot on 8 cards and
  their rebuilt 108-wide rows are distinct; Death's first target is the converted (left) card; a Strength pick and an
  in-hand Strength change exactly their targets.
- Sizes: P0's extreme cases at hand 8 give ref_overflow 0 and subsampled 0; a table past 2304 keeps every
  PlayHand/Discard entry and is counted (`table/subsampled`); more than 64 distinct shop entries are counted
  (`shop/ref_overflow`), never silent.
- AO1 (S4b's `JokerOrderLayer` counts jokers as SwapJokersLeft entries + 1): holds in v3 shop tables with BuyAndUse
  entries, injected and in natural lockstep games with a pack-seeking driver.

Deals: 1097000-1097199 (this file's block); the P0 natural packs use P0's deals 789001-789012.
"""
from __future__ import annotations

import json
from collections import Counter
from itertools import combinations

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")
pytest.importorskip("balatro_native")

import shop09_support as S  # noqa: E402
import v3_shapes as V  # noqa: E402
from jackdaw import _core  # noqa: E402
from test_shop09_native import _same_obs, _strict  # noqa: E402
from test_v3_parity import V3_FLAGS, NatV3, PyV3, lockstep  # noqa: E402

DEAL = 1097000
SELECT, SKIP, PLAY, CASH, NEXT, BUY, USE, PICK, SWAP_L, REROLL_BOSS, BUY_USE = 2, 3, 0, 4, 6, 8, 11, 14, 15, 21, 22
RANK_ID = {**{str(r): r for r in range(2, 11)}, "Jack": 11, "Queen": 12, "King": 13, "Ace": 14}
BUYUSE, VALID, NCARDS, KEY = 62, 61, 60, 58
SHOP_TYPES = set(range(5, 15)) | {BUY_USE}


def check_refs(obs: dict, table: list, mask: np.ndarray, phase: str) -> None:
    refs = obs["shop_refs"].astype(int)
    for i, e in enumerate(table):
        if phase in ("shop", "pack_opening") and e[0] in SHOP_TYPES:
            if mask[i]:
                assert refs[i, 0] > 0, (i, e)
            if refs[i, 0]:
                assert list(refs[i, 1:]) == [k + 1 for k in (e[2] or [])] + [0] * (3 - len(e[2] or [])), (i, e)
        else:
            assert not refs[i].any(), (phase, i, e)
    assert not refs[len(table):].any()


def rebuild(obs: dict, i: int) -> np.ndarray:
    """Action i's 108-wide row as the policy rebuilds it (build plan 2.2): base row with NCARDS = targets / 5, then the
    three target card rows (zeros when absent)."""
    ref = obs["shop_refs"][i].astype(int)
    row = obs["shop_base"][ref[0] - 1].copy()
    row[NCARDS] = np.float32(np.count_nonzero(ref[1:]) / 5)
    cards = [obs["shop_cards"][k - 1] if k else np.zeros(15, np.float32) for k in ref[1:]]
    return np.concatenate([row, *cards])


class Pair:
    """Both routes on one deal (obs v3, or `version` with shop09_support's v1/v2 routes), every injection and step
    compared."""

    def __init__(self, deal: int = DEAL, version: str = "v3", flags: dict = V3_FLAGS):
        if version == "v3":
            self.py, self.nat = PyV3(flags), NatV3(flags)
            self.nat.py = self.py
        else:
            self.py = S.PyRoute(version)
            self.nat = S.NatRoute(version, self.py)
        o_p, _ = self.py.reset(deal)
        o_n, _ = self.nat.env.reset(seed=deal)
        self.obs = self._same(o_p, o_n, f"reset {deal}")
        self.info = None

    def _same(self, o_p: dict, o_n: dict, where: str) -> dict:
        _same_obs(o_p, o_n, where)
        assert self.py.table() == self.nat.table(), f"{where}: tables differ"
        assert np.array_equal(self.py.mask(), self.nat.mask()), f"{where}: masks differ"
        return o_n

    @property
    def phase(self) -> str:
        return self.nat.env.native.phase

    def snap(self) -> dict:
        return json.loads(self.nat.env.native.snapshot())

    def table(self) -> list:
        return self.nat.table()

    def mask(self) -> np.ndarray:
        return self.nat.mask()

    def inject(self, s: dict) -> dict:
        text = json.dumps(s)
        self.obs = self._same(self.py.inject(text), self.nat.inject(text), "inject")
        return self.obs

    def step(self, a: int) -> dict:
        assert self.mask()[a], f"index {a} ({self.table()[a]}) is masked"
        o_p, r_p, te_p, tr_p, i_p = self.py.env.step(a)
        o_n, r_n, te_n, tr_n, i_n = self.nat.env.step(a)
        where = f"step {a} {self.py.table()[a] if a < len(self.py.table()) else ''}"
        assert (repr(float(r_p)), te_p, tr_p) == (repr(float(r_n)), te_n, tr_n), f"{where}: reward/flags differ"
        assert _strict(i_p) == _strict(i_n), f"{where}: info differs"
        assert self.py.game._g.state_hash() == self.nat.env.native.state_hash(), f"{where}: states differ"  # noqa: SLF001
        self.obs, self.info, self.done = self._same(o_p, o_n, where), i_n, te_n or tr_n
        return self.obs

    def index(self, t: int, pred=lambda e: True) -> list[int]:
        m = self.mask()
        return [i for i, e in enumerate(self.table()) if e[0] == t and m[i] and pred(e)]

    def step_type(self, t: int, pred=lambda e: True) -> dict:
        return self.step(self.index(t, pred)[0])

    def counts(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """This episode's (ref_overflow, subsampled) on (Python, native)."""
        return ((int(self.py.sw.ref_overflow), int(self.py.base.table_subsampled)),
                tuple(int(x) for x in self.nat.env.native.v3_counts()))

    def check_refs(self) -> None:
        """Every legal shop entry has a ref [base, targets + 1...]; every other index has none (shop phases only)."""
        check_refs(self.obs, self.table(), self.mask(), self.phase)


def new_cards(s: dict, keys: list[str], area: str = "consumables") -> list[dict]:
    """Card JSON for `keys` (debug_add on a scratch game of the same state)."""
    out = []
    for k in keys:
        g = _core.Game.from_snapshot(json.dumps(s))
        g.debug_add(k)
        out.append(json.loads(g.snapshot())["areas"][area][-1])
    return out


def put(s: dict, area: str, keys: list[str]) -> dict:
    """The first len(keys) cards of `area` replaced by new cards (sort ids kept), the rest dropped."""
    cards = s["areas"][area]
    for i, c in enumerate(new_cards(s, keys)):
        c["sort_id"] = cards[i]["sort_id"]
        cards[i] = c
    del cards[len(keys):]
    return s


def add(s: dict, keys: list[str]) -> dict:
    g = _core.Game.from_snapshot(json.dumps(s))
    for k in keys:
        g.debug_add(k)
    return json.loads(g.snapshot())


def to_hand(p: Pair) -> None:
    p.step_type(SELECT)
    assert p.phase == "selecting_hand"


def to_shop(p: Pair) -> None:
    to_hand(p)
    s = p.snap()
    s["game"]["chips"] = s["blind"]["chips"]
    p.inject(s)
    p.step_type(PLAY)
    p.step_type(CASH)
    assert p.phase == "shop"


def to_pack(p: Pair, tag: str = "tag_charm") -> None:
    """The Small blind's tag set to `tag`, then SkipBlind opens its free pack (Charm: Mega Arcana, choose 2 of 5)."""
    s = p.snap()
    s["round_resets"]["blind_tags"]["Small"] = tag
    p.inject(s)
    p.step_type(SKIP)
    assert p.phase == "pack_opening"


def ident(c: dict) -> tuple:
    return c["base"]["value"], c["base"]["suit"], c["center"], (c.get("edition") or None)


def hand_by_id(s: dict) -> dict:
    return {c["sort_id"]: ident(c) for c in s["areas"]["hand"]}


# ------------------------------------------------------------------------------------------------ RerollBoss
@pytest.mark.parametrize("vouchers,dollars,rerolled,legal", [
    ((), 100, False, False),
    (("v_directors_cut",), 10, False, True),
    (("v_directors_cut",), 9, False, False),
    (("v_directors_cut",), 100, True, False),
    (("v_directors_cut", "v_retcon"), 10, True, True),
], ids=["no-voucher", "dc-10", "dc-9", "dc-rerolled", "retcon-rerolled-10"])
def test_reroll_boss(vouchers, dollars, rerolled, legal):
    p = Pair()
    assert p.phase == "blind_select"
    s = p.snap()
    s["sets"]["used_vouchers"] = sorted(set(s["sets"]["used_vouchers"]) | set(vouchers))
    s["game"]["dollars"] = dollars
    s["round_resets"]["boss_rerolled"] = rerolled
    p.inject(s)
    rows = [i for i, e in enumerate(p.table()) if e[0] == REROLL_BOSS]
    if not legal:
        assert rows == []
        return
    assert rows == [len(p.table()) - 1] and p.table()[-1] == [REROLL_BOSS, None, None] and p.mask()[rows[0]]
    boss = s["round_resets"]["blind_choices"]["Boss"]
    p.step(rows[0])
    after = p.snap()
    assert p.phase == "blind_select"
    assert after["game"]["dollars"] == dollars - 10
    assert after["round_resets"]["boss_rerolled"] is True
    assert after["round_resets"]["blind_choices"]["Boss"] != boss


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_v1_v2_never_enumerate_21_22(version):
    """The RerollBoss and BuyAndUse states on v1 and v2 (both routes): no type 21/22 entry (edit (a) kept)."""
    p = Pair(version=version)
    s = p.snap()
    s["sets"]["used_vouchers"] = sorted(set(s["sets"]["used_vouchers"]) | {"v_directors_cut"})
    s["game"]["dollars"] = 50
    p.inject(s)
    assert p.table() and not any(e[0] in (REROLL_BOSS, BUY_USE) for e in p.table())
    shop_state(p, ["c_jupiter", "c_hermit"])
    assert p.phase == "shop" and p.table() and not any(e[0] in (REROLL_BOSS, BUY_USE) for e in p.table())


# ------------------------------------------------------------------------------------------------ BuyAndUse
def shop_state(p: Pair, cards: list[str], dollars: int = 50, jokers: tuple = ()) -> dict:
    to_shop(p)
    s = p.snap()
    s["game"]["dollars"] = dollars
    put(s, "shop_jokers", cards)
    if jokers:
        s = add(s, list(jokers))
    p.inject(s)
    return s


def test_buy_and_use_ref_and_execution():
    p = Pair()
    s = shop_state(p, ["c_star", "c_jupiter"])
    table, obs = p.table(), p.obs
    p.check_refs()
    bu = [i for i, e in enumerate(table) if e[0] == BUY_USE]
    # Star needs targets and the shop's hand is empty (P0 Q3): only Jupiter is usable; no entry has card targets
    assert [table[i] for i in bu] == [[BUY_USE, 1, None]] and len(s["areas"]["hand"]) == 0
    assert bu[0] > max(i for i, e in enumerate(table) if e[0] != BUY_USE), "type 22 entries come last"
    i, b = bu[0], table.index([BUY, 1, None])
    ref, buy_ref = obs["shop_refs"][i].astype(int), obs["shop_refs"][b].astype(int)
    assert ref[0] > 0 and not ref[1:].any(), "BuyAndUse: a base row, no targets"
    row, buy = obs["shop_base"][ref[0] - 1], obs["shop_base"][buy_ref[0] - 1]
    assert row[BUYUSE] == 1 and not row[:10].any() and row[NCARDS] == 0 and row[VALID] == 1 and row[KEY] > 0
    # the BuyCard base row of the same item: COST, AFFORD, SHOP, CONS, KEY, ENTITY, VALID; only the type columns differ
    assert np.array_equal(row[10:BUYUSE], buy[10:BUYUSE]) and buy[BUYUSE] == 0 and buy[BUY - 5] == 1
    price = s["areas"]["shop_jokers"][1]["costs"]["cost"]
    levels = {k: v["level"] for k, v in s["hands"].items()}
    p.step(i)
    after = p.snap()
    assert p.phase == "shop"
    assert after["game"]["dollars"] == 50 - price
    assert [c["center"] for c in after["areas"]["shop_jokers"]] == ["c_star"]
    assert after["areas"]["consumables"] == []
    assert {k: v["level"] for k, v in after["hands"].items() if v["level"] != levels[k]} == {"Flush": levels["Flush"] + 1}
    p.check_refs()


def test_buy_and_use_not_affordable():
    p = Pair()
    shop_state(p, ["c_jupiter"], dollars=1)
    assert not any(e[0] == BUY_USE for e in p.table())


def test_ao1_joker_count_with_buy_and_use():
    """S4b's JokerOrderLayer counts jokers as SwapJokersLeft entries + 1: v3 shop tables with BuyAndUse entries keep it."""
    for jokers in ((), ("j_joker",), ("j_joker", "j_greedy_joker", "j_jolly", "j_zany")):
        p = Pair()
        shop_state(p, ["c_jupiter", "c_hermit"], dollars=50, jokers=jokers)
        types = [e[0] for e in p.table()]
        assert types.count(SWAP_L) == max(len(jokers) - 1, 0), (jokers, types)
        assert types.count(BUY_USE) == 2 and types[-2:] == [BUY_USE, BUY_USE]
        p.check_refs()


def test_ref_overflow_counted():
    """70 jokers in the shop: 70 distinct SellJoker entries plus the rest pass the 64 base rows; the entries past them get
    no ref and the observation is counted on both routes (never silent)."""
    p = Pair()
    shop_state(p, ["c_jupiter"], dollars=50, jokers=("j_joker",) * 70)
    table, refs = p.table(), p.obs["shop_refs"].astype(int)
    shop = [i for i, e in enumerate(table) if e[0] in SHOP_TYPES]
    assert len({tuple(table[i][:2]) for i in shop}) > V.SHOP_BASE_V3[0]
    assert sorted(set(refs[shop, 0]) - {0}) == list(range(1, V.SHOP_BASE_V3[0] + 1))
    assert (refs[shop, 0] == 0).sum() == len(shop) - V.SHOP_BASE_V3[0]
    assert p.counts() == ((1, 0), (1, 0))


# ------------------------------------------------------------------------------------------------ targets
PACK = ["c_death", "c_star", "c_strength", "c_aura", "c_chariot"]


@pytest.fixture(scope="module")
def tarot_pack():
    """A Mega Arcana of Death, Star, Strength, Aura, Chariot on deal 1097001's 8-card hand (173 entries)."""
    p = Pair(DEAL + 1)
    to_pack(p)
    s = put(p.snap(), "pack_cards", PACK)
    p.inject(s)
    return p, s


def test_target_refs(tarot_pack):
    p, s = tarot_pack
    hand = s["areas"]["hand"]
    table, obs = p.table(), p.obs
    p.check_refs()
    assert len(hand) == 8 and len({(c["base"]["value"], c["base"]["suit"]) for c in hand}) == 8, "8 distinct cards"
    for k, c in enumerate(hand):       # the public hand-card rows by position: hand index / 20, rank id / 14, no times_played
        row = obs["shop_cards"][k]
        assert row[12] == np.float32(k / 20) and row[11] == 0 and row[0] == np.float32(RANK_ID[c["base"]["value"]] / 14)
    assert not obs["shop_cards"][len(hand):].any()
    picks = Counter(PACK[e[1]] for e in table if e[0] == PICK and e[2])
    assert picks == {"c_death": 28, "c_star": 92, "c_strength": 36, "c_aura": 8, "c_chariot": 8}
    # one base row per pack card, NCARDS 0; the rebuilt rows of one pack card are all distinct
    bases = {int(obs["shop_refs"][i, 0]) for i, e in enumerate(table) if e[0] == PICK}
    assert len(bases) == 5 and all(obs["shop_base"][b - 1, NCARDS] == 0 for b in bases)
    for e, name in enumerate(PACK):
        idx = [i for i, x in enumerate(table) if x[:2] == [PICK, e]]
        assert len({rebuild(obs, i).tobytes() for i in idx}) == len(idx), name
    star3 = [i for i, x in enumerate(table) if x[:2] == [PICK, 1] and len(x[2]) == 3]
    assert [table[i][2] for i in star3] == [list(c) for c in combinations(range(8), 3)]
    assert len({obs["shop_refs"][i].tobytes() for i in star3}) == 56
    assert len({rebuild(obs, i).tobytes() for i in star3}) == 56


def test_death_left_converted_into_right(tarot_pack):
    _, s = tarot_pack
    p = Pair(DEAL + 1)
    to_pack(p)
    p.inject(s)
    i = p.table().index([PICK, 0, [1, 4]])
    assert p.obs["shop_refs"][i, 1:].tolist() == [2, 5, 0], "t1 = the left card (hand index 1), t2 = the right (4)"
    hand = s["areas"]["hand"]
    before = hand_by_id(s)
    p.step(i)
    after = hand_by_id(p.snap())
    left, right = hand[1]["sort_id"], hand[4]["sort_id"]
    changed = {k for k in before if before[k] != after.get(k)}
    assert changed == {left}, "Death changes only the first target (the left card)"
    assert after[left] == before[right], "the left card becomes a copy of the right (second target) card"
    p.check_refs()


def test_strength_pick_changes_exactly_its_targets(tarot_pack):
    _, s = tarot_pack
    p = Pair(DEAL + 1)
    to_pack(p)
    p.inject(s)
    i = p.table().index([PICK, 2, [3, 6]])
    hand = s["areas"]["hand"]
    before = hand_by_id(s)
    p.step(i)
    after = hand_by_id(p.snap())
    assert {k for k in before if before[k] != after.get(k)} == {hand[3]["sort_id"], hand[6]["sort_id"]}


def test_in_hand_use_consumable_executes():
    """selecting_hand with a held Strength: its UseConsumable entries target hand cards; one executes on exactly those.
    The shop keys are zero outside the shop phases."""
    p = Pair(DEAL + 2)
    to_hand(p)
    s = add(p.snap(), ["c_strength"])
    p.inject(s)
    uses = [e for e in p.table() if e[0] == USE]
    assert len(uses) == 36 and all(e[1] == 0 and 1 <= len(e[2]) <= 2 for e in uses)
    assert not any(p.obs[k].any() for k in ("shop_base", "shop_cards", "shop_refs"))
    i = p.table().index([USE, 0, [0, 7]])
    hand = s["areas"]["hand"]
    before = hand_by_id(s)
    p.step(i)
    after = p.snap()
    assert {k for k in before if before[k] != hand_by_id(after).get(k)} == {hand[0]["sort_id"], hand[7]["sort_id"]}
    assert after["areas"]["consumables"] == [] and p.phase == "selecting_hand"


# ------------------------------------------------------------------------------------------------ sizes (P0 cases)
JOKERS5 = ["j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker"]


def hand_to(s: dict, n: int) -> dict:
    """P0's `hand_to`: hand size n, cards drawn from the deck (and noted as dealt in a pack)."""
    s["game"]["hand_size"] = n
    hand, deck = s["areas"]["hand"], s["areas"]["deck"]
    while len(hand) < n:
        c = deck.pop()
        hand.append(c)
        if s.get("pack") and isinstance(s["pack"].get("dealt"), list):
            s["pack"]["dealt"].append(c["sort_id"])
    return s


@pytest.mark.parametrize("pack,held", [
    (["c_world"] * 5, 0), (["c_world"] * 5, 2), (["c_world"] * 5, 3), (["c_world"] * 5, 5),
    (["c_star", "c_moon", "c_sun", "c_world", "c_strength"], 3),
], ids=["5W-0", "5W-2", "5W-3", "5W-5", "nodup-3"])
def test_p0_pack_extremes_fit(pack, held):
    """P0 Q1's worst packs at hand 8 with 5 jokers (466 / 652 / 745 / 931 entries; no-dup with Magician, Empress,
    Hierophant held: 521): every entry kept, every legal move with a ref, ref_overflow 0, subsampled 0."""
    p = Pair(DEAL + 4)
    to_pack(p)
    s = add(put(p.snap(), "pack_cards", pack), JOKERS5)
    held_keys = ["c_world"] * held if pack[0] == "c_world" else ["c_magician", "c_empress", "c_heirophant"][:held]
    s = add(s, held_keys)
    p.inject(s)
    want = {(5, 0): 466, (5, 2): 652, (5, 3): 745, (5, 5): 931}.get((pack.count("c_world"), held), 521)
    assert len(p.table()) == want
    p.check_refs()
    assert p.counts() == ((0, 0), (0, 0))


@pytest.mark.parametrize("held", [0, 2, 5])
def test_p0_hand_extremes_fit(held):
    """P0 Q2's worst hand-play tables at hand 8 with 5 jokers and k held World (465 / 651 / 930): not subsampled."""
    p = Pair(DEAL + 5)
    to_hand(p)
    s = add(add(hand_to(p.snap(), 8), JOKERS5), ["c_world"] * held)
    p.inject(s)
    assert len(p.table()) == {0: 465, 2: 651, 5: 930}[held]
    assert p.counts() == ((0, 0), (0, 0))


def test_subsample_keeps_play_and_discard():
    """Hand 11 with 10 held World: 2,667 entries, past 2,304. All 218 PlayHand and 218 Discard entries stay first and
    unchanged; only the rest is subsampled; the state is counted on both routes and reaches the episode-end info."""
    p = Pair(DEAL + 5)
    to_hand(p)
    s = add(hand_to(p.snap(), 11), ["c_world"] * 10)
    p.inject(s)
    table = p.table()
    assert len(table) == V.ACTIONS_V3
    assert [e[0] for e in table[:436]] == [0] * 218 + [1] * 218 and all(e[0] > 1 for e in table[436:])
    assert p.counts() == ((0, 1), (0, 1))
    rng = np.random.default_rng(DEAL + 5)
    p.done = False
    for _ in range(1000):
        if p.done:
            break
        p.step(S.menu_driver(rng, p.mask(), p.table(), p.obs))
    assert p.done and p.info["table/subsampled"] >= 1 and p.info["shop/ref_overflow"] == 0
    assert "shop/table_over_cap/pack_opening" not in p.info


P0_DEALS = range(789001, 789013)


def test_natural_mega_arcana_no_overflow():
    """P0's natural Mega Arcana packs (Charm tag, nothing held; 13 to 321 entries): refs for every legal move, nothing
    counted."""
    for deal in P0_DEALS:
        p = Pair(deal)
        to_pack(p)
        p.check_refs()
        assert p.counts() == ((0, 0), (0, 0)), deal


# ------------------------------------------------------------------------------------------------ natural lockstep
SEEN: Counter = Counter()


def pack_driver(rng, mask, table, obs) -> int:
    """menu_driver, except: take a BuyAndUse, open a booster, or pick a targeted pack card when one is legal. At every
    shop-phase observation it checks the refs (every legal shop move has one) and S4b's joker count."""
    legal = [i for i in np.flatnonzero(mask) if i < len(table)]
    types = [e[0] for e in table]
    if obs["shop_refs"].any() or NEXT in types or SKIP_PACK in types:
        phase = "shop" if NEXT in types else "pack_opening"
        SEEN[phase] += 1
        check_refs(obs, table, mask, phase)
        if phase == "shop":
            assert types.count(SWAP_L) == max(int(obs["entity_counts"][1]) - 1, 0), (types, obs["entity_counts"])
    for t, pred in ((BUY_USE, None), (13, None), (PICK, lambda e: e[2])):
        pool = [i for i in legal if table[i][0] == t and (pred is None or pred(table[i]))]
        if pool:
            SEEN[t] += 1
            return int(rng.choice(pool))
    return S.menu_driver(rng, mask, table, obs)


SKIP_PACK = 7
PACK_DEALS = range(1097100, 1097132)


def test_natural_lockstep_pack_driver():
    SEEN.clear()
    for deal in PACK_DEALS:
        s = lockstep(deal, tuple(V3_FLAGS.items()), pack_driver)
        assert s["end"] is not None
    # measured at this head: 102 shop and 46 pack observations, 45 boosters opened, 7 targeted picks, 9 BuyAndUse
    assert SEEN["shop"] > 50 and SEEN["pack_opening"] > 10 and SEEN[13] > 10 and SEEN[PICK] >= 3, SEEN
    assert SEEN[BUY_USE] >= 3, SEEN
