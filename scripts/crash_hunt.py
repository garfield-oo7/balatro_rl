"""Model-play hunt for the refused-consumable crash (shop04 plan section 4 step 1, R5; owner round 5 Q4 = A).

The trained models play fresh non-panel games with the crash capture armed (`crash_capture.py`), trying to reach the
state shop02x_s2 crashed in (`IllegalActionError: the consumable can't be used now`, a consumable use the mask offered
and the engine refused). Model play reaches the late antes and full consumable slots far more often than random play.
Actions are SAMPLED from the policy (deterministic=False): the crash happened in training, where actions are sampled,
and the greedy panels (several thousand games) never hit it.

    crash_hunt.py --route eval   --minutes 55 --seed-offset 600000 --out logs/crash_hunt/eval.jsonl   (official wheel venv)
    crash_hunt.py --route native --minutes 55 --prefix HUNT6x       --out logs/crash_hunt/native.jsonl (campaign venv)

- eval: one env through `evaluate.make_env` (the panel's flags), `CrashCaptureWrapper`; game seeds seed-offset + k
  (the reserved hunt range 600000-604999, logged in the campaign log; clear of every range in use).
- native: one `NativeVecEnv` of --n-envs envs (the hook in step_wait), deals `<prefix><i>_<episode>`; a prefix no
  other job uses. After a failure the vector is rebuilt with the next prefix generation.
- Models rotate per game (eval) or per vector (native): shop02x_s2 (the copy that crashed) and the shop03 finals.
- One JSON line per finished game; a failure line holds the exception and the capture file. The hunt never retries a
  refused action: the failing game ends there (the hook re-raised the error), the hunt moves to the next game.
- One core per route (torch 1 thread). Stops after --minutes.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

AGENTS = ("shop02x_s2", "shop03_s1", "shop03_s2", "shop03_s3")
HUNT_RANGE = (600_000, 604_999)


def _write(out: Path, row: dict) -> None:
    with open(out, "a") as f:
        f.write(json.dumps(row) + "\n")


def hunt_eval(args, models: dict) -> None:
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    from rust_shop_panel import agent_row
    envs = {a: CrashCaptureWrapper(make_env(**agent_row(a)[1]), source=f"crash_hunt eval {a}") for a in models}
    t_end = time.time() + 60 * args.minutes
    k = 0
    while time.time() < t_end:
        seed = args.seed_offset + k
        if not HUNT_RANGE[0] <= seed <= HUNT_RANGE[1]:
            raise SystemExit(f"seed {seed} outside the reserved hunt range {HUNT_RANGE}")
        agent = AGENTS[k % len(AGENTS)]
        env, model = envs[agent], models[agent]
        n0 = len(env.captures)
        t0 = time.time()
        obs, info = env.reset(seed=seed)
        steps, err = 0, None
        try:
            done = False
            while not done:
                a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=False)
                obs, _, term, trunc, info = env.step(int(a))
                steps += 1
                done = term or trunc
        except Exception as exc:                       # noqa: BLE001 (the capture is written; the game ends here)
            err = {"type": type(exc).__name__, "message": str(exc)}
        _write(args.out, {"route": "eval", "agent": agent, "seed": seed, "steps": steps, "seconds": round(time.time() - t0, 2),
                          "blinds": None if err else int(info.get("run/blinds_beaten", 0)),
                          "won": None if err else int(bool(info.get("run/won", False))),
                          "error": err, "captures": [str(p) for p in env.captures[n0:]]})
        k += 1


def hunt_native(args, models: dict) -> None:
    from native_vec_env import NativeVecEnv
    t_end = time.time() + 60 * args.minutes
    gen = 0
    while time.time() < t_end:
        agent = AGENTS[gen % len(AGENTS)]
        model = models[agent]
        prefix = f"{args.prefix}g{gen}x"
        v = NativeVecEnv([f"{prefix}{i}" for i in range(args.n_envs)], honest_menu=True, discard_menu=True, actions=640,
                         threads=1, shop_actions=True)
        v.seed(HUNT_RANGE[0] + gen)
        obs = v.reset()
        steps = np.zeros(args.n_envs, dtype=int)
        t_gen = time.time() + 60 * args.minutes_per_model
        try:
            while time.time() < min(t_end, t_gen):
                a, _ = model.predict(obs, action_masks=v.action_masks(), deterministic=False)
                seeds = [v._vec.game_seed(i) for i in range(args.n_envs)]   # noqa: SLF001 (the deal before the step)
                obs, _, dones, infos = v.step(a)
                steps += 1
                for i in np.flatnonzero(dones):
                    _write(args.out, {"route": "native", "agent": agent, "game_seed": seeds[i], "steps": int(steps[i]),
                                      "blinds": int(infos[i].get("run/blinds_beaten", 0)),
                                      "won": int(bool(infos[i].get("run/won", False))), "error": None})
                    steps[i] = 0
        except Exception as exc:                       # noqa: BLE001 (the hook wrote the capture before the re-raise)
            _write(args.out, {"route": "native", "agent": agent, "prefix": prefix, "error": {"type": type(exc).__name__,
                              "message": str(exc)}, "captures": "see BALATRO_CRASH_DIR (newest file)"})
        finally:
            v.close()
        gen += 1


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--route", choices=["eval", "native"], required=True)
    p.add_argument("--minutes", type=float, default=55)
    p.add_argument("--minutes-per-model", type=float, default=5, help="native: minutes per vector before the next model")
    p.add_argument("--seed-offset", type=int, default=HUNT_RANGE[0])
    p.add_argument("--prefix", default="HUNT6x")
    p.add_argument("--n-envs", type=int, default=5)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    import torch
    from sb3_contrib import MaskablePPO

    from rust_shop_panel import agent_row
    torch.set_num_threads(1)
    torch.manual_seed(HUNT_RANGE[0])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    models = {a: MaskablePPO.load(str(ROOT / agent_row(a)[0]), device="cpu") for a in AGENTS}
    (hunt_eval if args.route == "eval" else hunt_native)(args, models)


if __name__ == "__main__":
    main()
