"""Stage 3 step 9 (plan_draft step 9; plan section 3 compatibility encoder; O10): `shop_view.describe` rows on jackdaw
0.2.3 (`rust_shop_view`) against 42404f6's, bit for bit.

Data: players_py.py (42404f6, frozen shop_view.py unedited): every step taken in a shop phase (shop, pack_opening) of
- `look` (lookahead + shop C, 793001+), `cli_*` (the CLI players: NextRound at once), natural states;
- `shop_<scenario>` (greedy + shop C, 793601-793636) with injected states: `plain` (none), `stickers` (eternal,
  perishable with a tally, rental and Negative jokers held and in the shop), `credit` (Credit Card held, the shop
  entered in debt), `perframe` (Swashbuckler, Joker Stencil, Throwback held, a Swashbuckler in the shop), `aura` (Aura
  held, in the shop, and in an opened Spectral pack), `packs` (Standard, Arcana, Celestial, Spectral and Buffoon packs
  put in the shop and opened).
Each record holds the converted state (with next_action), the 42404f6 table and `describe` with cap = max(32, table
length) (the first 32 rows are the capped rows), and 42404f6's `consumable_block_reason` per consumable row.

Rust side: the state installed into a RunWrapper (`install_game`), the compat table checked against 42404f6's, then
`rust_shop_view.describe` on the decision's snapshot view. Aura (O10, allowed difference 2, owner; compat_env edit
(c)): where the state holds an Aura with an editionless hand card, the Rust table expands the untargeted Aura entry;
the expected Rust rows are then 42404f6's rows with that row repeated once per editionless hand card and NCARDS = 1/5
(cited, counted), and with the expansion switched off (`compat_env.AURA_EXPAND = False`, the control) the rows equal
42404f6's bit for bit.
"""
from __future__ import annotations

import collections
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_players_support as P  # noqa: E402
import test_rs_support as S  # noqa: E402

import balatro_wrappers as bw  # noqa: E402
import compat_env as ce  # noqa: E402
import rust_baselines as RB  # noqa: E402
import rust_shop_state as ss  # noqa: E402
import rust_shop_view as RV  # noqa: E402
import shop_view as SV  # noqa: E402
from hand_features import HandSummaryWrapper  # noqa: E402
from jackdaw.env.action_space import ActionType, get_action_mask  # noqa: E402
from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id  # noqa: E402

TAGS = ("look", "cli_greedy", "cli_greedy-discard", "cli_menu-argmax", "cli_lookahead", "shop_plain", "shop_stickers",
        "shop_credit", "shop_perframe", "shop_aura", "shop_packs")
AURA_TYPES = (int(ActionType.UseConsumable), int(ActionType.PickPackCard))


def _shop_records():
    for tag in TAGS:
        for path in P.games(tag):
            for rec in P.lines(path):
                if rec["kind"] == "shop":
                    yield tag, path, rec


def aura_rows(py_rows: np.ndarray, py_tab: list, game) -> np.ndarray:
    """42404f6's rows with each untargeted Aura entry repeated once per editionless hand card (NCARDS = 1/5), in the
    order S.aura_expected gives the table."""
    out = []
    hand = game.hand
    for row, e in zip(py_rows, py_tab):
        t, ent, card = e
        if t in AURA_TYPES and card is None:
            cards = game.consumables if t == AURA_TYPES[0] else game.pack_cards
            if ent < len(cards) and cards[ent].key == ce.AURA_KEY:
                for c in hand:
                    if c.edition is None:
                        r = row.copy()
                        r[SV.NCARDS] = np.float32(1 / 5)
                        out.append(r)
                continue
        out.append(row)
    return np.array(out, dtype=np.float32).reshape(-1, SV.N_FEATURES)


class Sweep:
    """One pass over every recorded shop state; counts and differences per class."""

    def __init__(self) -> None:
        self.n = collections.Counter()
        self.bad: list = []
        self.cover = collections.Counter()
        self.block_bad: list = []
        self.mask_vs_gate = collections.Counter()
        self.aura_states: list = []


