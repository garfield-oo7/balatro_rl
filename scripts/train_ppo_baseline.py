"""Baseline run: MaskablePPO on jackdaw's Gymnasium env with its built-in shaped reward.

This is the "does the pipeline work end to end" run, not a serious attempt at the game.
Full runs (Red Deck, White Stake), jackdaw's Discrete(500) action space, jackdaw's
reward_shaping=True table, SB3 defaults otherwise.

Usage (from the project folder):
    .balatro/bin/python scripts/train_ppo_baseline.py --timesteps 300000 --n-envs 8 --run-name first
Then:
    .balatro/bin/tensorboard --logdir runs
"""
from __future__ import annotations

import argparse
import json
import time
from collections import deque
from pathlib import Path

import numpy as np
from sb3_contrib import MaskablePPO
from stable_baselines3.common.callbacks import BaseCallback, CheckpointCallback
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402


def make_env(index: int, reward_shaping: bool, max_steps: int, wrapped: bool, full_combos: bool = True, hand_features: bool = False,
             scored_menu: bool = False, honest_menu: bool = False):
    # Each worker needs its own seed_prefix, otherwise all workers play identical runs.
    def _init():
        base = make_base_env(max_steps=max_steps, seed_prefix=f"TRAIN{index}", reward_shaping=reward_shaping, full_combos=full_combos)
        if not wrapped:
            return base
        env = RunWrapper(base)
        if hand_features or scored_menu or honest_menu:
            from hand_features import HandSummaryWrapper
            env = HandSummaryWrapper(env, scored_menu=scored_menu or honest_menu, honest=honest_menu)
        return env

    return _init


