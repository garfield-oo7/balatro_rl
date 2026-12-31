"""v3.0 trainer pieces (notes/decisions/v3/build_plan.md 2.7): step-keyed schedules, the move recorder, the resume
bundle saved at update boundaries, the exact replay on --resume, and the --stop-at deadline.

Data shapes:

    Schedules(lr, lr_kind, lr_final, ent, ent_kind, ent_final, steps, ent_steps)   lr and ent_coef as functions of num_timesteps
    moves[i]: list[int]                env i's in-flight game since its reset: the agent's actions, in order
    bundle (ppo_<T>_steps.resume.pkl beside ppo_<T>_steps.zip): see `save_bundle`

A bundle is written only at an update boundary (rollout start, or after learn() returns), so nothing of a rollout is
half done. On --resume each env replays its in-flight game: `set_episode_count(i, n)` then an unseeded reset plays the
deal `<prefix>_<n>` again, every recorded move is stepped, and the state hash, the deal, the episode counter, the
stacked observation and the masks must equal the bundle's, or the trainer stops. Replay is exact because obs v2 and
v3 reseed the table RNG with a constant at every reset (shop09 S9).
"""
from __future__ import annotations

import hashlib
import io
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

def parse_ent_knots(spec: str) -> tuple[tuple[int, float], ...]:
    """Parse '--ent-knots STEP:VAL,STEP:VAL,...' into strictly increasing (step, value) pairs."""
    if not isinstance(spec, str) or not spec.strip():
        raise ValueError("--ent-knots must be a non-empty 'STEP:VAL,STEP:VAL,...' list")
    parts = [s.strip() for s in spec.split(",") if s.strip()]
    if len(parts) < 2:
        raise ValueError(f"--ent-knots needs at least 2 knots, got {spec!r}")
    knots: list[tuple[int, float]] = []
    prev_step = -1
    for item in parts:
        if ":" not in item:
            raise ValueError(f"--ent-knots entry {item!r} must be STEP:VAL")
        s_str, v_str = item.split(":", 1)
        try:
            step = int(s_str.strip())
            val = float(v_str.strip())
        except ValueError as exc:
            raise ValueError(f"--ent-knots entry {item!r} has invalid STEP:VAL") from exc
        if step < 0 or step <= prev_step:
            raise ValueError(f"--ent-knots steps must be >= 0 and strictly increasing, got {step} after {prev_step}")
        if not (math.isfinite(val) and val >= 0.0):
            raise ValueError(f"--ent-knots values must be finite and >= 0, got {val!r}")
        knots.append((step, val))
        prev_step = step
    return tuple(knots)