@pytest.fixture(scope="module")
def sweep() -> Sweep:
    sw = Sweep()
    rw = P.new_env()
    for tag, path, rec in _shop_records():
        game = P.install(rw, rec)
        tab = P.table_of(rw)
        py_rows = np.array(rec["rows"], dtype=np.float32)
        aura = S.holds_aura(game) and tab != rec["table"]
        if aura:
            assert tab == S.aura_expected(rec["table"], game), (path.name, rec["step"])
            want = aura_rows(py_rows[:len(rec["table"])], rec["table"], game)
            sw.aura_states.append((tag, path, rec))
            sw.n["aura_states"] += 1
        else:
            assert tab == rec["table"], (path.name, rec["step"])
            want = py_rows
        raw = ss.snapshot_of(rw.cache).raw
        cap = max(SV.N_ROWS, len(tab))
        got = RV.describe(raw, rec["phase"], rw.action_table, cap)
        want = np.vstack([want, np.zeros((cap - len(want), SV.N_FEATURES), np.float32)]) if len(want) < cap else want
        sw.n["states"] += 1
        sw.n[f"phase_{rec['phase']}"] += 1
        for i in range(len(tab)):
            if np.array_equal(got[i], want[i]):
                sw.n["rows_equal"] += 1
                sw.n[f"type_{tab[i][0]}"] += 1
            else:
                cols = np.flatnonzero(got[i] != want[i]).tolist()
                sw.bad.append((tag, path.name, rec["step"], i, tab[i], cols, got[i][cols].tolist(), want[i][cols].tolist()))
        if not aura:
            capped = RV.describe(raw, rec["phase"], rw.action_table, SV.N_ROWS)
            sw.n["capped_equal"] += int(np.array_equal(capped, py_rows[:SV.N_ROWS]))
        for i, reason in rec["block"]:
            fa = rw.action_table[i] if not aura else None
            if fa is None:
                continue
            lst = SV.TARGET_LISTS[int(fa.action_type)]
            card = raw[lst][fa.entity_target]
            mine = RV.consumable_block_reason(card, raw)
            sw.n["block_rows"] += 1
            if mine != reason:
                sw.block_bad.append((path.name, rec["step"], i, card.center_key, mine, reason))
            t = int(fa.action_type)
            if t in (SV.USE, SV.SELL_CONS, SV.PICK):
                m = get_action_mask(game)
                et = int(ActionType.PickPackCard) if t == SV.PICK else int(ActionType.UseConsumable)
                em = m.entity_masks.get(et)
                rust_ok = bool(em is not None and fa.entity_target < len(em) and em[fa.entity_target])
                sw.mask_vs_gate[(card.center_key, "pack" if t == SV.PICK else "tray", rust_ok, mine is None)] += 1
        _cover(sw.cover, tag, rec, raw)
    return sw


def _cover(c, tag, rec, raw) -> None:
    c[f"tag_{tag}"] += 1
    pack = rec["snap"].get("pack") or {}
    if rec["phase"] == "pack_opening" and pack:
        c[f"pack_{pack.get('kind')}"] += 1
    t = [x[0] for x in rec["table"]]
    c["redeem_rows"] += t.count(SV.REDEEM)
    for a in ("jokers", "shop_cards", "pack_cards"):
        for card in raw[a]:
            if card.ability.get("set") != "Joker":
                continue
            if isinstance(card.edition, dict) and card.edition.get("negative"):
                c[f"negative_{a}"] += 1
            for s in ("eternal", "perishable", "rental"):
                c[f"{s}_{a}"] += int(getattr(card, s))
            if card.center_key in RV.PER_FRAME_FIELDS:
                c[f"perframe_{a}"] += 1
    for a in ("consumables", "shop_cards", "pack_cards"):
        c[f"aura_{a}"] += sum(card.center_key == ce.AURA_KEY for card in raw[a])
    c["debt"] += int(raw["dollars"] < 0 and raw["bankrupt_at"] < 0)


def test_rows_equal_42404f6_on_every_recorded_shop_and_pack_state(sweep):
    print(f"\n{dict(sweep.n)}")
    assert sweep.n["states"] > 300 and sweep.n["rows_equal"] > 5000
    assert sweep.n["capped_equal"] == sweep.n["states"] - sweep.n["aura_states"]
    assert not sweep.bad, sweep.bad[:5]


def test_coverage_of_the_step9_cases(sweep):
    c = sweep.cover
    print(f"\n{dict(c)}")
    for k in ("pack_Standard", "pack_Arcana", "pack_Celestial", "pack_Spectral", "pack_Buffoon", "redeem_rows",
              "negative_jokers", "negative_shop_cards", "eternal_jokers", "eternal_shop_cards", "perishable_jokers",
              "perishable_shop_cards", "rental_jokers", "rental_shop_cards", "perframe_jokers", "perframe_shop_cards",
              "aura_consumables", "aura_shop_cards", "aura_pack_cards", "debt"):
        assert c[k] > 0, k
    assert sweep.n["aura_states"] > 0


def test_consumable_gate_is_42404f6_s_on_every_consumable_row(sweep):
    """The ported consumable_block_reason gives 42404f6's answer, message included, on every consumable row. 0.2.3's
    own gate (the mask's UseConsumable / PickPackCard entities) is compared too and reported (not used)."""
    print(f"\nconsumable rows {sweep.n['block_rows']}; Rust mask vs 42404f6 gate "
          f"(key, where, rust usable, 42404f6 usable): {dict(sweep.mask_vs_gate)}")
    assert sweep.n["block_rows"] > 100
    assert not sweep.block_bad, sweep.block_bad[:5]


