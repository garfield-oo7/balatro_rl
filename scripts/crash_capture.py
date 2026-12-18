"""Crash capture hook for a refused action (shop04 plan section 4 step 1, R5, section 10 item 5; owner round 5 Q4 = A).

shop02x_s2 crashed in training with `IllegalActionError: the consumable can't be used now` (first Rust campaign,
`notes/decisions/rust_port/first_campaign/evidence/`): the action mask offered a consumable use the engine refused. The
state was lost. This hook writes what is needed to reproduce such a failure to a JSON capture file, then lets the
ORIGINAL exception continue unchanged (a bare `raise` in the caller). It changes no behaviour: no retry, no skip, no
partial-batch use; shop03's crash rule applies as before. A failure inside the capture is printed and swallowed, so it
can never replace the original exception.

Two routes:

* Native (training, `native_vec_env.NativeVecEnv`, and the shop04 Spectral layer's `step_one`): `native_pre(vec,
  actions)` before the vector step keeps each env's pre-step identifiers (episode counter, step counter, game seed,
  phase, wrapper state JSON); `capture_native(...)` after an error records every env and marks as a **candidate** each
  env whose (episode counter, step counter) did not move. A refused base step returns before its step counter is
  incremented (`native/crates/balatro_native/src/env.rs:227-239`) and leaves its game unchanged (`engine.rs:66-71`);
  every successful step increments it or autoresets (episode counter), except a dead-end index past the table, which is
  recorded as such. Candidates are not proven culprits (Sol plan r2 finding 5); the lowest candidate is the one the
  vector's error names (`py_vec.rs:54-56`: the lowest failing index). For each candidate the file holds the game
  snapshot and state hash (read after the error: the refused game is the pre-step game), the chosen action's table
  entry and mask bit, and the wrapper state before and after (the native wrapper's bookkeeping runs before the base
  step, `native.rs:163-177`).
  Deviation from plan R5's wording, for cost: R5 says "keeps every env's pre-step ... state hash" and "captures all
  envs whose state hash did not change". Hashing every env before every step costs about 0.47 ms per env (2.4 ms per
  5-env vector step, measured on the Mac, 10 Nov 2026) against about 1.9 ms for the env step and the policy together;
  the step counter identifies the same envs exactly (see above) for about 0.002 ms per env. The hash is taken for the
  candidates after the error.
* Evaluation route (official 0.2.3 wheel, `rust_shop_panel.py`; `compat_env.CompatGymEnv` raises
  `jackdaw.core.IllegalActionError` on a refusal, `on_refusal="raise"`, compat_env.py:191): `CrashCaptureWrapper`
  around the env. One env and a slow step (about 30 ms), so here the pre-step state hash is kept and compared, as R5
  says.

Capture files: `$BALATRO_CRASH_DIR` (default `logs/crash_capture/`), one `crash_<UTC>_<pid>_<n>.json` per failure.
"""
from __future__ import annotations

import datetime
import itertools
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any

import gymnasium as gym

ROOT = Path(__file__).resolve().parents[1]
_counter = itertools.count()


def capture_dir() -> Path:
    return Path(os.environ.get("BALATRO_CRASH_DIR") or ROOT / "logs" / "crash_capture")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


def write_capture(record: dict) -> Path | None:
    """Write one capture file; never raises (a failed write is printed)."""
    try:
        d = capture_dir()
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"crash_{_now()}_{os.getpid()}_{next(_counter)}.json"
        path.write_text(json.dumps(record, indent=1, default=str))
        print(f"crash_capture: wrote {path}", file=sys.stderr, flush=True)
        return path
    except Exception:                                  # noqa: BLE001 (the capture must never replace the error)
        _warn("could not write the capture file")
        return None


def _warn(what: str) -> None:
    try:
        print(f"crash_capture: {what}:\n{traceback.format_exc()}", file=sys.stderr, flush=True)
    except Exception:                                  # noqa: BLE001
        pass


def _exc_info(exc: BaseException) -> dict:
    return {"type": f"{type(exc).__module__}.{type(exc).__qualname__}", "message": str(exc)}


# --------------------------------------------------------------------------- native route

