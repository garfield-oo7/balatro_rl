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
def test_canonical_view_sorts_the_deck_and_drops_face_down_cards():
    def c(sid, rank, suit, facing="front", center="c_base"):
        return {"sort_id": sid, "base": {"id": rank, "suit": suit}, "center": center, "seal": None, "edition": None,
                "facing": facing}
    d = {"areas": {"hand": [c(1, 5, "Hearts"), c(2, 9, "Spades", "back"), c(3, 2, "Clubs")],
                   "deck": [c(4, 14, "Hearts"), c(5, 2, "Spades"), c(6, 2, "Clubs", center="m_steel")]}}
    v, visible = lhr.player_view(d)
    assert visible == [0, 2] and [x["sort_id"] for x in v["areas"]["hand"]] == [1, 3]
    assert [x["sort_id"] for x in v["areas"]["deck"]] == [6, 5, 4]       # rank, then suit, then the rest
    v2, _ = lhr.player_view({"areas": {"hand": d["areas"]["hand"], "deck": list(reversed(d["areas"]["deck"]))}})
    assert v2["areas"]["deck"] == v["areas"]["deck"]
    assert len(d["areas"]["hand"]) == 3                                   # input unchanged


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
    fa = rw.action_table[a] if a is not None else None
    return a, (int(fa.action_type), tuple(fa.card_target)) if fa is not None else None, lh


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


def test_face_down_identities_do_not_change_the_choice(S, snap0):
    """Two hand cards face down; their hidden identities replaced by other cards' (the deck, the face-up cards, the
    hand indices and the table stay the same): same choice, and no face-down card is in the lookahead's action."""
    base = face_down(snap0, (0, 1))
    a0, act0, _ = choice(S, base)
    assert act0 is not None and not {0, 1} & set(act0[1])
    for j in (0, 5, 17):
        s = copy.deepcopy(base)
        hand, deck = s["areas"]["hand"], s["areas"]["deck"]
        for i in (0, 1):
            keep = {k: hand[i][k] for k in ("sort_id", "facing")}
            hand[i] = {**copy.deepcopy(deck[j + i]), **keep}     # another identity, the deck untouched
        assert choice(S, s)[1] == act0, j


def test_all_face_down_keeps_the_networks_choice(S, snap0):
    s = face_down(snap0, range(len(snap0["areas"]["hand"])))
    a, act, lh = choice(S, s)
    assert a is None and lh.counts["no_visible"] == 1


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
    table = [NS(action_type=0, card_target=(0, 1)), NS(action_type=1, card_target=(2,))]
    d = {"round_resets": {"ante": 5}, "blind": {"key": "bl_small", "chips": 900}, "game": {"chips": 100},
         "current_round": {"hands_left": 3, "discards_left": 2}, "areas": {"hand": [{}] * 8}}
    lh.note(1, 10, 0, d, table, 0, 1, 8, 0.5)
    lh.note(1, 11, 1, d, table, 0, None, 0, 0.0)
    assert lh.row_fields() == {"lh_decisions": 2, "lh_replaced": 1, "lh_changed": 1, "lh_no_visible": 0}
    assert set(lh.log[0]) == set(lhr.DECISION_COLUMNS) and lh.log[0]["need"] == 800


# ------------------------------------------------------------------------------------------------ model games
MODEL = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip"


@pytest.fixture(scope="module")
def trained():
    if not MODEL.exists():
        pytest.skip("no shop04c_s1 model in runs/")
    import rust_shop_panel as panel
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(MODEL), device="cpu"), panel.agent_row("shop04c_s1")[1]


def play(trained, arm, seed):
    import rust_scripted_shop as rss
    from test_shop07_ao import stack
    model, flags = trained
    env, rec = stack(flags)
    trace = []
    row = rss.play_seed(env, model, rss.ShopController(arm), seed, trace=trace)
    return row, trace


LATE_DEAL = 797013                                   # reaches Ante 5 under arm A (checked by the test)


def test_antes_1_to_4_equal_arm_a_and_a_shadow_lh_plays_arm_as_game(trained, monkeypatch):
    a, tr_a = play(trained, "A", LATE_DEAL)
    assert a["ante"] >= 5, "pick a deal that reaches Ante 5"
    real = lhr.LookaheadHand.choose
    calls = []

    def shadow(self, rw, d, table, mask):
        calls.append(real(self, rw, d, table, mask))   # the full search runs, its answer is dropped
        return None
    monkeypatch.setattr(lhr.LookaheadHand, "choose", shadow)
    s, tr_s = play(trained, "LH", LATE_DEAL)
    assert calls and tr_s == tr_a and s["blinds"] == a["blinds"] and s["lh_replaced"] == 0
    monkeypatch.undo()
    lh, tr_l = play(trained, "LH", LATE_DEAL)
    first = lh["lh_log"][0]["step"] if lh["lh_log"] else len(tr_l)
    assert tr_l[:first] == tr_a[:first]               # identical up to the first replaced decision (Antes 1-4 included)
    assert lh["lh_decisions"] >= lh["lh_replaced"] > 0 and lh["masked_taken"] == 0 and lh["agent_steps"] == lh["steps"]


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