def _piecewise(knots: tuple[tuple[int, float], ...], t: int) -> float:
    if t <= knots[0][0]:
        return float(knots[0][1])
    if t >= knots[-1][0]:
        return float(knots[-1][1])
    for i in range(len(knots) - 1):
        s0, v0 = knots[i]
        s1, v1 = knots[i + 1]
        if t <= s1:
            f = (t - s0) / (s1 - s0)
            return float(v0 + (v1 - v0) * f)
    return float(knots[-1][1])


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
    ent_steps: int | None = None
    ent_knots: tuple[tuple[int, float], ...] | None = None
    ent_move: float | None = None
    move_prior_coef: float | None = None
    jm_prior: float | None = None
    hm_prior: float | None = None
    move_prior_mode: str | None = None
    move_prior_kind: str = "constant"
    move_prior_final: float | None = None
    move_prior_steps: int | None = None
    sell_prior_coef: float | None = None
    sell_prior: float | None = None
    sell_prior_kind: str = "constant"
    sell_prior_final: float | None = None
    sell_prior_steps: int | None = None

    def lr_at(self, t: int) -> float:
        return _value(self.lr_kind, self.lr, self.lr_final, t, self.steps)

    def ent_at(self, t: int) -> float:
        if self.ent_kind == "piecewise":
            assert self.ent_knots is not None
            return _piecewise(self.ent_knots, t)
        horizon = self.ent_steps if self.ent_steps is not None else self.steps
        return _value(self.ent_kind, self.ent, self.ent_final, t, horizon)

    def jm_move_scale_at(self, t: int) -> float:
        if self.ent_move is None:
            return 1.0
        ec = self.ent_at(t)
        if ec <= 0.0:
            raise ValueError(f"ent_move={self.ent_move} requires positive ent_coef at step {t}, got {ec}")
        return float(self.ent_move / ec)

    def move_prior_coef_at(self, t: int) -> float:
        if self.move_prior_coef is None:
            return 0.0
        if self.move_prior_kind == "constant":
            return float(self.move_prior_coef)
        horizon = self.move_prior_steps if self.move_prior_steps is not None else self.steps
        return _value(self.move_prior_kind, self.move_prior_coef, self.move_prior_final, t, horizon)

    def sell_prior_coef_at(self, t: int) -> float:
        if self.sell_prior_coef is None:
            return 0.0
        if self.sell_prior_kind == "constant":
            return float(self.sell_prior_coef)
        horizon = self.sell_prior_steps if self.sell_prior_steps is not None else self.steps
        return _value(self.sell_prior_kind, self.sell_prior_coef, self.sell_prior_final, t, horizon)

    def config(self) -> dict:
        d = asdict(self)
        if self.ent_steps is None:
            d.pop("ent_steps", None)
        if self.ent_knots is None:
            d.pop("ent_knots", None)
        else:
            d["ent_knots"] = [[int(s), float(v)] for s, v in self.ent_knots]
        if self.ent_move is None:
            d.pop("ent_move", None)
        if self.move_prior_coef is None:
            d.pop("move_prior_coef", None)
            d.pop("jm_prior", None)
            d.pop("hm_prior", None)
        if self.move_prior_mode is None:
            d.pop("move_prior_mode", None)
        if self.move_prior_kind == "constant":
            d.pop("move_prior_kind", None)
        if self.move_prior_final is None:
            d.pop("move_prior_final", None)
        if self.move_prior_steps is None:
            d.pop("move_prior_steps", None)
        if self.sell_prior_coef is None:
            d.pop("sell_prior_coef", None)
            d.pop("sell_prior", None)
        if self.sell_prior_kind == "constant":
            d.pop("sell_prior_kind", None)
        if self.sell_prior_final is None:
            d.pop("sell_prior_final", None)
        if self.sell_prior_steps is None:
            d.pop("sell_prior_steps", None)
        return d


def schedules_of(args) -> Schedules:
    raw_knots = getattr(args, "ent_knots", None)
    knots = parse_ent_knots(raw_knots) if raw_knots is not None else None
    raw_em = getattr(args, "jm_ent_move", None)
    raw_mp = getattr(args, "move_prior_coef", None)
    mp_coef = None if raw_mp is None or float(raw_mp) == 0.0 else float(raw_mp)
    jm_p = None
    hm_p = None
    mp_mode = None
    mp_kind = "constant"
    mp_final = None
    mp_steps = None
    if mp_coef is not None:
        jm_on = bool(getattr(args, "joker_moves", False))
        hm_on = bool(getattr(args, "hand_moves", False))
        jm_p = float(getattr(args, "jm_prior", 0.010 if jm_on else 0.0))
        hm_p = float(getattr(args, "hm_prior", 0.005 if hm_on else 0.0))
        if hasattr(args, "move_prior_mode"):
            mp_mode = str(args.move_prior_mode)
        mp_kind = str(getattr(args, "move_prior_schedule", "constant"))
        if hasattr(args, "move_prior_final"):
            mp_final = float(args.move_prior_final)
        if hasattr(args, "move_prior_schedule_steps"):
            mp_steps = int(args.move_prior_schedule_steps)
    raw_sp = getattr(args, "sell_prior_coef", None)
    sp_coef = None if raw_sp is None or float(raw_sp) == 0.0 else float(raw_sp)
    sp_p = None
    sp_kind = "constant"
    sp_final = None
    sp_steps = None
    if sp_coef is not None:
        sp_p = float(getattr(args, "sell_prior", 0.02))
        sp_kind = str(getattr(args, "sell_prior_schedule", "constant"))
        if hasattr(args, "sell_prior_final"):
            sp_final = float(args.sell_prior_final)
        if hasattr(args, "sell_prior_schedule_steps"):
            sp_steps = int(args.sell_prior_schedule_steps)
    return Schedules(lr=float(args.lr), lr_kind=getattr(args, "lr_schedule", "constant"),
                     lr_final=getattr(args, "lr_final", None), ent=float(args.ent_coef),
                     ent_kind=getattr(args, "ent_schedule", "constant"), ent_final=getattr(args, "ent_final", None),
                     steps=getattr(args, "schedule_steps", None),
                     ent_steps=getattr(args, "ent_schedule_steps", None),
                     ent_knots=knots,
                     ent_move=None if raw_em is None else float(raw_em),
                     move_prior_coef=mp_coef,
                     jm_prior=jm_p,
                     hm_prior=hm_p,
                     move_prior_mode=mp_mode,
                     move_prior_kind=mp_kind,
                     move_prior_final=mp_final,
                     move_prior_steps=mp_steps,
                     sell_prior_coef=sp_coef,
                     sell_prior=sp_p,
                     sell_prior_kind=sp_kind,
                     sell_prior_final=sp_final,
                     sell_prior_steps=sp_steps)


