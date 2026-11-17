"""shop08's agent joker swaps in the shop (notes/decisions/shop08_plan.md 3.2-3.4; owner round 9 and follow-up 3a).

One implementation of the rule, shared by evaluation (`balatro_wrappers.RunWrapper(shop_swaps=True)`) and training
(`SwapLayer` below, around `native_vec_env.NativeVecEnv(shop_swaps=True)`, whose Rust mask is `table::swap_mask`).

**The rule (flag on).** The agent may take SwapJokersLeft (type 15; Left(j) moves joker j to slot j-1) only in phase
`shop`, only at a table index below `MAX_INDEX` (32, the shop head's rows; later indices get a -1e8 logit), and only
while it has made fewer than `CAP` (10) agent swaps in the current shop visit. SwapJokersRight (16) and the hand idle
types (17-20) stay masked everywhere, as do type-15 entries outside the shop.

**The agent-mask invariant.** After every filter: every entry of types 15-20 is false, except a type-15 entry that is
in the base (prefix) mask, in phase `shop`, at an index below 32, while the visit counter is below `CAP`. The mask is
built as today's flag-off mask (idle fallback and Cerulean Bell filtering included), then every type 15-20 entry
cleared, then the eligible type-15 entries set, then the cap filter. It **fails closed**: when today's idle fallback
fired (only idle entries were legal) or when nothing is left, `SwapMaskError` is raised with diagnostics; a forbidden
idle action is never restored. A raise halts acceptance or the production run.

**Visit and counter semantics (shop05's `VisitCounter`).** A visit starts when the phase enters `shop` from outside
`shop`/`pack_opening`; the counter resets then and only then (it survives shop -> pack_opening -> shop); it resets at
every new episode. Only executed agent swaps count: a step is scripted by `RunWrapper.scripted`, never by its type, so
AO's swaps never count and the agent mask never restricts AO (AO reads the base mask).

**Undo.** An agent swap is an immediate undo when it exchanges the same two jokers (by sort_id) as the agent's previous
action in the same visit (a swap with no action between). `took` with a non-swap action clears that memory.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

VERSION = 1
CAP = 10                                 # agent swaps per shop visit (owner, 12 Nov 2026)
SWAP_LEFT, SWAP_RIGHT = 15, 16
IDLE_LO, IDLE_HI = 15, 20                # RunWrapper's IDLE_ACTION_TYPES
PHASE = "shop"
MAX_INDEX = 32                           # shop_view.N_ROWS: the shop head scores table rows 0-31 only
SHOP_PHASES = ("shop", "pack_opening")
CONFIG = {"version": VERSION, "cap": CAP, "type": SWAP_LEFT, "phase": PHASE, "max_index": MAX_INDEX,
          "visit": "starts on entering shop from outside shop/pack_opening; resets per episode",
          "fail_closed": "raise on idle fallback or empty mask"}


class SwapMaskError(RuntimeError):
    """The flag-on agent mask failed closed (plan 3.2): halt, diagnose, owner."""


def _types(types) -> np.ndarray:
    return np.frombuffer(bytes(types), dtype=np.uint8) if isinstance(types, (bytes, bytearray)) else \
        np.asarray([int(t) for t in types], dtype=np.int64)


def base_mask(n_table: int, n_actions: int) -> np.ndarray:
    """The prefix mask: entry i is in the base mask when i < len(table) (and < the action space)."""
    out = np.zeros(n_actions, dtype=bool)
    out[:min(n_table, n_actions)] = True
    return out


def _diag(why: str, phase: str, types, k: int, mask=None, ctx: str = "") -> str:
    """The fail-closed message (plan 3.2: deal, step, phase, table, base mask, counter); `ctx` names the deal and step."""
    t = _types(types).tolist()
    m = None if mask is None else np.flatnonzero(np.asarray(mask, dtype=bool)).tolist()
    return (f"shop08 swap mask fails closed: {why} ({ctx + ', ' if ctx else ''}phase {phase}, counter {k}, table types {t}, "
            f"base mask true at 0..{len(t) - 1}, mask true at {m})")


def eligible(types, n_actions: int, phase: str, k: int) -> np.ndarray:
    """Entries the agent may take as a swap: type 15, in the base mask, phase `shop`, index < MAX_INDEX, k < CAP."""
    t = _types(types)
    out = np.zeros(n_actions, dtype=bool)
    if phase != PHASE or k >= CAP:
        return out
    n = min(len(t), n_actions, MAX_INDEX)
    out[:n] = t[:n] == SWAP_LEFT
    return out


def stateless_mask(flag_off: np.ndarray, types, phase: str, k: int = -1, ctx: str = "") -> np.ndarray:
    """`table::swap_mask` (Rust) in Python: the flag-off mask with types 15-20 cleared and the eligible Left entries
    set, ignoring the cap. Raises `SwapMaskError` when today's idle fallback fired or the result is empty."""
    t = _types(types)
    n_actions = len(flag_off)
    n = min(len(t), n_actions)
    idle = np.zeros(n_actions, dtype=bool)
    idle[:n] = (t[:n] >= IDLE_LO) & (t[:n] <= IDLE_HI)
    if not (base_mask(len(t), n_actions) & ~idle).any():
        raise SwapMaskError(_diag("only idle entries are legal (flag-off fallback)", phase, types, k, flag_off, ctx))
    out = np.asarray(flag_off, dtype=bool).copy()
    out[idle] = False
    out |= eligible(types, n_actions, phase, 0)
    if not out.any():
        raise SwapMaskError(_diag("no legal action", phase, types, k, out, ctx))
    return out


