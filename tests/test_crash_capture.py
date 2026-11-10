"""crash_capture.py (shop04 plan R5, section 10 item 5): the capture changes nothing, writes a file on a refusal, marks
the right candidates, and never replaces the original exception. Evaluation-route tests need jackdaw 0.2.3 (Linux
py-rust023 or the Mac); native tests need balatro_native (the Mac campaign venv). Game seeds 796601+ and prefix CCAP
only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import crash_capture as cc  # noqa: E402


@pytest.fixture(autouse=True)
def _capture_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("BALATRO_CRASH_DIR", str(tmp_path / "cap"))
    return tmp_path / "cap"


def _files(d: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(d.glob("crash_*.json"))] if d.exists() else []


def _play(env, seed: int, n: int, rng_seed: int):
    """n random legal steps; returns the observations' bytes, rewards and dones."""
    rng = np.random.default_rng(rng_seed)
    obs, _ = env.reset(seed=seed)
    out = []
    for _ in range(n):
        a = int(rng.choice(np.flatnonzero(env.action_masks())))
        obs, r, term, trunc, _ = env.step(a)
        out.append((b"".join(np.asarray(v).tobytes() for v in obs.values()), r, term, trunc))
        if term or trunc:
            obs, _ = env.reset(seed=None)
    return out


# --------------------------------------------------------------------------- evaluation route

def _eval_env():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    from evaluate import make_env
    return make_env(seed_prefix="CCAP", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)


def test_eval_wrapper_is_an_identity(_capture_dir):
    bare = _play(_eval_env(), 796601, 120, 1)
    wrapped = _play(cc.CrashCaptureWrapper(_eval_env()), 796601, 120, 1)
    assert bare == wrapped
    assert _files(_capture_dir) == []


def _refuse_next_step(env, monkeypatch):
    """Make the engine refuse the next step the way it refuses an illegal action (nothing changes, the jackdaw
    IllegalActionError leaves CompatGymEnv.step)."""
    from balatro_wrappers import run_wrapper_of
    from jackdaw.core import IllegalActionError
    inner = run_wrapper_of(env).env._inner                # noqa: SLF001
    err = IllegalActionError("the consumable can't be used now")

    def refuse(_action):
        raise err
    monkeypatch.setattr(inner, "step", refuse)
    return err


def test_eval_refusal_writes_a_capture_and_reraises_the_same_exception(_capture_dir, monkeypatch):
    env = cc.CrashCaptureWrapper(_eval_env(), source="test")
    env.reset(seed=796602)
    a = int(np.flatnonzero(env.action_masks())[0])
    err = _refuse_next_step(env, monkeypatch)
    with pytest.raises(type(err)) as got:
        env.step(a)
    assert got.value is err
    (rec,) = _files(_capture_dir)
    assert rec["route"] == "eval" and rec["seed"] == 796602 and rec["action"] == a and rec["source"] == "test"
    assert rec["exception"]["message"] == "the consumable can't be used now"
    assert rec["candidate"] is True and rec["state_hash"] == rec["pre"]["state_hash"]
    assert rec["mask_bit"] is True and rec["table_entry"]["action_type"] >= 0
    assert rec["snapshot"]["phase"] and "areas" in rec["snapshot"]


def test_eval_capture_failure_never_replaces_the_original(_capture_dir, monkeypatch):
    env = cc.CrashCaptureWrapper(_eval_env())
    env.reset(seed=796603)
    a = int(np.flatnonzero(env.action_masks())[0])
    err = _refuse_next_step(env, monkeypatch)

    def broken(_record):
        raise RuntimeError("disk full")
    monkeypatch.setattr(cc, "write_capture", broken)
    with pytest.raises(type(err)) as got:
        env.step(a)
    assert got.value is err


# --------------------------------------------------------------------------- native route

def _native_vec(n=3):
    pytest.importorskip("balatro_native", reason="needs the native module (Mac campaign venv)")
    from native_vec_env import NativeVecEnv
    v = NativeVecEnv([f"CCAP{i}" for i in range(n)], honest_menu=True, discard_menu=True, actions=640, threads=1,
                     shop_actions=True)
    v.seed(796610)
    return v


