"""Stage 3 step 4 on jackdaw 0.2.3 (py-rust023): the helper pool for shop C's stage-1 boards
(`scripts/rust_hand_pool.py`), the port of 42404f6's `hand_pool.py`, against the serial loop and 42404f6's recorded
per-hand outputs (O4, stage0.md "Stage 2/3 obligations").

A Rust `Game` does not pickle, so the helpers receive the visit's pool card dicts and draws once (per Valuation token)
and, per batch, the decision's base snapshot dict; each helper builds every pad-route board with `from_dict` itself
(`rust_score.ShopBoard`: dict in, scores out). Hand k uses NOPEEK{seed_base + k} on every route.

Pool sizes 1, 2 and 4 are checked on a handful of recorded boards only (the Mac budget is two processes per builder).
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_records as R  # noqa: E402

import rust_hand_pool as rhp  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
from jackdaw.core import Game  # noqa: E402

need_visits = pytest.mark.skipif(not R.have_visits(("C",)), reason=f"step 2.1 data missing in {R.VISITS}")
N_BOARDS = 6


def _recorded(n_boards=N_BOARDS, want=("j_misprint", "j_green_joker", "j_blue_joker")):
    """(snapshot, valuation record, boards) of the first recorded visits whose boards hold a random, a scaling and a
    full-deck reader between them; boards are 42404f6's `best` per sample."""
    out, seen = [], set()
    for g in R.games(("C",)):
        for r in g.decisions():
            if not r.get("valuations"):
                continue
            boards = [b for b in r.get("boards") or [] if b["token"] == r["valuations"][0]["token"]]
            centers = {c["center"] for b in boards for c in b["joker_cards"]}
            if not boards or (seen and not (centers & set(want)) - seen):
                continue
            seen |= centers & set(want)
            out.append((rs3.ShopSnapshot(r["nsnap"]), r["valuations"][0], boards))
            if sum(len(b) for _, _, b in out) >= n_boards and seen >= set(want):
                return out
    return out


def _values(cases, pool=None):
    """Every recorded board of `cases` through Valuation._eval (pool: prefetched as one batch, as the controller does)."""
    rss.Valuation.pool = pool
    try:
        res = []
        for snap, v, boards in cases:
            val = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=1)
            specs = []
            for b in boards:
                hands, _ = R.hands_for_levels(snap.d["hands"], b["levels"], rs3.level_up)
                specs.append(([rs3.card(d) for d in b["joker_cards"]], rs3.HandLevels(hands), b["hand_size"], b["probs"]))
            val.prefetch(specs)
            res.append([val._eval(*s)[0].copy() for s in specs])
            assert val.n_boards == len(boards)
        return res
    finally:
        rss.Valuation.pool = None


@need_visits
def test_serial_per_hand_outputs_equal_42404f6():
    """O4: the serial route's per-hand `best` equals 42404f6's (the record) on every board used below."""
    cases = _recorded()
    assert cases
    serial = _values(cases)
    for (snap, v, boards), got in zip(cases, serial):
        for b, best in zip(boards, got):
            assert best.tolist() == b["best"], (v["seed"], b["jokers"])


@need_visits
@pytest.mark.parametrize("n", [1, 2, 4])
def test_pool_per_hand_outputs_equal_serial_and_42404f6(n):
    cases = _recorded()
    pool = rhp.HandPool(n)
    try:
        pooled = _values(cases, pool)
    finally:
        pool.close()
    for (snap, v, boards), got in zip(cases, pooled):
        for b, best in zip(boards, got):
            assert best.tolist() == b["best"], (n, v["seed"], b["jokers"])


@need_visits
def test_hand_best_is_the_serial_loop_body_per_hand():
    """`rust_hand_pool.hand_best` (one hand k, its seed set explicitly) equals the serial board's sample k."""
    snap, v, boards = _recorded(1)[0]
    val = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=1)
    b = boards[0]
    hands, _ = R.hands_for_levels(snap.d["hands"], b["levels"], rs3.level_up)
    spec = val.board_spec([rs3.card(d) for d in b["joker_cards"]], rs3.HandLevels(hands), b["hand_size"], b["probs"])
    sb = val.shop_board()
    for k in (0, 5, len(val.draws) - 1):
        assert rhp.hand_best(sb, spec, val.draws, k, {}) == b["best"][k]


@need_visits
def test_pool_never_writes_to_the_live_game():
    cases = _recorded(2)
    snap0 = cases[0][0]
    live = Game.from_dict(snap0.d)
    d0 = copy.deepcopy(snap0.d)
    pool = rhp.HandPool(2)
    try:
        with rs.score_guard(live):
            _values(cases, pool)
    finally:
        pool.close()
    assert snap0.d == d0


@need_visits
def test_a_dead_helper_raises_instead_of_hanging(monkeypatch):
    monkeypatch.setattr(rhp, "TIMEOUT", 5.0)
    cases = _recorded(1)
    pool = rhp.HandPool(2)
    try:
        pool.procs[1].kill()
        pool.procs[1].join()
        with pytest.raises((RuntimeError, EOFError, BrokenPipeError, OSError)):
            _values(cases, pool)
    finally:
        pool.close()


@need_visits
def test_pool_control_wrong_seed_differs():
    """Control: helpers seeding hand k with NOPEEK{seed_base} (the board's first seed for every hand) differ on a
    random board, so the per-hand comparison above can see a seed error."""
    cases = [c for c in _recorded() if any(j["center"] == "j_misprint" for b in c[2] for j in b["joker_cards"])]
    assert cases
    pool = rhp.HandPool(2)
    pool.seed_control = True
    try:
        pooled = _values(cases[:1], pool)
    finally:
        pool.close()
    snap, v, boards = cases[0]
    assert any(best.tolist() != b["best"] for b, best in zip(boards, pooled[0]))


def test_shop_c_definition_is_pinned():
    """The port keeps shop C's frozen definition (42404f6 tests/test_hand_pool.py)."""
    assert rss.ARM_THRESHOLDS["C"] == rss.Thresholds(buy_bar=0.01, swap_margin=0.3, econ_discount=0.5)
    assert rss.N_HANDS == 32
    assert rss.ARMS["C"] == dict(scripted=True, money=False)
    assert np.array_equal(np.zeros(1), np.zeros(1))
