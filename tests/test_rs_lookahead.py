"""Stage 3 step 8 (plan_draft step 8; plan section 3, lookahead row): the lookahead on jackdaw 0.2.3 against the 2.2
node records, node for node.

Data: players_py.py (42404f6, frozen baselines.py and lookahead_shop_panel.py unedited, read-only hooks):
- `look`: `ScriptedHandModel("lookahead")` (draws 8, depth 2, `default_rng(seed)` per game) + shop C, 793001-793004;
- `cli_lookahead`: the baselines CLI path (draws 6, depth 2, `ScriptedPlayer(seed=chunk[0])` once per worker chunk,
  2 workers), 793401-793406;
- `look_nodefix`: `look` with Blue Joker held and the deck cut before one searched decision per game, 793051-793056
  (node hands shorter than the live hand; `rust_baselines.SHORT_NODE_FIX`).
Per hand decision: the converted state (with next_action), the table, the lookahead's RNG state before the decision,
and the node trace (players_py.py docstring): every `hand_action`, `best_play` (hand, every combo and its score, the
pick), `draw` (deck length, k, the indices), `value` / `greedy_playout` / `options` (hand, local deck, hands_left,
discards_left, need, depth, the values), `keep_sets`, the chosen index.

Rust side: the state installed into a RunWrapper (Stage 1 test-only `install_game`), the compat table checked equal to
42404f6's, the player's generator set to the recorded state, `rust_baselines.ScriptedPlayer.act()` traced by
`test_rs_players_support.Tracer` (wrappers that call the real functions). Equal means the whole event list equal: the
same nodes in the same order, every score, every draw, every value, the same decision and `last_options`.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_players_support as P  # noqa: E402

import rust_baselines as RB  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_shop_state as ss  # noqa: E402

NAMES = {1: "hand_action", 2: "best_play", 3: "draw", 4: "value", 6: "greedy_playout", 8: "options", 10: "keep_sets"}


def _hand_records(tag, rw=None, n=None):
    rw = rw or P.new_env()
    for path in P.games(tag):
        for rec in P.hand_records(path, rw, n):
            yield path, rec


def _short_nodes(py: list) -> int:
    """best_play nodes whose hand is shorter than the decision's live hand (the local deck ran dry)."""
    live = py[0][1][5]                       # H: kind, need, hands_left, discards_left, forced, nh, ...
    return sum(1 for code, payload, _ in py if code == 2 and payload[0] < live)


def _run(tag: str, draws: int) -> tuple[collections.Counter, list]:
    rw = P.new_env()
    n, bad = collections.Counter(), []
    for path, rec in _hand_records(tag, rw, n):
        tr = P.Tracer()
        a, p = P.replay_hand(rw, rec, draws, 2, tr)
        py, rs_ev = P.record_events(path, rec), tr.events()
        d = P.first_diff(py, rs_ev)
        lo = None if p.last_options is None else [[k, list(map(int, t)), float(v)] for (k, t), v in p.last_options]
        n["decisions"] += 1
        n["searched"] += int(rec["last_options"] is not None)
        for code, payload, _ in py:
            if code in NAMES:
                n[NAMES[code]] += 1
            if code == 2:
                n["combos"] += payload[payload[0] + 1]
        n["short_nodes"] += _short_nodes(py)
        if d is not None or a != rec["decision"] or lo != rec["last_options"]:
            bad.append((path.name, rec["step"], None if d is None else d[0],
                        None if d is None else (str(d[1])[:200], str(d[2])[:200]), a, rec["decision"]))
    return n, bad


@pytest.mark.parametrize("tag,draws", [("look", 8), ("cli_lookahead", 6), ("look_nodefix", 8)])
def test_every_lookahead_node_equals_42404f6(tag, draws):
    """`look_nodefix` (793051-793056): `look` with Blue Joker held and the deck cut before one decision per game
    (players_py.py `nodefix_inject`), so node hands come out shorter than the live hand and the board's deck length
    is read (RB.SHORT_NODE_FIX)."""
    n, bad = _run(tag, draws)
    print(f"\n{tag}: {dict(n)}")
    assert n["decisions"] > 0 and n["searched"] > 0
    if tag == "look_nodefix":
        assert n["short_nodes"] > 0
    assert not bad, bad[:5]