class _FailOne:
    """A proxy of a `_native.NativeVecEnv` whose `step` steps every env but `bad` (as the real vector does) and then
    raises the engine's IllegalActionError for `bad`, leaving it unchanged."""

    def __init__(self, vec, bad: int):
        self._v, self.bad = vec, bad

    def __getattr__(self, name):
        return getattr(self._v, name)

    def step(self, actions):
        from balatro_native import _native
        for i, a in enumerate(actions):
            if i != self.bad:
                self._v.step_one(i, a)
        raise _native.IllegalActionError("the consumable can't be used now")


def test_native_hook_is_an_identity_and_writes_nothing(_capture_dir):
    a, b = _native_vec(), _native_vec()
    oa, ob = a.reset(), b.reset()
    rng = np.random.default_rng(3)
    for _ in range(150):
        m = a.action_masks()
        assert (m == b.action_masks()).all()
        acts = np.array([int(rng.choice(np.flatnonzero(row))) for row in m])
        ra = a.step(acts)
        rb_raw = b._vec.step([int(x) for x in acts])          # the module's step with no hook
        assert all((ra[0][k] == np.frombuffer(rb_raw[0][k], dtype=np.float32).reshape(ra[0][k].shape)).all() for k in ra[0])
        assert list(ra[1]) == [np.float32(x) for x in rb_raw[1]]
    assert _files(_capture_dir) == []


def test_native_failure_marks_the_unmoved_env_and_reraises(_capture_dir):
    v = _native_vec(3)
    v.reset()
    from crash_capture import step_vec_captured
    acts = [int(np.flatnonzero(row)[0]) for row in v.action_masks()]
    hash1 = v._vec.state_hash(1)
    proxy = _FailOne(v._vec, bad=1)
    with pytest.raises(Exception) as got:
        step_vec_captured(proxy, acts, "test")
    assert type(got.value).__name__ == "IllegalActionError"
    (rec,) = _files(_capture_dir)
    assert rec["route"] == "native" and rec["candidates"] == [1] and rec["reported_index"] == 1
    (d,) = rec["detail"]
    assert d["state_hash"] == hash1 and d["action"] == acts[1] and d["mask_bit"] is True
    assert d["table_entry"] is not None and d["dead_end_index"] is False and "areas" in d["snapshot"]
    assert d["wrapper_state_pre"]["base"]["step_count"] == d["wrapper_state_now"]["base"]["step_count"]


def test_native_step_one_failure_is_captured(_capture_dir, monkeypatch):
    v = _native_vec(2)
    v.reset()
    from balatro_native import _native

    class Refuse:
        def __init__(self, vec):
            self._v = vec

        def __getattr__(self, name):
            return getattr(self._v, name)

        def step_one(self, i, a):
            raise _native.IllegalActionError("refused")
    a = int(np.flatnonzero(v.action_masks()[1])[0])
    with pytest.raises(_native.IllegalActionError):
        cc.step_one_captured(Refuse(v._vec), 1, a, "test-one", context={"why": "layer"})
    (rec,) = _files(_capture_dir)
    assert rec["candidates"] == [1] and rec["context"] == {"why": "layer"} and rec["detail"][0]["action"] == a


# --------------------------------------------------------------------------- Sol code r1 finding 1: diagnostics never block the step

class _DiagFails:
    """A one-env vector whose diagnostic reads fail (wrapper_state_json raises) and whose steps count their calls."""

    num_envs = 1

    def __init__(self, step_error=None):
        self.calls, self.step_error = 0, step_error

    def episode_count(self, i):
        return 0

    def step_count(self, i):
        return 0

    def game_seed(self, i):
        return "X"

    def phase(self, i):
        return "shop"

    def wrapper_state_json(self, i):
        raise RuntimeError("diagnostic serialization failed")

    def _step(self):
        self.calls += 1
        if self.step_error is not None:
            raise self.step_error
        return "ok"

    def step(self, actions):
        return self._step()

    def step_one(self, i, a):
        return self._step()


def test_a_failed_pre_read_never_prevents_the_step(_capture_dir):
    for call in (lambda v: cc.step_vec_captured(v, [0], "t"), lambda v: cc.step_one_captured(v, 0, 0, "t")):
        v = _DiagFails()
        assert call(v) == "ok" and v.calls == 1


def test_a_failed_pre_read_keeps_the_original_exception(_capture_dir):
    for call in (lambda v: cc.step_vec_captured(v, [0], "t"), lambda v: cc.step_one_captured(v, 0, 0, "t")):
        err = ValueError("the consumable can't be used now")
        v = _DiagFails(step_error=err)
        with pytest.raises(ValueError) as got:
            call(v)
        assert got.value is err and v.calls == 1
