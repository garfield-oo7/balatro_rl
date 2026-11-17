"""shop07 arm LH, acceptance LH0 (scripts/lookahead_hand_rule.py; notes/decisions/shop07_plan.md section 5; Sol plan
r2.6, r3.4): isolation, previews independent of the live future, no hidden information (deck order, face-down
identities) at the search input and the scoring path with legal hand indices preserved, deterministic seeding from
(deal, k), the scoring module's RNG mode restored, Antes 1-4 equal to arm A, and a shadow LH (searched, never used)
playing arm A's game. Game seeds 797xxx only (never the panel, never the pilot deals 900000-900019).
"""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
import lookahead_hand_rule as lhr  # noqa: E402


# ------------------------------------------------------------------------------------------------ pure
def test_view_replaces_face_down_cards_by_the_placeholder_and_sorts_the_deck():
    def c(sid, rank, suit, facing="front", center="c_base", forced=None):
        return {"sort_id": sid, "base": {"id": rank, "suit": suit}, "center": center, "seal": None, "edition": None,
                "facing": facing, "ability": {"forced_selection": forced}}
    d = {"areas": {"hand": [c(1, 5, "Hearts"), c(2, 9, "Spades", "back", "m_gold", True), c(3, 2, "Clubs")],
                   "deck": [c(4, 14, "Hearts"), c(5, 2, "Spades"), c(6, 2, "Clubs", center="m_steel")]}}
    v, n_down = lhr.player_view(d)
    assert n_down == 1 and [x["sort_id"] for x in v["areas"]["hand"]] == [1, 2, 3]
    p = v["areas"]["hand"][1]
    assert p == {**lhr.PLACEHOLDER, "sort_id": 2, "ability": {**lhr.PLACEHOLDER["ability"], "forced_selection": True}}
    assert [x["sort_id"] for x in v["areas"]["deck"]] == [6, 5, 4]       # rank, then suit, then the rest
    v2, _ = lhr.player_view({"areas": {"hand": d["areas"]["hand"], "deck": list(reversed(d["areas"]["deck"]))}})
    assert v2["areas"]["deck"] == v["areas"]["deck"]
    assert d["areas"]["hand"][1]["center"] == "m_gold"                   # input unchanged


def test_placeholder_refuses_unknown_card_fields():
    with pytest.raises(ValueError):
        lhr.placeholder({"sort_id": 1, "facing": "back", "secret": 3})


def test_routing_only_ante_5_plays_and_discards():
    d = lambda a: {"round_resets": {"ante": a}}  # noqa: E731
    assert lhr.LookaheadHand.routed("selecting_hand", d(5), 0) and lhr.LookaheadHand.routed("selecting_hand", d(8), 1)
    assert not lhr.LookaheadHand.routed("selecting_hand", d(4), 0)
    assert not lhr.LookaheadHand.routed("selecting_hand", d(6), 11) and not lhr.LookaheadHand.routed("selecting_hand", d(6), 9)
    assert not lhr.LookaheadHand.routed("shop", d(6), 0)


def test_seed_base_is_unique_per_deal_and_call():
    assert len({lhr.seed_base(d, k) for d in (100000, 100001, 900019) for k in range(200)}) == 600


# ------------------------------------------------------------------------------------------------ engine states
@pytest.fixture(scope="module")
def S():
    import test_rs_support as S
    return S


def base_round(seed=797201, jokers=("j_misprint", "j_joker"), lucky=True):
    """A round state (Small Blind, Ante 1) with a random joker (Misprint) and Lucky cards in hand, so the previews'
    random streams matter; returned as a snapshot dict."""
    import rust_score as rs
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    rw.reset(seed=seed)
    rw.step(next(i for i, fa in enumerate(rw.action_table) if int(fa.action_type) == 2))
    g = rw.cache.game.clone()
    for k in jokers:
        g.debug_add(k)
    if lucky:
        g.debug_add("H_A", enhancement="m_lucky")
        g.debug_add("S_A", enhancement="m_lucky")
    d = rs.game_to_dict(g)
    d["blind"]["chips"] = 20000                      # out of reach of one play: the search (draws, discards) runs
    return d