def cap_filter(mask: np.ndarray, types, k: int) -> np.ndarray:
    """A fresh mask with every type-15 entry cleared once the visit has `CAP` agent swaps."""
    out = np.asarray(mask, dtype=bool).copy()
    if k >= CAP:
        t = _types(types)
        n = min(len(t), len(out))
        out[:n] &= t[:n] != SWAP_LEFT
    return out


def check_invariant(mask: np.ndarray, types, phase: str, k: int, ctx: str = "") -> None:
    """The agent-mask invariant (module docstring); raises `SwapMaskError` on any breach or an empty mask."""
    m = np.asarray(mask, dtype=bool)
    t = _types(types)
    n = min(len(t), len(m))
    if m[n:].any():
        raise SwapMaskError(_diag("an entry past the table is legal", phase, types, k, m, ctx))
    idle = (t[:n] >= IDLE_LO) & (t[:n] <= IDLE_HI)
    allowed = eligible(types, len(m), phase, k)[:n]
    if (m[:n] & idle & ~allowed).any():
        raise SwapMaskError(_diag("a forbidden idle entry is legal", phase, types, k, m, ctx))
    if not m.any():
        raise SwapMaskError(_diag("no legal action", phase, types, k, m, ctx))


def agent_mask(flag_off: np.ndarray, types, phase: str, k: int, ctx: str = "") -> np.ndarray:
    """The whole flag-on rule (evaluation route): stateless mask, cap filter, invariant."""
    out = cap_filter(stateless_mask(flag_off, types, phase, k, ctx), types, k)
    check_invariant(out, types, phase, k, ctx)
    return out


def over_index(types, phase: str, n_actions: int) -> int:
    """Type-15 entries in the base mask excluded only because their index is MAX_INDEX or more (`swap_over_cap`)."""
    if phase != PHASE:
        return 0
    t = _types(types)[:n_actions]
    return int((t[MAX_INDEX:] == SWAP_LEFT).sum())


def left_pair(sort_ids: list[int], j: int) -> tuple[int, int]:
    """The two sort_ids Left(j) exchanges (joker j and joker j-1), ordered."""
    a, b = int(sort_ids[j - 1]), int(sort_ids[j])
    return (a, b) if a < b else (b, a)


@dataclass
class VisitSwaps:
    visit: int
    swaps: int = 0
    at_cap: int = 0
    undos: int = 0


