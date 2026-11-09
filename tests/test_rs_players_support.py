"""Support for the Stage 3 step 8-9 tests (builder B; py-rust023). No tests here.

Data (42404f6 side): `notes/decisions/rust_port/stage3/regen/players_py.py` output in JRU_S3B_PLAYERS (default
/tmp/jru/stage3_players): per game `<tag>/s<seed>.jsonl.gz` (records "hand", "shop", "end") and, for traced games,
`<tag>/s<seed>.npz` (the node trace stream, format in players_py.py's docstring).

* `install(rw, rec)`: the record's converted state installed into a Rust RunWrapper (`test_rs_support.install_game`,
  Stage 1 decision 7, with the record's obs_compat record); returns the game.
* `Tracer`: the Rust side's node trace in players_py.py's stream format, from wrappers on `rust_baselines`
  (`ScriptedPlayer.hand_action`, `best_play` + `score_combos`, `Lookahead._draw_idx`, `value`, `greedy_playout`,
  `options`, `keep_sets`). Every wrapper calls the real function; the wrappers only record.
* `events(S, F)`: a stream parsed into `(code, payload, floats)` tuples; `first_diff` compares two event lists.
"""
from __future__ import annotations

import functools
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import rust_baselines as RB  # noqa: E402
from jackdaw.core import Game  # noqa: E402

PLAYERS = Path(os.environ.get("JRU_S3B_PLAYERS", "/tmp/jru/stage3_players"))
HINT = ("make it with notes/decisions/rust_port/stage3/regen/run_mac_b.sh (players_py.py in py-42404f6; notes_89.md) "
        "and point JRU_S3B_PLAYERS at it")
KIND_CODE = {"greedy": 0, "greedy-discard": 1, "lookahead": 2, "menu-argmax": 3}
FLOAT_CODES = {5: 1, 7: 1}          # value / greedy exit: one float; options exit: n floats (payload[0])
BLOCK = (793001, 793999)


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def require_dir(tag: str) -> Path:
    d = PLAYERS / tag
    if not d.is_dir() or not any(d.glob("s*.jsonl.gz")):
        pytest.skip(f"{d} missing: {HINT}")
    return d


def games(tag: str) -> list[Path]:
    return sorted(require_dir(tag).glob("s*.jsonl.gz"))


@functools.lru_cache(maxsize=8)
def stream(path: str) -> tuple[np.ndarray, np.ndarray]:
    z = np.load(Path(path).with_suffix("").with_suffix(".npz"))
    return z["S"], z["F"]


def events(S, F) -> list[tuple[int, tuple, tuple]]:
    out, i, j = [], 0, 0
    S = [int(x) for x in S]
    while i < len(S):
        code, n = S[i], S[i + 1]
        payload = tuple(S[i + 2:i + 2 + n])
        i += 2 + n
        nf = payload[0] if code == 9 else FLOAT_CODES.get(code, 0)
        floats = tuple(float(x) for x in F[j:j + nf])
        j += nf
        out.append((code, payload, floats))
    assert j == len(F), (j, len(F))
    return out


def record_events(path: Path, rec: dict) -> list:
    S, F = stream(str(path))
    return events(S[rec["s_off"]:rec["s_off"] + rec["s_len"]], F[rec["f_off"]:rec["f_off"] + rec["f_len"]])


def first_diff(py: list, rs: list):
    """(index, py event, rs event) of the first difference, or None."""
    for i in range(max(len(py), len(rs))):
        a = py[i] if i < len(py) else None
        b = rs[i] if i < len(rs) else None
        if a != b:
            return i, a, b
    return None


def game_of(rec) -> Game:
    return S.game_from_snap(rec["snap"])


def install(rw, rec) -> Game:
    """With `rec["table_rng"]` (from `hand_records`) the env's table generator is set to 42404f6's state first, so a
    subsampled table comes out as recorded."""
    game = game_of(rec)
    if "table_rng" in rec:
        rw.unwrapped._np_rng = rng_from(rec["table_rng"])  # noqa: SLF001
    S.install_game(rw, game, rec.get("obs_record"))
    return game


