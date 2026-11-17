"""Stage 2 step 3, the 42404f6 side of the NOPEEK counter test: record every NOPEEK consumption point, call for call.

Runs the frozen pre-port checkout's own scripts (`~/.t3/worktrees/balatro_rl/pre-rust-port/scripts`, jackdaw 42404f6)
in a nopeek_check-style loop: per arm, `pure_score.set_rng_mode(mode[, base])`, a fresh `make_env(...)`, then 10 games
(game seeds 754001-754010, prefix "S2B3", a random masked policy). In three arms each hand-play state also gets two
`diagnose_hand_play.score_combo` calls (pure_score's own consumption point), interleaved with the wrappers' Scorers. Recorded, in order:
  {"ev": "mode", "mode", "base"}                       every set_rng_mode call (wrapped)
  {"ev": "call", "kind", "mode", "seed", "arm", "game", "t"}
      kind "scorer" / "pure_score": every `pure_score._freeze` call, classified by its caller (Scorer.__init__ or
      pure_score); kind "best_low": every `discard_menu.best_low` call. "seed" is the NOPEEK number the call took from
      `pure_score._nopeek_seeds` (a logging iterator re-installed after every set_rng_mode), or null when it took none.
Arms: copy and independent (as nopeek_check.py:74-80) for hand_features+scored_menu, then independent with base 754001
for discard_menu (all three kinds; a nonzero base), then copy again (nopeek_check's closing reset).

    taskset -c 5 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I \
        notes/decisions/rust_port/stage2/build/nopeek_trace_py.py   # writes nopeek_trace_42404f6.jsonl.gz next to it
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np

FROZEN = Path.home() / ".t3/worktrees/balatro_rl/pre-rust-port/scripts"
sys.path.insert(0, str(FROZEN))
import pure_score  # noqa: E402
import discard_menu  # noqa: E402
from evaluate import make_env  # noqa: E402
from diagnose_hand_play import prepare_state, score_combo  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402

assert Path(pure_score.__file__).resolve().parent == FROZEN.resolve(), pure_score.__file__
OUT = Path(__file__).resolve().parent / "nopeek_trace_42404f6.jsonl.gz"
GAME_SEEDS = range(754001, 754011)
POLICY_SEED = 754900
MAX_STEPS = 300

events: list[dict] = []
ctx = {"arm": None, "game": None, "t": None}
_taken: list[int] = []          # seeds the logging iterator handed out since the last read


class LoggingCount:
    def __init__(self, it):
        self._it = it

    def __iter__(self):
        return self

    def __next__(self):
        n = next(self._it)
        _taken.append(n)
        return n


_orig_set = pure_score.set_rng_mode


def set_rng_mode(mode, seed_base=0):
    prev = _orig_set(mode, seed_base)
    pure_score._nopeek_seeds = LoggingCount(pure_score._nopeek_seeds)  # noqa: SLF001
    events.append({"ev": "mode", "mode": mode, "base": seed_base})
    return prev


pure_score.set_rng_mode = set_rng_mode
pure_score._nopeek_seeds = LoggingCount(pure_score._nopeek_seeds)  # noqa: SLF001

_orig_freeze = pure_score._freeze  # noqa: SLF001


def _call(kind, fn, *a, **kw):
    _taken.clear()
    mode = pure_score.rng_mode()
    out = fn(*a, **kw)
    assert len(_taken) <= 1, (kind, _taken)
    events.append({"ev": "call", "kind": kind, "mode": mode, "seed": _taken[0] if _taken else None, **ctx})
    _taken.clear()
    return out


def _freeze(gs, cards):
    caller = sys._getframe(1).f_code.co_name  # noqa: SLF001
    kind = {"__init__": "scorer", "pure_score": "pure_score"}[caller]
    return _call(kind, _orig_freeze, gs, cards)


pure_score._freeze = _freeze  # noqa: SLF001
_orig_best_low = discard_menu.best_low


def best_low(gs, hand):
    # best_low's own _score_frozen calls never reach _freeze; its consumption is the explicit next() at dm:66-67
    return _call("best_low", _orig_best_low, gs, hand)


discard_menu.best_low = best_low


def play_arm(arm: str, env_kw: dict, diag: bool) -> None:
    env = make_env(max_steps=MAX_STEPS, seed_prefix="S2B3", **env_kw)
    rng = np.random.default_rng(POLICY_SEED)
    for g in GAME_SEEDS:
        ctx.update(arm=arm, game=g, t=0)
        env.reset(seed=g)
        done, t = False, 0
        while not done:
            t += 1
            ctx["t"] = t
            mask = env.action_masks()
            if diag and env._phase() == PLAYING_PHASE:  # noqa: SLF001   diagnose_hand_play's per-combo pure_score
                gs = prepare_state(env.raw_state)
                for combo in ((0,), (0, 1)):
                    score_combo(gs, combo)
            _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(mask))))
            done = term or trunc


def main() -> None:
    t0 = time.perf_counter()
    arms = [("copy_hf", "copy", 0, dict(hand_features=True, scored_menu=True), True),
            ("indep_hf", "independent", 0, dict(hand_features=True, scored_menu=True), True),
            ("indep_dm_base", "independent", 754001, dict(discard_menu=True), True),
            ("copy_dm", "copy", 0, dict(discard_menu=True), False)]
    for arm, mode, base, kw, diag in arms:
        ctx.update(arm=arm, game=None, t=None)
        pure_score.set_rng_mode(mode, base) if base else pure_score.set_rng_mode(mode)
        play_arm(arm, kw, diag)
        n = sum(1 for e in events if e["ev"] == "call" and e["arm"] == arm)
        print(f"{arm}: {n} calls ({time.perf_counter() - t0:.0f} s)", flush=True)
    pure_score.set_rng_mode("copy")
    with gzip.open(OUT, "wt") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    calls = [e for e in events if e["ev"] == "call"]
    by = {}
    for e in calls:
        by[(e["kind"], e["mode"], e["seed"] is not None)] = by.get((e["kind"], e["mode"], e["seed"] is not None), 0) + 1
    print("counts (kind, mode, took_seed):", by)
    print(f"wrote {OUT}: {len(events)} events")


if __name__ == "__main__":
    main()
