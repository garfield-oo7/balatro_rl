"""shop06 arm AF (scripts/fading_ban_rule.py, rust_scripted_shop arm "AF"): the ban on acquiring Popcorn and Ice Cream
in Antes 4-7 (notes/decisions/shop06_plan.md section 3; Sol plan r1.4, r2.4, r3.3).

Three layers:
1. Pure rule and counter tests on hand-built tables (no engine).
2. Engine states (jackdaw 0.2.3): the stored Ante 5 shop (tests/data/shop05_ante5_shop.json.gz) with its shop cards,
   or the cards of a Buffoon pack opened in it, replaced by real Popcorn / Ice Cream / Gros Michel cards (taken from a
   `debug_add` of each key, sort ids kept). A preference policy built on sb3-contrib's own masked distribution plays
   them through `play_seed`, so `greedy_pair` runs the real masking code.
3. A trained model (shop04c_s1 when copied into runs/, else shop02_s1): `greedy_pair` equals two deterministic
   `predict` calls on every decision of real 796xxx games, with no RNG or training-mode side effect.
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fading_ban_rule as fbr  # noqa: E402

BUY, SELL, PICK, REROLL, NEXT, SKIP, OPEN = 8, 9, 14, 5, 6, 7, 13
POP, ICE, GROS = "j_popcorn", "j_ice_cream", "j_gros_michel"


# ------------------------------------------------------------------------------------------------ 1. pure rule
def card(key):
    return NS(center_key=key, ability={})


def raw(ante=5, shop=(POP, GROS, ICE), pack=(), jokers=("j_joker",)):
    return {"round_resets": {"ante": ante}, "dollars": 40, "shop_cards": [card(k) for k in shop],
            "pack_cards": [card(k) for k in pack], "jokers": [card(k) for k in jokers]}


def fa(t, e=None):
    return NS(action_type=t, entity_target=e)


SHOP_TABLE = [fa(BUY, 0), fa(BUY, 1), fa(BUY, 2), fa(SELL, 0), fa(REROLL), fa(NEXT)]


def test_masks_only_popcorn_and_ice_cream_buys_and_keeps_gros_michel():
    m = np.ones(len(SHOP_TABLE), dtype=bool)
    d = fbr.apply("shop", raw(), SHOP_TABLE, m)
    assert d.status == fbr.REMOVED and d.removed == [0, 2]
    assert d.mask.tolist() == [False, True, False, True, True, True]   # Gros Michel, sell, reroll, leave stay legal
    assert m.all() and d.mask is not m                                  # input untouched, fresh array


def test_pack_picks_are_acquisitions_too():
    table = [fa(PICK, 0), fa(PICK, 0), fa(PICK, 1), fa(SKIP)]          # two table rows may pick the same card
    d = fbr.apply("pack_opening", raw(pack=(ICE, GROS)), table, np.ones(4, dtype=bool))
    assert d.removed == [0, 1] and d.mask.tolist() == [False, False, True, True]


def test_selling_a_held_popcorn_is_not_touched():
    d = fbr.apply("shop", raw(shop=(GROS,), jokers=(POP, ICE)), [fa(SELL, 0), fa(SELL, 1), fa(BUY, 0), fa(NEXT)],
                  np.ones(4, dtype=bool))
    assert d.status == fbr.NONE and d.mask.all()


@pytest.mark.parametrize("ante,inside", [(3, False), (4, True), (7, True), (8, False)])
def test_ante_boundaries_read_round_resets_ante(ante, inside):
    d = fbr.apply("shop", raw(ante=ante), SHOP_TABLE, np.ones(len(SHOP_TABLE), dtype=bool))
    assert (d.status == fbr.REMOVED) is inside
    assert d.mask.all() is not inside


@pytest.mark.parametrize("phase", ["selecting_hand", "blind_select", "round_eval"])
def test_only_the_shop_phases(phase):
    d = fbr.apply(phase, raw(), SHOP_TABLE, np.ones(len(SHOP_TABLE), dtype=bool))
    assert d.status == fbr.OUT and d.mask.all()


def test_an_already_illegal_banned_buy_is_not_a_removal():
    m = np.array([False, True, False, True, True, True])
    d = fbr.apply("shop", raw(), SHOP_TABLE, m)
    assert d.status == fbr.NONE and d.removed == [] and (d.mask == m).all()


def test_steps_aside_when_nothing_else_is_legal_and_dead_end_is_separate():
    m = np.array([True, False, True, False, False, False])
    d = fbr.apply("shop", raw(), SHOP_TABLE, m)
    assert d.status == fbr.STEP_ASIDE and d.removed == [0, 2] and (d.mask == m).all()
    e = fbr.apply("shop", raw(), SHOP_TABLE, np.zeros(len(SHOP_TABLE), dtype=bool))
    assert e.status == fbr.DEAD_END and not e.mask.any()


def test_keys_are_read_like_events_csv():
    import rust_scripted_shop as rss
    for c in (card(POP), NS(center_key=None, ability={"name": ICE})):
        assert fbr.card_key(c) == rss.item(c)[0]


# ------------------------------------------------------------------------------------------------ 1b. counters
def removed_decision(r=None):
    return fbr.apply("shop", r or raw(), SHOP_TABLE, np.ones(len(SHOP_TABLE), dtype=bool))


def test_tracker_counts_changed_only_when_the_choices_differ():
    t = fbr.Tracker()
    t.observe("shop")
    t.decided(removed_decision(), 7, 10, "shop", raw(), SHOP_TABLE, a_base=1, a_eff=1)       # removed, unchanged
    t.decided(removed_decision(), 7, 11, "shop", raw(), SHOP_TABLE, a_base=0, a_eff=1)       # changed
    sa = fbr.apply("shop", raw(), SHOP_TABLE, np.array([True, False, True, False, False, False]))
    t.decided(sa, 7, 12, "shop", raw(), SHOP_TABLE)                                         # step-aside: never changed
    t.decided(fbr.apply("shop", raw(), SHOP_TABLE, np.zeros(6, dtype=bool)), 7, 13, "shop", raw(), SHOP_TABLE)
    assert t.row_fields() == {"af_removed": 2, "af_changed": 1, "af_step_asides": 1, "af_dead_ends": 1,
                              "af_prior_sales": 0, "af_invariant_violations": 0}
    c = t.changes[0]
    assert (c["base_key"], c["af_key"], c["base_type"], c["removed"]) == (POP, GROS, BUY, f"0:{POP} 2:{ICE}")
    assert (c["step"], c["visit"], c["ante"]) == (11, 1, 5)


def test_invariant_violation_is_counted_not_asserted():
    t = fbr.Tracker()
    t.observe("shop")
    t.decided(removed_decision(), 7, 1, "shop", raw(), SHOP_TABLE, a_base=4, a_eff=5)      # base was not removed
    assert t.counts["invariant_violations"] == 1 and t.counts["changed"] == 1


def test_prior_sales_count_each_sale_once_within_the_visit():
    t = fbr.Tracker()
    t.observe("shop")                                            # visit 1
    t.note_sale(7, 3, raw(jokers=("j_joker", "j_egg")), fa(SELL, 1))
    t.observe("pack_opening")                                    # same visit (shop -> pack -> shop)
    t.observe("shop")
    t.note_sale(7, 5, raw(), fa(SELL, 0))
    t.decided(removed_decision(), 7, 6, "shop", raw(), SHOP_TABLE, a_base=0, a_eff=1)
    t.decided(removed_decision(), 7, 7, "shop", raw(), SHOP_TABLE, a_base=2, a_eff=1)       # no new sale since
    assert t.counts["prior_sales"] == 2 and [s["sold"] for s in t.sales] == ["j_egg", "j_joker"]
    assert t.sales[0]["n_jokers"] == 2 and t.sales[0]["offers"] == f"{POP} {GROS} {ICE}" and t.sales[0]["changed_step"] == 6
    t.observe("blind_select")
    t.observe("shop")                                            # visit 2: last visit's sales are gone
    t.note_sale(7, 20, raw(), fa(SELL, 0))
    t.observe("selecting_hand")
    t.observe("shop")                                            # visit 3
    t.decided(removed_decision(), 7, 30, "shop", raw(), SHOP_TABLE, a_base=0, a_eff=1)
    assert t.counts["prior_sales"] == 2 and t.visit == 3


def test_greedy_pair_refuses_a_sell_rule_policy():
    model = NS(policy=NS(sell_rule="mass"))
    with pytest.raises(ValueError, match="sell rule"):
        fbr.greedy_pair(model, {}, np.ones(3, dtype=bool), np.ones(3, dtype=bool))


# ------------------------------------------------------------------------------------------------ 2. engine states
STATE = Path(__file__).resolve().parent / "data" / "shop05_ante5_shop.json.gz"


@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import test_rs_support as S
    return S


def joker_card(S, base: dict, key: str) -> dict:
    """A real card object of `key` as the snapshot writes it: debug_add into a copy of the state, then read it back."""
    g = S.game_from_snap(copy.deepcopy(base))
    g.debug_add(key)
    return copy.deepcopy(json.loads(g._g.view("jokers"))[-1])  # noqa: SLF001


def with_cards(S, base: dict, area: str, keys: list[str]) -> dict:
    """`base` with the first len(keys) cards of `area` replaced by real cards of `keys`, sort ids and costs kept."""
    snap = copy.deepcopy(base)
    cards = snap["areas"][area]
    assert len(cards) >= len(keys), f"{area} holds {len(cards)} cards"
    for i, k in enumerate(keys):
        c = joker_card(S, base, k)
        c["sort_id"], c["costs"], c["added_to_deck"] = cards[i]["sort_id"], cards[i]["costs"], cards[i]["added_to_deck"]
        cards[i] = c
    return snap


def base_shop(ante: int = 5, dollars: int = 47) -> dict:
    snap = json.load(gzip.open(STATE, "rt"))
    snap["game"]["dollars"] = dollars
    snap["round_resets"]["ante"] = ante
    return snap


class Install:
    """A gym wrapper that resets into a stored snapshot (tests/test_shop05_panel_arms.Install, any snapshot)."""

    def __new__(cls, env, snap: dict, S):
        import gymnasium as gym

        class _I(gym.Wrapper):
            def action_masks(self):
                return self.env.action_masks()

            def reset(self, **kw):
                self.env.reset(**kw)
                return S.install_game(self.env, S.game_from_snap(copy.deepcopy(snap))), {}
        return _I(env)


class PrefPolicy:
    """A policy over sb3-contrib's MaskableCategoricalDistribution whose logits prefer, by (type, key): Popcorn 10,
    Ice Cream 9, Gros Michel 5 for BuyCard / PickPackCard; NextRound 3, SkipPack 1, SelectBlind 2, CashOut 2,
    PlayHand 2 (the first one wins ties), everything else 0. `sell_first`: a SellJoker scores 20 while the board holds
    4 jokers and none of the three keys (one sale, then buys)."""

    sell_rule = None

    def __init__(self, rw, sell_first: bool = False, extra: dict | None = None) -> None:
        self.rw, self.sell_first, self.training, self.calls = rw, sell_first, True, 0
        self.extra = extra or {}                  # action type -> score, over the defaults below

    def set_training_mode(self, mode: bool) -> None:
        self.training = mode

    def obs_to_tensor(self, obs):
        return obs, False

    def logits(self, n: int) -> list[float]:
        import rust_shop_state as rs3
        table = self.rw.action_table
        r = rs3.snapshot_of(self.rw.cache).raw
        held = [fbr.card_key(c) for c in r.get("jokers") or []]
        pref = {POP: 10.0, ICE: 9.0, GROS: 5.0}
        out = []
        for i in range(n):
            if i >= len(table):
                out.append(-5.0)
                continue
            t = int(table[i].action_type)
            k = fbr.acquisition_key(r, table[i])
            if k is not None:
                out.append(pref.get(k, 0.0))
            elif t == SELL and self.sell_first and len(held) == 4 and not set(held) & set(pref):
                out.append(20.0)
            else:
                out.append({NEXT: 3.0, SKIP: 1.0, 2: 2.0, 4: 2.0, 0: 2.0, **self.extra}.get(t, 0.0))
        return out

    def get_distribution(self, obs, action_masks=None):
        import torch as th
        from sb3_contrib.common.maskable.distributions import MaskableCategoricalDistribution
        self.calls += 1
        n = len(action_masks)
        dist = MaskableCategoricalDistribution(n)
        dist.proba_distribution(th.tensor([self.logits(n)], dtype=th.float32))
        dist.apply_masking(action_masks)
        return dist


class PrefModel:
    def __init__(self, rw, **kw) -> None:
        self.policy = PrefPolicy(rw, **kw)

    def predict(self, obs, action_masks=None, deterministic=True):
        d = self.policy.get_distribution(obs, action_masks)
        return np.array(int(d.get_actions(deterministic=True)[0])), None


def play(S, arm: str, snap: dict, **kw):
    import rust_scripted_shop as rss
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    env = Install(rw, snap, S)
    ev: list = []
    trace: list = []
    row = rss.play_seed(env, PrefModel(rw, **kw), rss.ShopController(arm), 796971, ev, trace=trace)
    first = [(e["action"], e["key"], e["rule"]) for e in ev if e["ante"] == int(snap["round_resets"]["ante"])]
    first = first[:next((k + 1 for k, e in enumerate(first) if e[0] == "NextRound"), len(first))]
    return row, ev, first, trace


def test_engine_shop_mask_removes_exactly_the_banned_buys(eng):
    import rust_shop_state as rs3
    from balatro_wrappers import RunWrapper, make_base_env
    snap = with_cards(eng, base_shop(), "shop_jokers", [POP, GROS])
    rw = RunWrapper(make_base_env())
    env = Install(rw, snap, eng)
    env.reset(seed=796971)
    r = rs3.snapshot_of(rw.cache).raw
    assert [fbr.card_key(c) for c in r["shop_cards"][:2]] == [POP, GROS]
    table, mask = rw.action_table, env.action_masks()
    d = fbr.apply("shop", r, table, mask)
    buys = {fbr.acquisition_key(r, table[i]): i for i in range(len(table)) if mask[i] and int(table[i].action_type) == BUY}
    assert POP in buys and GROS in buys, buys
    assert d.status == fbr.REMOVED and d.removed == [buys[POP]] and d.mask[buys[GROS]]
    assert (d.mask | np.isin(np.arange(len(mask)), d.removed) == mask).all()


def test_engine_af_changes_a_popcorn_buy_into_the_next_choice(eng):
    snap = with_cards(eng, base_shop(), "shop_jokers", [POP, GROS])
    row_a, _, first_a, _ = play(eng, "A", snap)
    row_f, ev_f, first_f, _ = play(eng, "AF", snap)
    assert first_a[0] == ("BuyCard", POP, "")
    assert first_f[0] == ("BuyCard", GROS, "AF")
    assert row_f["af_changed"] >= 1 and row_f["af_removed"] >= row_f["af_changed"] and row_f["af_invariant_violations"] == 0
    c = row_f["af_changes"][0]
    assert (c["base_key"], c["af_key"], c["ante"]) == (POP, GROS, 5)
    assert not any(e["action"] in ("BuyCard", "PickPackCard") and e["key"] in fbr.KEYS and 4 <= e["ante"] <= 7 for e in ev_f)
    assert "af_changed" not in row_a                      # arm A rows carry no AF fields


def test_engine_ice_cream_is_banned_and_gros_michel_stays_buyable(eng):
    snap = with_cards(eng, base_shop(), "shop_jokers", [ICE, GROS])
    _, _, first_f, _ = play(eng, "AF", snap)
    assert first_f[0] == ("BuyCard", GROS, "AF")
    only_gros = with_cards(eng, base_shop(), "shop_jokers", [GROS])
    _, _, first_g, _ = play(eng, "AF", only_gros)
    assert first_g[0] == ("BuyCard", GROS, "")               # nothing removed: Gros Michel bought as in arm A


@pytest.mark.parametrize("ante,changed", [(3, False), (4, True), (7, True), (8, False)])
def test_engine_ante_boundaries(eng, ante, changed):
    snap = with_cards(eng, base_shop(ante=ante), "shop_jokers", [POP, GROS])
    _, ev_a, first_a, t_a = play(eng, "A", snap)
    row_f, ev_f, first_f, t_f = play(eng, "AF", snap)
    assert (first_f[0] == ("BuyCard", GROS, "AF")) is changed
    if not changed:                                       # out of scope: this shop is played as in arm A
        assert first_f == first_a and first_a[0] == ("BuyCard", POP, "")
    if ante == 8:                                         # and from Ante 8 on, the whole game, step for step
        assert t_f == t_a and ev_f == ev_a and row_f["af_removed"] == 0


def test_engine_prior_sale_is_logged_with_the_changed_buy(eng):
    snap = with_cards(eng, base_shop(dollars=60), "shop_jokers", [POP, GROS])
    row, ev, first, _ = play(eng, "AF", snap, sell_first=True)
    assert first[0][0] == "SellJoker" and first[1] == ("BuyCard", GROS, "AF")
    assert row["af_prior_sales"] == 1
    s = row["af_sales"][0]
    assert s["sold"] == first[0][1] and s["n_jokers"] == 4 and POP in s["offers"].split()


def test_engine_pack_pick_of_popcorn_is_banned(eng):
    """A Buffoon pack added to the stored shop and opened; its two cards replaced by Popcorn and Gros Michel."""
    import canon
    import rust_shop_state as rs3
    from balatro_wrappers import RunWrapper, make_base_env
    g = eng.game_from_snap(copy.deepcopy(base_shop(dollars=60)))
    g.debug_add("p_buffoon_normal_1")
    rw = RunWrapper(make_base_env())
    rw.reset(seed=796971)
    eng.install_game(rw, g)
    r = rs3.snapshot_of(rw.cache).raw
    table, mask = rw.action_table, rw.action_masks()
    opens = [i for i in range(len(table)) if mask[i] and int(table[i].action_type) == OPEN
             and fbr.card_key(r["shop_boosters"][table[i].entity_target]) == "p_buffoon_normal_1"]
    assert opens, "the added Buffoon pack can be opened"
    rw.step(opens[0])
    assert rw._phase() == "pack_opening"                  # noqa: SLF001
    snap = canon.to_json_compatible(rw.cache.game.to_dict())
    snap = json.loads(json.dumps(snap))
    snap = with_cards(eng, snap, "pack_cards", [POP, GROS])
    rw2 = RunWrapper(make_base_env())
    env = Install(rw2, snap, eng)
    env.reset(seed=796971)
    r2 = rs3.snapshot_of(rw2.cache).raw
    table2, mask2 = rw2.action_table, env.action_masks()
    d = fbr.apply("pack_opening", r2, table2, mask2)
    picks = {i: fbr.acquisition_key(r2, table2[i]) for i in range(len(table2)) if mask2[i] and int(table2[i].action_type) == PICK}
    assert set(picks.values()) == {POP, GROS}, picks
    assert d.status == fbr.REMOVED and sorted(d.removed) == sorted(i for i, k in picks.items() if k == POP)
    assert all(d.mask[i] for i, k in picks.items() if k == GROS)
    import rust_scripted_shop as rss
    ev: list = []
    row = rss.play_seed(env, PrefModel(rw2), rss.ShopController("AF"), 796971, ev)
    pick = next(e for e in ev if e["action"] == "PickPackCard")
    assert (pick["key"], pick["rule"]) == (GROS, "AF") and row["af_changes"][0]["phase"] == "pack_opening"


# ------------------------------------------------------------------------------------------------ 3. trained model
MODELS = [ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip"]        # the pass's model only


@pytest.fixture(scope="module")
def trained():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    path = next((p for p in MODELS if p.exists()), None)
    if path is None:
        pytest.skip("no shop04c_s1 model in runs/")
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(path), device="cpu")
    assert getattr(model.policy, "sell_rule", None) is None, "shop04c_s1 carries a sell rule: greedy_pair would refuse it"
    return model, agent_row("shop04c_s1")[1]


def test_greedy_pair_equals_two_predicts_on_real_states_without_side_effects(trained):
    import random

    import torch as th
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    model, flags = trained
    env = make_env(**flags)
    rw = run_wrapper_of(env)
    checked = differ = 0
    for seed in (796981, 796982, 796983):
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            mask = env.action_masks()
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            legal = np.flatnonzero(mask)
            eff = mask.copy()
            if len(legal) >= 2:                              # remove the greedy choice: the pair must differ
                eff[a] = False
            th_state, np_state, py_state = th.random.get_rng_state().clone(), np.random.get_state(), random.getstate()
            pair = fbr.greedy_pair(model, obs, mask, eff)
            assert th.equal(th.random.get_rng_state(), th_state) and random.getstate() == py_state
            assert np.random.get_state()[1].tolist() == np_state[1].tolist()
            assert not model.policy.training
            expect = (a, int(model.predict(obs, action_masks=eff, deterministic=True)[0]))
            assert pair == expect, (seed, rw._phase(), pair, expect)   # noqa: SLF001
            checked += 1
            differ += int(pair[0] != pair[1])
            obs, _, term, trunc, _ = env.step(a)
            done = term or trunc
    assert checked > 100 and differ > 50


def test_greedy_pair_breaks_ties_exactly_as_predict():
    """Sol plan r2.4 (tie handling): equal logits everywhere and in blocks; the pair equals two predict calls."""
    pytest.importorskip("sb3_contrib")
    import torch as th
    from sb3_contrib.common.maskable.distributions import MaskableCategoricalDistribution

    class Flat:
        sell_rule, training = None, True

        def __init__(self, logits):
            self.l = logits

        def set_training_mode(self, m):
            self.training = m

        def obs_to_tensor(self, obs):
            return obs, False

        def get_distribution(self, obs, action_masks=None):
            d = MaskableCategoricalDistribution(len(self.l))
            d.proba_distribution(th.tensor([self.l], dtype=th.float32))
            d.apply_masking(action_masks)
            return d

    def predict(pol, m):
        return int(pol.get_distribution(None, m).get_actions(deterministic=True)[0])

    rng = np.random.default_rng(0)
    for logits in ([0.0] * 8, [1.0, 1.0, 0.0, 1.0, 2.0, 2.0, 0.0, 2.0], [-1e8 + 1, 3.0, 3.0, 3.0, -2.0, 3.0, 0.0, 0.0]):
        pol = Flat(logits)
        for _ in range(50):
            base = rng.random(8) < 0.7
            base[rng.integers(8)] = True
            eff = base & (rng.random(8) < 0.6)
            if not eff.any():
                eff = base.copy()
            assert fbr.greedy_pair(NS(policy=pol), None, base, eff) == (predict(pol, base), predict(pol, eff))


# ------------------------------------------------------------------------------------------------ Sol code r1.1
def test_target_key_areas_equal_the_event_log_areas():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    import rust_scripted_shop as rss
    from jackdaw.env import ActionType
    assert {int(ActionType[n].value): a for n, a in rss.TARGET_LIST.items()} == fbr.TARGET_AREA


def test_changed_log_names_the_key_of_a_non_acquisition_replacement():
    r = {**raw(), "jokers": [card("j_egg"), card("j_joker")], "shop_boosters": [card("p_buffoon_normal_1")],
         "shop_vouchers": [card("v_overstock_norm")], "consumables": [card("c_mars")]}
    table = SHOP_TABLE + [fa(13, 0), fa(12, 0), fa(10, 0), fa(SELL, 1)]
    d = fbr.apply("shop", r, table, np.ones(len(table), dtype=bool))
    t = fbr.Tracker()
    t.observe("shop")
    for a_eff, key in ((6, "p_buffoon_normal_1"), (7, "v_overstock_norm"), (8, "c_mars"), (9, "j_joker"), (5, "")):
        t.decided(d, 7, a_eff, "shop", r, table, a_base=0, a_eff=a_eff)
        assert (t.changes[-1]["af_key"], t.changes[-1]["base_key"]) == (key, POP)


@pytest.mark.parametrize("pref,atype", [(SELL, SELL), (OPEN, OPEN)])
def test_engine_replacement_by_a_sale_or_a_pack_keeps_its_key(eng, pref, atype):
    """Popcorn and Ice Cream both banned; the next preference is selling a held joker or opening a pack."""
    import rust_shop_state as rs3
    snap = with_cards(eng, base_shop(dollars=60), "shop_jokers", [POP, ICE])
    row, ev, first, _ = play(eng, "AF", snap, extra={pref: 4.0})
    c = row["af_changes"][0]
    assert c["base_key"] in fbr.KEYS and c["af_type"] == atype and c["af_key"], c
    assert first[0][2] == "AF" and first[0][1] == c["af_key"]          # events.csv names the same card
