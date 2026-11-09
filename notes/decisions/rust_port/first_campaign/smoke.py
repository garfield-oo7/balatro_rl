"""First-campaign fact 1: do shop02's finals load and act in the Rust env (CompatGymEnv + shop02's wrappers)?

Usage: taskset -c 5 env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 py-rust023/bin/python smoke.py WORKTREE ZIP [ZIP...]
Builds evaluate.make_env's stack for shop02's flags (honest + discard menu, actions 640, shop_actions) but with
rust_shop_view.ShopActionsWrapper (the branch's evaluate.make_env still imports the 42404f6 shop_view wrapper).
Compares spaces with the zip's saved spaces, loads the model, plays 200 steps per zip on game seeds 796001+.
Writes nothing but stdout.
"""
import sys
import time
from collections import Counter
from pathlib import Path

wt = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(wt / "scripts"))

import numpy as np  # noqa: E402
import torch  # noqa: E402

torch.set_num_threads(1)

from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
try:
    from balatro_wrappers import engine_label
except ImportError:
    engine_label = lambda: "42404f6 (pre-rust-port scripts)"  # noqa: E731
from hand_features import HandSummaryWrapper  # noqa: E402
try:
    from rust_shop_view import ShopActionsWrapper  # noqa: E402
except ImportError:
    ShopActionsWrapper = None
from sb3_contrib import MaskablePPO  # noqa: E402
from stable_baselines3.common.save_util import load_from_zip_file  # noqa: E402

import shop_head  # noqa: E402,F401  (custom policy class must be importable)


MODE = __import__("os").environ.get("SMOKE_MODE", "rust_view")


def build():
    if MODE == "f6":                       # 42404f6: the frozen checkout's evaluate.make_env
        from evaluate import make_env
        return make_env(seed_prefix="SMOKE", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
    if MODE == "branch_make_env":          # the branch's evaluate.make_env as it is today (42404f6 shop_view wrapper)
        from evaluate import make_env
        return make_env(seed_prefix="SMOKE", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
    env = RunWrapper(make_base_env(max_steps=600, seed_prefix="SMOKE", full_combos=True, actions=640), mask_idle=True)
    env = HandSummaryWrapper(env, scored_menu=True, honest=True, discard_menu=True, discard_draws=6)
    return ShopActionsWrapper(env)


def space_report(name, a, b):
    if a == b:
        print(f"  {name}: EQUAL")
        return True
    print(f"  {name}: DIFFER")
    if hasattr(a, "spaces"):
        for k in sorted(set(a.spaces) | set(b.spaces)):
            sa, sb = a.spaces.get(k), b.spaces.get(k)
            if sa != sb:
                print(f"    key {k}: env {sa} vs zip {sb}")
    else:
        print(f"    env {a} vs zip {b}")
    return False


print("engine:", engine_label(), "mode:", MODE)
env = build()
for zp in sys.argv[2:]:
    print(f"== {zp}")
    data, _, _ = load_from_zip_file(zp, device="cpu", print_system_info=False)
    ok_o = space_report("observation_space", env.observation_space, data["observation_space"])
    ok_a = space_report("action_space", env.action_space, data["action_space"])
    print("  policy_class:", data["policy_class"], "num_timesteps:", data.get("num_timesteps"))
    model = MaskablePPO.load(zp, device="cpu")
    steps, games, phases, acts, nonfinite = 0, 0, Counter(), Counter(), 0
    blinds = []
    seed = 796001
    obs, info = env.reset(seed=seed)
    t0 = time.perf_counter()
    while steps < int(__import__("os").environ.get("SMOKE_STEPS", "200")):
        mask = env.action_masks()
        a, _ = model.predict(obs, action_masks=mask, deterministic=True)
        a = int(a)
        assert mask[a], f"model chose a masked action {a}"
        phases[env._phase()] += 1  # noqa: SLF001
        acts[getattr(env.action_table[a], "action_type", "?").__str__() if a < len(env.action_table) else "?"] += 1
        obs, r, term, trunc, info = env.step(a)
        nonfinite += sum(int(not np.all(np.isfinite(v))) for v in obs.values())
        steps += 1
        if term or trunc:
            games += 1
            blinds.append(int(info.get("run/blinds_beaten", 0)))
            seed += 1
            obs, info = env.reset(seed=seed)
    dt = time.perf_counter() - t0
    print(f"  played {steps} steps, {games} finished games (blinds {blinds}), seeds 796001-{seed}, {steps/dt:.1f} steps/s")
    print(f"  phases {dict(phases)}")
    print(f"  action types {dict(acts)}")
    print(f"  non-finite obs arrays: {nonfinite}; over_cap {dict(env.over_cap)}")
    print(f"  RESULT spaces_equal={ok_o and ok_a}")
