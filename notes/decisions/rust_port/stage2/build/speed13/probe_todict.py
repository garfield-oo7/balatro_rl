"""Stage 2 step 13, follow-up 1 (diagnosis only): where the snapshot JSON decodes per hand-play decision come from.

Wraps jackdaw.core.game.Game's `to_dict`, `from_dict`, `replace_state`, `clone` and `_view` (the JSON view behind
`Game.hand`, `.deck`, `.jokers`, `.blind`, `.last_score`, ...) with counters and timers, keyed by the call site: the first
frame in this worktree's `scripts/` (file:line function), plus the jackdaw property for a view. Nothing in scripts/ or
tests/ is changed; the wraps live in this process only.

Two parts, per env (run07: honest menu, 500; run10: discard menu, 640), this worktree's evaluate.make_env:
  native  random legal play (default_rng(0)), resets 762001 upward; every env.step is one bucket, attributed to the
          phase of the state it produces and, in hand play, to that board's class by
          rust_score.Scorer(live, view="honest").deterministic (computed with the counters off);
  random  2.1 golden honest records (JRU_S2DATA golden/honest) whose board is random (Scorer.deterministic False),
          installed with the Stage 1 test-only install_game (counters off), then the wrapper's own `_augment` counted
          (the observation pass only: no step, no score check, no RunWrapper reads).
Usage: probe_todict.py ENV N_HAND_STEPS N_RANDOM OUT.json"""
from __future__ import annotations

import collections
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[5]
SCRIPTS = str(PORT / "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, str(PORT / "tests"))

from jackdaw.core import game as jg  # noqa: E402
from evaluate import make_env  # noqa: E402
import rust_score as rs  # noqa: E402

FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}
ON = [False]
REC: collections.Counter = collections.Counter()      # (method, site) -> calls, in the current bucket
TIM: collections.Counter = collections.Counter()      # (method, site) -> seconds


def site(depth_start: int = 2) -> str:
    f = sys._getframe(depth_start)
    prop = None
    while f is not None:
        fn = f.f_code.co_filename
        if fn.startswith(SCRIPTS):
            return f"{os.path.basename(fn)}:{f.f_lineno} {f.f_code.co_name}" + (f" [{prop}]" if prop else "")
        if fn.endswith("jackdaw/core/game.py") and f.f_code.co_name not in ("_view", "_cards"):
            prop = f.f_code.co_name
        f = f.f_back
    return "outside scripts" + (f" [{prop}]" if prop else "")


def wrap(name, kind="method"):
    real = getattr(jg.Game, name)
    if kind == "classmethod":
        real = real.__func__

        def f(cls, *a, **k):
            if not ON[0]:
                return real(cls, *a, **k)
            key = (name, site())
            t0 = time.perf_counter()
            out = real(cls, *a, **k)
            TIM[key] += time.perf_counter() - t0
            REC[key] += 1
            return out
        setattr(jg.Game, name, classmethod(f))
        return

    def f(self, *a, **k):
        if not ON[0]:
            return real(self, *a, **k)
        key = (name if name != "_view" else f"view:{a[0]}", site())
        t0 = time.perf_counter()
        out = real(self, *a, **k)
        TIM[key] += time.perf_counter() - t0
        REC[key] += 1
        return out
    setattr(jg.Game, name, f)


for n in ("to_dict", "replace_state", "clone", "_view"):
    wrap(n)
wrap("from_dict", "classmethod")


def det_of(env) -> bool:
    return bool(rs.Scorer(env.cache, view="honest").deterministic)


class Bucket:
    def __init__(self):
        self.n = 0
        self.wall = 0.0
        self.calls = collections.Counter()
        self.time = collections.Counter()

    def add(self, wall):
        self.n += 1
        self.wall += wall
        self.calls.update(REC)
        self.time.update(TIM)

    def table(self):
        rows = []
        for key in sorted(self.calls, key=lambda k: -self.time[k]):
            rows.append({"method": key[0], "site": key[1], "calls_per_decision": round(self.calls[key] / max(self.n, 1), 3),
                         "ms_per_decision": round(1000 * self.time[key] / max(self.n, 1), 3),
                         "share_of_time": round(self.time[key] / self.wall, 4) if self.wall else None})
        return {"decisions": self.n, "ms_per_decision_wall": round(1000 * self.wall / max(self.n, 1), 3), "rows": rows}


def native(kind, n_hand):
    env = make_env(max_steps=600, seed_prefix="BENCH", full_combos=True, **FLAGS[kind])
    rng = np.random.default_rng(0)
    seed = 762001
    env.reset(seed=seed)
    buckets = collections.defaultdict(Bucket)
    hand = 0
    while hand < n_hand:
        a = int(rng.choice(np.flatnonzero(env.action_masks())))
        REC.clear(); TIM.clear()
        ON[0] = True
        t0 = time.perf_counter()
        _, _, term, trunc, _ = env.step(a)
        wall = time.perf_counter() - t0
        ON[0] = False
        if env._phase() == "selecting_hand":  # noqa: SLF001
            b = "hand_det" if det_of(env) else "hand_random"
            hand += 1
        else:
            b = "other_phase"
        buckets[b].add(wall)
        if term or trunc:
            seed += 1
            assert 762001 <= seed <= 769999
            env.reset(seed=seed)
    return {k: v.table() for k, v in buckets.items()}, seed


def random_boards(kind, n):
    import gzip
    import test_rs_support as S
    from jackdaw.core import Game
    env = make_env(max_steps=600, seed_prefix="BENCH", full_combos=True, **FLAGS[kind])
    d = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata")) / "golden" / "honest"
    buckets = collections.defaultdict(Bucket)
    for p in sorted(d.glob("s*.jsonl.gz")):
        for ln in gzip.open(p, "rt"):
            rec = json.loads(ln)
            if rec["phase"] != "selecting_hand" or not rec.get("answers"):
                continue
            game = Game.from_dict(S.canon.from_json_compatible(rec["snap"]))
            o = S.install_game(env.env, game)
            env.memo.value = rec["memo_discards_left"]
            det = det_of(env)
            if det and buckets["transfer_det"].n >= n:
                continue
            REC.clear(); TIM.clear()
            ON[0] = True
            t0 = time.perf_counter()
            env._augment(o)  # noqa: SLF001
            wall = time.perf_counter() - t0
            ON[0] = False
            buckets["transfer_det" if det else "transfer_random"].add(wall)
            if buckets["transfer_random"].n >= n and buckets["transfer_det"].n >= n:
                return {k: v.table() for k, v in buckets.items()}
    return {k: v.table() for k, v in buckets.items()}


if __name__ == "__main__":
    kind, n_hand, n_rand, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    rs.set_rng_mode("copy")
    nat, last = native(kind, n_hand)
    res = {"env": kind, "native": nat, "native_last_seed": last, "transfer": random_boards(kind, n_rand)}
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    for part in ("native", "transfer"):
        for b, t in res[part].items():
            print(f"== {kind} {part} {b}: {t['decisions']} decisions, {t['ms_per_decision_wall']} ms each")
            for r in t["rows"][:14]:
                print(f"   {r['calls_per_decision']:7.2f} calls {r['ms_per_decision']:8.3f} ms {100*(r['share_of_time'] or 0):5.1f}%  {r['method']:24s} {r['site']}")