def table_of(rw) -> list:
    return [S.fa(a) for a in rw.action_table]


def hand_records(path: Path, rw, counts=None):
    """The game's hand records in play order, each carrying 42404f6's table-generator state at that point
    (`rec["table_rng"]`, used by `install`).

    A table is subsampled when a hand of 9+ cards offers more than the 218-combo budget (or a table passes the action
    cap): `compat_env._subsample` draws from the env's `_np_rng`, which 42404f6 seeded `default_rng(seed)` at reset
    (gymnasium_wrapper.py:254) and advanced at every subsampled table since. `install_game` keeps the env's generator,
    so a replayed record's table needs the generator's state at that point of the game. It is replayed here: one
    `default_rng(seed)` per game, advanced through every recorded table in order (hand, shop and pack records) by
    `compat_env.table_for_game` on the converted state, each table checked equal to the recorded one (a `look_nodefix`
    record's table was rebuilt after its edit: the replay starts it from the recorded `nodefix.table_rng`). Records can
    be skipped by the caller. `counts["sampled_tables"]` counts the tables that moved the generator.
    Not for games holding an Aura: there the Rust table expands the Aura entries (allowed difference 2) and the
    replayed table cannot equal the record (tests/test_rs_shop_view.py handles those states)."""
    import compat_env as ce
    base = rw.unwrapped
    rng = None
    for rec in lines(path):
        if rec["kind"] not in ("hand", "shop"):
            continue
        if rng is None:
            rng = np.random.default_rng(int(rec["seed"]))
        fx = rec.get("nodefix") or {}
        if "table_rng" in fx:   # players_py nodefix: the table rebuilt after the edit, from this generator state
            rng.bit_generator.state = fx["table_rng"]
        before = rng.bit_generator.state
        table, _ = ce.table_for_game(base, game_of(rec), rng)
        assert [S.fa(a) for a in table] == rec["table"], (path.name, rec["step"], rec["kind"], "replayed table")
        if counts is not None:
            counts["sampled_tables"] += int(rng.bit_generator.state != before)
        if rec["kind"] == "hand":
            rec["table_rng"] = before
            yield rec


def mask_of(combo) -> int:
    m = 0
    for i in combo:
        m |= 1 << int(i)
    return m