def install(S, snap, seed=797201):
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, snap, S)
    env.reset(seed=seed)
    return env, rw


def choice(S, snap, deal=797201, k=0):
    import rust_scripted_shop as rss
    import rust_shop_state as rs3
    env, rw = install(S, snap)
    lh = lhr.LookaheadHand()
    lh.start(deal)
    lh.k = k
    iso = rss.isolation_state(rw)
    d = rs3.snapshot_of(rw.cache).d
    a = lh.choose(rw, d, rw.action_table, env.action_masks())
    assert rss.isolation_state(rw) == iso, "the lookahead changed the live game or a generator"
    fa = rw.action_table[a]
    return a, (int(fa.action_type), tuple(fa.card_target)), lh


@pytest.fixture(scope="module")
def snap0():
    return base_round()


@pytest.fixture(scope="module")
def ref(S, snap0):
    return choice(S, snap0)


def test_lookahead_searches_and_leaves_everything_alone(S, snap0, ref, monkeypatch):
    a, act, lh = ref
    assert a is not None and act[0] in (lhr.PLAY, lhr.DISCARD) and lh.k == 1
    import rust_baselines as rb
    draws = []
    real = rb.Lookahead.draw                                 # HonestLookahead inherits it
    monkeypatch.setattr(rb.Lookahead, "draw", lambda self, deck, k: draws.append(k) or real(self, deck, k))
    assert choice(S, snap0)[1] == act and len(draws) > 50     # the search ran (hypothetical draws), same answer


def test_rng_mode_and_counter_restored(S, snap0):
    import rust_score as rs
    mode, counter = rs.rng_mode(), rs._nopeek_seeds  # noqa: SLF001
    choice(S, snap0)
    assert rs.rng_mode() == mode and rs._nopeek_seeds is counter  # noqa: SLF001


def test_live_future_rolls_do_not_change_the_choice(S, snap0, ref):
    """The live game's random streams (Misprint, Lucky cards, draws) replaced by another seed's: same choice."""
    import rust_score as rs
    snap = copy.deepcopy(snap0)
    rng = rs.fresh_rng("SOME_OTHER_FUTURE")
    snap["rng"] = rng
    snap["run"]["seed"] = rng["seed"]
    assert choice(S, snap)[1] == ref[1]


def drawn(S, snap, monkeypatch):
    """(choice, the sort ids of every hypothetical draw in order)."""
    import rust_baselines as rb
    seen = []
    real = rb.Lookahead.draw

    def draw(self, deck, k):
        out = real(self, deck, k)
        seen.append(tuple(int(c.sort_id) for c in out[0]))
        return out
    monkeypatch.setattr(rb.Lookahead, "draw", draw)
    got = choice(S, snap)[1]
    monkeypatch.undo()
    return got, seen


def test_deck_order_does_not_change_the_draws_or_the_choice(S, snap0, ref, monkeypatch):
    c0, d0 = drawn(S, snap0, monkeypatch)
    assert c0 == ref[1] and len(d0) > 50
    shuffled = []
    for shuffle_seed in (1, 2):
        snap = copy.deepcopy(snap0)
        random.Random(shuffle_seed).shuffle(snap["areas"]["deck"])
        shuffled.append(snap)
        c, d = drawn(S, snap, monkeypatch)
        assert c == c0 and d == d0, shuffle_seed      # the same hypothetical cards, in the same order
    # negative control: without the canonical order the same draws take other cards
    monkeypatch.setattr(lhr, "canonical_key", lambda c: 0)        # a constant key: sorted() keeps the live order
    _, d_ctl = drawn(S, shuffled[0], monkeypatch)
    assert d_ctl != d0


def face_down(snap, idx):
    s = copy.deepcopy(snap)
    for i in idx:
        s["areas"]["hand"][i]["facing"] = "back"
    return s