def apply_schedules(model, s: Schedules) -> None:
    """lr and ent_coef for the next train() from num_timesteps (not SB3's progress_remaining, which depends on this
    launch's budget). learning_rate stays a float, so the zip never pickles a schedule object."""
    from stable_baselines3.common.utils import ConstantSchedule
    model.lr_schedule = ConstantSchedule(s.lr_at(model.num_timesteps))
    model.ent_coef = s.ent_at(model.num_timesteps)
    if hasattr(model.policy, "_jm_ent_move_scale") or s.ent_move is not None:
        model.policy._jm_ent_move_scale = s.jm_move_scale_at(model.num_timesteps)
    if hasattr(model.policy, "_move_prior_coef") or s.move_prior_coef is not None:
        model.policy._move_prior_coef = s.move_prior_coef_at(model.num_timesteps)
        model.policy._move_prior_mode = s.move_prior_mode or "two_sided"
        model.policy._jm_prior = 0.0 if s.jm_prior is None else float(s.jm_prior)
        model.policy._hm_prior = 0.0 if s.hm_prior is None else float(s.hm_prior)
    if hasattr(model.policy, "_sell_prior_coef") or s.sell_prior_coef is not None:
        model.policy._sell_prior_coef = s.sell_prior_coef_at(model.num_timesteps)
        model.policy._sell_prior = 0.0 if s.sell_prior is None else float(s.sell_prior)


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
    """NativeVecEnv that records every move of each env's in-flight game, in the order the vector executed them. With
    `deal_log`, one JSONL row per deal started."""

    def __init__(self, seed_prefixes, *args, deal_log: str | Path | None = None, **kwargs) -> None:
        super().__init__(seed_prefixes, *args, **kwargs)
        self.prefixes = list(seed_prefixes)
        self.moves: list[list] = [[] for _ in range(self.num_envs)]
        self.deal_log = None if deal_log is None else Path(deal_log)
        self._deal_fh = None

    def _write_deal_row(self, row: dict) -> None:
        self._write_deal_text(json.dumps(row) + "\n")

    def _write_deal_text(self, text: str) -> None:
        if self.deal_log is None:
            return
        if self._deal_fh is None or self._deal_fh.closed:
            self._deal_fh = open(self.deal_log, "a", buffering=65536)
        self._deal_fh.write(text)

    def _flush_deal_log(self) -> None:
        if self._deal_fh is not None and not self._deal_fh.closed:
            self._deal_fh.flush()

    def close(self) -> None:
        self._flush_deal_log()
        if self._deal_fh is not None and not self._deal_fh.closed:
            self._deal_fh.close()
            self._deal_fh = None
        super().close()

    def _started(self, i: int, event: str) -> None:
        self.moves[i] = []
        if self.deal_log is not None:
            self._write_deal_row({"env": i, "deal": self.game_seed_of(i), "episode_count": self._vec.episode_count(i),
                                  "event": event})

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

    # ---- the bundle's per-env record and its replay
    def env_record(self, i: int) -> dict:
        self._flush_deal_log()
        return {"prefix": self.prefixes[i], "episode_count": int(self._vec.episode_count(i)), "deal": self.game_seed_of(i),
                "moves": list(self.moves[i]), **self._live(i)}

    def _live(self, i: int) -> dict:
        """What the replay must reproduce beyond the moves: the game's state hash, the wrapper state (reward
        bookkeeping, counters), the table RNG and the step cap."""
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
            obs, _r, term, trunc, _ = self.step_one_arrays(i, m, context=ctx)
            self.moves[i].append(m)
            if term or trunc:
                raise SystemExit(f"--resume: env {i} deal {rec['deal']} ended at replay move {n}")
        got = {**self._live(i), "episode_count": int(self._vec.episode_count(i))}
        bad = {k: (rec[k], v) for k, v in got.items() if rec[k] != v}
        if bad:
            raise SystemExit(f"--resume: env {i} deal {rec['deal']} did not replay exactly (bundle, replay): {bad}")
        if self.deal_log is not None:
            self._write_deal_row({"env": i, "deal": rec["deal"], "episode_count": rec["episode_count"],
                                  "event": "resume", "moves": len(rec["moves"])})
            self._flush_deal_log()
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
    from stable_baselines3.common.vec_env import VecNormalize
    env = model.get_env()
    rec = base_of(env)
    rec._flush_deal_log()
    vn = layer_of(env, VecNormalize)
    return {
        "version": BUNDLE_VERSION,
        "num_timesteps": int(model.num_timesteps),
        "total_env_steps": int(getattr(model, "_total_env_steps", model.num_timesteps)),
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
        "joker_layer": None,                         # the AO layer's state before 16 Dec 2026; no layer since
    }


