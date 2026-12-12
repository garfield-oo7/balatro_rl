"""S1, v3 actions and shop rows (`notes/decisions/v3/build_plan.md` 2.2, 2.4; acceptance check N3).

Every state is installed on both routes (the Python evaluation route and the native training route, `test_v3_parity`'s
`PyV3` / `NatV3`) by `inject_snapshot` with the same table generator, and every observation, table and mask is compared
after each injection and each step; each step must also reach the same engine state hash.

- RerollBoss (type 21) at blind_select: legal only with Director's Cut (not yet rerolled) or Retcon and $10; it executes,
  charges $10 and changes the boss. BuyAndUse (type 22) in the shop: one entry per usable consumable, never with card
  targets (P0 Q3); its row is the BuyCard row of the same item with BUYUSE instead of a TYPE column; it charges the price
  and uses that item. v1/v2 tables never hold either type.
- Target rows: a targeting PickPackCard / UseConsumable row carries its targets' public hand rows in TGT0-TGT2 (hand
  order); all 56 three-card rows of a suit Tarot on 8 cards are distinct; executing Death (left converted into right),
  Strength (pack) and an in-hand Strength changes exactly the targeted cards.
- Over-cap: natural Mega Arcana packs (P0's deals) count `shop/table_over_cap/pack_opening` exactly when the table is
  longer than the row cap, and a constructed 397-entry pack is counted through to the episode-end info.
- AO1 (S4b's `JokerOrderLayer` counts jokers as SwapJokersLeft entries + 1): holds in v3 shop tables with BuyAndUse
  entries, injected and in natural lockstep games.
- Natural lockstep games with a pack-seeking driver (packs with targeting Tarots, BuyAndUse) and with the row cap
  overridden to 576 (`shop_cap`, no rebuild); float16 storage of `shop_actions` behind `SHOP_ACTIONS_DTYPE_V3`.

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
BUYUSE, TGT = 62, (slice(63, 78), slice(78, 93), slice(93, 108))
VALID, NCARDS, KEY, ENTITY = 61, 60, 58, 59


class Pair:
    """Both routes on one deal (obs v3, or `version` with shop09_support's v1/v2 routes), every injection and step
    compared."""

    def __init__(self, deal: int = DEAL, version: str = "v3"):
        if version == "v3":
            self.py, self.nat = PyV3(), NatV3()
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

    def over_cap(self) -> tuple[int, int]:
        """(Python, native) pack_opening over-cap counts of this episode."""
        return int(self.py.sw.over_cap["pack_opening"]), int(self.nat.env.native.over_cap_counts()[1])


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


def test_buy_and_use_row_and_execution():
    p = Pair()
    s = shop_state(p, ["c_star", "c_jupiter"])
    table = p.table()
    bu = [i for i, e in enumerate(table) if e[0] == BUY_USE]
    # Star needs targets and the shop's hand is empty (P0 Q3): only Jupiter is usable; no entry has card targets
    assert [table[i] for i in bu] == [[BUY_USE, 1, None]] and len(s["areas"]["hand"]) == 0
    assert bu[0] > max(i for i, e in enumerate(table) if e[0] != BUY_USE), "type 22 entries come last"
    i, b = bu[0], table.index([BUY, 1, None])
    row, buy = p.obs["shop_actions"][i], p.obs["shop_actions"][b]
    assert row[BUYUSE] == 1 and not row[:10].any() and row[NCARDS] == 0 and row[VALID] == 1
    assert not row[63:].any()
    # the BuyCard row of the same item: COST, AFFORD, SHOP, CONS, KEY, ENTITY, VALID; it differs only in type columns
    assert np.array_equal(row[10:BUYUSE], buy[10:BUYUSE]) and buy[BUYUSE] == 0 and row[KEY] > 0
    price = s["areas"]["shop_jokers"][1]["costs"]["cost"]
    levels = {k: v["level"] for k, v in s["hands"].items()}
    p.step(i)
    after = p.snap()
    assert p.phase == "shop"
    assert after["game"]["dollars"] == 50 - price
    assert [c["center"] for c in after["areas"]["shop_jokers"]] == ["c_star"]
    assert after["areas"]["consumables"] == []
    assert {k: v["level"] for k, v in after["hands"].items() if v["level"] != levels[k]} == {"Flush": levels["Flush"] + 1}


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


# ------------------------------------------------------------------------------------------------ target rows
PACK = ["c_death", "c_star", "c_strength", "c_aura", "c_chariot"]


@pytest.fixture(scope="module")
def tarot_pack():
    """A Mega Arcana of Death, Star, Strength, Aura, Chariot on deal 1097001's 8-card hand (173 entries: all rows)."""
    p = Pair(DEAL + 1)
    to_pack(p)
    s = put(p.snap(), "pack_cards", PACK)
    p.inject(s)
    return p, s


def test_target_rows(tarot_pack):
    p, s = tarot_pack
    hand = s["areas"]["hand"]
    table, sa = p.table(), p.obs["shop_actions"]
    assert len(hand) == 8 and len(table) <= V.SHOP_ROWS_V3
    assert len({(c["base"]["value"], c["base"]["suit"]) for c in hand}) == 8, "8 distinct cards"
    seen = Counter()
    for i, (t, e, cards) in enumerate(table):
        row = sa[i]
        if t != PICK or not cards:
            assert not row[63:].any(), (i, table[i])
            continue
        seen[PACK[e]] += 1
        assert row[NCARDS] == pytest.approx(len(cards) / 5)
        for k, cols in enumerate(TGT):
            if k >= len(cards):
                assert not row[cols].any(), (i, table[i], k)
                continue
            c = hand[cards[k]]
            blk = row[cols]
            # the hand-card row: position (hand index) / 20, rank id / 14, the Stone scrub and times_played 0
            assert blk[12] == np.float32(cards[k] / 20) and blk[11] == 0, (i, table[i], k)
            assert blk[0] == np.float32(RANK_ID.get(c["base"]["value"], 0) / 14), (i, table[i], k)
    assert seen == {"c_death": 28, "c_star": 92, "c_strength": 36, "c_aura": 8, "c_chariot": 8}
    # every row of one pack card is distinct; Star's 56 three-card rows included
    for e, name in enumerate(PACK):
        rows = [sa[i].tobytes() for i, x in enumerate(table) if x[0] == PICK and x[1] == e]
        assert len(set(rows)) == len(rows), name
    star3 = [sa[i].tobytes() for i, x in enumerate(table) if x[:2] == [PICK, 1] and len(x[2]) == 3]
    assert [x[2] for x in table if x[:2] == [PICK, 1] and len(x[2]) == 3] == [list(c) for c in combinations(range(8), 3)]
    assert len(star3) == 56 and len(set(star3)) == 56


def test_death_left_converted_into_right(tarot_pack):
    p, s = tarot_pack
    p2 = Pair(DEAL + 1)
    to_pack(p2)
    p2.inject(s)
    i = p2.table().index([PICK, 0, [1, 4]])
    row = p2.obs["shop_actions"][i]
    hand = s["areas"]["hand"]
    assert row[TGT[0]][12] == np.float32(1 / 20) and row[TGT[1]][12] == np.float32(4 / 20)
    before = hand_by_id(s)
    p2.step(i)
    after = hand_by_id(p2.snap())
    left, right = hand[1]["sort_id"], hand[4]["sort_id"]
    changed = {k for k in before if before[k] != after.get(k)}
    assert changed == {left}, "Death changes only the left (TGT0) card"
    assert after[left] == before[right], "the left card becomes a copy of the right (TGT1) card"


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
    """selecting_hand with a held Strength: its UseConsumable rows target hand cards; one executes on exactly those."""
    p = Pair(DEAL + 2)
    to_hand(p)
    s = add(p.snap(), ["c_strength"])
    p.inject(s)
    uses = [e for e in p.table() if e[0] == USE]
    assert len(uses) == 36 and all(e[1] == 0 and 1 <= len(e[2]) <= 2 for e in uses)
    i = p.table().index([USE, 0, [0, 7]])
    hand = s["areas"]["hand"]
    before = hand_by_id(s)
    p.step(i)
    after = p.snap()
    assert {k for k in before if before[k] != hand_by_id(after).get(k)} == {hand[0]["sort_id"], hand[7]["sort_id"]}
    assert after["areas"]["consumables"] == [] and p.phase == "selecting_hand"
    assert not p.obs["shop_actions"].any(), "no shop rows outside the shop phases"


# ------------------------------------------------------------------------------------------------ over-cap
P0_DEALS = range(789001, 789013)


def test_over_cap_natural_mega_arcana():
    """P0's natural Mega Arcana packs (Charm tag, nothing held): counted exactly when the table exceeds the row cap."""
    fits = over = 0
    for deal in P0_DEALS:
        p = Pair(deal)
        to_pack(p)
        n = len(p.table())
        assert p.over_cap() == (int(n > V.SHOP_ROWS_V3),) * 2, (deal, n)
        fits += n <= V.SHOP_ROWS_V3
        over += n > V.SHOP_ROWS_V3
    assert fits >= 3 and over >= 1, (fits, over)      # measured: 9 fit, 3 over (258, 321, 286 entries)


def test_over_cap_counted_to_episode_end():
    """A 397-entry pack (Star, Moon, Sun, World, Death on 8 cards) is over the cap; the counter reaches the end info."""
    p = Pair(DEAL + 3)
    to_pack(p)
    base = p.over_cap()[0]
    s = put(p.snap(), "pack_cards", ["c_star", "c_moon", "c_sun", "c_world", "c_death"])
    p.inject(s)
    assert len(p.table()) == 397 > V.SHOP_ROWS_V3
    assert p.over_cap() == (base + 1,) * 2
    assert p.obs["shop_actions"].shape == (V.SHOP_ROWS_V3, V.SHOP_FEATURES_V3)
    rng = np.random.default_rng(DEAL + 3)
    p.done = False
    for _ in range(1000):
        if p.done:
            break
        p.step(S.menu_driver(rng, p.mask(), p.table(), p.obs))
    assert p.done
    assert p.info["shop/table_over_cap/pack_opening"] >= base + 1


# ------------------------------------------------------------------------------------------------ natural lockstep
SEEN: Counter = Counter()


def pack_driver(rng, mask, table, obs) -> int:
    """menu_driver, except: open a booster when one is legal, pick a targeted pack card when one is legal, take a
    BuyAndUse when legal, each only at a described row (the shop head never picks an index past the row cap). Checks
    S4b's joker count at every shop observation and counts what it saw."""
    rows = obs["shop_actions"].shape[0]
    legal = [i for i in np.flatnonzero(mask) if i < min(len(table), rows)]
    types = [table[i][0] for i in range(len(table))]
    if NEXT in types:
        SEEN["shop"] += 1
        assert types.count(SWAP_L) == max(int(obs["entity_counts"][1]) - 1, 0), (types, obs["entity_counts"])
    for t, pred in ((BUY_USE, None), (13, None), (PICK, lambda e: e[2])):
        pool = [i for i in legal if table[i][0] == t and (pred is None or pred(table[i]))]
        if pool:
            SEEN[t] += 1
            if t == PICK:
                SEEN["target_rows"] += int(np.abs(obs["shop_actions"][pool][:, 63:]).sum() > 0)
            return int(rng.choice(pool))
    return S.menu_driver(rng, mask, table, obs)


PACK_DEALS = range(1097100, 1097132)


def test_natural_lockstep_pack_driver():
    SEEN.clear()
    for deal in PACK_DEALS:
        s = lockstep(deal, tuple(V3_FLAGS.items()), pack_driver)
        assert s["end"] is not None
    # measured at this head: 102 shop observations, 45 boosters opened, 7 targeted picks (all with target rows), 9 BuyAndUse
    assert SEEN["shop"] > 50 and SEEN[13] > 10 and SEEN[PICK] >= 3 and SEEN["target_rows"] == SEEN[PICK], SEEN
    assert SEEN[BUY_USE] >= 3, SEEN


def test_natural_lockstep_rows_576():
    """The row cap overridden to 576 at run time (`shop_cap`): both routes still agree (the action count needs a rebuild,
    `EnvConfig::check`)."""
    s = lockstep(PACK_DEALS[0], tuple(dict(V3_FLAGS, shop_cap=576).items()), pack_driver)
    assert s["end"] is not None


# ------------------------------------------------------------------------------------------------ float16 storage
def test_shop_actions_float16_storage(monkeypatch):
    """SHOP_ACTIONS_DTYPE_V3 flipped to float16 in-process: every route's space and arrays follow (native single env,
    vector incl. terminal observations, Python route), the routes still agree, and SB3's DictRolloutBuffer stores it."""
    from evaluate import make_env
    from native_env import make_native_env
    from native_vec_env import NativeVecEnv
    import torch
    from stable_baselines3.common.buffers import DictRolloutBuffer
    monkeypatch.setattr(V, "SHOP_ACTIONS_DTYPE_V3", np.float16)
    f16 = np.dtype(np.float16)
    ne, py = make_native_env(**V3_FLAGS), make_env(**V3_FLAGS)
    for env in (ne, py):
        assert env.observation_space["shop_actions"].dtype == f16
        assert all(s.dtype == np.float32 for k, s in env.observation_space.spaces.items() if k != "shop_actions")
    o, _ = ne.reset(seed=DEAL)
    assert all(o[k].dtype == ne.observation_space[k].dtype for k in o)
    s = lockstep.__wrapped__(PACK_DEALS[1], tuple(V3_FLAGS.items()), pack_driver)
    assert s["end"] is not None
    v = NativeVecEnv(["F0", "F1"], threads=1, max_steps=8, **V3_FLAGS)
    obs = v.reset()
    assert obs["shop_actions"].dtype == f16 and obs["global"].dtype == np.float32
    buf = DictRolloutBuffer(4, v.observation_space, v.action_space, device="cpu", n_envs=2)
    terminal = None
    for k in range(12):
        m = v.action_masks()
        acts = np.array([int(np.flatnonzero(m[i])[0]) for i in range(2)])
        if k < 4:
            buf.add(obs, acts[:, None], np.zeros(2, np.float32), np.zeros(2, np.float32), torch.zeros(2), torch.zeros(2))
        obs, _, dones, infos = v.step(acts)
        assert obs["shop_actions"].dtype == f16
        for i in np.flatnonzero(dones):
            terminal = infos[i]["terminal_observation"]
    assert terminal is not None and terminal["shop_actions"].dtype == f16 and terminal["global"].dtype == np.float32
    assert buf.observations["shop_actions"].dtype == f16 and buf.full
    v.close()
