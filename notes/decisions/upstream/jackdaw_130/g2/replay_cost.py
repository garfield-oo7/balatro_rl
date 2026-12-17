"""Unit 6.1 cost timing (adapter_design.md section 3, "Cost"): `NativeEnv.replay_play_orders` on `_jo_board` boards
with 5, 6, 7 and 8 jokers, every order (n!, Steinhaus-Johnson-Trotter: one adjacent swap apart), against the same
number of agent's-order replays (no swap), so the swap's share shows. The method is single-threaded; the process is
held to 2 threads (RAYON_NUM_THREADS=2, OMP_NUM_THREADS=2). Each timing is the best of `REPEATS`.

    RAYON_NUM_THREADS=2 OMP_NUM_THREADS=2 .venvs/py-j130/bin/python notes/decisions/upstream/jackdaw_130/g2/replay_cost.py
"""
from __future__ import annotations

import json
import math
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tests"))
import unit6_support as u  # noqa: E402

import balatro_native as bn  # noqa: E402
from native_env import NativeEnv  # noqa: E402

REPEATS = 3
DEAL = 1098470
# Scoring jokers of every kind (mult, x mult, chips, per-card, editions); the 6th to 8th are Negative (slots).
JOKERS = [{"op": "add", "key": "j_joker"}, {"op": "add", "key": "j_cavendish", "edition": "polychrome"},
          {"op": "add", "key": "j_greedy_joker"}, {"op": "add", "key": "j_banner", "edition": "foil"},
          {"op": "add", "key": "j_scary_face", "edition": "holo"}, {"op": "add", "key": "j_abstract", "edition": "negative"},
          {"op": "add", "key": "j_half", "edition": "negative"}, {"op": "add", "key": "j_bloodstone", "edition": "negative"}]


def board_env(n: int) -> tuple[NativeEnv, int]:
    env = NativeEnv(seed_prefix="EVAL", **u.scoring_flags())
    env.reset(seed=DEAL)
    env.step(next(i for i, t in enumerate(env.native.table_tuples()) if t[0] == u.SELECT_BLIND))
    env.native.inject_snapshot(bn._native._jo_board(env.native.snapshot(), json.dumps(JOKERS[:n])))
    held = json.loads(env.native.snapshot())["areas"]["jokers"]
    assert len(held) == n, f"{len(held)} jokers held, wanted {n}"
    a = next(i for i, t in enumerate(env.native.table_tuples()) if t[0] == u.PLAY_HAND and len(t[2] or []) == 5)
    return env, a


def best(fn) -> float:
    out = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t0)
    return min(out)


def main() -> None:
    print(f"# {platform.platform()} {platform.processor()} python {platform.python_version()}")
    print("n_jokers\torders\thand_s\tper_play_us\tno_swap_per_play_us\tswap_share")
    for n in (5, 6, 7, 8):
        env, a = board_env(n)
        orders = list(u.sjt_orders(n))
        same = [list(range(n))] * len(orders)
        outcomes, _, _ = env.native.replay_play_orders(a, orders)
        assert len(outcomes) == math.factorial(n) and all(e is None for _, _, e in outcomes)
        full = best(lambda: env.native.replay_play_orders(a, orders))
        flat = best(lambda: env.native.replay_play_orders(a, same))
        k = len(orders)
        print(f"{n}\t{k}\t{full:.4f}\t{full / k * 1e6:.1f}\t{flat / k * 1e6:.1f}\t{(full - flat) / full:.2f}")


if __name__ == "__main__":
    main()
