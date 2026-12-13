"""v3.0 trainer pieces (notes/decisions/v3/build_plan.md 2.7): step-keyed schedules, the move recorder under AO1, the
resume bundle saved at update boundaries, the exact replay on --resume, and the --stop-at deadline.

Data shapes:

    Schedules(lr, lr_kind, lr_final, ent, ent_kind, ent_final, steps)   lr and ent_coef as functions of num_timesteps
    moves[i]: list[int | [int, int]]   env i's in-flight game since its reset: an agent action (the index the vector
                                       stepped, after AO1's NextRound re-index) or [index, sort_id] for an AO1 swap
    bundle (ppo_<T>_steps.resume.pkl beside ppo_<T>_steps.zip): see `save_bundle`

A bundle is written only at an update boundary (rollout start, or after learn() returns), so nothing of a rollout is
half done. On --resume each env replays its in-flight game: `set_episode_count(i, n)` then an unseeded reset plays the
deal `<prefix>_<n>` again, every recorded move is stepped, and the state hash, the deal, the episode counter, the
stacked observation and the masks must equal the bundle's, or the trainer stops. Replay is exact because obs v2 and
v3 reseed the table RNG with a constant at every reset (shop09 S9).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pickle
import random
import time
from collections import OrderedDict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from native_vec_env import NativeVecEnv

BUNDLE_VERSION = 1
BUNDLE_SUFFIX = ".resume.pkl"


# --------------------------------------------------------------------------- schedules

def _value(kind: str, start: float, final: float | None, t: int, steps: int | None) -> float:
    if kind == "constant":
        return float(start)
    f = min(max(t, 0) / steps, 1.0)
    if kind == "linear":
        return float(start + (final - start) * f)
    return float(final + (start - final) * 0.5 * (1.0 + math.cos(math.pi * f)))


@dataclass(frozen=True)
class Schedules:
    lr: float
    lr_kind: str
    lr_final: float | None
    ent: float
    ent_kind: str
    ent_final: float | None
    steps: int | None

    def lr_at(self, t: int) -> float:
        return _value(self.lr_kind, self.lr, self.lr_final, t, self.steps)

    def ent_at(self, t: int) -> float:
        return _value(self.ent_kind, self.ent, self.ent_final, t, self.steps)

    def config(self) -> dict:
        return asdict(self)


def schedules_of(args) -> Schedules:
    return Schedules(lr=float(args.lr), lr_kind=getattr(args, "lr_schedule", "constant"),
                     lr_final=getattr(args, "lr_final", None), ent=float(args.ent_coef),
                     ent_kind=getattr(args, "ent_schedule", "constant"), ent_final=getattr(args, "ent_final", None),
                     steps=getattr(args, "schedule_steps", None))


def apply_schedules(model, s: Schedules) -> None:
    """lr and ent_coef for the next train() from num_timesteps (not SB3's progress_remaining, which depends on this
    launch's budget). learning_rate stays a float, so the zip never pickles a schedule object."""
    from stable_baselines3.common.utils import ConstantSchedule
    model.lr_schedule = ConstantSchedule(s.lr_at(model.num_timesteps))
    model.ent_coef = s.ent_at(model.num_timesteps)


# --------------------------------------------------------------------------- the --stop-at deadline

def stop_deadline(hhmm: str, now: datetime) -> float:
    """The next local time HH:MM strictly after `now`, as a Unix time."""
    h, m = (int(x) for x in hhmm.split(":"))
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target.timestamp()


def deadline_passed(deadline: float) -> bool:
    return time.time() >= deadline


# --------------------------------------------------------------------------- the recorder

class RecordingNativeVecEnv(NativeVecEnv):
    """NativeVecEnv that records every move of each env's in-flight game, in the order the vector executed them: the
    batch step's action (what AO1's layer passed down) and every `step_one_scripted` swap. A subclass, not a wrapper,
    because JokerOrderLayer wraps a NativeVecEnv directly. With `deal_log`, one JSONL row per deal started."""

    def __init__(self, seed_prefixes, *args, deal_log: str | Path | None = None, **kwargs) -> None:
        super().__init__(seed_prefixes, *args, **kwargs)
        self.prefixes = list(seed_prefixes)
        self.moves: list[list] = [[] for _ in range(self.num_envs)]
        self.deal_log = None if deal_log is None else Path(deal_log)

    def _started(self, i: int, event: str) -> None:
        self.moves[i] = []
        if self.deal_log is not None:
            with open(self.deal_log, "a") as f:
                f.write(json.dumps({"env": i, "deal": self.game_seed_of(i), "episode_count": self._vec.episode_count(i),
                                    "event": event}) + "\n")

    def reset(self):
        obs = super().reset()
        for i in range(self.num_envs):
            self._started(i, "reset")
        return obs

    def step_wait(self):
        acts = [int(a) for a in self.actions]
        obs, rewards, dones, infos = super().step_wait()
        for i in range(self.num_envs):
            if dones[i]:
                self._started(i, "autoreset")
            else:
                self.moves[i].append(acts[i])
        return obs, rewards, dones, infos

    def step_one_scripted(self, i: int, a: int, sort_id: int, context: dict | None = None):
        out = super().step_one_scripted(i, a, sort_id, context)
        self.moves[i].append([int(a), int(sort_id)])
        return out

    # ---- the bundle's per-env record and its replay
    def env_record(self, i: int) -> dict:
        return {"prefix": self.prefixes[i], "episode_count": int(self._vec.episode_count(i)), "deal": self.game_seed_of(i),
                "moves": [m if isinstance(m, int) else list(m) for m in self.moves[i]], **self._live(i)}

    def _live(self, i: int) -> dict:
        """What the replay must reproduce beyond the moves: the game's state hash, the wrapper state (reward
        bookkeeping, counters), the table RNG and the step cap (AO1 swaps raise it)."""
        return {"hash": self._vec.state_hash(i), "wrapper": self._vec.wrapper_state_json(i),
                "np_rng": list(self._vec.np_rng_state(i)), "max_steps": self.max_steps_of(i)}

    def replay(self, i: int, rec: dict) -> dict:
        """Env i back to `rec`'s live game (module docstring); returns its observation arrays."""
        import balatro_native as bn
        if not hasattr(self, "set_episode_count"):
            raise SystemExit("--resume: this NativeVecEnv has no set_episode_count (needs the S0 native build)")
        if rec["prefix"] != self.prefixes[i]:
            raise SystemExit(f"--resume: env {i} plays prefix {self.prefixes[i]}, the bundle's is {rec['prefix']}")
        self.set_episode_count(i, rec["episode_count"] - 1)
        raw, _ = self._vec.reset_one(i, None)
        obs = bn.as_arrays(raw, self.envs[i]._shapes)
        if self.game_seed_of(i) != rec["deal"]:
            raise SystemExit(f"--resume: env {i} dealt {self.game_seed_of(i)}, the bundle's game is {rec['deal']}")
        self.moves[i] = []
        for n, m in enumerate(rec["moves"]):
            ctx = {"resume_replay": rec["deal"], "replay_step": n}
            if isinstance(m, int):
                obs, _r, term, trunc, _ = self.step_one_arrays(i, m, context=ctx)
                self.moves[i].append(m)
            else:
                obs, _r, term, trunc, _ = self.step_one_scripted(i, m[0], m[1], context=ctx)
            if term or trunc:
                raise SystemExit(f"--resume: env {i} deal {rec['deal']} ended at replay move {n}")
        got = {**self._live(i), "episode_count": int(self._vec.episode_count(i))}
        bad = {k: (rec[k], v) for k, v in got.items() if rec[k] != v}
        if bad:
            raise SystemExit(f"--resume: env {i} deal {rec['deal']} did not replay exactly (bundle, replay): {bad}")
        if self.deal_log is not None:
            with open(self.deal_log, "a") as f:
                f.write(json.dumps({"env": i, "deal": rec["deal"], "episode_count": rec["episode_count"],
                                    "event": "resume", "moves": len(rec["moves"])}) + "\n")
        return obs

    def stack(self, per_env: list[dict]) -> OrderedDict:
        return OrderedDict((k, np.stack([o[k] for o in per_env]).astype(np.float32, copy=False)) for k in self.keys)


def base_of(env) -> RecordingNativeVecEnv:
    v = env
    while not isinstance(v, RecordingNativeVecEnv):
        v = v.venv
    return v


def layer_of(env, cls):
    v = env
    while v is not None and not isinstance(v, cls):
        v = getattr(v, "venv", None)
    return v


def digest(arrays) -> str:
    """sha256 over the arrays (a dict's in sorted key order, a list's in order): names, dtypes, shapes and bytes."""
    h = hashlib.sha256()
    items = sorted(arrays.items()) if isinstance(arrays, dict) else enumerate(arrays)
    for k, a in items:
        a = np.ascontiguousarray(a)
        h.update(f"{k}:{a.dtype}:{a.shape};".encode())
        h.update(a.tobytes())
    return h.hexdigest()


# --------------------------------------------------------------------------- the bundle

def bundle_path(zip_path: str | Path) -> Path:
    p = Path(zip_path)
    return p.with_name(p.name.removesuffix(".zip") + BUNDLE_SUFFIX)


def _space_rng(space):
    rng = getattr(space, "_np_random", None)
    return None if rng is None else rng.bit_generator.state


def capture(model, sched: Schedules) -> dict:
    """Everything an exact continuation needs that the zip does not hold. Call at an update boundary."""
    import torch as th
    from joker_order_layer import JokerOrderLayer
    from stable_baselines3.common.vec_env import VecNormalize
    env = model.get_env()
    rec = base_of(env)
    vn = layer_of(env, VecNormalize)
    jl = layer_of(env, JokerOrderLayer)
    return {
        "version": BUNDLE_VERSION,
        "num_timesteps": int(model.num_timesteps),
        "schedules": sched.config(),
        "lr": sched.lr_at(model.num_timesteps), "ent_coef": sched.ent_at(model.num_timesteps),
        "rng": {"torch": th.get_rng_state(), "numpy": np.random.get_state(), "python": random.getstate(),
                "action_space": _space_rng(model.action_space)},
        "last_episode_starts": np.array(model._last_episode_starts, dtype=bool),
        "obs_sha256": digest(model._last_obs),
        "masks_sha256": digest([rec.action_masks()]),
        "envs": [rec.env_record(i) for i in range(rec.num_envs)],
        "vecnorm": None if vn is None else {"ret_rms": vn.ret_rms, "returns": vn.returns.copy(), "gamma": vn.gamma,
                                            "clip_reward": vn.clip_reward, "epsilon": vn.epsilon},
        "joker_layer": None if jl is None else {"counts": [dict(c) for c in jl._counts], "deal": list(jl._deal),
                                                "episode": list(jl._episode), "first_deals": jl.first_deals},
    }


def save_bundle(model, zip_stem: Path, sched: Schedules) -> Path:
    """The bundle (atomically), then the zip: a complete zip always has its bundle beside it."""
    b = bundle_path(zip_stem.with_name(zip_stem.name + ".zip"))
    tmp = b.with_name(b.name + ".tmp")
    tmp.write_bytes(pickle.dumps(capture(model, sched)))
    os.replace(tmp, b)
    model.save(str(zip_stem))
    return b


def load_bundle(zip_path: str | Path) -> dict:
    b = bundle_path(zip_path)
    if not b.is_file():
        raise SystemExit(f"--resume with --policy v3 needs the resume bundle {b} beside the checkpoint")
    bundle = pickle.loads(b.read_bytes())
    if bundle.get("version") != BUNDLE_VERSION:
        raise SystemExit(f"{b}: bundle version {bundle.get('version')}, this trainer reads {BUNDLE_VERSION}")
    return bundle


def restore(model, bundle: dict) -> None:
    """The live games, VecNormalize, the joker layer and _last_obs from the bundle (RNG states: `restore_rng`, last)."""
    from joker_order_layer import JokerOrderLayer
    from stable_baselines3.common.vec_env import VecNormalize
    if int(model.num_timesteps) != bundle["num_timesteps"]:
        raise SystemExit(f"--resume: the zip is at {model.num_timesteps} steps, its bundle at {bundle['num_timesteps']}")
    env = model.get_env()
    rec = base_of(env)
    rec._reset_seeds()                               # load's set_random_seed queued numeric deals (VecEnv.seed)
    if len(bundle["envs"]) != rec.num_envs:
        raise SystemExit(f"--resume: {rec.num_envs} envs, the bundle has {len(bundle['envs'])}")
    obs = rec.stack([rec.replay(i, r) for i, r in enumerate(bundle["envs"])])
    if digest(obs) != bundle["obs_sha256"] or digest([rec.action_masks()]) != bundle["masks_sha256"]:
        raise SystemExit("--resume: the replayed observations or masks differ from the bundle's")
    vn, jl = layer_of(env, VecNormalize), layer_of(env, JokerOrderLayer)
    if (vn is None) != (bundle["vecnorm"] is None) or (jl is None) != (bundle["joker_layer"] is None):
        raise SystemExit("--resume: --norm-reward or --joker-layer differs from the bundle's")
    if vn is not None:
        b = bundle["vecnorm"]
        if (vn.gamma, vn.clip_reward, vn.epsilon) != (b["gamma"], b["clip_reward"], b["epsilon"]):
            raise SystemExit(f"--resume: VecNormalize settings differ from the bundle's {b}")
        vn.ret_rms = b["ret_rms"]
        vn.returns = np.array(b["returns"], dtype=np.float64)
    if jl is not None:
        b = bundle["joker_layer"]
        jl._counts, jl._deal, jl._episode, jl.first_deals = ([dict(c) for c in b["counts"]], list(b["deal"]),
                                                              list(b["episode"]), b["first_deals"])
    model._last_obs = obs
    model._last_episode_starts = np.array(bundle["last_episode_starts"], dtype=bool)
    if vn is not None:
        model._last_original_obs = obs


def restore_rng(model, bundle: dict) -> None:
    """Last, right before learn(): building and loading the model reseed and draw from these."""
    import torch as th
    r = bundle["rng"]
    th.set_rng_state(r["torch"])
    np.random.set_state(r["numpy"])
    random.setstate(r["python"])
    if r["action_space"] is not None:
        model.action_space.np_random.bit_generator.state = r["action_space"]


# --------------------------------------------------------------------------- the update-boundary callback

class StopAtBoundary(Exception):
    """Raised from the rollout-start hook after the bundle is written: --stop-at's clean exit."""


def boundary_callback(save_dir: Path, sched: Schedules, every_updates: int, rollout: int, deadline: float | None,
                      on_save=None):
    """Applies the schedules before every train() (`_on_rollout_end`); at every rollout start after `every_updates`
    updates writes ckpt/ppo_<T>_steps.{resume.pkl,zip}; when the deadline has passed, writes the bundle (if this
    boundary has none yet) and raises StopAtBoundary. The launch's own starting boundary is never rewritten."""
    from stable_baselines3.common.callbacks import BaseCallback

    class Boundary(BaseCallback):
        def _on_training_start(self) -> None:
            save_dir.mkdir(parents=True, exist_ok=True)
            self.start = int(self.num_timesteps)
            apply_schedules(self.model, sched)

        def save(self) -> None:
            save_bundle(self.model, save_dir / f"ppo_{self.num_timesteps}_steps", sched)
            if on_save is not None:
                on_save(self.num_timesteps)

        def _on_rollout_start(self) -> None:
            t = int(self.num_timesteps)
            saved = t == self.start
            if not saved and (t // rollout) % every_updates == 0:
                self.save()
                saved = True
            if deadline is not None and deadline_passed(deadline):
                if not saved:
                    self.save()
                raise StopAtBoundary(t)

        def _on_rollout_end(self) -> None:
            apply_schedules(self.model, sched)

        def _on_step(self) -> bool:
            return True

    return Boundary()
