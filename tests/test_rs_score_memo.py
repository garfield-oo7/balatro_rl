"""Stage 2 step 5 on jackdaw 0.2.3 (py-rust023): the per-episode `discards_left` memo (plan_draft R3) and
`Game.last_score`, against 42404f6.

42404f6 writes the top-level `discards_left` only inside a play (py:engine/game.py:671, `cr["discards_left"]` just
before `score_hand`; the play does not change the counter), so the value is absent before an episode's first play and
stale afterwards (stage2.md, "Finding for the owner"). `rust_view.DiscardsLeftMemo` reproduces it: written from
`Game.discards_left` before each PlayHand step, cleared at reset.

The 2.2 records (JRU_S2DATA/discard: the frozen discard_fixture.py random walk, seeds 11-40 and 751301-751330, 640 and
500 tables) carry 42404f6's memo and `last_score_result.total` per hand-play state. The test replays the same walk on
the Rust env (same policy stream: `default_rng(seed)` over the mask's legal indices; same table size and seed prefix)
and checks, at every recorded state, that the Rust hand equals the record's (lockstep) before comparing."""
from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402
import rust_view as rv  # noqa: E402
from evaluate import make_env  # noqa: E402
from jackdaw.core import Game, GameBuilder  # noqa: E402
from jackdaw.engine.actions import Discard, PlayHand  # noqa: E402

S2 = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata"))
need_s2 = pytest.mark.skipif(not (S2 / "discard").is_dir(), reason=f"Stage 2 data missing in {S2} (notes_12.md)")
SEEDS = [*range(11, 41), *range(751301, 751331)]


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def test_memo_semantics_on_a_rust_game():
    """Absent (None, `get` gives the default) before the first play; a discard does not write it; a play writes the
    counter as it stood before the play; a later discard leaves it stale; reset clears it."""
    m = rv.DiscardsLeftMemo()
    g = GameBuilder(seed="755201").select_blind().build()
    assert m.value is None and m.get(0) == 0
    m.before_step(g, Discard(card_indices=(0,)))
    g.step(Discard(card_indices=(0,)))
    assert m.value is None
    left = g.discards_left
    m.before_step(g, PlayHand(card_indices=(0,)))
    g.step(PlayHand(card_indices=(0,)))
    assert m.value == left == g.discards_left
    m.before_step(g, Discard(card_indices=(0,)))
    g.step(Discard(card_indices=(0,)))
    assert m.value == left and g.discards_left == left - 1        # stale
    m.reset()
    assert m.value is None


def test_memo_reads_action_types_from_the_table():
    """The env form: `before_step` with a table entry (FlatAction-like: action_type 0 = PlayHand)."""
    class FA:
        def __init__(self, t):
            self.action_type = t
    m = rv.DiscardsLeftMemo()
    g = GameBuilder(seed="755202").select_blind().build()
    m.before_step(g, FA(1))
    assert m.value is None
    m.before_step(g, FA(0))
    assert m.value == g.discards_left


@need_s2
@pytest.mark.parametrize("actions", [640, 500])
def test_memo_and_last_score_reproduce_42404f6_on_every_22_step(actions):
    """Lockstep replay of the 2.2 walks on Rust: at every recorded hand-play state the hand is the record's, the memo
    equals 42404f6's top-level discards_left (None when absent), and Game.last_score.total equals
    last_score_result.total (None before any play). The memo resets at every reset."""
    env = make_env(actions=actions)
    memo = rv.DiscardsLeftMemo()
    n = absent = stale = scored = 0
    for seed in SEEDS:
        recs = {r["step"]: r for r in lines(S2 / "discard" / f"a{actions}_s{seed}.jsonl.gz")}
        rng = np.random.default_rng(seed)
        env.reset(seed=seed)
        memo.reset()
        step, done = 0, False
        while not done and step <= max(recs):
            g = env.cache.game
            if step in recs:
                r = recs[step]
                assert [c.front for c in g.hand] == [c["front"] for c in r["snap"]["areas"]["hand"]], (seed, step)
                assert memo.value == r["memo_discards_left"], (seed, step, memo.value, r["memo_discards_left"])
                assert r["live_discards_left"] == g.discards_left
                ls = g.last_score
                assert (None if ls is None else int(ls.total)) == r["last_score_total"], (seed, step)
                n += 1
                absent += memo.value is None
                stale += memo.value is not None and memo.value != g.discards_left
                scored += ls is not None
            a = int(rng.choice(np.flatnonzero(env.action_masks())))
            memo.before_step(g, env.action_table[a])
            _, _, term, trunc, _ = env.step(a)
            done, step = term or trunc, step + 1
    assert n == 396 and absent == 96 and stale == 120, (n, absent, stale)   # notes_12.md: 194 + 202; 55 + 41; 49 + 71
    assert scored == n - absent


@need_s2
def test_converted_last_score_equals_42404f6_on_every_record():
    """Converter level: Game.from_dict(snap).last_score.total equals the record's last_score_result.total on every
    2.1 and 2.2 record (sim.last_score is in every converted snapshot)."""
    n = 0
    for p in [*sorted((S2 / "golden").rglob("s*.jsonl.gz")), *sorted((S2 / "discard").glob("a*_s*.jsonl.gz"))]:
        for r in lines(p):
            ls = Game.from_dict(canon.from_json_compatible(r["snap"])).last_score
            assert (None if ls is None else int(ls.total)) == r["last_score_total"], (p.name, r.get("step"))
            n += 1
    assert n > 5000, n