def other_identities(snap, idx, j):
    """`snap` with the face-down cards at `idx` given other hidden identities (deck cards' from position j on); the
    deck, the face-up cards, the hand indices, the forced flag and the table stay the same."""
    s = copy.deepcopy(snap)
    hand, deck = s["areas"]["hand"], s["areas"]["deck"]
    for n, i in enumerate(idx):
        keep = {k: hand[i][k] for k in ("sort_id", "facing")}
        forced = hand[i]["ability"].get("forced_selection")
        hand[i] = {**copy.deepcopy(deck[j + n]), **keep}
        hand[i]["ability"]["forced_selection"] = forced
    return s


@pytest.mark.parametrize("idx", [(0, 1), "all"])
def test_face_down_identities_do_not_change_the_choice(S, snap0, idx):
    """Some or all hand cards face down; their hidden identities replaced by others': the same action, always one of
    the lookahead's own (no fallback)."""
    idx = tuple(range(len(snap0["areas"]["hand"]))) if idx == "all" else idx
    base = face_down(snap0, idx)
    a0, act0, lh = choice(S, base)
    assert act0[0] in (lhr.PLAY, lhr.DISCARD) and lh.n_face_down == len(idx)
    for j in (0, 9):
        assert choice(S, other_identities(base, idx, j))[1] == act0, j


def bell(snap, forced):
    """`snap` under Cerulean Bell with hand card `forced` raised (forced_selection)."""
    s = copy.deepcopy(snap)
    s["blind"]["key"] = "bl_final_bell"
    for c in s["areas"]["hand"]:
        c["ability"]["forced_selection"] = None
    s["areas"]["hand"][forced]["ability"]["forced_selection"] = True
    return s


def test_forced_face_down_card_is_played_and_identity_free(S, snap0):
    base = face_down(bell(snap0, 1), (1, 2))
    env, rw = install(S, base)
    assert rw.forced_card_index() == 1
    a0, act0, _ = choice(S, base)
    assert 1 in act0[1]                                   # the forced card is in the lookahead's action
    for j in (0, 9):
        assert choice(S, other_identities(base, (1, 2), j))[1] == act0, j


def executed(S, snap):
    """The action `play_seed` (arm LH) executes at the installed Ante 5 decision: one step (the base env's cap is 1),
    the network replaced by a preference policy that plays."""
    import rust_scripted_shop as rss
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    s = copy.deepcopy(snap)
    s["round_resets"]["ante"] = 5
    rw = RunWrapper(make_base_env(max_steps=1))
    env = t6.Install(rw, s, S)
    trace = []
    row = rss.play_seed(env, t6.PrefModel(rw), rss.ShopController("LH"), 797201, trace=trace)
    assert row["lh_replaced"] == 1 and row["steps"] == 1
    fa = row["lh_log"][0]
    return fa["lh_type"], fa["lh_targets"], trace[0][1]


@pytest.mark.parametrize("case", ["all_down", "forced_down"])
def test_executed_action_is_identity_free_through_play_seed(S, snap0, case):
    """Sol code r1.1: the action play_seed executes under LH, with every card face down or a face-down forced card,
    is the same whatever the face-down cards hide."""
    if case == "all_down":
        idx = tuple(range(len(snap0["areas"]["hand"])))
        base = face_down(snap0, idx)
    else:
        idx = (1, 2)
        base = face_down(bell(snap0, 1), idx)
    e0 = executed(S, base)
    for j in (0, 9):
        assert executed(S, other_identities(base, idx, j)) == e0, j


def test_seeding_depends_on_deal_and_k_only(S, snap0, ref):
    """Calls on other states first, then the reference state at k = 0 again: the same choice (the counter restarts
    from (deal, k), the draws from default_rng([deal, k]))."""
    import rust_scripted_shop as rss
    import rust_shop_state as rs3
    other = base_round(seed=797202)
    env, rw = install(S, other)
    lh = lhr.LookaheadHand()
    lh.start(797201)
    for _ in range(2):
        lh.choose(rw, rs3.snapshot_of(rw.cache).d, rw.action_table, env.action_masks())
    env2, rw2 = install(S, snap0)
    lh.k = 0
    a = lh.choose(rw2, rs3.snapshot_of(rw2.cache).d, rw2.action_table, env2.action_masks())
    fa = rw2.action_table[a]
    assert (int(fa.action_type), tuple(fa.card_target)) == ref[1]
    assert rss  # imported for isolation_state in choice()


