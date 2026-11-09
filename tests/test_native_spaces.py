"""Gate G2 (spaces part): the native env's observation and action spaces equal the Python stack's
(`evaluate.make_env`) for run07 and run10. Needs balatro_native and the jackdaw wheel; skips otherwise."""
from __future__ import annotations

import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest

pytest.importorskip("balatro_native")
pytest.importorskip("jackdaw._core")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

FLAGS = {"run07": dict(honest_menu=True), "run10": dict(honest_menu=True, discard_menu=True, actions=640)}


@pytest.mark.parametrize("name", ["run07", "run10"])
def test_spaces_equal_python_stack(name):
    from evaluate import make_env
    from native_env import make_native_env
    py = make_env(seed_prefix="NOBS", **FLAGS[name])
    nat = make_native_env(seed_prefix="NOBS", **FLAGS[name])
    assert nat.observation_space == py.observation_space
    assert list(nat.observation_space.spaces) == list(py.observation_space.spaces)
    for k, sp in py.observation_space.spaces.items():
        ns = nat.observation_space.spaces[k]
        assert ns.dtype == sp.dtype and ns.shape == sp.shape, k
        assert np.array_equal(ns.low, sp.low) and np.array_equal(ns.high, sp.high), k
        assert ns.low.dtype == sp.low.dtype and ns.high.dtype == sp.high.dtype, k
    assert nat.action_space == py.action_space
    assert isinstance(nat.action_space, gym.spaces.Discrete)
