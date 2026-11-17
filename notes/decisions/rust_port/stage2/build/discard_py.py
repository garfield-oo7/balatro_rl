"""Stage 2 step 2.2: discard-menu walks, 42404f6 side (py-42404f6, one core).

Env: the frozen `evaluate.make_env(discard_menu=True, actions=A)`, A = 640 (run10) and 500. Walk policy: the frozen
scripts/discard_fixture.py random part, unchanged: per seed `np.random.default_rng(seed)`, a uniform draw over the
mask's legal indices each step.
  * fixture seeds 11-40 (discard_fixture.py's random part, non-panel): the walk stops where the fixture's stops (after
    8 hand-play states with the top-level discards_left > 0); those 8 states are marked fixture_pick;
  * Stage 2 seeds 751301-751330: the whole episode.
Every hand-play state is recorded (also those where the stale memo is absent or 0, where the menu is all zero).

Per state: the converted state (Stage 2 converter with the run history), the action table, the discards_left memo
(42404f6's top-level value: None before the episode's first play), last_score_result.total, every observation key,
score_bounds' output (need and per combo low, high, hand type), and compute_discard_menu's intermediates from an
instrumented call (every patch in place only for that call): `_state_seed`, keep_sets, per keep-set the discarded
positions and the slot, every rng.choice draw, best_low per drawn hand (the hand as fronts and centers), every combo's
low total inside it, and the two arrays. The instrumented arrays are checked bit-equal to the observation's.
Usage: discard_py.py OUTDIR ACTIONS fixture|stage2"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4] / "tests" / "parity"))
import exporter as X  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402
from honest_view import score_bounds  # noqa: E402
import discard_menu as dm  # noqa: E402
import pure_score  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402

PER_SEED = 8                               # discard_fixture.py --per-seed default


def card_id(c):
    return [c.card_key, c.center_key]


def instrumented(raw, table, size):
    """compute_discard_menu(raw, PLAYING_PHASE, score_bounds(raw, PLAYING_PHASE), table, size) with every intermediate
    logged (discard_fixture.py's numpy shim plus wraps of _state_seed, keep_sets, best_low and _score_frozen)."""
    log: list = []
    real_np, real_seed, real_keep, real_best, real_frozen = dm.np, dm._state_seed, dm.keep_sets, dm.best_low, pure_score._score_frozen  # noqa: SLF001

    class Rec:
        def __init__(self, seed):
            self.g = np.random.default_rng(seed)
            log.append(["rng_seed", int(seed)])

        def choice(self, *a, **k):
            out = self.g.choice(*a, **k)
            log.append(["choice", [int(x) for x in out]])
            return out

    class Shim:
        random = type("R", (), {"default_rng": Rec})

        def __getattr__(self, name):
            return getattr(np, name)

    def state_seed(hand, deck, need, gs):
        v = real_seed(hand, deck, need, gs)
        log.append(["state_seed", int(v), {"hand": [card_id(c) for c in hand], "deck_len": len(deck), "need": need,
                                          "hands_left": int(gs.get("hands_left", 0)),
                                          "discards_left": int(gs.get("discards_left", 0))}])
        return v

    def keep_sets(hand, best):
        out = real_keep(hand, best)
        log.append(["keep_sets", [list(k) for k in out], list(best)])
        return out

    def best_low(gs, hand):
        log.append(["best_low_hand", [card_id(c) for c in hand]])
        v = real_best(gs, hand)
        log.append(["best_low", int(v)])
        return v

    def score_frozen(gs, blob, combo, rng_override=None, state_patch=None):
        r = real_frozen(gs, blob, combo, rng_override, state_patch)
        log.append(["combo_low", list(combo), int(r.total)])
        return r

    bounds = score_bounds(raw, PLAYING_PHASE)
    dm.np, dm._state_seed, dm.keep_sets, dm.best_low = Shim(), state_seed, keep_sets, best_low  # noqa: SLF001
    pure_score._score_frozen = score_frozen  # noqa: SLF001
    try:
        p, r = dm.compute_discard_menu(raw, PLAYING_PHASE, bounds, table, size)
    finally:
        dm.np, dm._state_seed, dm.keep_sets, dm.best_low = real_np, real_seed, real_keep, real_best  # noqa: SLF001
        pure_score._score_frozen = real_frozen  # noqa: SLF001
    bjson = None if bounds is None else {"need": bounds[0], "combos": [[list(c), lo, hi, t] for c, lo, hi, t in bounds[1]]}
    return p, r, log, bjson


def run(outdir, actions, part):
    assert pure_score.rng_mode() == "copy"
    env = make_env(discard_menu=True, actions=actions)
    seeds = range(11, 41) if part == "fixture" else range(751301, 751331)
    tot = {"states": 0, "fixture_pick": 0, "nonzero": 0, "memo_absent": 0, "memo_stale": 0}
    for seed in seeds:
        assert not X.forbidden(seed)
        card_module.reset_sort_id_counter()
        tracker = X.Tracker()
        original = X.hook_wrapper_step(type(env), lambda e: tracker)
        try:
            rng = np.random.default_rng(seed)
            obs, _ = env.reset(seed=seed)
            tracker.observe(env.raw_state)
            n, done, step = 0, False, 0
            with X.gz_writer(os.path.join(outdir, f"a{actions}_s{seed}.jsonl.gz")) as f:
                while not done and (part != "fixture" or n < PER_SEED):
                    raw = env.raw_state
                    if env._phase() == PLAYING_PHASE:  # noqa: SLF001
                        pick = part == "fixture" and int(raw.get("discards_left", 0)) > 0
                        with X.Guard(raw):
                            p, r, log, bjson = instrumented(raw, env.action_table, actions)
                            snap = X.snap(raw, tracker.hist)
                        assert p.tobytes() == np.asarray(obs["menu_discard"]).tobytes()
                        assert r.tobytes() == np.asarray(obs["menu_discard_ratio"]).tobytes()
                        cr = raw["current_round"]["discards_left"]
                        rec = {"seed": seed, "step": step, "actions": actions, "fixture_pick": pick, "snap": snap,
                               "table": X.table(env), "memo_discards_left": X.memo(raw),
                               "live_discards_left": int(cr), "last_score_total": X.last_total(raw),
                               "obs": {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(obs.items())},
                               "bounds": bjson, "menu_log": log}
                        f.write(json.dumps(rec) + "\n")
                        tot["states"] += 1
                        tot["fixture_pick"] += pick
                        tot["nonzero"] += bool(p.any() or r.any())
                        tot["memo_absent"] += X.memo(raw) is None
                        tot["memo_stale"] += X.memo(raw) is not None and X.memo(raw) != int(cr)
                        n += pick
                    obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
                    done, step = term or trunc, step + 1
        finally:
            type(env).step = original
    return tot


if __name__ == "__main__":
    outdir, actions, part = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    os.makedirs(outdir, exist_ok=True)
    tot = run(outdir, actions, part)
    print(json.dumps({"actions": actions, "part": part, **tot}), flush=True)
    json.dump(tot, open(os.path.join(outdir, f"summary_a{actions}_{part}.json"), "w"), indent=1)