def native_pre(vec, actions, indices=None) -> dict[int, dict]:
    """Pre-step identifiers of envs `indices` (default all) of a `_native.NativeVecEnv`. Cheap: counters and the
    wrapper state JSON (kept as text; parsed only on a capture).
    Best effort (Sol code r1 finding 1): a failed read is recorded in the context and never prevents the step; the
    candidate test then treats that env as unknown."""
    try:
        idx = list(range(vec.num_envs) if indices is None else indices)
    except Exception:                                  # noqa: BLE001
        _warn("pre-step read failed (env count)")
        return {}
    out: dict[int, dict] = {}
    for i in idx:
        row: dict[str, Any] = {}
        for name, fn in (("action", lambda: int(actions[i])), ("episode_count", lambda: vec.episode_count(i)),
                         ("step_count", lambda: vec.step_count(i)), ("game_seed", lambda: vec.game_seed(i)),
                         ("phase", lambda: vec.phase(i)), ("wrapper_state", lambda: vec.wrapper_state_json(i))):
            try:
                row[name] = fn()
            except Exception:                          # noqa: BLE001
                row[name] = None
                row[f"{name}_error"] = traceback.format_exc()
        out[i] = row
    return out


def capture_native(vec, pre: dict[int, dict], exc: BaseException, source: str, context: dict | None = None) -> Path | None:
    """After `vec.step(actions)` (or `vec.step_one(i, a)`) raised `exc`: one capture file. Never raises."""
    try:
        envs, candidates = [], []
        for i, p in pre.items():
            row: dict[str, Any] = {"index": i, "pre": {k: v for k, v in p.items() if k != "wrapper_state"}}
            try:
                now = (vec.episode_count(i), vec.step_count(i))
                row["now"] = {"episode_count": now[0], "step_count": now[1]}
                pre_ids = (p.get("episode_count"), p.get("step_count"))
                row["candidate"] = None if None in pre_ids else now == pre_ids
            except Exception:                          # noqa: BLE001
                row["candidate"], row["read_error"] = None, traceback.format_exc()
            envs.append(row)
            if row["candidate"]:
                candidates.append(i)
        detail = []
        for i in candidates:
            p, a = pre[i], pre[i].get("action")
            c: dict[str, Any] = {"index": i, "action": a, "game_seed": p["game_seed"], "phase": p["phase"]}
            for name, fn in (("table_entry", lambda: _entry(vec.table_tuples_one(i), a)),
                             ("table_len", lambda: len(vec.table_tuples_one(i))),
                             ("mask_bit", lambda: bool(vec.action_masks_one(i)[a])),
                             ("mask_legal_count", lambda: int(sum(vec.action_masks_one(i)))),
                             ("state_hash", lambda: vec.state_hash(i)),
                             ("wrapper_state_pre", lambda: json.loads(p["wrapper_state"]) if p.get("wrapper_state") else None),
                             ("wrapper_state_now", lambda: json.loads(vec.wrapper_state_json(i))),
                             ("snapshot", lambda: json.loads(vec.snapshot(i)))):
                try:
                    c[name] = fn()
                except Exception:                      # noqa: BLE001
                    c[f"{name}_error"] = traceback.format_exc()
            c["dead_end_index"] = c.get("table_len") is not None and a >= c["table_len"]
            detail.append(c)
        record = {"route": "native", "source": source, "time_utc": _now(), "pid": os.getpid(), "exception": _exc_info(exc),
                  "traceback": "".join(traceback.format_exception(exc)),
                  "candidates": candidates, "reported_index": min(candidates) if candidates else None,
                  "note": "candidate = env whose (episode_count, step_count) did not move in the failed step; not a "
                          "proven culprit. The vector raises the lowest failing index's error (py_vec.rs:54-56).",
                  "context": context or {}, "envs": envs, "detail": detail}
        return write_capture(record)
    except Exception:                                  # noqa: BLE001
        _warn("capture failed")
        return None


def _entry(table, a: int):
    return None if a >= len(table) else list(table[a]) if isinstance(table[a], (tuple, list)) else table[a]


def step_vec_captured(vec, actions: list[int], source: str, context: dict | None = None):
    """`vec.step(actions)` with the capture on failure (the original exception is re-raised unchanged). The step runs
    exactly once whatever the diagnostics do."""
    pre = native_pre(vec, actions)
    try:
        return vec.step(actions)
    except Exception as exc:
        capture_native(vec, pre, exc, source, context)
        raise


