"""shop09 obs v2 test support: H1 pair fixtures, installed through the whole evaluation stack (and, once the native
route has v2, through `native_env.NativeEnv.inject_snapshot`).

A fixture is a seeded deal (prefix S9H, deals 909400-909699: non-panel), a prefix of setup ops and engine actions, and
two snapshot edits A and B of the same pre-state. Each member is installed into a freshly reset env that ran the same
prefix (so the memo, ObsCompat and counters are equal), with the table generator frozen at `TABLE_SEED`, by
`replace_state` plus the stack's own post-step refresh (as `rust_port/native_obs/build/inject_steps.py` `py_refresh`).
`pair()` returns both members' observation, table and mask; `diff()` lists what differs, by key and flat index.

Card dicts are snapshot dicts (`Game._g.snapshot()`); hand order is never re-sorted by an edit (H1 holds the order).
"""
from __future__ import annotations

import copy
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True}
PREFIX = "S9H"
TABLE_SEED = 4_242_001
PLAY, DISCARD, SELECT, SKIP, CASH, REROLL, NEXT, SKIPPACK, BUY, SELLJ = 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
OPEN = 13


# ------------------------------------------------------------------------------------------------ the Python route
class PyRoute:
    def __init__(self, version: str = "v1"):
        from balatro_wrappers import run_wrapper_of
        from evaluate import make_env
        kw = {} if version == "v1" else {"obs_version": version}
        self.version = version
        self.env = make_env(seed_prefix=PREFIX, **FLAGS, **kw)
        self.rw = run_wrapper_of(self.env)
        self.base = self.rw.env
        self.hs = self.env.env              # ShopActionsWrapper -> HandSummaryWrapper
        self.sw = self.env

    @property
    def game(self):
        return self.base.live_game

    def snap(self) -> dict:
        return json.loads(self.game._g.snapshot())  # noqa: SLF001

    def table(self) -> list:
        return [fa_tuple(fa) for fa in self.base._action_table]  # noqa: SLF001

    def mask(self) -> np.ndarray:
        return np.asarray(self.env.action_masks(), dtype=bool)

    def reset(self, deal: int):
        return self.env.reset(seed=deal)

    def step_type(self, t: int, pred: Callable | None = None, pick: int = 0):
        m = self.mask()
        idx = [i for i, e in enumerate(self.table()) if e[0] == t and m[i] and (pred is None or pred(e))]
        if len(idx) <= pick:
            raise LookupError(f"no legal action of type {t} (pick {pick}) at phase {self.game.phase}")
        return self.env.step(idx[pick])

    def inject(self, text: str, table_seed: int | None = TABLE_SEED) -> dict:
        """replace_state(text), then the stack's refresh with the table generator at `table_seed` (None: keep the env's
        current generator, e.g. the one its reset seeded)."""
        from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
        self.game._g.replace_state(text)  # noqa: SLF001
        base, inner = self.base, self.base._inner  # noqa: SLF001
        if table_seed is not None:
            base._np_rng = np.random.default_rng(table_seed)  # noqa: SLF001
        game = base.live_game
        obs_, mask_, state_, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))  # noqa: SLF001
        inner._state = state_  # noqa: SLF001
        info = {"game": game, "state": state_, "shop_splits": splits, "observation": obs_, "action_mask": mask_}
        base._hand_memo = None  # noqa: SLF001
        base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)  # noqa: SLF001
        obs = base._output(base._build_obs(obs_.to_game_observation()))  # noqa: SLF001
        base.obs_compat.apply(obs["global"], base.live_game)
        self.rw.cache.invalidate()
        self.rw._last_obs = obs  # noqa: SLF001
        obs = self.hs._augment(obs)  # noqa: SLF001
        obs = self.sw._augment(obs)  # noqa: SLF001
        return obs


def fa_tuple(fa) -> list:
    ct = getattr(fa, "card_target", None)
    return [int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
            None if ct is None else [int(i) for i in ct]]


# ------------------------------------------------------------------------------------------------ fixtures
@dataclass
class Fixture:
    name: str
    deal: int
    prefix: list = field(default_factory=list)     # ops: ("boss", key) ("add", key, kwargs) ("set", f, v) ("step", t, pred)
    edit_a: Callable[[dict], dict] = lambda d: d
    edit_b: Callable[[dict], dict] = lambda d: d
    expect_v1: tuple = ()                          # keys that must differ between A and B on v1 (red evidence)
    note: str = ""