def test_note_logs_replacements():
    from types import SimpleNamespace as NS
    lh = lhr.LookaheadHand()
    lh.start(1)
    lh.n_face_down, lh.seeds_used = 2, 77
    table = [NS(action_type=0, card_target=(0, 1)), NS(action_type=1, card_target=(2,))]
    d = {"round_resets": {"ante": 5}, "blind": {"key": "bl_small", "chips": 900}, "game": {"chips": 100},
         "current_round": {"hands_left": 3, "discards_left": 2}, "areas": {"hand": [{}] * 8}}
    lh.note(1, 10, 0, d, table, 0, 1, 0.5)
    lh.note(1, 11, 1, d, table, 0, 0, 0.0)
    assert lh.row_fields() == {"lh_decisions": 2, "lh_replaced": 2, "lh_changed": 1, "lh_face_down": 2}
    assert set(lh.log[0]) == set(lhr.DECISION_COLUMNS) and lh.log[0]["need"] == 800 and lh.log[0]["seeds"] == 77


# ------------------------------------------------------------------------------------------------ model games
MODEL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip"


@pytest.fixture(scope="module")
def trained():
    if not MODEL.exists():
        pytest.skip("no shop04c_s1 model in runs/")
    import rust_shop_panel as panel
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(MODEL), device="cpu"), panel.agent_row("shop04c_s1")[1]


class Recording:
    """The model, remembering its last greedy action (the shadow test's network choice)."""

    def __init__(self, model) -> None:
        self.model, self.last = model, None

    def predict(self, obs, action_masks=None, deterministic=True):
        out = self.model.predict(obs, action_masks=action_masks, deterministic=deterministic)
        self.last = int(out[0])
        return out


def play(trained, arm, seed, model=None):
    import rust_scripted_shop as rss
    from test_shop07_ao import stack
    m, flags = trained
    env, rec = stack(flags)
    trace = []
    row = rss.play_seed(env, model or m, rss.ShopController(arm), seed, trace=trace)
    return row, trace


LATE_DEAL = 797013                                   # reaches Ante 5 under arm A (checked by the test)


def test_antes_1_to_4_equal_arm_a_and_a_shadow_lh_plays_arm_as_game(trained, monkeypatch):
    a, tr_a = play(trained, "A", LATE_DEAL)
    assert a["ante"] >= 5, "pick a deal that reaches Ante 5"
    real = lhr.LookaheadHand.choose
    net = Recording(trained[0])
    calls = []

    def shadow(self, rw, d, table, mask):
        calls.append(real(self, rw, d, table, mask))   # the full search runs; the network's own choice is returned
        return net.last
    monkeypatch.setattr(lhr.LookaheadHand, "choose", shadow)
    s, tr_s = play(trained, "LH", LATE_DEAL, model=net)
    assert calls and tr_s == tr_a and s["blinds"] == a["blinds"] and s["lh_changed"] == 0
    monkeypatch.undo()
    lh, tr_l = play(trained, "LH", LATE_DEAL)
    first = lh["lh_log"][0]["step"] if lh["lh_log"] else len(tr_l)
    assert tr_l[:first] == tr_a[:first]               # identical up to the first replaced decision (Antes 1-4 included)
    assert lh["lh_decisions"] == lh["lh_replaced"] > 0 and lh["masked_taken"] == 0 and lh["agent_steps"] == lh["steps"]


def test_rng_context_restores_after_an_exception():
    import rust_score as rs
    mode, counter = rs.rng_mode(), rs._nopeek_seeds  # noqa: SLF001
    with pytest.raises(RuntimeError):
        with rs.rng_context("independent", 5) as used:
            assert rs.take_seed() == "NOPEEK5"
            raise RuntimeError("x")
    assert used["used"] == 1 and rs.rng_mode() == mode and rs._nopeek_seeds is counter  # noqa: SLF001


def test_seed_span_is_respected(ref):
    _, _, lh = ref
    assert 0 < lh.seeds_used < lhr.SEED_SPAN