def test_short_nodes_need_the_deck_length_measure():
    """Switched-off control for RB.SHORT_NODE_FIX: on the look_nodefix decisions holding short nodes, the replay with
    the measure off differs from 42404f6, first at a best_play on a short node hand (Blue Joker reads the board
    deck, k cards longer than the live deck); with it on, the same decisions are equal."""
    picks = []
    for path, rec in _hand_records("look_nodefix"):
        py = P.record_events(path, rec)
        if _short_nodes(py):
            picks.append((sum(1 for e in py if e[0] == 2), path, rec, py))
    assert picks, "no decision with short nodes in look_nodefix"
    rw = P.new_env()
    off_diffs, on_equal = 0, 0
    for _, path, rec, py in sorted(picks, key=lambda t: t[0])[:3]:
        live = py[0][1][5]
        for fix in (False, True):
            RB.SHORT_NODE_FIX = fix
            try:
                tr = P.Tracer()
                P.replay_hand(rw, rec, 8, 2, tr)
            finally:
                RB.SHORT_NODE_FIX = True
            d = P.first_diff(py, tr.events())
            if fix:
                assert d is None, (path.name, rec["step"], d)
                on_equal += 1
            else:
                assert d is not None and d[1][0] == 2 and d[1][1][0] < live, (path.name, rec["step"], d)
                off_diffs += 1
    print(f"\nshort-node decisions: {len(picks)}; measure off differs on {off_diffs}, on equal on {on_equal}")


def test_driver_and_cli_records_are_what_they_claim():
    """The 2.2 games are ScriptedHandModel('lookahead') games (draws 8, depth 2, reseeded per game: the first decision
    of each game starts from default_rng(seed)); the CLI games ran in chunks seeds[i::2], seeded once per chunk."""
    for path in P.games("look"):
        recs = list(P.lines(path))
        end = recs[-1]
        assert end["kind"] == "end" and (end["draws"], end["depth"]) == (8, 2)
        first = next(r for r in recs if r["kind"] == "hand")
        assert first["rng"] == np.random.default_rng(end["seed"]).bit_generator.state, path.name
    ends = [list(P.lines(p))[-1] for p in P.games("cli_lookahead")]
    assert {e["workers"] for e in ends} == {2} and {(e["draws"], e["depth"]) for e in ends} == {(6, 2)}
    seeds = sorted(e["seed"] for e in ends)
    assert sorted(tuple(e["chunk"]) for e in ends) == sorted([tuple(seeds[0::2])] * 3 + [tuple(seeds[1::2])] * 3)


def _chunk_records():
    """{chunk: [(seed, [hand records])]} of the CLI lookahead games, in play order."""
    rw = P.new_env()
    by = collections.defaultdict(list)
    for path in P.games("cli_lookahead"):
        recs = list(P.lines(path))
        end = recs[-1]
        by[tuple(end["chunk"])].append((end["seed"], path, list(P.hand_records(path, rw))))
    return {c: sorted(v, key=lambda t: c.index(t[0])) for c, v in by.items()}


def test_cli_seeds_the_lookahead_once_per_chunk_on_both_engines():
    """baselines.py:251: one generator per worker chunk, seeded with chunk[0]; a later game continues the stream (not
    `ScriptedHandModel.start`'s per-game reseed). 42404f6 record: game 1's first decision starts at default_rng(chunk[0]);
    each later game's first decision starts where the Rust replay of the previous game's last decision leaves the
    generator. Rust: `rust_baselines.play_seeds` builds one player per chunk (counted)."""
    chunks = _chunk_records()
    assert chunks
    rw = P.new_env()
    checked = 0
    for chunk, games in chunks.items():
        assert games[0][2][0]["rng"] == np.random.default_rng(chunk[0]).bit_generator.state
        for (s0, path0, prev), (s1, _, nxt) in zip(games, games[1:]):
            last = prev[-1]
            _, p = P.replay_hand(rw, last, 6, 2)
            after = p.look.rng.bit_generator.state if p.look is not None else None
            assert nxt[0]["rng"] == after, (chunk, s0, s1)
            assert nxt[0]["rng"] != np.random.default_rng(s1).bit_generator.state
            checked += 1
    assert checked >= 2
    made = []
    real = RB.ScriptedPlayer.__init__

    def spy(self, kind, draws=6, depth=2, seed=0):
        made.append(seed)
        real(self, kind, draws, depth, seed)
    RB.ScriptedPlayer.__init__ = spy
    try:
        RB.play_seeds(("greedy", [793751, 793752, 793753], 6, 2))
    finally:
        RB.ScriptedPlayer.__init__ = real
    assert made == [793751]
    assert RB.chunks_of(list(range(10)), 3) == [[0, 3, 6, 9], [1, 4, 7], [2, 5, 8]]