class BalatroStatsCallback(BaseCallback):
    """Log jackdaw's episode-end info (ante reached, rounds beaten, won) to TensorBoard."""

    def __init__(self, window: int = 200, dead_end_log: Path | None = None):
        super().__init__()
        self.antes: deque[int] = deque(maxlen=window)
        self.rounds: deque[int] = deque(maxlen=window)
        self.wins: deque[int] = deque(maxlen=window)
        self.episodes = 0
        self.dead_ends = 0
        self.dead_end_log = dead_end_log
        self._t0 = time.perf_counter()

    def _on_step(self) -> bool:
        for info in self.locals.get("infos", []):
            if "run/dead_end" in info:               # simulator could not continue (wrapper note 4)
                self.dead_ends += 1
                if self.dead_end_log is not None:
                    with open(self.dead_end_log, "a") as f:
                        f.write(json.dumps({"num_timesteps": self.num_timesteps, **info["run/dead_end"]}) + "\n")
            if "run/blinds_beaten" in info:          # our wrapper (honest counts)
                self.antes.append(int(info["run/ante"]))
                self.rounds.append(int(info["run/blinds_beaten"]))
                self.wins.append(int(bool(info["run/won"])))
                self.episodes += 1
            elif "balatro/ante_reached" in info:     # jackdaw's own (rounds *reached*)
                self.antes.append(int(info["balatro/ante_reached"]))
                self.rounds.append(int(info["balatro/rounds_beaten"]))
                self.wins.append(int(bool(info["balatro/won"])))
                self.episodes += 1
        return True

    def _on_rollout_end(self) -> None:
        if not self.antes:
            return
        elapsed = time.perf_counter() - self._t0
        self.logger.record("balatro/mean_ante_reached", float(np.mean(self.antes)))
        self.logger.record("balatro/max_ante_reached", int(np.max(self.antes)))
        self.logger.record("balatro/mean_rounds_beaten", float(np.mean(self.rounds)))
        self.logger.record("balatro/win_rate", float(np.mean(self.wins)))
        self.logger.record("balatro/episodes", self.episodes)
        self.logger.record("balatro/dead_ends", self.dead_ends)
        self.logger.record("time/steps_per_second", self.num_timesteps / max(elapsed, 1e-9))
        policy = self.model.policy                     # the scored-menu head's learned bias weights (entries 20, 21)
        if hasattr(policy, "menu_weights"):
            for name, w in zip(("low", "high", "hidden"), policy.menu_weights.detach().tolist()):
                self.logger.record(f"menu/w_{name}", w)
        elif hasattr(policy, "menu_weight"):
            self.logger.record("menu/w", float(policy.menu_weight))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--timesteps", type=int, default=300_000)
    p.add_argument("--n-envs", type=int, default=8)
    p.add_argument("--n-steps", type=int, default=512, help="rollout length per env")
    p.add_argument("--batch-size", type=int, default=1024)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--ent-coef", type=float, default=0.01)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--max-steps", type=int, default=600, help="truncate an episode after this many steps")
    p.add_argument("--no-shaping", action="store_true", help="(raw mode) use jackdaw's sparse ±1 reward instead of its shaped table")
    p.add_argument("--hand-features", action="store_true", help="add the hand-summary observation (scripts/hand_features.py, entry 17)")
    p.add_argument("--scored-menu", action="store_true", help="hand summary + per-slot combo scores with a logit-bias policy head (scripts/scored_menu.py, entry 19)")
    p.add_argument("--honest-menu", action="store_true", help="run07: scored menu from what a player can know (lower/upper bounds, hands left at scoring time, face-down cards hidden; scripts/honest_view.py)")
    p.add_argument("--legacy-encoding", action="store_true", help="jackdaw's 200-combo dropout table (runs 01-03); default is the full 218-combo table (wrapper note 5)")
    p.add_argument("--raw", action="store_true", help="run01 mode: jackdaw env as-is, no RunWrapper (idle actions allowed, jackdaw reward)")
    p.add_argument("--run-name", default="baseline")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--subproc", action="store_true", help="use SubprocVecEnv (default: DummyVecEnv)")
    p.add_argument("--resume", default=None, help="continue from this checkpoint .zip up to --timesteps total (same run folder and TensorBoard log)")
    args = p.parse_args()

    out = Path("runs") / args.run_name
    out.mkdir(parents=True, exist_ok=True)

    # Wrapped (default): our reward + idle masking; jackdaw's own reward is ignored.
    # Raw: jackdaw's env untouched, with its shaped (or sparse) reward.
    fns = [make_env(i, not args.no_shaping, args.max_steps, wrapped=not args.raw, full_combos=not args.legacy_encoding, hand_features=args.hand_features, scored_menu=args.scored_menu, honest_menu=args.honest_menu) for i in range(args.n_envs)]
    env = SubprocVecEnv(fns) if args.subproc else DummyVecEnv(fns)

    if args.resume:
        model = MaskablePPO.load(args.resume, env=env, tensorboard_log=str(out / "tb"), verbose=1)
        remaining = args.timesteps - model.num_timesteps
        print(f"resuming from {args.resume} at {model.num_timesteps} steps; {remaining} to go")
    else:
        policy = "MultiInputPolicy"
        if args.scored_menu or args.honest_menu:
            from scored_menu import ScoredMenuPolicy
            policy = ScoredMenuPolicy
        model = MaskablePPO(
            policy,
            env,
            n_steps=args.n_steps,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            ent_coef=args.ent_coef,
            gamma=args.gamma,
            seed=args.seed,
            verbose=1,
            tensorboard_log=str(out / "tb"),
        )
        remaining = args.timesteps
    callbacks = [
        BalatroStatsCallback(dead_end_log=out / "dead_ends.jsonl"),
        CheckpointCallback(save_freq=max(50_000 // args.n_envs, 1), save_path=str(out / "ckpt"), name_prefix="ppo"),
    ]
    t0 = time.perf_counter()
    model.learn(total_timesteps=remaining, callback=callbacks, tb_log_name="ppo", reset_num_timesteps=not args.resume)
    dt = time.perf_counter() - t0
    model.save(str(out / "final"))
    print(f"done: {remaining} steps in {dt/60:.1f} min ({remaining/dt:.0f} steps/s incl. training); model at {out/'final.zip'}")


if __name__ == "__main__":
    main()
