"""Stage 3 step 8 (plan_draft step 8): greedy, greedy-discard and menu-argmax on jackdaw 0.2.3 against 42404f6's
decisions, and the plain evaluator against 42404f6's `evaluate_hand`.

Data: players_py.py (42404f6, frozen baselines.py unedited, read-only hooks):
- `cli_greedy` (793101-793130, 3 chunks), `cli_greedy-discard` (793201-793230), `cli_menu-argmax` (793301-793310):
  the baselines CLI path (`play_seeds`), every hand decision with its node trace (one `best_play` per greedy decision:
  every offered play's score) and the decision;
- `cli_greedy-discard_evalfix` (793501-793510): greedy-discard with Splash, Four Fingers, Shortcut and Smeared held
  from the first blind and ten deck cards made Stone, Wild, and Wild + debuffed (the plain evaluator must ignore the
  jokers, as 42404f6's `evaluate_hand(played)` with no jokers did);
- `evals` in every hand record of every tag: 42404f6's `evaluate_hand(played)` on every PlayHand combo of the table;
- `evalfix` (one numpy generator, seed 793900): 5,000 synthetic 1-5 card hands with Stone, Wild, debuffed Wild and
  debuffed cards, and 42404f6's answer.
The ported behaviour tests of tests/test_baselines.py (panel seeds 100000-100004 there) are re-seeded at 793701-793705
and played natively on Rust.
"""
from __future__ import annotations

import collections
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_players_support as P  # noqa: E402

import canon  # noqa: E402  (test_rs_support put it on sys.path)
import rust_baselines as RB  # noqa: E402
import rust_shop_state as ss  # noqa: E402
from jackdaw.env.action_space import ActionType  # noqa: E402

DECISION_TAGS = ("cli_greedy", "cli_greedy-discard", "cli_greedy-discard_evalfix", "cli_menu-argmax")
EVAL_TAGS = ("look", "cli_greedy", "cli_greedy-discard", "cli_greedy-discard_evalfix", "cli_menu-argmax",
             "cli_lookahead", "shop_plain")


def _answer(cards) -> tuple[str, list[int]]:
    ev = RB.evaluate_hand(cards)
    pos = {id(c): k for k, c in enumerate(cards)}
    return ev.detected_hand, [pos[id(c)] for c in ev.scoring_cards]


def test_plain_evaluator_on_the_synthetic_hands():
    recs = [r for p in P.games("evalfix") for r in P.lines(p)]
    n, bad, kinds = 0, [], collections.Counter()
    for r in recs:
        cards = [ss.card(canon.from_json_compatible(d)) for d in r["cards"]]
        got = _answer(cards)
        n += 1
        kinds[r["detected"]] += 1
        kinds["with_stone"] += any(c.ability.get("effect") == "Stone Card" for c in cards)
        kinds["with_wild"] += any(c.ability.get("name") == "Wild Card" for c in cards)
        if got != (r["detected"], r["scoring"]):
            bad.append((r["k"], got, r["detected"], r["scoring"]))
    print(f"\nsynthetic hands: {n}, {dict(kinds)}")
    assert n >= 5000 and kinds["with_stone"] > 100 and kinds["with_wild"] > 100
    assert not bad, bad[:5]


def test_plain_evaluator_on_every_played_combo_of_the_records():
    """Every PlayHand combo of every recorded hand decision: the snapshot's hand (dict view, no Rust game needed)."""
    n, states, bad = 0, 0, []
    held = collections.Counter()
    for tag in EVAL_TAGS:
        for path in P.games(tag):
            for r in P.lines(path):
                if r["kind"] != "hand":
                    continue
                states += 1
                raw = ss.ShopSnapshot(canon.from_json_compatible(r["snap"])).raw
                hand = raw["hand"]
                for k in ("j_splash", "j_four_fingers", "j_shortcut", "j_smeared"):
                    held[k] += any(j.center_key == k for j in raw["jokers"])
                for combo, detected, scoring in r["evals"]:
                    n += 1
                    got = _answer([hand[i] for i in combo])
                    if got != (detected, scoring):
                        bad.append((tag, path.name, r["step"], combo, got, detected, scoring))
    print(f"\nplayed combos: {n} on {states} states; states holding a detection joker: {dict(held)}")
    assert n > 10_000 and all(held[k] > 0 for k in held)
    assert not bad, bad[:5]


