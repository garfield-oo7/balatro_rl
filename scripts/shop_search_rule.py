"""shop05's money-aware shop search rule (notes/decisions/shop05_plan.md section 2; owner round 6 Q2 and its correction).

One implementation, shared by the evaluation arms (`rust_scripted_shop`, arms "AM" and "AR") and the training layer
(`SearchLayer` below, around `native_vec_env.NativeVecEnv`), so the two routes cannot drift.

Definitions, for a decision in the `shop` phase:
- `price`: the current reroll price (`current_round.reroll_cost`; 0 while a free reroll is available). Never divided by.
- `rich`: `dollars - price >= 25` (dollars, not spendable dollars: interest is computed on dollars; a Credit Card
  credit line is not cash). $25 is the default interest cap, fixed here, not raised by vouchers.
- `k`: the number of actions taken in this shop visit while the rule bound.

**AM, the mask form (a bounded requirement to take another shop action).** The rule binds when `ante in 4..7 and
rich and k < 5` and some legal action other than NextRound exists. While it binds, NextRound (leave the shop) is masked
out; every other legal action stays legal and the agent picks freely (reroll, buy, sell, use, open a pack). Each action
taken while it binds increments `k`; at `k = 5` the rule releases for the rest of the visit. It never binds in
`pack_opening` and nothing inside a pack counts (OpenBooster, taken in the shop while bound, counts once). The money
test guarantees only that the available reroll keeps $25; a buy taken while bound may go below $25 or into debt.

**AR, the swap form (evaluation only, descriptive).** When the model picks NextRound while `ante in 4..7 and rich and
r < 5` (`r` = rule rerolls this visit) and a Reroll is legal, a Reroll is executed instead.

**Visit and counter semantics (Sol plan r1.3).** A visit starts when the phase enters `shop` from outside
(`shop`, `pack_opening`): `k` resets then, and only then. It survives shop -> pack_opening -> shop and money dropping
below eligibility and rising again. A new episode starts a new counter (`VisitCounter.reset`). Each vector env has its
own counter. Rewards and step accounting are untouched: every executed action is an ordinary engine step.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

VERSION = 1
ANTES = (4, 5, 6, 7)
FLOOR = 25
CAP = 5
REROLL, NEXT_ROUND, BUY, SELL_JOKER, SELL_CONSUMABLE, USE, OPEN = 5, 6, 8, 9, 10, 11, 13
SHOP_PHASES = ("shop", "pack_opening")
CONFIG = {"version": VERSION, "antes": list(ANTES), "floor": FLOOR, "cap": CAP,
          "rich": "dollars - reroll price >= floor", "am": "NextRound masked while bound; k counts bound actions",
          "ar": "NextRound swapped for a legal Reroll, at most cap per visit (evaluation only)"}
KINDS = {REROLL: "reroll", BUY: "buy", SELL_JOKER: "sell_joker", SELL_CONSUMABLE: "sell_consumable", USE: "use",
         OPEN: "open"}


def reroll_price(d: dict[str, Any]) -> int:
    """The current reroll price from a `to_dict()` snapshot: 0 while a free reroll is available (Chaos the Clown),
    else `current_round.reroll_cost` (which already holds D6 Tag's reduced base and the per-round increments)."""
    cr = d.get("current_round") or {}
    return 0 if int(cr.get("free_rerolls", 0) or 0) > 0 else int(cr.get("reroll_cost", 5))


def ante(d: dict[str, Any]) -> int:
    return int(d["round_resets"]["ante"])


def rich(d: dict[str, Any]) -> bool:
    return int(d["game"]["dollars"]) - reroll_price(d) >= FLOOR


def eligible(d: dict[str, Any]) -> bool:
    """Ante 4-7 and rich (the phase and the counter are checked by the callers)."""
    return ante(d) in ANTES and rich(d)


def am_binds(phase: str, d: dict[str, Any] | None, k: int, types, mask) -> bool:
    """Whether AM binds at this decision. `types`: the action type of each table entry (same order as `mask`).
    `d` is read only when the phase is `shop` and `k < CAP` (callers may pass None otherwise)."""
    if phase != "shop" or k >= CAP:
        return False
    legal = [int(types[i]) for i in range(min(len(types), len(mask))) if mask[i]]
    if NEXT_ROUND not in legal or all(t == NEXT_ROUND for t in legal):
        return False                                   # NextRound not offered, or the only legal action: no dead end
    return eligible(d)


def am_mask(mask: np.ndarray, types, bound: bool) -> np.ndarray:
    """The mask with every NextRound entry cleared when the rule binds; a fresh array either way."""
    out = np.array(mask, dtype=bool, copy=True)
    if bound:
        for i in range(min(len(types), len(out))):
            if int(types[i]) == NEXT_ROUND:
                out[i] = False
    return out


def ar_swap(phase: str, d: dict[str, Any] | None, r: int, chosen_type: int, types, mask) -> int | None:
    """AR: the index of the first legal Reroll to execute instead of the chosen NextRound, or None."""
    if phase != "shop" or chosen_type != NEXT_ROUND or r >= CAP or d is None or not eligible(d):
        return None
    return next((i for i in range(min(len(types), len(mask))) if mask[i] and int(types[i]) == REROLL), None)


class VisitCounter:
    """`k` (or AR's `r`) per shop visit. Call `observe(phase)` once per decision state, before the mask; `took(kind)`
    after an action the rule bound (or swapped). `reset()` at every new episode."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.k, self.visit, self.last_phase = 0, 0, None
        self.kinds: Counter[str] = Counter()
        self.visits_bound = 0
        self._bound_this_visit = False

    def observe(self, phase: str) -> None:
        if phase == "shop" and self.last_phase not in SHOP_PHASES:
            self.k, self.visit, self._bound_this_visit = 0, self.visit + 1, False
        self.last_phase = phase

    def took(self, action_type: int) -> None:
        self.k += 1
        self.kinds[KINDS.get(int(action_type), "other")] += 1
        if not self._bound_this_visit:
            self.visits_bound, self._bound_this_visit = self.visits_bound + 1, True

    def readout(self, prefix: str) -> dict[str, int]:
        out = {f"{prefix}/bound": sum(self.kinds.values()), f"{prefix}/visits_bound": self.visits_bound}
        out.update({f"{prefix}/{k}": self.kinds.get(k, 0) for k in (*KINDS.values(), "other")})
        return out


# ------------------------------------------------------------------------------------------------ training layer
def _vec_env_wrapper():
    from stable_baselines3.common.vec_env.base_vec_env import VecEnvWrapper
    return VecEnvWrapper


class SearchLayer(_vec_env_wrapper()):
    """AM in training: a VecEnvWrapper around `NativeVecEnv` that masks NextRound while the rule binds.

    PPO's contract holds: the mask is applied before the policy samples, so the stored action and log-probability are
    those of the action the env executes. Per env: one `VisitCounter`; the binding is decided once per decision state
    (after reset and after every step, from `phase_of`, and `snapshot_of` / `table_of` only in `shop` states with
    `k < CAP`), and both the mask and the count read that decision. `env_method("action_masks")` (how MaskablePPO asks)
    returns the restricted masks. At an episode end (`done`), `info` carries `am/*` readouts and the counter resets for
    the new episode the vector has already started. Rewards, dones and observations pass through unchanged."""

    def __init__(self, venv) -> None:
        super().__init__(venv)
        self.counters = [VisitCounter() for _ in range(self.num_envs)]
        self._bound = [False] * self.num_envs
        self._types: list[list[int] | None] = [None] * self.num_envs
        self._actions: np.ndarray | None = None

    def config(self) -> dict:
        return {"am": CONFIG}

    def _decide(self, i: int) -> None:
        phase = self.venv.phase_of(i)
        c = self.counters[i]
        c.observe(phase)
        self._bound[i], self._types[i] = False, None
        if phase != "shop" or c.k >= CAP:
            return
        d = self.venv.snapshot_of(i)
        if not eligible(d):
            return
        types = [int(t) for t, _, _ in self.venv.table_of(i)]
        self._types[i] = types
        self._bound[i] = am_binds(phase, d, c.k, types, self.venv.mask_of(i))

    def reset(self):
        obs = self.venv.reset()
        for i in range(self.num_envs):
            self.counters[i].reset()
            self._decide(i)
        return obs

    def action_masks(self) -> np.ndarray:
        masks = self.venv.action_masks()
        for i in range(self.num_envs):
            if self._bound[i]:
                masks[i] = am_mask(masks[i], self._types[i], True)
        return masks

    def env_method(self, method_name: str, *method_args, indices=None, **method_kwargs):
        if method_name == "action_masks" and not method_args and not method_kwargs:
            idx = list(self.venv._get_indices(indices))  # noqa: SLF001
            m = self.action_masks()
            return [m[i] for i in idx]
        return self.venv.env_method(method_name, *method_args, indices=indices, **method_kwargs)

    def step_async(self, actions: np.ndarray) -> None:
        self._actions = np.asarray(actions)
        for i in range(self.num_envs):
            if self._bound[i]:
                a = int(self._actions[i])
                assert self._types[i][a] != NEXT_ROUND, f"env {i}: NextRound taken while the rule bound"
                self.counters[i].took(self._types[i][a])
        self.venv.step_async(actions)

    def step_wait(self):
        obs, rewards, dones, infos = self.venv.step_wait()
        for i in range(self.num_envs):
            if dones[i]:
                infos[i].update(self.counters[i].readout("am"))
                self.counters[i].reset()
            self._decide(i)
        return obs, rewards, dones, infos