def test_aura_rows_are_the_expansion_and_equal_42404f6_with_it_switched_off(sweep):
    """O10: on every recorded Aura state the expansion is the only difference (the rows above), and with
    compat_env.AURA_EXPAND = False the table and every row equal 42404f6's bit for bit."""
    assert sweep.aura_states
    rw = P.new_env()
    prev = ce.AURA_EXPAND
    ce.AURA_EXPAND = False
    try:
        for tag, path, rec in sweep.aura_states:
            P.install(rw, rec)
            assert P.table_of(rw) == rec["table"]
            raw = ss.snapshot_of(rw.cache).raw
            cap = max(SV.N_ROWS, len(rec["table"]))
            got = RV.describe(raw, rec["phase"], rw.action_table, cap)
            assert np.array_equal(got, np.array(rec["rows"], dtype=np.float32)), (path.name, rec["step"])
    finally:
        ce.AURA_EXPAND = prev
    print(f"\nAura states: {len(sweep.aura_states)} (expanded rows checked; switched off: equal)")


def test_controls_fail():
    """(a) The per-frame joker fields read off the snapshot (no rebuild): the Swashbuckler rows differ. (b) can_afford
    with a strict `<`: some AFFORD / SHOP column differs. (c) The consumable gate read off 0.2.3's mask: counted."""
    rw = P.new_env()
    recs = [r for tag in ("shop_perframe", "shop_credit", "shop_packs") for p in P.games(tag) for r in P.lines(p)
            if r["kind"] == "shop"]
    real_pf, real_aff = dict(RV.PER_FRAME_FIELDS), RV.can_afford

    def differing() -> int:
        n = 0
        for rec in recs:
            game = P.install(rw, rec)
            if S.holds_aura(game) and P.table_of(rw) != rec["table"]:
                continue
            raw = ss.snapshot_of(rw.cache).raw
            got = RV.describe(raw, rec["phase"], rw.action_table, max(SV.N_ROWS, len(rec["table"])))
            n += int(not np.array_equal(got, np.array(rec["rows"], dtype=np.float32)))
        return n
    try:
        RV.PER_FRAME_FIELDS.clear()
        a = differing()
        RV.PER_FRAME_FIELDS.update(real_pf)
        RV.can_afford = lambda raw, cost: cost <= 0 or cost < ss.spendable_dollars(raw)
        b = differing()
    finally:
        RV.PER_FRAME_FIELDS.clear()
        RV.PER_FRAME_FIELDS.update(real_pf)
        RV.can_afford = real_aff
    print(f"\ncontrols: per-frame read off the snapshot {a} states differ, strict can_afford {b}")
    assert a > 0 and b > 0


# ------------------------------------------------------------------------------------------------ ported behaviour
# tests/test_shop_view.py, re-seeded (900000, 900002, 900006 there; 793711-793720 here), played natively on Rust with
# the run10 stack and a minimal scripted player (`MiniShop`) in place of shop C (its port is step 6): the test needs
# shops, packs and a reroll, not C's choices.
SEEDS = tuple(range(793711, 793721))


def _stack(cap: int | None, shop: bool):
    base = bw.RunWrapper(bw.make_base_env(seed_prefix="SHOPSMOKE", actions=640))
    env = HandSummaryWrapper(base, scored_menu=True, honest=True, discard_menu=True)
    return RV.ShopActionsWrapper(env, cap=cap or SV.N_ROWS) if shop else env


class MiniShop:
    """Per visit: reroll once (with at least $11, so the Reroll row after it is still offered), then on every other
    visit open the first pack it can afford, buy only with $25 or more (it saves for the reroll), then leave. In a pack it
    picks the first pickable card. Hand play: the greedy best play over the offered plays (rust_baselines)."""

    def __init__(self) -> None:
        self.visit, self.rerolled, self.opened = 0, -1, -1

    def act(self, env, mask) -> int:
        table, phase = env.action_table, env._phase()  # noqa: SLF001
        legal = [i for i in np.flatnonzero(mask) if i < len(table)]
        by = collections.defaultdict(list)
        for i in legal:
            by[int(table[i].action_type)].append(i)
        if phase == "selecting_hand":
            run = bw.run_wrapper_of(env)
            st = RB.HandState(run.cache)
            plays = {tuple(table[i].card_target): i for i in by[int(ActionType.PlayHand)]}
            best, _ = RB.best_play(run.cache, st.hand, list(plays))
            return plays[best]
        if phase == "shop":
            dollars = ss.snapshot_of(bw.run_wrapper_of(env).cache).raw["dollars"]
            if by[SV.REROLL] and self.rerolled != self.visit and dollars >= 11:     # $6 left: the next row reads 6
                self.rerolled = self.visit
                return by[SV.REROLL][0]
            if by[SV.OPEN] and self.opened != self.visit and self.visit % 2 == 0:
                self.opened = self.visit
                return by[SV.OPEN][0]
            if by[SV.BUY] and dollars >= 25:
                return by[SV.BUY][0]
            self.visit += 1
            return by[SV.NEXT_ROUND][0]
        if phase == "pack_opening":
            return (by[SV.PICK] or by[SV.SKIP_PACK])[0]
        for t in (ActionType.SelectBlind, ActionType.CashOut):
            if by[int(t)]:
                return by[int(t)][0]
        return int(legal[0])


