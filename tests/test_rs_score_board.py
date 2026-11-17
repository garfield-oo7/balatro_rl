"""Stage 2 step 3 (jackdaw 0.2.3, py-rust023): `rust_score.Board`, the RNG modes, the NOPEEK counter and `score_guard`.

Plan section 3 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:170-206`) and `stage2/plan_draft.md` step 3:
- copy mode: a board carries the live RNG unadvanced, so a Misprint preview equals the real play (20 game seeds);
- independent mode: the board's `rng` is `{seed: NOPEEK<n>, hashed_seed, streams: {}}` with `run.seed` set, built from
  the seed alone (provenance: mutating every live stream and the run seed changes nothing; copy mode is the control
  that must change); the predictions do not follow the live roll (at most 5 of 20 Misprint matches);
- counter: the NOPEEK sequence equals 42404f6's call for call on a recorded nopeek_check-style run (10 game seeds);
- guard: `state_hash` is unchanged on the live game across board builds and previews; a planted write fails it.
Game seeds 754001-754999 (the step's block)."""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import rust_score as rs  # noqa: E402
from jackdaw.core import Game, GameBuilder  # noqa: E402
from jackdaw.engine.actions import PlayHand  # noqa: E402

TRACE = ROOT / "notes/decisions/rust_port/stage2/build/nopeek_trace_42404f6.jsonl.gz"
TRACE_CMD = ("taskset -c 5 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I "
             "notes/decisions/rust_port/stage2/build/nopeek_trace_py.py")
SEEDS = [str(754100 + k) for k in range(1, 21)]          # 754101-754120
COMBOS = [(0,), (1,), (0, 1), (2, 3, 4)]


@pytest.fixture(autouse=True)
def _reset_module_state():
    prev_mode, prev_guard = rs.rng_mode(), rs.guard_enabled()
    yield
    rs.set_rng_mode(prev_mode)
    rs.set_guard(prev_guard)


def misprint_game(seed: str, warm: bool = False) -> Game:
    """A Small-blind hand with Misprint. `warm`: the blind's chips raised to 1e9 (the round cannot end) and one card
    played first, so the live `misprint` stream exists."""
    g = GameBuilder(seed=seed).joker("j_misprint").select_blind().build()
    if warm:
        d = g.to_dict()
        d["blind"]["chips"] = 1e9
        g = Game.from_dict(d)
        g.step(PlayHand(card_indices=(0,)))
        assert g.phase.value == "selecting_hand" and "misprint" in g.to_dict()["rng"]["streams"]
    return g


def mutate_live_rng(g: Game) -> Game:
    """The same visible game with every live RNG value changed: every stream, the run seed, the hashed seed."""
    d = g.to_dict()
    new = "MUTATED754"
    d["run"]["seed"] = d["rng"]["seed"] = new
    d["rng"]["hashed_seed"] = rs.pseudohash(new)
    d["rng"]["streams"] = {k: (v + 0.37) % 1.0 for k, v in d["rng"]["streams"].items()}
    assert d["rng"]["streams"], "the test needs live streams to mutate"
    return Game.from_dict(d)


def preview_totals(board) -> list[int]:
    return [int(board.preview(c).total) for c in COMBOS]


# ----------------------------------------------------------------------------------------------------- the seed hash
def test_pseudohash_matches_rust():
    for s in ["NOPEEK0", "NOPEEK1", "NOPEEK754001", "NOPEEK754912", "SEQ754001", "754101"]:
        assert rs.pseudohash(s) == Game.new(seed=s).to_dict()["rng"]["hashed_seed"], s


# ----------------------------------------------------------------------------------------------------- mode switch
def test_set_rng_mode_returns_previous_and_restarts_counter():
    rs.set_rng_mode("copy")
    assert rs.rng_mode() == "copy"
    assert rs.take_seed() is None and rs.take_seed() is None          # copy mode consumes nothing
    assert rs.set_rng_mode("independent") == "copy"
    assert [rs.take_seed() for _ in range(3)] == ["NOPEEK0", "NOPEEK1", "NOPEEK2"]
    assert rs.set_rng_mode("independent", 754001) == "independent"
    assert rs.take_seed() == "NOPEEK754001"
    rs.set_rng_mode("independent")
    assert rs.take_seed() == "NOPEEK0"
    with pytest.raises(ValueError):
        rs.set_rng_mode("sequence")
    assert rs.rng_mode() == "independent"