@dataclass
class SwapCounter:
    """Per env (or per game on the evaluation route). `observe(phase, types)` once per decision state (after reset and
    after every step, scripted steps included); `took(action_type, pair)` for each executed agent action, before the
    step; `reset()` at every new episode. Never touched by `action_masks`."""
    k: int = 0
    visit: int = 0
    last_phase: str | None = None
    agent_swaps: int = 0
    undos: int = 0
    over_cap: int = 0
    visits: list[VisitSwaps] = field(default_factory=list)
    _last_pair: tuple[int, int] | None = None

    def reset(self) -> None:
        self.k, self.visit, self.last_phase = 0, 0, None
        self.agent_swaps, self.undos, self.over_cap = 0, 0, 0
        self.visits = []
        self._last_pair = None

    def observe(self, phase: str, types=None, n_actions: int | None = None) -> None:
        if phase == PHASE and self.last_phase not in SHOP_PHASES:
            self.k, self.visit, self._last_pair = 0, self.visit + 1, None
        self.last_phase = phase
        if phase == PHASE and types is not None:
            self.over_cap += over_index(types, phase, n_actions if n_actions is not None else len(types))

    def took(self, action_type: int, pair: tuple[int, int] | None = None) -> bool:
        """Count one executed agent action. Returns whether it was an immediate undo."""
        if int(action_type) != SWAP_LEFT:
            self._last_pair = None
            return False
        if self.last_phase != PHASE:
            raise SwapMaskError(f"an agent swap outside the shop (phase {self.last_phase})")
        if self.k >= CAP:
            raise SwapMaskError(f"an agent swap past the cap (counter {self.k})")
        if not self.visits or self.visits[-1].visit != self.visit:
            self.visits.append(VisitSwaps(self.visit))
        v = self.visits[-1]
        self.k += 1
        self.agent_swaps += 1
        v.swaps += 1
        undo = pair is not None and pair == self._last_pair
        self.undos += int(undo)
        v.undos += int(undo)
        if self.k == CAP:
            v.at_cap = 1
        self._last_pair = pair
        return undo

    def readout(self, prefix: str = "swap") -> dict[str, int]:
        return {f"{prefix}/agent_swaps": self.agent_swaps, f"{prefix}/visits_with_swaps": len(self.visits),
                f"{prefix}/visits_at_cap": sum(v.at_cap for v in self.visits), f"{prefix}/undos": self.undos,
                f"{prefix}/over_cap": self.over_cap}


READOUT_KEYS = tuple(SwapCounter().readout().keys())


# ------------------------------------------------------------------------------------------------ order readout
def board_changes(before: list[int], after: list[int]) -> int:
    """Jokers added plus jokers removed between two consecutive boards (by sort_id); a pure reorder is 0."""
    return sum(1 for s in after if s not in before) + sum(1 for s in before if s not in after)


def order_readout(entry: list[int], exit_: list[int], acquired: list[int], changes: int | None = None) -> dict[str, Any]:
    """Per shop exit (plan 3.4), from sort_id sequences at visit entry and at the agent's exit decision (before AO):
    (a) `acquisition_changes`: jokers bought, sold or gained during the visit, i.e. the additions plus removals summed
    over every observed board transition of the visit (`changes`, kept by SwapReadout, so a joker bought and sold in
    the same visit counts 2); without `changes`, the entry/exit difference (a lower bound); (b) `net_reorder`: the
    relative order of the jokers present at both entry and exit differs; (c) `acquired_moved`: jokers acquired during
    the visit whose exit position differs from the no-swap shadow order (entry order, removals deleted, additions
    appended in acquisition order)."""
    kept_entry = [s for s in entry if s in exit_]
    kept_exit = [s for s in exit_ if s in entry]
    gained = [s for s in exit_ if s not in entry]
    shadow = kept_entry + [s for s in acquired if s in gained] + [s for s in gained if s not in acquired]
    moved = sum(1 for s in gained if shadow.index(s) != exit_.index(s))
    return {"acquisition_changes": board_changes(entry, exit_) if changes is None else changes,
            "net_reorder": int(kept_entry != kept_exit), "acquired_moved": moved}


SWAP_COLUMNS = ("seed", "step", "visit", "ante", "index", "entity", "sid_a", "sid_b", "undo", "board_before", "board_after")
VISIT_FIELDS = ("agent_swaps", "swap_cap_reached", "swap_undos", "exit_seen", "acquisition_changes", "net_reorder",
                "acquired_moved", "ao_fired", "ao_changed_exit")
GAME_FIELDS = ("agent_swaps", "visits_with_swaps", "visits_at_cap", "swap_undos", "swap_over_cap", "net_reorder_exits")