def test_plain_evaluator_controls_fail():
    """(a) Stone cards keep their rank (no get_id -1), (b) Wild cards not matching every suit, (c) no Stone pures:
    each changes some synthetic answer."""
    recs = [r for p in P.games("evalfix") for r in P.lines(p)]
    real_id, real_suit, real_eval = RB._get_id, RB._flush_suit, RB.evaluate_hand  # noqa: SLF001

    def count() -> int:
        return sum(_answer([ss.card(canon.from_json_compatible(d)) for d in r["cards"]]) != (r["detected"], r["scoring"])
                   for r in recs)
    try:
        RB._get_id = lambda c: 0 if c.base is None else int(c.base.id)  # noqa: SLF001
        a = count()
        RB._get_id = real_id  # noqa: SLF001
        RB._flush_suit = lambda c, s: c.base is not None and str(c.base.suit) == s  # noqa: SLF001
        b = count()
        RB._flush_suit = real_suit  # noqa: SLF001

        def no_pures(played):
            res = RB.evaluate_poker_hand(played)
            for ht in RB.HAND_TYPE_ORDER:
                if res[ht]:
                    order = {id(c): i for i, c in enumerate(played)}
                    return RB.HandEval(ht, sorted(res[ht][0], key=lambda c: order[id(c)]), played)
            return RB.HandEval("NULL", [], played)
        RB.evaluate_hand = no_pures
        c = count()
    finally:
        RB._get_id, RB._flush_suit, RB.evaluate_hand = real_id, real_suit, real_eval  # noqa: SLF001
    print(f"\ncontrols: stone rank {a}, wild suit {b}, no pures {c}")
    assert a > 0 and b > 0 and c > 0


@pytest.mark.parametrize("tag", DECISION_TAGS)
def test_scripted_player_decisions_equal_42404f6(tag):
    """Every hand decision: the same trace (for greedy and greedy-discard one best_play over the offered plays, every
    score; menu-argmax none) and the same action index."""
    rw = P.new_env()
    n, bad = collections.Counter(), []
    for path in P.games(tag):
        for rec in P.hand_records(path, rw, n):
            tr = P.Tracer()
            a, _ = P.replay_hand(rw, rec, 6, 2, tr)
            d = P.first_diff(P.record_events(path, rec), tr.events())
            n["decisions"] += 1
            t = rec["table"][rec["decision"]]
            n["discards"] += int(t[0] == int(ActionType.Discard))
            n["forced"] += int(rec["forced"] is not None)
            if d is not None or a != rec["decision"]:
                bad.append((path.name, rec["step"], a, rec["decision"], None if d is None else (d[0], str(d[1])[:160], str(d[2])[:160])))
    print(f"\n{tag}: {dict(n)}")
    assert n["decisions"] > 0
    if tag.startswith("cli_greedy-discard"):
        assert n["discards"] > 0
    assert not bad, bad[:5]


def test_greedy_decisions_control_fails():
    """A greedy player that takes the second-best offered play differs on the recorded decisions."""
    rw = P.new_env()
    real = RB.best_play

    def second(live, hand, combos):
        scores = RB.score_combos(live, hand, combos)
        order = sorted(range(len(combos)), key=lambda i: -scores[i])
        i = order[1] if len(order) > 1 else order[0]
        return combos[i], scores[i]
    RB.best_play = second
    try:
        differ = 0
        for path in P.games("cli_greedy")[:5]:
            for rec in P.hand_records(path, rw):
                a, _ = P.replay_hand(rw, rec)
                differ += int(a != rec["decision"])
    finally:
        RB.best_play = real
    assert differ > 0


# ------------------------------------------------------------------------------------------------ ported behaviour
def _hand_state(seed: int):
    env = P.new_env()
    env.reset(seed=seed)
    table = env.action_table
    env.step(next(i for i, a in enumerate(table) if a.action_type == ActionType.SelectBlind))
    return env, RB.HandState(env.cache)


def test_structural_combos_contain_the_best_play_without_jokers():
    """test_baselines.py's first test, re-seeded (793701-793705, played natively on Rust)."""
    for seed in range(793701, 793706):
        env, st = _hand_state(seed)
        hand = st.hand
        _, s_all = RB.best_play(env.cache, hand, RB.all_combos(len(hand)))
        _, s_struct = RB.best_play(env.cache, hand, RB.structural_combos(hand))
        assert s_struct == s_all, (seed, s_struct, s_all)
        assert len(RB.structural_combos(hand)) < 40


def test_keep_sets_discard_between_one_and_five_cards():
    """test_baselines.py's second test, re-seeded (793702)."""
    env, st = _hand_state(793702)
    hand = st.hand
    best, _ = RB.best_play(env.cache, hand, RB.structural_combos(hand))
    for keep in RB.keep_sets(hand, best):
        assert 1 <= len(hand) - len(keep) <= 5
        assert all(0 <= i < len(hand) for i in keep)