def _small_searched(tag="look"):
    best = None
    for path, rec in _hand_records(tag):
        if rec["last_options"] is not None:
            nb = sum(1 for e in P.record_events(path, rec) if e[0] == 2)
            if best is None or nb < best[2]:
                best = (path, rec, nb)
    assert best is not None
    return best


def test_one_scorer_per_best_play_and_the_live_game_unchanged():
    """One rust_score.Scorer (one NOPEEK seed in independent mode) per best_play call, as 42404f6's one
    pure_score.Scorer per call (baselines.py:59-66); in copy mode the live game (state hash, RNG included) is unchanged
    by the whole search (score_guard on every board build and preview), and so is the decision's snapshot that every
    node's board dict is copied from (`RB.DecisionLive`, A8)."""
    path, rec, nb = _small_searched()
    rw = P.new_env()
    prev = rs.set_rng_mode("independent", 0)
    try:
        tr = P.Tracer()
        P.replay_hand(rw, rec, 8, 2, tr)
        used = rs.take_seed()
    finally:
        rs.set_rng_mode(prev)
    assert used == f"NOPEEK{tr.best_play_calls}"
    assert tr.best_play_calls == sum(1 for e in tr.events() if e[0] == 2)
    game = P.install(rw, rec)
    before = game.state_hash()
    snap = json.dumps(ss.snapshot_of(rw.cache).d, sort_keys=True, default=str)
    was = rs.set_guard(True)
    try:
        p = P.player_for(rec)
        p.env = rw
        a = p.act()
    finally:
        rs.set_guard(was)
    assert a == rec["decision"] and game.state_hash() == before
    # the decision's snapshot, shared by every node's board dict (RB.DecisionLive), is unchanged by the search
    assert json.dumps(ss.snapshot_of(rw.cache).d, sort_keys=True, default=str) == snap
    print(f"\nsearched decision with {nb} best_play calls: {tr.best_play_calls} Scorers, guard clean")


def test_controls_fail():
    """The comparison can fail: (a) the generator one draw ahead; (b) the deck in reverse order (Lookahead.draw
    indexes the deck list, which must be 42404f6's order, bottom = index 0); (c) a node scored on the live hand's board
    (no swap route)."""
    path, rec, _ = _small_searched()
    py = P.record_events(path, rec)
    rw = P.new_env()

    def traced(setup):
        tr = P.Tracer()
        P.install(rw, rec)
        p = P.player_for(rec)
        p.env = rw
        undo = setup(p)
        try:
            with tr:
                p.act()
        finally:
            if undo:
                undo()
        return P.first_diff(py, tr.events())

    def ahead(p):
        p.look.rng.random()
    assert traced(ahead) is not None

    real_state = RB.HandState.__init__

    def rev(p):
        def init(self, cache):
            real_state(self, cache)
            self.deck = self.deck[::-1]
        RB.HandState.__init__ = init
        return lambda: setattr(RB.HandState, "__init__", real_state)
    assert traced(rev) is not None

    real_score = RB.score_combos

    def no_swap(p):
        def sc(live, hand, combos):
            if any(c.sort_id not in {h.sort_id for h in RB.HandState(live.cache).hand} for c in hand):
                return real_score(live, None, combos)
            return real_score(live, hand, combos)
        RB.score_combos = sc
        return lambda: setattr(RB, "score_combos", real_score)
    d = traced(no_swap)
    assert d is not None and d[1][0] == 2