def step_one_captured(vec, i: int, a: int, source: str, context: dict | None = None):
    """`vec.step_one(i, a)` with the capture on failure (the original exception is re-raised unchanged)."""
    acts = {i: a}
    pre = native_pre(vec, acts, indices=[i])
    try:
        return vec.step_one(i, a)
    except Exception as exc:
        capture_native(vec, pre, exc, source, context)
        raise


# --------------------------------------------------------------------------- evaluation route (official wheel)

class CrashCaptureWrapper(gym.Wrapper):
    """Around an `evaluate.make_env` stack: on an exception from `step`, one capture file (the game's snapshot and
    state hash, the pre-step hash, the action's table entry and mask bit, the RunWrapper's counters), then the same
    exception continues. Every call passes through unchanged."""

    def __init__(self, env: gym.Env, source: str = "eval") -> None:
        super().__init__(env)
        self.source = source
        self.seed = None
        self.captures: list[Path] = []
        self._rw_cache = None

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.seed = kw.get("seed")
        return self.env.reset(**kw)

    def step(self, action):
        pre = self._pre(action)
        try:
            return self.env.step(action)
        except Exception as exc:
            path = self._capture(pre, action, exc)
            if path is not None:
                self.captures.append(path)
            raise

    def _rw(self):
        rw = self._rw_cache
        if rw is None:
            from native_eval import run_of
            rw = self._rw_cache = run_of(self.env)
        return rw

    def _pre(self, action) -> dict:
        try:
            from native_eval import RunFace
            rw = self._rw()
            if isinstance(rw, RunFace):
                n = rw.native
                return {"episode_count": n.episode_count, "step_count": n.step_count, "phase": rw._phase()}  # noqa: SLF001
            inner = getattr(rw.env, "_inner", None)     # noqa: SLF001 (jackdaw BalatroEnvironment; none on the native face)
            return {"state_hash": rw.cache.game.state_hash(), "phase": rw._phase(),  # noqa: SLF001
                    "step_count": getattr(inner, "_step_count", None), "agent_steps": getattr(rw, "_agent_steps", None)}
        except Exception:                              # noqa: BLE001
            _warn("pre-step read failed")
            return {"error": traceback.format_exc()}

    def _capture(self, pre: dict, action, exc: BaseException) -> Path | None:
        try:
            from native_eval import RunFace
            rw = self._rw()
            game = rw.cache.game
            rec: dict[str, Any] = {"route": "eval", "source": self.source, "time_utc": _now(), "pid": os.getpid(),
                                   "seed": self.seed, "action": int(action), "exception": _exc_info(exc),
                                   "traceback": "".join(traceback.format_exception(exc)), "pre": pre}
            for name, fn in (("state_hash", lambda: game.state_hash()),
                             ("table_entry", lambda: _fa(rw.action_table, int(action))),
                             ("table_len", lambda: len(rw.action_table)),
                             ("mask_bit", lambda: bool(self.env.action_masks()[int(action)])),
                             ("run_wrapper", lambda: {"phase": rw._phase(), "ante": rw._ante(),  # noqa: SLF001
                                                      "agent_steps": getattr(rw, "_agent_steps", None)}),
                             ("snapshot", lambda: game.to_dict())):
                try:
                    rec[name] = fn()
                except Exception:                      # noqa: BLE001
                    rec[f"{name}_error"] = traceback.format_exc()
            if isinstance(rw, RunFace) and "state_hash" not in pre:
                n = rw.native
                rec["now"] = {"episode_count": n.episode_count, "step_count": n.step_count}
                pre_ids = (pre.get("episode_count"), pre.get("step_count"))
                rec["candidate"] = None if None in pre_ids else (n.episode_count, n.step_count) == pre_ids
            else:
                rec["candidate"] = rec.get("state_hash") is not None and rec.get("state_hash") == pre.get("state_hash")
            return write_capture(rec)
        except Exception:                              # noqa: BLE001
            _warn("capture failed")
            return None


def _fa(table, a: int):
    if a >= len(table):
        return None
    fa = table[a]
    return {"action_type": int(fa.action_type), "entity_target": fa.entity_target,
            "card_target": None if fa.card_target is None else list(fa.card_target)}