def test_env_vars_read_at_import():
    code = "import sys; sys.path.insert(0, %r); import rust_score as r; print(r.rng_mode(), r.guard_enabled())" % str(ROOT / "scripts")
    run = lambda env: subprocess.run([sys.executable, "-c", code], env={**os.environ, **env}, capture_output=True, text=True)  # noqa: E731
    assert run({"BALATRO_SCORE_RNG": "", "BALATRO_SCORE_GUARD": "0"}).returncode != 0      # "" is not a mode, as 42404f6
    out = run({"BALATRO_SCORE_RNG": "independent", "BALATRO_SCORE_GUARD": "1"})
    assert out.stdout.split() == ["independent", "True"], out.stderr
    env = {k: v for k, v in os.environ.items() if k not in ("BALATRO_SCORE_RNG", "BALATRO_SCORE_GUARD")}
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert out.stdout.split() == ["copy", "False"], out.stderr
    assert run({"BALATRO_SCORE_RNG": "bogus"}).returncode != 0


# ----------------------------------------------------------------------------------------------------- copy mode
@pytest.mark.parametrize("route", ["clone", "replace_state", "from_dict"])
def test_copy_mode_sees_the_roll(route):
    """The board carries the live RNG, unadvanced (streams included, not just the seed): the preview is the real
    play's roll, on every route."""
    rs.set_rng_mode("copy")
    edit = None if route == "clone" else (lambda d: None)
    for seed in SEEDS:
        live = misprint_game(seed, warm=True)      # the live `misprint` stream exists, so a dropped stream would show
        board = rs.Board(live, edit, route=None if route == "clone" else route)
        assert board.route == route and board.seed is None
        first = board.preview((0,)).total
        assert [board.preview((0,)).total for _ in range(3)] == [first] * 3   # previews never advance the board
        live.step(PlayHand(card_indices=(0,)))
        assert live.last_score.total == first, seed


def test_routes_agree_on_an_edited_snapshot():
    """replace_state (same phase) and from_dict give the same preview on the same edited snapshot, both modes."""
    def edit(d):
        d["current_round"]["hands_left"] += 1
        d["game"]["probabilities_normal"] = 2
    for mode in ("copy", "independent"):
        for seed in SEEDS[:5]:
            live = misprint_game(seed, warm=True)
            rs.set_rng_mode(mode, 754300)
            a = rs.Board(live, edit, route="replace_state")
            rs.set_rng_mode(mode, 754300)
            b = rs.Board(live, edit, route="from_dict")
            assert a.seed == b.seed
            assert preview_totals(a) == preview_totals(b), (mode, seed)
            assert a.game.state_hash() == b.game.state_hash()


def test_route_auto_picks_replace_state_only_in_the_same_phase():
    live = misprint_game(SEEDS[0])
    assert rs.Board(live, lambda d: None).route == "replace_state"
    g = GameBuilder(seed=SEEDS[1]).joker("j_misprint").build()          # blind select
    b = rs.Board(g, lambda d: None)
    assert b.route == "replace_state"
    b = rs.Board(g, lambda d: d.update(phase="selecting_hand"))           # a phase edit: from_dict
    assert b.route == "from_dict" and b.game.phase.value == "selecting_hand"
    with pytest.raises(ValueError):
        rs.Board(live, lambda d: d.update(phase="blind_select"), route="replace_state")


# ----------------------------------------------------------------------------------------------------- independent mode
def test_independent_board_rng_is_seed_only():
    rs.set_rng_mode("independent", 754200)
    for route in ("replace_state", "from_dict"):
        live = misprint_game(SEEDS[0], warm=True)
        b = rs.Board(live, route=route)
        d = b.game.to_dict()
        assert b.seed == d["rng"]["seed"] == d["run"]["seed"]
        assert d["rng"] == {"seed": b.seed, "hashed_seed": rs.pseudohash(b.seed), "streams": {}}
    assert rs.take_seed() == "NOPEEK754202"                        # one seed per board build
    assert rs.Board(live, seed="SEQ754001").seed == "SEQ754001"     # an explicit seed takes none from the counter
    assert rs.take_seed() == "NOPEEK754203"


