"""Record or check the discard menu on a fixed set of hand states (run10 speed-up, notes/decisions/advisor/
run10_speedup_plan.md). The states come from deterministic walks: random legal play on training-style seeds
(640-action table) and run07_s1 greedy on panel seeds (500-action table, states with jokers). At each hand-play
state with a discard left, the feature is computed and its two arrays and every `rng.choice` draw are kept.
`check` replays the same walks with the code under `--code-dir` and compares bytes. The walks themselves do not
read the feature (random play uses the mask; run07's observation has no discard menu), so both sides see the
same states whatever the feature code.

Usage:
    .balatro/bin/python scripts/discard_fixture.py record --code-dir scripts --out tests/fixtures/discard_menu.pkl
    .balatro/bin/python scripts/discard_fixture.py check  --code-dir scripts --fixture tests/fixtures/discard_menu.pkl

jackdaw 0.2.3 (Stage 2 step 8 of the Rust port): the walks read the env's state through the wrapper's StateCache
(`env.cache`) and 42404f6's top-level `discards_left` through the per-episode memo (`env.memo`, HandSummaryWrapper);
the menu is computed with `memo=env.memo` under `rust_score.score_guard`. With `--panel-seeds 0` the check compares the
random part only (the fixture's states tagged "random ...", in order): the panel part plays run07_s1 on panel seeds,
which the Stage 2 port tests may not use (plan:419), and its model on Rust is a Stage 3 item.
"""
from __future__ import annotations

import argparse
import pickle
import subprocess
import sys
import time
from pathlib import Path


def _walks(args):
    import numpy as np
    from evaluate import make_env
    from hand_features import PLAYING_PHASE
    from honest_view import score_bounds
    import discard_menu as dm
    import rust_score

    draws_log: list = []
    real_rng = dm.np.random.default_rng

    class _Rec:
        def __init__(self, seed):
            self.g = real_rng(seed)
            draws_log.append(("seed", int(seed)))

        def choice(self, *a, **k):
            out = self.g.choice(*a, **k)
            draws_log.append(("idx", out.tobytes()))
            return out

    class _NumpyShim:                 # discard_menu's own `np`: numpy, except default_rng records its draws
        random = type("R", (), {"default_rng": _Rec})

        def __getattr__(self, name):
            return getattr(np, name)

    dm.np = _NumpyShim()
    states, spent = [], 0.0

    def at_state(env, size, tag):
        nonlocal spent
        cache, table = env.cache, env.action_table
        bounds = score_bounds(cache, PLAYING_PHASE)
        start = len(draws_log)
        with rust_score.score_guard(cache):
            t0 = time.perf_counter()
            p, r = dm.compute_discard_menu(cache, PLAYING_PHASE, bounds, table, size, memo=env.memo)
            spent += time.perf_counter() - t0
        states.append({"tag": tag, "p": p.tobytes(), "r": r.tobytes(), "draws": draws_log[start:]})

    env = make_env(discard_menu=True, actions=640)
    for seed in range(11, 11 + args.random_seeds):
        rng = np.random.default_rng(seed)
        obs, _ = env.reset(seed=seed)
        n, done, step = 0, False, 0
        while not done and n < args.per_seed:
            if env._phase() == PLAYING_PHASE and env.memo.get(0) > 0:  # noqa: SLF001
                at_state(env, 640, f"random s{seed} step{step}")
                n += 1
            obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
            done, step = term or trunc, step + 1

    if args.panel_seeds:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(args.model, device="cpu")
        env = make_env(honest_menu=True)
        for seed in range(100000, 100000 + args.panel_seeds):
            obs, _ = env.reset(seed=seed)
            done, step = False, 0
            while not done:
                if env._phase() == PLAYING_PHASE and env.memo.get(0) > 0:  # noqa: SLF001
                    at_state(env, 500, f"run07_s1 panel {seed} step{step}")
                a = int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0])
                obs, _, term, trunc, _ = env.step(a)
                done, step = term or trunc, step + 1
    return states, spent


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["record", "check"])
    p.add_argument("--code-dir", required=True)
    p.add_argument("--out", default=None)
    p.add_argument("--fixture", default=None)
    p.add_argument("--random-seeds", type=int, default=30)
    p.add_argument("--per-seed", type=int, default=8)
    p.add_argument("--panel-seeds", type=int, default=5)
    p.add_argument("--model", default=str(Path(__file__).resolve().parent.parent / "runs/run07_s1/final.zip"), help="run07_s1 (the main checkout's runs/ when run from a worktree)")
    args = p.parse_args()
    code = Path(args.code_dir).resolve()
    sys.path.insert(0, str(code))
    states, spent = _walks(args)
    nonzero = sum(1 for s in states if any(s["p"]) or any(s["r"]))
    commit = subprocess.run(["git", "-C", str(code), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(code), "status", "--porcelain", "scripts"], capture_output=True, text=True).stdout.strip()
    print(f"{len(states)} states ({nonzero} with a nonzero feature), {sum(len(s['draws']) for s in states)} draw records, "
          f"feature time {spent:.2f} s, code {code} at {commit[:7]}{' +dirty' if dirty else ''}")
    if args.mode == "record":
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        pickle.dump({"commit": commit, "states": states, "seconds": spent}, open(args.out, "wb"))
        print(f"wrote {args.out}")
        return
    ref = pickle.load(open(args.fixture, "rb"))
    old = ref["states"] if args.panel_seeds else [s for s in ref["states"] if s["tag"].startswith("random ")]
    bad = [i for i, (a, b) in enumerate(zip(old, states)) if a != b]
    if len(old) != len(states) or bad:
        print(f"MISMATCH: {len(old)} vs {len(states)} states; first differing: {[old[i]['tag'] for i in bad[:5]]}")
        sys.exit(1)
    print(f"IDENTICAL: all {len(states)} states, arrays and draws bitwise equal to the fixture from {ref['commit'][:7]}; "
          f"feature time {ref['seconds']:.2f} s -> {spent:.2f} s ({ref['seconds'] / spent:.2f}x)")


if __name__ == "__main__":
    main()