class _HashingWriter(io.BufferedWriter):
    """Force ZIP to append sizes and CRCs so no header changes after we hash it."""

    def __init__(self, path: Path):
        super().__init__(io.FileIO(path, "w"))
        self.sha = hashlib.sha256()

    def seekable(self):
        return False

    def seek(self, *args):
        raise io.UnsupportedOperation("streaming ZIP")

    def write(self, data):
        n = super().write(data)
        self.sha.update(data)
        return n


def save_zip(model, path: Path, resume: bytes | None = None) -> str:
    """Finish both files before publishing either. The supervisor admits a pair only after both ledger entries."""
    tmp = path.with_suffix(".zip.tmp")
    pending = bundle_path(path).with_suffix(".pkl.tmp") if resume is not None else None
    try:
        with _HashingWriter(tmp) as f:
            model.save(f)
            f.flush()
            os.fsync(f.fileno())
        if resume is not None and pending is not None:
            bundle = bundle_path(path)
            with pending.open("wb") as sidecar:
                sidecar.write(resume)
                sidecar.flush()
                os.fsync(sidecar.fileno())
            os.replace(pending, bundle)
        os.replace(tmp, path)
        return f.sha.hexdigest()
    except BaseException:
        tmp.unlink(missing_ok=True)
        if pending is not None:
            pending.unlink(missing_ok=True)
        raise


def save_bundle(model, zip_stem: Path, sched: Schedules) -> tuple[str, str]:
    """Return the SHA-256 of the resume bundle and model in ledger order."""
    resume = pickle.dumps(capture(model, sched))
    zip_sha = save_zip(model, zip_stem.with_name(zip_stem.name + ".zip"), resume)
    return hashlib.sha256(resume).hexdigest(), zip_sha


def load_bundle(zip_path: str | Path) -> dict:
    b = bundle_path(zip_path)
    if not b.is_file():
        raise SystemExit(f"--resume with --policy v3 needs the resume bundle {b} beside the checkpoint")
    bundle = pickle.loads(b.read_bytes())
    if bundle.get("version") != BUNDLE_VERSION:
        raise SystemExit(f"{b}: bundle version {bundle.get('version')}, this trainer reads {BUNDLE_VERSION}")
    return bundle


def restore(model, bundle: dict) -> None:
    """The live games, VecNormalize and _last_obs from the bundle (RNG states: `restore_rng`, last)."""
    from stable_baselines3.common.vec_env import VecNormalize
    if bundle["joker_layer"] is not None:
        raise SystemExit("--resume: this bundle was written with the AO joker layer, retired on 16 Dec 2026")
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
    vn = layer_of(env, VecNormalize)
    if (vn is None) != (bundle["vecnorm"] is None):
        raise SystemExit("--resume: --norm-reward differs from the bundle's")
    if vn is not None:
        b = bundle["vecnorm"]
        if (vn.gamma, vn.clip_reward, vn.epsilon) != (b["gamma"], b["clip_reward"], b["epsilon"]):
            raise SystemExit(f"--resume: VecNormalize settings differ from the bundle's {b}")
        vn.ret_rms = b["ret_rms"]
        vn.returns = np.array(b["returns"], dtype=np.float64)
    model._last_obs = obs
    model._last_episode_starts = np.array(bundle["last_episode_starts"], dtype=bool)
    model._total_env_steps = int(bundle.get("total_env_steps", model.num_timesteps))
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