class SwapReadout:
    """Evaluation readouts of plan 3.4 for one game (`rust_scripted_shop.play_seed` with `shop_swaps`): the per-swap
    log (`swaps.csv`), per-visit fields joined onto `visits.csv` rows, and per-game fields for `runs.csv`. Fed the
    board's sort_ids at every shop decision (`observe`), each agent swap before and after its step (`swap_before`,
    `swap_after`), the agent's NextRound in the shop before AO (`exit`) and AO's firing there (`ao`)."""

    def __init__(self) -> None:
        self.log: list[dict] = []
        self.exits: dict[int, dict] = {}
        self._last_phase: str | None = None
        self._entry: list[int] = []
        self._acquired: list[int] = []
        self._prev: list[int] = []          # the last observed board of the current visit
        self._changes = 0                   # additions + removals over the visit's board transitions so far
        self._visit = 0
        self._pending: dict | None = None

    def observe(self, phase: str, sids: list[int] | None, visit: int) -> None:
        if phase == PHASE and self._last_phase not in SHOP_PHASES:
            self._entry, self._acquired, self._visit = list(sids or []), [], visit
            self._prev, self._changes = list(sids or []), 0
        if phase in SHOP_PHASES and sids is not None:
            known = set(self._entry) | set(self._acquired)
            self._acquired += [s for s in sids if s not in known]
            self._changes += board_changes(self._prev, list(sids))
            self._prev = list(sids)
        self._last_phase = phase

    def swap_before(self, seed: int, step: int, visit: int, ante: int, index: int, j: int, sids: list[int]) -> None:
        a, b = left_pair(sids, j)
        self._pending = {"seed": seed, "step": step, "visit": visit, "ante": ante, "index": index, "entity": j, "sid_a": a, "sid_b": b,
                         "board_before": " ".join(map(str, sids))}

    def swap_after(self, sids: list[int], undo: bool) -> None:
        row, self._pending = self._pending, None
        assert row is not None, "swap_after without swap_before"
        row.update({"undo": int(undo), "board_after": " ".join(map(str, sids))})
        self.log.append({k: row[k] for k in SWAP_COLUMNS})

    def exit(self, sids: list[int]) -> None:
        changes = self._changes + board_changes(self._prev, list(sids))   # 0 when exit follows its own observe
        r = order_readout(self._entry, list(sids), self._acquired, changes)
        self.exits[self._visit] = {"exit_seen": 1, **r, "ao_fired": 0, "ao_changed_exit": 0}

    def ao(self, changed: bool) -> None:
        e = self.exits.get(self._visit)
        if e is not None:
            e["ao_fired"], e["ao_changed_exit"] = 1, int(changed)

    def visit_fields(self, counter: SwapCounter, n_visits: int) -> list[dict]:
        by = {v.visit: v for v in counter.visits}
        out = []
        for i in range(1, n_visits + 1):
            v = by.get(i)
            e = self.exits.get(i, {"exit_seen": 0, "acquisition_changes": "", "net_reorder": "", "acquired_moved": "",
                                   "ao_fired": 0, "ao_changed_exit": 0})
            out.append({"agent_swaps": v.swaps if v else 0, "swap_cap_reached": v.at_cap if v else 0,
                        "swap_undos": v.undos if v else 0, **e})
        return out

    def game_fields(self, counter: SwapCounter) -> dict:
        c = counter.readout("swap")
        return {"agent_swaps": c["swap/agent_swaps"], "visits_with_swaps": c["swap/visits_with_swaps"],
                "visits_at_cap": c["swap/visits_at_cap"], "swap_undos": c["swap/undos"], "swap_over_cap": c["swap/over_cap"],
                "net_reorder_exits": sum(int(e["net_reorder"] or 0) for e in self.exits.values())}


# ------------------------------------------------------------------------------------------------ training layer
def _vec_env_wrapper():
    from stable_baselines3.common.vec_env.base_vec_env import VecEnvWrapper
    return VecEnvWrapper