def run_prefix(route, fx: Fixture):
    """Reset to the deal and run the prefix; returns the last observation (reset or step)."""
    obs, _ = route.reset(fx.deal)
    for op in fx.prefix:
        kind = op[0]
        if kind == "boss":
            route.game._g.apply_setup(json.dumps({"op": "force_boss", "key": op[1]}))  # noqa: SLF001
        elif kind == "add":
            kw = op[2] if len(op) > 2 else {}
            route.game._g.debug_add(op[1], kw.get("seal"), kw.get("edition"), kw.get("enhancement"))  # noqa: SLF001
        elif kind == "set":
            route.game._g.debug_set(op[1], float(op[2]))  # noqa: SLF001
        elif kind == "step":
            obs = route.step_type(op[1], op[2] if len(op) > 2 else None)[0]
        elif kind == "call":
            obs = op[1](route) or obs
        else:
            raise ValueError(op)
    return obs


def member(route, fx: Fixture, which: str) -> dict:
    run_prefix(route, fx)
    s0 = route.snap()
    d = (fx.edit_a if which == "a" else fx.edit_b)(copy.deepcopy(s0))
    obs = route.inject(json.dumps(d))
    return {"obs": {k: np.asarray(v).copy() for k, v in obs.items()}, "table": route.table(), "mask": route.mask().copy()}


def pair(route, fx: Fixture) -> tuple[dict, dict]:
    return member(route, fx, "a"), member(route, fx, "b")


def diff(a: dict, b: dict) -> dict:
    out: dict[str, Any] = {}
    for k in sorted(set(a["obs"]) | set(b["obs"])):
        x, y = a["obs"].get(k), b["obs"].get(k)
        if x is None or y is None or x.dtype != y.dtype or x.shape != y.shape:
            out[k] = "shape/dtype"
        elif x.tobytes() != y.tobytes():
            out[k] = [int(i) for i in np.flatnonzero(x.ravel() != y.ravel())[:40]]
    if a["table"] != b["table"]:
        out["table"] = "differs"
    if not np.array_equal(a["mask"], b["mask"]):
        out["mask"] = [int(i) for i in np.flatnonzero(a["mask"] != b["mask"])[:40]]
    return out


# ------------------------------------------------------------------------------------------------ snapshot edits
def area(d: dict, name: str) -> list:
    return d["areas"][name]


def swap_cards(x: dict, y: dict, keep=("facing",)) -> None:
    """Exchange two card dicts' contents in place, except the fields in `keep` (position facts)."""
    kx = {k: x[k] for k in keep if k in x}
    ky = {k: y[k] for k in keep if k in y}
    tmp = copy.deepcopy(x)
    x.clear()
    x.update(copy.deepcopy(y))
    y.clear()
    y.update(tmp)
    x.update(kx)
    y.update(ky)


def rebase(card: dict, donor: dict) -> None:
    """Give `card` the donor's base and front (its hidden identity), keeping its own play counter."""
    tp = card["base"].get("times_played", 0)
    card["base"] = copy.deepcopy(donor["base"])
    card["base"]["times_played"] = tp
    card["front"] = donor["front"]


def donor_of(d: dict, card: dict, *, other_suit: bool = True) -> dict:
    """A card in the deck or discard with another rank (and suit, when asked) than `card`."""
    for c in area(d, "deck") + area(d, "discard"):
        if c["base"]["id"] != card["base"]["id"] and (not other_suit or c["base"]["suit"] != card["base"]["suit"]):
            return c
    raise LookupError("no donor card")


def stone(card: dict) -> None:
    card["center"] = "m_stone"


def is_face(c: dict) -> bool:
    return c["base"]["id"] in (11, 12, 13)


def edition_present(c: dict) -> bool:
    return bool(c.get("edition"))


def find_deal(route, deals, prefix: list, pred: Callable) -> int:
    """The first deal whose post-prefix state satisfies `pred(route, obs)`."""
    for deal in deals:
        try:
            obs = run_prefix(route, Fixture("probe", deal, prefix))
        except LookupError:
            continue
        if pred(route, obs):
            return deal
    raise LookupError("no deal found")
