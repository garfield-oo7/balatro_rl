"""Scoring on the native route (`notes/decisions/upstream/jackdaw_130/adapter_design.md`, unit 6.2).

`make_env(**flags)` builds what `evaluate.make_env(**flags)` built for `v3_eval`, on the Rust crate the models trained
on: `native_env.NativeEnv(seed_prefix="EVAL", **flags)` (the class each env of the trainer's `NativeVecEnv` is), under
a `RunFace`. The face sits where `RunWrapper` sat and gives the evaluation's readers (`rust_scripted_shop.play_seed`,
`BlindRecorder`, `MechanicsWrapper`, `HandEventWrapper`, `CrashCaptureWrapper`) only what arm V3 reads:

- `_phase()`, `_ante()`: the live phase name and ante;
- `action_table`: the table as `(action_type, entity_target, card_target)` named tuples;
- `cache.game`: `to_dict()` (the decoded snapshot), `view("last_score")` (its `sim.last_score`), `state_hash()`, all
  read live; `cache.state`: a new object at every reset and step (`rust_shop_state.snapshot_of` memoises on it);
- `scripted` False, `swaps` None (obs v3 refuses shop swaps).

It has no catch-all attribute, so any other read fails loudly. It never changes what the agent sees or does: every
`reset`, `step` and `action_masks` call goes to the native env unchanged.

`run_of(env)` finds the face (native route) or, failing that, the `RunWrapper` (the Python route, which closed rounds
still use) in a wrapper stack. `engine_block()` is the native module's identity for the evaluation cache.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, NamedTuple

import gymnasium as gym


class FactoredAction(NamedTuple):
    """One table entry, with the attribute names of jackdaw's `FactoredAction` that the readers use."""
    action_type: int
    entity_target: int | None
    card_target: tuple[int, ...] | None


def from_json(obj: Any) -> Any:
    """A snapshot's JSON with non-finite numbers (`{"$f": "inf"}`) as floats, as jackdaw's `Game.to_dict` decodes it
    (`jackdaw/core/game.py` `_from_json`)."""
    if isinstance(obj, dict):
        if len(obj) == 1 and "$f" in obj:
            return float(obj["$f"])
        return {k: from_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [from_json(v) for v in obj]
    return obj


class FaceGame:
    """The live game as the readers see it: three reads, each from the native env at the time of the call."""

    __slots__ = ("_n",)

    def __init__(self, native) -> None:
        self._n = native

    def to_dict(self) -> dict[str, Any]:
        return from_json(json.loads(self._n.snapshot()))

    def view(self, name: str) -> Any:
        if name != "last_score":
            raise KeyError(f"the native face has only view('last_score'), not {name!r}")
        return self.to_dict()["sim"]["last_score"]

    def state_hash(self) -> str:
        return self._n.state_hash()


class FaceCache:
    """`StateCache`'s two reads: `game` (one stable object) and `state` (a new object after every reset and step)."""

    __slots__ = ("game", "state")

    def __init__(self, native) -> None:
        self.game = FaceGame(native)
        self.state = object()

    def invalidate(self) -> None:
        self.state = object()


class RunFace(gym.Wrapper):
    """Where `RunWrapper` sat, over `native_env.NativeEnv` (module docstring)."""

    scripted = False
    swaps = None

    def __init__(self, env) -> None:
        super().__init__(env)
        self.native = env.native
        self.cache = FaceCache(self.native)
        self._table: list[FactoredAction] | None = None

    def reset(self, **kw):
        out = self.env.reset(**kw)
        self._fresh()
        return out

    def step(self, action):
        out = self.env.step(action)
        self._fresh()
        return out

    def action_masks(self):
        return self.env.action_masks()

    def _fresh(self) -> None:
        self.cache.invalidate()
        self._table = None

    @property
    def action_table(self) -> list[FactoredAction]:
        if self._table is None:
            self._table = [FactoredAction(int(t), e, None if c is None else tuple(c))
                           for t, e, c in self.native.table_tuples()]
        return self._table

    def committed_action(self, a: int) -> FactoredAction | None:
        """Resolve action index `a` BEFORE stepping into the committed engine action, or None for non-committing substeps."""
        if hasattr(self.native, "resolve_action"):
            res = self.native.resolve_action(int(a))
            if res is None:
                return None
            t, e, c = res
            return FactoredAction(int(t), e, None if c is None else tuple(c))
        table = self.action_table
        return table[int(a)] if int(a) < len(table) else None

    def _phase(self) -> str:
        return self.native.phase

    def _ante(self) -> int:
        return int(self.cache.game.to_dict()["round_resets"]["ante"])


def make_env(seed_prefix: str = "EVAL", **flags) -> RunFace:
    """The scoring env of one copy: `native_env.NativeEnv` with the copy's flags (`v3_eval.env_flags`), under a face."""
    from native_env import NativeEnv
    return RunFace(NativeEnv(seed_prefix=seed_prefix, **flags))


def run_of(env) -> Any:
    """The `RunFace` in a wrapper stack; on the Python route, `balatro_wrappers.run_wrapper_of(env)`."""
    bw = sys.modules.get("balatro_wrappers")
    rw = getattr(bw, "RunWrapper", None)
    e = env
    while e is not None:
        if isinstance(e, RunFace):
            return e
        if rw is not None and isinstance(e, rw):
            break
        e = getattr(e, "env", None)
    import balatro_wrappers
    return balatro_wrappers.run_wrapper_of(env)


def engine_block() -> dict:
    """The native engine a cached game was scored on: route, module version and file sha256, and the jackdaw commit
    the crate is built against (the trainer's `native_provenance` fields of the same names)."""
    import balatro_native as bn
    from balatro_native import _native
    return {"route": "native", "module_version": bn.__version__,
            "module_sha256": hashlib.sha256(Path(_native.__file__).read_bytes()).hexdigest(),
            "jackdaw_source_commit": bn.JACKDAW_SHA}


#: The native scoring modules a cached game depends on beyond the engine (unit 6.4: the joker-order check).
CODE_MODULES = ("native_eval.py", "joker_order_check.py")


def code_pins() -> dict[str, str]:
    """sha256 of each native scoring module, by file name (the identity's `code`)."""
    here = Path(__file__).resolve().parent
    return {name: hashlib.sha256((here / name).read_bytes()).hexdigest() for name in CODE_MODULES}