class SwapLayer(_vec_env_wrapper()):
    """The rule in training: a VecEnvWrapper around `NativeVecEnv(shop_swaps=True)` whose Rust mask is the stateless
    rule (`table::swap_mask`, failing closed). Per env: one `SwapCounter`; each decision state reads `phase_of` and the
    table types (`table_types_one`), and the cap filter and the invariant check run on every env's mask at every
    `action_masks` call (MaskablePPO asks through `env_method("action_masks")`). The mask is applied before the policy
    samples, so the stored action and log-probability are those executed. A swap taken reads the snapshot once for the
    exchanged sort_ids (undo). At an episode end `info` carries `swap/*` readouts; rewards, dones and observations pass
    through unchanged."""

    def __init__(self, venv) -> None:
        super().__init__(venv)
        self.counters = [SwapCounter() for _ in range(self.num_envs)]
        self._phase: list[str] = [""] * self.num_envs
        self._types: list[np.ndarray] = [np.zeros(0, dtype=np.uint8)] * self.num_envs
        self.n_actions = int(self.action_space.n)

    def config(self) -> dict:
        return {"swaps": CONFIG}

    def _decide(self, i: int) -> None:
        self._phase[i] = self.venv.phase_of(i)
        self._types[i] = np.frombuffer(bytes(self.venv._vec.table_types_one(i)), dtype=np.uint8)  # noqa: SLF001
        self.counters[i].observe(self._phase[i], self._types[i], self.n_actions)

    def reset(self):
        obs = self.venv.reset()
        for i in range(self.num_envs):
            self.counters[i].reset()
            self._decide(i)
        return obs

    def _ctx(self, i: int) -> str:
        v = self.venv._vec  # noqa: SLF001
        return f"env {i}, deal {v.game_seed(i)}, episode {v.episode_count(i)}, engine step {v.step_count(i)}"

    def action_masks(self) -> np.ndarray:
        try:
            masks = self.venv.action_masks()             # Rust swap_mask: raises (fails closed) before any cap filter
        except RuntimeError as e:                        # name the env(s) that failed, with the plan 3.2 diagnostics
            bad = []
            for i in range(self.num_envs):
                try:
                    self.venv._vec.action_masks_one(i)  # noqa: SLF001
                except RuntimeError as ei:
                    bad.append(f"[{self._ctx(i)}, counter {self.counters[i].k}] {ei}")
            raise SwapMaskError("; ".join(bad) or str(e)) from e
        for i in range(self.num_envs):
            k = self.counters[i].k
            masks[i] = cap_filter(masks[i], self._types[i], k)
            check_invariant(masks[i], self._types[i], self._phase[i], k, self._ctx(i))
        return masks

    def env_method(self, method_name: str, *method_args, indices=None, **method_kwargs):
        if method_name == "action_masks" and not method_args and not method_kwargs:
            idx = list(self.venv._get_indices(indices))  # noqa: SLF001
            m = self.action_masks()
            return [m[i] for i in idx]
        return self.venv.env_method(method_name, *method_args, indices=indices, **method_kwargs)

    def step_async(self, actions: np.ndarray) -> None:
        acts = np.asarray(actions)
        for i in range(self.num_envs):
            a, types = int(acts[i]), self._types[i]
            t = int(types[a]) if a < len(types) else -1
            pair = None
            if t == SWAP_LEFT:
                c = self.counters[i]
                if not eligible(types, self.n_actions, self._phase[i], c.k)[a]:
                    raise SwapMaskError(_diag(f"env {i}: an ineligible swap {a} was taken", self._phase[i], types, c.k))
                j = int(self.venv.table_of(i)[a][1])
                sids = [int(x["sort_id"]) for x in self.venv.snapshot_of(i)["areas"]["jokers"]]
                pair = left_pair(sids, j)
            elif IDLE_LO <= t <= IDLE_HI:
                raise SwapMaskError(_diag(f"env {i}: idle type {t} taken", self._phase[i], types, self.counters[i].k))
            self.counters[i].took(t, pair)
        self.venv.step_async(acts)

    def step_wait(self):
        obs, rewards, dones, infos = self.venv.step_wait()
        for i in range(self.num_envs):
            if dones[i]:
                infos[i].update(self.counters[i].readout("swap"))
                self.counters[i].reset()
            self._decide(i)
        return obs, rewards, dones, infos
