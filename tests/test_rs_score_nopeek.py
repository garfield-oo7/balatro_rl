"""Stage 2 step 4 on jackdaw 0.2.3 (py-rust023): the NOPEEK seed sequence through the real Rust callers, against the
42404f6 trace, call for call (plan:199-200; notes_3.md open issue 1).

The 42404f6 half is `notes/decisions/rust_port/stage2/build/nopeek_trace_42404f6.jsonl.gz` (nopeek_trace_py.py: the
frozen pure_score / hand_features / diagnose_hand_play in a nopeek_check-style loop, game seeds 754001-754010, prefix
"S2B3", a random masked policy seeded 754900, max_steps 300). This test replays its two hand-feature arms on Rust with
the same env settings and the same policy stream:
  copy_hf    set_rng_mode("copy"),       then per game: reset, and at every step ...
  indep_hf   set_rng_mode("independent") (base 0)
... the callers 42404f6 ran: `score_structural`'s one Scorer per hand-play state (at reset and after every step, when
the hand and the blind exist), and before each step in hand play diagnose_hand_play's two `score_combo` calls, i.e.
two `pure_score(played, held)` calls for combos (0,) and (0, 1). On Rust these are `rust_score.Scorer(game)` (legacy
view, scoring the structural combos) and `rust_score.pure_score`. Every `take_seed` call is logged with its caller.

The discard-menu arms (indep_dm_base, copy_dm) need `best_low` inside `compute_discard_menu`, which is step 8; they are
not replayed here (notes_54.md, open issues). The game seeds are the trace's own (754001-754010, step 3's block)."""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import hand_combos as hc  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_view as rv  # noqa: E402
from evaluate import make_env  # noqa: E402

TRACE = ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "nopeek_trace_42404f6.jsonl.gz"
GAME_SEEDS = range(754001, 754011)
POLICY_SEED = 754900
MAX_STEPS = 300
PLAYING = "selecting_hand"


def trace_arm(arm: str) -> list[tuple]:
    with gzip.open(TRACE, "rt") as f:
        ev = [json.loads(ln) for ln in f]
    return [(e["kind"], e["mode"], e["seed"], e["game"], e["t"]) for e in ev if e["ev"] == "call" and e["arm"] == arm]


def run_arm(arm: str, mode: str, monkeypatch) -> list[tuple]:
    calls: list[tuple] = []
    ctx = {"game": None, "t": None, "kind": None}
    taken: list = []
    real_take = rs.take_seed

    def logging_take():
        v = real_take()
        taken.append(v)
        return v
    monkeypatch.setattr(rs, "take_seed", logging_take)

    def call(kind, fn, *a):
        taken.clear()
        out = fn(*a)
        assert len(taken) == 1, (kind, taken)          # exactly one consumption point per Scorer build / pure_score
        n = taken[0]
        calls.append((kind, rs.rng_mode(), None if n is None else int(n[len("NOPEEK"):]), ctx["game"], ctx["t"]))
        return out

    def augment(env):
        game = env.cache.game
        if env.cache.phase != PLAYING or not game.hand or game.blind is None:
            return
        sc = call("scorer", rs.Scorer, game)
        for combo in hc.structural_combos([rv.adapt(c) for c in game.hand]):
            sc.score(combo)

    rs.set_rng_mode(mode)
    env = make_env(max_steps=MAX_STEPS, seed_prefix="S2B3")
    rng = np.random.default_rng(POLICY_SEED)
    for g in GAME_SEEDS:
        ctx.update(game=g, t=0)
        env.reset(seed=g)
        augment(env)
        done, t = False, 0
        while not done:
            t += 1
            ctx["t"] = t
            mask = env.action_masks()
            if env.cache.phase == PLAYING:
                game = env.cache.game
                hand = list(game.hand)
                for combo in ((0,), (0, 1)):
                    played = [hand[i] for i in combo]
                    held = [c for i, c in enumerate(hand) if i not in combo]
                    call("pure_score", rs.pure_score, game, played, held)
            _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(mask))))
            augment(env)
            done = term or trunc
    rs.set_rng_mode("copy")
    return calls


@pytest.mark.parametrize("arm, mode", [("copy_hf", "copy"), ("indep_hf", "independent")])
def test_nopeek_sequence_through_the_rust_callers_equals_42404f6(arm, mode, monkeypatch):
    """Same calls in the same order (kind, mode, seed taken, game, step): Scorer builds and pure_score calls."""
    want = trace_arm(arm)
    got = run_arm(arm, mode, monkeypatch)
    first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), None)
    assert first is None and len(got) == len(want), (len(got), len(want), first,
                                                      None if first is None else (got[first], want[first]))
    assert len(want) == 234
    if mode == "independent":
        assert [c[2] for c in got] == list(range(234))          # NOPEEK0 ... NOPEEK233, one per call
    else:
        assert all(c[2] is None for c in got)


def test_control_an_extra_seed_per_call_diverges(monkeypatch):
    """Control: a pure_score that builds two Scorers (two seeds) no longer matches the trace."""
    real = rs.pure_score

    def double(live, played, held, view="legacy"):
        rs.take_seed()
        return real(live, played, held, view)
    want = trace_arm("indep_hf")
    monkeypatch.setattr(rs, "pure_score", double)
    taken_twice = None
    try:
        run_arm("indep_hf", "independent", monkeypatch)
    except AssertionError as e:          # the one-seed-per-call assertion inside run_arm fires
        taken_twice = str(e)
    assert taken_twice is not None and "pure_score" in taken_twice
    assert len(want) == 234