def test_independent_provenance_mutated_live_rng_changes_nothing():
    """Every live stream, the run seed and the hashed seed mutated: independent predictions unchanged; the copy-mode
    control on the same pair of games must change, or the test could not see a leak."""
    same, control_changed = 0, 0
    for k, seed in enumerate(SEEDS):
        live = misprint_game(seed, warm=True)
        mut = mutate_live_rng(live)
        rs.set_rng_mode("independent", 754400 + k)
        a = preview_totals(rs.Board(live))
        rs.set_rng_mode("independent", 754400 + k)
        b = preview_totals(rs.Board(mut))
        same += a == b
        rs.set_rng_mode("copy")
        control_changed += preview_totals(rs.Board(live)) != preview_totals(rs.Board(mut))
    assert same == len(SEEDS)
    assert control_changed >= len(SEEDS) // 2, control_changed


def test_independent_predictions_do_not_follow_the_live_roll():
    matches = 0
    for k, seed in enumerate(SEEDS):
        live = misprint_game(seed)
        rs.set_rng_mode("independent", 754500 + k)
        pred = rs.Board(live).preview((0,)).total
        live.step(PlayHand(card_indices=(0,)))
        matches += live.last_score.total == pred
    assert matches <= 5, matches


# ----------------------------------------------------------------------------------------------------- the counter
def test_nopeek_sequence_equals_42404f6_call_for_call():
    """Replays the recorded 42404f6 run's consumption points (Scorer build, pure_score call, best_low call) through
    rust_score: a Board build for Scorer and pure_score, a bare take for best_low. Every NOPEEK seed must be equal."""
    if not TRACE.exists():
        pytest.skip(f"{TRACE} missing: run {TRACE_CMD}")
    events = [json.loads(ln) for ln in gzip.open(TRACE, "rt")]
    live = misprint_game(SEEDS[0], warm=True)
    calls = taken = 0
    for e in events:
        if e["ev"] == "mode":
            rs.set_rng_mode(e["mode"], e["base"])
            continue
        calls += 1
        assert rs.rng_mode() == e["mode"]
        if e["kind"] == "best_low":
            got = rs.take_seed()
        else:
            got = rs.Board(live).seed
        want = None if e["seed"] is None else f"NOPEEK{e['seed']}"
        assert got == want, e
        taken += want is not None
    kinds = {e["kind"] for e in events if e["ev"] == "call" and e["seed"] is not None}
    assert kinds == {"scorer", "pure_score", "best_low"}
    assert len({e["game"] for e in events if e["ev"] == "call"}) == 10
    assert calls > 1000 and taken > 500, (calls, taken)


# ----------------------------------------------------------------------------------------------------- the guard
class _Cache:                      # StateCache's shape: the live game behind `.game`
    def __init__(self, g):
        self.game = g


def test_guard_holds_on_the_live_game():
    prev = rs.set_guard(True)
    assert rs.guard_enabled() and rs.set_guard(True) is True
    rs.set_guard(prev)
    rs.set_guard(True)
    for mode in ("copy", "independent"):
        rs.set_rng_mode(mode, 754600)
        live = misprint_game(SEEDS[2], warm=True)
        h = live.state_hash()
        for target in (live, _Cache(live)):
            with rs.score_guard(target):
                for edit in (None, lambda d: d["current_round"].update(hands_left=4)):
                    for route in (None, "from_dict"):
                        board = rs.Board(target, edit, route=route)
                        preview_totals(board)
        assert live.state_hash() == h


def test_guard_fires_on_a_planted_write():
    live = misprint_game(SEEDS[3])
    with pytest.raises(rs.ScoreGuardError):
        with rs.score_guard(live):
            live.debug_set(money=99)
    with pytest.raises(rs.ScoreGuardError):
        with rs.score_guard(_Cache(live)):
            live.step(PlayHand(card_indices=(0,)))


def test_board_preview_guard_catches_a_write_to_the_live_game():
    """With the guard on, Board.preview checks the live game: a planted preview that writes to it raises."""
    rs.set_guard(True)
    live = misprint_game(SEEDS[4])
    board = rs.Board(live)
    assert board.preview((0,)).total > 0                     # the real board passes

    class Planted:                                            # a "board" whose preview reaches the live game
        def preview_play(self, combo):
            live.debug_set(money=99)
            return live.preview_play(combo)

    board.game = Planted()
    with pytest.raises(rs.ScoreGuardError):
        board.preview((0,))