def boundary_callback(save_dir: Path, sched: Schedules, save_due, deadline: float | None, on_save=None):
    """Apply schedules before each train(). Save at due boundaries and at the deadline, never at the launch step."""
    import inspect

    from stable_baselines3.common.callbacks import BaseCallback

    from v3_callbacks import rollout_callback

    _due_nargs = len(inspect.signature(save_due).parameters)

    @rollout_callback
    class Boundary(BaseCallback):
        def _on_training_start(self) -> None:
            save_dir.mkdir(parents=True, exist_ok=True)
            self.start = int(self.num_timesteps)
            self.prev_t = self.start
            self.prev_env = int(getattr(self.model, "_total_env_steps", self.start))
            apply_schedules(self.model, sched)

        def save(self) -> None:
            digests = save_bundle(self.model, save_dir / f"ppo_{self.num_timesteps}_steps", sched)
            if on_save is not None:
                on_save(self.num_timesteps, digests)

        def _on_rollout_start(self) -> None:
            t = int(self.num_timesteps)
            cur_env = int(getattr(self.model, "_total_env_steps", t))
            saved = t == self.start
            if _due_nargs >= 4:
                due = save_due(t, self.prev_t, cur_env, self.prev_env)
            elif _due_nargs >= 2:
                due = save_due(t, self.prev_t)
            else:
                due = save_due(t)
            if not saved and due:
                self.save()
                saved = True
            self.prev_t = t
            self.prev_env = cur_env
            if deadline is not None and deadline_passed(deadline):
                if not saved:
                    self.save()
                raise StopAtBoundary(t)

        def _on_rollout_end(self) -> None:
            apply_schedules(self.model, sched)

        def _on_step(self) -> bool:
            return True

    return Boundary()


# --------------------------------------------------------------------------- per-phase diagnostics (read-only)

G_PHASE_BLIND = 0