# ------------------------------------------------------------------------------------------------ the Rust tracer
class Tracer:
    """Records rust_baselines' node calls in players_py.py's stream format while installed (a context manager)."""

    def __init__(self) -> None:
        self.S: list[int] = []
        self.F: list[float] = []
        self.on = False
        self._scores: list | None = None
        self.best_play_calls = 0

    def ev(self, code, payload, floats=()):
        if self.on:
            self.S.extend([code, len(payload), *map(int, payload)])
            self.F.extend(float(v) for v in floats)

    @staticmethod
    def ids(cards) -> list[int]:
        return [int(c.sort_id) for c in cards]

    def cards(self, hand, deck) -> list[int]:
        h, d = self.ids(hand), self.ids(deck)
        return [len(h), *h, len(d), *d]

    def events(self) -> list:
        return events(self.S, self.F)

    def __enter__(self):
        tr = self
        self.real = (RB.ScriptedPlayer.hand_action, RB.best_play, RB.score_combos, RB.Lookahead._draw_idx,
                     RB.Lookahead.value, RB.Lookahead.greedy_playout, RB.Lookahead.options, RB.keep_sets)
        hand_action, best_play, score_combos, draw_idx, value, greedy, options, keep = self.real

        def w_hand_action(self_, table):
            st = RB.HandState(self_.env.cache)
            forced = self_.env.forced_card_index()
            tr.on = True
            tr.ev(1, [KIND_CODE[self_.kind], st.need, st.hands_left, st.discards_left, -1 if forced is None else forced,
                      *tr.cards(st.hand, st.deck)])
            a = None
            try:
                a = hand_action(self_, table)
            finally:
                tr.ev(11, [-1 if a is None else int(a)])
                tr.on = False
            return a

        def w_score_combos(live, hand, combos):
            out = score_combos(live, hand, combos)
            tr._scores = out
            return out

        def w_best_play(live, hand, combos):
            tr.best_play_calls += 1
            b, s = best_play(live, hand, combos)
            h = tr.ids(hand)
            tr.ev(2, [len(h), *h, len(combos), *[mask_of(c) for c in combos], *tr._scores, mask_of(b), s])
            return b, s

        def w_draw_idx(self_, n, k):
            idx = draw_idx(self_, n, k)
            tr.ev(3, [n, k, len(idx), *[int(i) for i in idx]])
            return idx

        def w_value(self_, live, hand, deck, hands_left, discards_left, need, depth):
            tr.ev(4, [hands_left, discards_left, need, depth, *tr.cards(hand, deck)])
            v = value(self_, live, hand, deck, hands_left, discards_left, need, depth)
            tr.ev(5, [], [v])
            return v

        def w_greedy(self_, live, hand, deck, hands_left, need):
            tr.ev(6, [hands_left, need, *tr.cards(hand, deck)])
            v = greedy(self_, live, hand, deck, hands_left, need)
            tr.ev(7, [], [v])
            return v

        def w_options(self_, live, hand, deck, hands_left, discards_left, need, depth, best, s):
            tr.ev(8, [hands_left, discards_left, need, depth, mask_of(best), s, *tr.cards(hand, deck)])
            acts = options(self_, live, hand, deck, hands_left, discards_left, need, depth, best, s)
            flat = []
            for (kind, target), _ in acts:
                flat += [0 if kind == "play" else 1, mask_of(target)]
            tr.ev(9, [len(acts), *flat], [v for _, v in acts])
            return acts

        def w_keep(hand, best):
            out = keep(hand, best)
            tr.ev(10, [mask_of(best), len(out), *[mask_of(k) for k in out]])
            return out

        RB.ScriptedPlayer.hand_action, RB.best_play, RB.score_combos = w_hand_action, w_best_play, w_score_combos
        RB.Lookahead._draw_idx, RB.Lookahead.value, RB.Lookahead.greedy_playout = w_draw_idx, w_value, w_greedy
        RB.Lookahead.options, RB.keep_sets = w_options, w_keep
        return self

    def __exit__(self, *exc):
        (RB.ScriptedPlayer.hand_action, RB.best_play, RB.score_combos, RB.Lookahead._draw_idx, RB.Lookahead.value,
         RB.Lookahead.greedy_playout, RB.Lookahead.options, RB.keep_sets) = self.real
        return False


def rng_from(state: dict) -> np.random.Generator:
    g = np.random.default_rng(0)
    g.bit_generator.state = state
    return g


def player_for(rec: dict, draws: int = 8, depth: int = 2) -> RB.ScriptedPlayer:
    p = RB.ScriptedPlayer(rec["player"], draws, depth, seed=0)
    if p.look is not None:
        p.look.rng = rng_from(rec["rng"])
    return p


def new_env() -> bw.RunWrapper:
    return bw.RunWrapper(bw.make_base_env(seed_prefix="S3B"))


def replay_hand(rw, rec, draws: int = 8, depth: int = 2, tracer: Tracer | None = None) -> tuple[int, RB.ScriptedPlayer]:
    """Install the record's state, check the table, run the Rust player's decision (traced when `tracer` is given)."""
    install(rw, rec)
    assert table_of(rw) == rec["table"], "the compat table differs from 42404f6's on the installed state"
    p = player_for(rec, draws, depth)
    p.env = rw
    if tracer is None:
        return p.act(), p
    with tracer:
        a = p.act()
    return a, p
