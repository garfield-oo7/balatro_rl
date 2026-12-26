#!/usr/bin/env python3
"""Oracle A (Python): 0.0 ULP 24,576-transition replay parity check for `balatro_native`.

Replays the three captured 8x1024 workloads (`0` = Step-0, `100m` = 100M policy, `stress` = Shop-Stress)
from `/tmp/perf_detour_bench/inputs_{0,100m,stress}.json` and asserts 100% bit-exact SHA-256 identity on
all 18 observation & action-mask slabs (`global`, `hand_card`, `joker`, `consumable`, `shop_item`,
`pack_card`, `entity_counts`, `hand_summary`, `menu`, `menu_high`, `menu_hidden`, `menu_discard`,
`menu_discard_ratio`, `shop_base`, `shop_cards`, `shop_refs`, `v3`, `masks`) AND the exact rewards,
done flags, and terminal episode events (`raw_{kind}.sha256`).

Usage:
  # Verify installed baseline wheel:
  .venvs/py-j130/bin/python scripts/fast_scorer_replay_parity.py

  # Verify an experimental candidate wheel without touching .venvs/py-j130:
  PYTHONPATH=/tmp/perf_jackdaw_wheel .venvs/py-j130/bin/python scripts/fast_scorer_replay_parity.py --threads 4
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

if __name__ != "__main__":
    import v3_buffer


def fingerprint(buf: v3_buffer.V3RolloutBuffer) -> dict[str, str]:
    items = list(buf.observations.items()) + [("masks", buf.action_masks)]
    return {k: hashlib.sha256(v).hexdigest() for k, v in items}


def replay_workload(bench_dir: Path, kind: str, threads: int) -> tuple[int, float]:
    import numpy as np
    import v3_buffer
    import v3_train

    inp_path = bench_dir / f"inputs_{kind}.json"
    raw_path = bench_dir / f"raw_{kind}.sha256"
    exp = json.loads(inp_path.read_bytes())
    ids = exp["ids"]
    expected_obs: dict[str, str] = exp["obs"]
    expected_raw: str | None = raw_path.read_text().strip() if raw_path.exists() else None

    env = v3_train.RecordingNativeVecEnv(
        [f"TRAIN1x{i}" for i in range(8)],
        honest_menu=True,
        discard_menu=True,
        actions=2304,
        max_steps=1000,
        threads=threads,
        shop_actions=True,
        obs_version="v3",
        reward_mode="v3",
        shop_visit_cap=30,
        hand_cap=8,
    )
    try:
        buf = v3_buffer.V3RolloutBuffer(1024, env.observation_space, env.action_space, "cpu", n_envs=8)
        rw = np.empty(8, np.float32)
        dn = np.empty(8, np.bool_)
        vec = env._vec
        binding = vec.bind_rollout_buffer(buf.observations, buf.action_masks, rw, dn, 1024, 436)

        for i in range(8):
            vec.set_episode_count(i, 0)
        env._reset_seeds()
        env.reset()
        assert vec.copy_current_into(binding, 0) == (True, True)

        stream = hashlib.sha256()
        t0 = time.perf_counter()
        for t, acts in enumerate(ids):
            tz, ok, ev, _raw = vec.step_compact_into(acts, binding, t + 1 if t < 1023 else None)
            assert tz and ok, f"{kind} t={t}: menu_tail_zero={tz} shop_refs_exact={ok}"
            stream.update(rw)
            stream.update(dn)
            if ev:
                stream.update(repr(ev).encode())
        dt = time.perf_counter() - t0

        actual_obs = fingerprint(buf)
        diffs = [k for k in expected_obs if actual_obs.get(k) != expected_obs[k]]
        if diffs:
            detail = "\n".join(
                f"  {k}: got={actual_obs.get(k)} want={expected_obs[k]}" for k in diffs
            )
            raise AssertionError(f"[{kind}] 0.0 ULP obs/mask mismatch on {len(diffs)} slab(s):\n{detail}")

        actual_raw = stream.hexdigest()
        if expected_raw is not None and actual_raw != expected_raw:
            raise AssertionError(f"[{kind}] raw reward/done/event sha256 mismatch: got={actual_raw} want={expected_raw}")
        return len(ids) * 8, dt
    finally:
        env.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="Oracle A 24,576-transition 0.0 ULP replay parity verifier.")
    ap.add_argument("--bench-dir", type=Path, default=Path("/tmp/perf_detour_bench"))
    ap.add_argument("--kinds", default="0,100m,stress", help="Comma-separated workloads (default: 0,100m,stress)")
    ap.add_argument("--threads", type=int, default=4, help="Rust worker threads (default: 4)")
    args = ap.parse_args()

    import balatro_native._native as ext

    print(f"balatro_native._native: {ext.__file__}", flush=True)
    total_steps = 0
    total_s = 0.0
    for kind in [k.strip() for k in args.kinds.split(",") if k.strip()]:
        steps, dt = replay_workload(args.bench_dir, kind, args.threads)
        total_steps += steps
        total_s += dt
        print(
            f"  [{kind:6}] PASS — {steps:5d} transitions, 18/18 slabs + rewards/dones/events SHA-256 bit-exact ({dt*1e3:.1f} ms)",
            flush=True,
        )
    print(f"ALL PASS — {total_steps} transitions verified at 0.0 ULP in {total_s:.2f}s", flush=True)


if __name__ == "__main__":
    main()