def phase_diagnostics(policy, rollout_buffer, max_rows: int = 512) -> dict[str, float]:
    """Read-only per-phase committing-action entropy, move probability, and full-board shop sell probability.

    Evaluated deterministically on an evenly spaced slice of the completed rollout buffer under `torch.no_grad()`
    without touching any RNG state, weights, buffer generator state, or Metal/AMX training path.
    """
    import torch as th
    from stable_baselines3.common.preprocessing import preprocess_obs
    from shop_head import E_JOKER, G_PHASE_PACK, G_PHASE_SHOP, SELL_COL
    from slot_head import G_PHASE_HAND
    import v3_policy as vp

    if not getattr(rollout_buffer, "full", False):
        return {}
    buf_size = int(rollout_buffer.buffer_size)
    n_envs = int(rollout_buffer.n_envs)
    total = buf_size * n_envs
    if total <= 0:
        return {}
    n_take = min(int(max_rows), total)
    idx = np.linspace(0, total - 1, n_take, dtype=np.int64)

    menu_prefix = getattr(rollout_buffer, "_menu_prefix", {})
    raw_obs: dict[str, th.Tensor] = {}
    for key, buf in rollout_buffer.observations.items():
        flat = buf.reshape(total, *buf.shape[2:]) if (buf.ndim >= 2 and buf.shape[0] == buf_size and buf.shape[1] == n_envs) else buf
        if key in menu_prefix:
            prefix, full_w = menu_prefix[key]
            out_t = th.zeros((n_take, full_w), dtype=th.float32, device=policy.device)
            out_t[:, :prefix] = th.as_tensor(flat[idx], dtype=th.float32, device=policy.device)
            raw_obs[key] = out_t
        else:
            raw_obs[key] = th.as_tensor(flat[idx], device=policy.device)
    am = rollout_buffer.action_masks
    flat_masks = am.reshape(total, am.shape[-1]) if (am.ndim == 3 and am.shape[0] == buf_size and am.shape[1] == n_envs) else am
    masks = th.as_tensor(flat_masks[idx], dtype=th.bool, device=policy.device)

    prev_cache = getattr(policy, "_cache_shop_rows", False)
    prev_rows = getattr(policy, "_cached_shop_rows", None)
    prev_cap = getattr(policy, "_capture_raw_logits", False)
    prev_raw = getattr(policy, "_last_raw_logits", None)
    prev_shop_obs = getattr(policy, "_shop_obs", None)
    prev_slot_obs = getattr(policy, "_slot_obs", None)
    prev_menu = getattr(policy, "_menu", None)
    prev_masks = getattr(policy, "_cur_action_masks", None)
    try:
        with th.no_grad():
            obs = preprocess_obs(raw_obs, policy.observation_space, normalize_images=policy.normalize_images)
            policy._cache_shop_rows = False
            policy._cached_shop_rows = None
            policy._capture_raw_logits = False
            policy._menu = policy._bias_inputs(obs)
            policy._shop_obs = obs
            policy._cur_action_masks = masks
            latent_pi = policy.extract_latent(obs)
            logits = policy._logits_from_latent(latent_pi)
    finally:
        policy._cache_shop_rows = prev_cache
        policy._cached_shop_rows = prev_rows
        policy._capture_raw_logits = prev_cap
        policy._last_raw_logits = prev_raw
        policy._shop_obs = prev_shop_obs
        policy._slot_obs = prev_slot_obs
        policy._menu = prev_menu
        policy._cur_action_masks = prev_masks

    with th.no_grad():
        tarot_sub = vp.is_tarot_substep(obs)
        mv_sub = vp.is_move_substep(obs)
        top = (~tarot_sub) & (~mv_sub)
        real_mask = masks.clone()
        if mv_sub.any():
            real_mask[mv_sub] = False
        jmv_mask = th.zeros_like(masks)
        if getattr(policy, "joker_moves", False) and "move_refs" in obs:
            mr_kind = obs["move_refs"][:, :, 0]
            has_mv = mr_kind > 0.5
            if has_mv.any():
                bm, rm = has_mv.nonzero(as_tuple=True)
                am = obs["move_refs"][bm, rm, 1].round().long()
                real_mask[bm, am] = False
                jmv_mask[bm, am] = True
        hmv_mask = th.zeros_like(masks)
        if getattr(policy, "hand_moves", False) and "hmove_refs" in obs:
            hmr_kind = obs["hmove_refs"][:, :, 0]
            has_hmv = hmr_kind > 0.5
            if has_hmv.any():
                bhm, rhm = has_hmv.nonzero(as_tuple=True)
                ahm = obs["hmove_refs"][bhm, rhm, 1].round().long()
                real_mask[bhm, ahm] = False
                hmv_mask[bhm, ahm] = True
        h_real, lse_real = vp._masked_entropy_lse(logits, real_mask)  # noqa: SLF001
        lse_legal = vp._masked_lse(logits, masks)  # noqa: SLF001
        move_mask = masks & ~real_mask
        has_mv_legal = move_mask.any(dim=-1) & real_mask.any(dim=-1) & top
        lse_move = vp._masked_lse(logits, move_mask)  # noqa: SLF001
        p_move = th.where(has_mv_legal, th.exp((lse_move - lse_legal).clamp(max=0.0)), th.zeros_like(h_real))
        jmv_legal_mask = masks & jmv_mask
        has_jmv_legal = jmv_legal_mask.any(dim=-1) & real_mask.any(dim=-1) & top
        lse_jmv = vp._masked_lse(logits, jmv_legal_mask)  # noqa: SLF001
        p_joker_move = th.where(has_jmv_legal, th.exp((lse_jmv - lse_legal).clamp(max=0.0)), th.zeros_like(h_real))
        jm_logodds = lse_jmv - lse_real
        hmv_legal_mask = masks & hmv_mask
        has_hmv_legal = hmv_legal_mask.any(dim=-1) & real_mask.any(dim=-1) & top
        lse_hmv = vp._masked_lse(logits, hmv_legal_mask)  # noqa: SLF001
        p_hand_move = th.where(has_hmv_legal, th.exp((lse_hmv - lse_legal).clamp(max=0.0)), th.zeros_like(h_real))
        hm_logodds = lse_hmv - lse_real

        g = obs["global"]
        out: dict[str, float] = {}
        phase_defs = (
            ("shop", g[:, G_PHASE_SHOP] > 0.5),
            ("pack", g[:, G_PHASE_PACK] > 0.5),
            ("hand", g[:, G_PHASE_HAND] > 0.5),
            ("blind", g[:, G_PHASE_BLIND] > 0.5),
        )
        for name, pm in phase_defs:
            sel = top & pm & real_mask.any(dim=-1)
            if sel.any():
                val = float(h_real[sel].mean().item())
                if math.isfinite(val):
                    out[f"diag/h_{name}"] = val
            msel = has_mv_legal & pm
            if msel.any():
                mval = float(p_move[msel].mean().item())
                if math.isfinite(mval):
                    out[f"diag/p_move_{name}"] = mval
        if getattr(policy, "joker_moves", False):
            for name, pm in (("shop", g[:, G_PHASE_SHOP] > 0.5), ("blind", g[:, G_PHASE_BLIND] > 0.5), ("hand", g[:, G_PHASE_HAND] > 0.5)):
                jsel = has_jmv_legal & pm
                if jsel.any():
                    jval = float(p_joker_move[jsel].mean().item())
                    if math.isfinite(jval):
                        out[f"diag/p_joker_move_{name}"] = jval
                    if int(jsel.sum().item()) >= 2:
                        sd_val = float(jm_logodds[jsel].std(unbiased=True).item())
                        if math.isfinite(sd_val):
                            out[f"diag/jm_logodds_sd_{name}"] = sd_val
            if "pending" in obs:
                jm_rep = obs["pending"][:, 3] > 0.0
                jf = has_jmv_legal & (~jm_rep)
                jr = has_jmv_legal & jm_rep
                if jf.any():
                    v = float(p_joker_move[jf].mean().item())
                    if math.isfinite(v):
                        out["diag/p_jm_first"] = v
                if jr.any():
                    v = float(p_joker_move[jr].mean().item())
                    if math.isfinite(v):
                        out["diag/p_jm_repeat"] = v
            if has_jmv_legal.any():
                out["diag/jm_p50_frac"] = float((p_joker_move[has_jmv_legal] >= 0.50).float().mean().item())
                out["diag/jm_p90_frac"] = float((p_joker_move[has_jmv_legal] >= 0.90).float().mean().item())
        if getattr(policy, "hand_moves", False):
            hsel = has_hmv_legal & (g[:, G_PHASE_HAND] > 0.5)
            if hsel.any():
                hval = float(p_hand_move[hsel].mean().item())
                if math.isfinite(hval):
                    out["diag/p_hand_move"] = hval
                if int(hsel.sum().item()) >= 2:
                    sd_val = float(hm_logodds[hsel].std(unbiased=True).item())
                    if math.isfinite(sd_val):
                        out["diag/hm_logodds_sd_hand"] = sd_val
            hpsel = has_hmv_legal & (g[:, G_PHASE_PACK] > 0.5)
            if hpsel.any():
                hpval = float(p_hand_move[hpsel].mean().item())
                if math.isfinite(hpval):
                    out["diag/p_hand_move_pack"] = hpval
                if int(hpsel.sum().item()) >= 2:
                    sd_val = float(hm_logodds[hpsel].std(unbiased=True).item())
                    if math.isfinite(sd_val):
                        out["diag/hm_logodds_sd_pack"] = sd_val
            if "hand_pending" in obs:
                hm_rep = obs["hand_pending"][:, 3] > 0.0
                hf = has_hmv_legal & (~hm_rep)
                hr = has_hmv_legal & hm_rep
                if hf.any():
                    v = float(p_hand_move[hf].mean().item())
                    if math.isfinite(v):
                        out["diag/p_hm_first"] = v
                if hr.any():
                    v = float(p_hand_move[hr].mean().item())
                    if math.isfinite(v):
                        out["diag/p_hm_repeat"] = v
        if tarot_sub.any():
            tsel = tarot_sub & masks.any(dim=-1)
            if tsel.any():
                tval = float(h_real[tsel].mean().item())
                if math.isfinite(tval):
                    out["diag/h_tarot"] = tval

        # SelectingHand scale & non-slot real action visibility (held Tarot + SellJoker/SellConsumable)
        is_hand = top & (g[:, G_PHASE_HAND] > 0.5) & real_mask.any(dim=-1)
        if is_hand.any():
            hlse = float(lse_real[is_hand].mean().item())
            if math.isfinite(hlse):
                out["diag/hand_lse_real"] = hlse
            if getattr(policy, "tarot_steps", False) and "shop_refs" in obs:
                held_tarot_mask = (obs["shop_refs"][..., 0] > 0.5) & real_mask & is_hand.unsqueeze(1)
                ht_scope = is_hand & held_tarot_mask.any(dim=-1)
                if ht_scope.any():
                    lse_ht = vp._masked_lse(logits[ht_scope], held_tarot_mask[ht_scope])  # noqa: SLF001
                    p_ht = th.exp((lse_ht - lse_legal[ht_scope]).clamp(max=0.0))
                    v = float(p_ht.mean().item())
                    if math.isfinite(v):
                        out["diag/p_held_tarot_hand"] = v
            non_slot_mask = real_mask.clone()
            non_slot_mask[:, :436] = False
            if getattr(policy, "tarot_steps", False) and "shop_refs" in obs:
                non_slot_mask = non_slot_mask & ~(obs["shop_refs"][..., 0] > 0.5)
            ns_scope = is_hand & non_slot_mask.any(dim=-1)
            if ns_scope.any():
                lse_ns = vp._masked_lse(logits[ns_scope], non_slot_mask[ns_scope])  # noqa: SLF001
                p_ns = th.exp((lse_ns - lse_legal[ns_scope]).clamp(max=0.0))
                v = float(p_ns.mean().item())
                if math.isfinite(v):
                    out["diag/p_sell_hand"] = v

        # Full-rollout completed/taken top-level move entries (exact numpy scan over all rollout rows, ~0.2 ms)
        buf_obs = rollout_buffer.observations
        acts_arr = rollout_buffer.actions
        if acts_arr is not None:
            acts_flat = acts_arr.reshape(total)
            g_all = buf_obs["global"].reshape(total, buf_obs["global"].shape[-1])
            top_all = np.ones(total, dtype=bool)
            if "tarot_pending" in buf_obs:
                tp_all = buf_obs["tarot_pending"].reshape(total, buf_obs["tarot_pending"].shape[-1])
                top_all &= tp_all[:, 0] <= 0.5
            if "pending" in buf_obs:
                p_all = buf_obs["pending"].reshape(total, buf_obs["pending"].shape[-1])
                top_all &= p_all[:, 0] > 0.5
            if "hand_pending" in buf_obs:
                hp_all = buf_obs["hand_pending"].reshape(total, buf_obs["hand_pending"].shape[-1])
                top_all &= hp_all[:, 0] > 0.5
            if getattr(policy, "joker_moves", False) and "move_refs" in buf_obs:
                mr_all = buf_obs["move_refs"].reshape(total, *buf_obs["move_refs"].shape[2:])
                is_jm_e = top_all & (np.rint(mr_all[:, 0, 0]).astype(np.int64) == 1)
                jm_a_all = np.rint(mr_all[:, 0, 1]).astype(np.int64)
                jm_taken = is_jm_e & (acts_flat.astype(np.int64) == jm_a_all)
                out["diag/jm_entries_rollout"] = float(int(jm_taken.sum()))
            if getattr(policy, "hand_moves", False) and "hmove_refs" in buf_obs:
                hr_all = buf_obs["hmove_refs"].reshape(total, *buf_obs["hmove_refs"].shape[2:])
                is_hm_e = top_all & (np.rint(hr_all[:, 0, 0]).astype(np.int64) == 1)
                hm_a_all = np.rint(hr_all[:, 0, 1]).astype(np.int64)
                hm_taken = is_hm_e & (acts_flat.astype(np.int64) == hm_a_all)
                out["diag/hm_entries_rollout"] = float(int(hm_taken.sum()))
                out["diag/hm_entries_hand_rollout"] = float(int((hm_taken & (g_all[:, G_PHASE_HAND] > 0.5)).sum()))
                out["diag/hm_entries_pack_rollout"] = float(int((hm_taken & (g_all[:, G_PHASE_PACK] > 0.5)).sum()))

        # Full-board shop SellJoker probability (on top-level shop decisions with >=5 jokers and legal SellJoker)
        is_shop = top & (g[:, G_PHASE_SHOP] > 0.5)
        if is_shop.any() and "entity_counts" in obs:
            full_board = is_shop & (th.round(obs["entity_counts"][:, E_JOKER].float()) >= 5)
            if full_board.any():
                sell_mask = th.zeros_like(masks)
                if "shop_refs" in obs and "shop_base" in obs:
                    refs = obs["shop_refs"]
                    sb, sa = th.nonzero((refs[..., 0] > 0.5) & full_board.unsqueeze(1), as_tuple=True)
                    if len(sb) > 0:
                        r0 = refs[sb, sa, 0].round().long() - 1
                        is_sell = obs["shop_base"][sb, r0, SELL_COL] > 0.5
                        if is_sell.any():
                            sell_mask[sb[is_sell], sa[is_sell]] = True
                elif "shop_actions" in obs:
                    n = obs["shop_actions"].shape[1]
                    sell_mask[:, :n] = (obs["shop_actions"][:, :n, SELL_COL] > 0.5) & full_board.unsqueeze(1)
                sell_legal = sell_mask & masks
                scope = full_board & sell_legal.any(dim=-1)
                if scope.any():
                    lse_sell = vp._masked_lse(logits[scope], sell_legal[scope])  # noqa: SLF001
                    p_sell = th.exp((lse_sell - lse_legal[scope]).clamp(max=0.0))
                    sval = float(p_sell.mean().item())
                    if math.isfinite(sval):
                        out["diag/p_sell_full_shop"] = sval
        return out