def _play(seed: int, cap: int | None = None, with_plain: bool = True):
    env = _stack(cap, True)
    plain = _stack(None, False) if with_plain else None
    obs, _ = env.reset(seed=seed)
    pobs = plain.reset(seed=seed)[0] if plain else None
    pl = MiniShop()
    states, done, info = [], False, {}
    while not done:
        phase, mask, table = env._phase(), env.action_masks(), env.action_table  # noqa: SLF001
        raw = ss.snapshot_of(bw.run_wrapper_of(env).cache).raw
        cr = raw.get("current_round") or {}
        snap = {"targets": [_target(raw, fa) for fa in table],
                "reroll": 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))}
        states.append((obs, pobs, phase, list(table), mask.copy(), snap))
        a = pl.act(env, mask)
        obs, _, term, trunc, info = env.step(a)
        if plain:
            pobs = plain.step(a)[0]
        done = term or trunc or len(states) > 400
    return states, info


def _target(raw, fa):
    lst = SV.TARGET_LISTS.get(int(fa.action_type))
    if not lst or fa.entity_target is None:
        return None
    card = (raw.get(lst) or [])[fa.entity_target]
    return center_key_id(card.center_key), RV._set(card)  # noqa: SLF001


def test_rows_describe_the_action_table_and_other_keys_are_unchanged():
    n_shop, n_pack, n_rows = 0, 0, 0
    for seed in SEEDS:
        states, _ = _play(seed)
        for obs, pobs, phase, table, mask, snap in states:
            assert set(obs) == set(pobs) | {"shop_actions"}
            for k in pobs:
                assert np.array_equal(obs[k], pobs[k]), (seed, phase, k)
            sa = obs["shop_actions"]
            assert sa.shape == (SV.N_ROWS, SV.N_FEATURES) and sa.dtype == np.float32
            if phase not in SV.SHOP_PHASES:
                assert not sa.any(), phase
                continue
            n_shop += 1
            n_pack += int(phase == "pack_opening")
            for i in range(SV.N_ROWS):
                row = sa[i]
                if i >= len(table) or int(table[i].action_type) not in SV.SHOP_TYPES:
                    assert not row.any(), (i, table[i] if i < len(table) else None)
                    continue
                fa = table[i]
                n_rows += 1
                assert row[SV.VALID] == 1.0
                assert np.flatnonzero(row[SV.TYPE]).tolist() == [SV.SHOP_TYPES.index(int(fa.action_type))]
                assert row[SV.ENTITY] == (0.0 if fa.entity_target is None else (fa.entity_target + 1) / 10)
                key, kind = snap["targets"][i] or (0, "")
                assert row[SV.KEY] == key
                if kind == "Joker":
                    assert abs(row[SV.JOKER][0] - key / NUM_CENTER_KEYS) < 1e-6
                if int(fa.action_type) in (SV.BUY, SV.OPEN, SV.REDEEM):
                    assert row[SV.COST] > 0 and row[SV.SHOP].any()
    print(f"\nshop states {n_shop}, pack states {n_pack}, rows {n_rows}")
    assert n_shop > 20 and n_rows > 100 and n_pack > 0, (n_shop, n_rows, n_pack)


def test_overflow_is_counted_and_rows_past_the_cap_are_left_out():
    states, info = _play(SEEDS[0], cap=4, with_plain=False)
    over = sum(1 for obs, _, phase, table, _, _ in states if phase in SV.SHOP_PHASES and len(table) > 4)
    assert over > 0
    assert info["shop/table_over_cap/shop"] + info["shop/table_over_cap/pack_opening"] == over
    for obs, _, phase, table, _, _ in states:
        assert obs["shop_actions"].shape == (4, SV.N_FEATURES)


def test_reroll_row_reads_its_cost_and_the_visit_s_reroll():
    costs = set()
    for obs, _, phase, table, _, snap in (x for seed in SEEDS for x in _play(seed, with_plain=False)[0]):
        if phase != "shop":
            continue
        for i, fa in enumerate(table[:SV.N_ROWS]):
            if int(fa.action_type) == SV.REROLL:
                want = snap["reroll"]
                assert obs["shop_actions"][i, SV.COST] == SV.cost_feature(want)
                costs.add(want)
    assert {5, 6} <= costs, costs
