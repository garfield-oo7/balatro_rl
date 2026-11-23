"""Round 30 rule DC (round30_plan.md v4 section 3, as amended by A1): buy Director's Cut, reroll a deadly Ante 8 Boss.

Imported only by an arm with flag `dc` (`rust_scripted_shop.ShopController`) and by `round30_check.py` (the one
purchase predicate, `qualifies`). Nothing here trains or enters a reward.

- **Purchase (3.1).** At the entry of a shop visit, before the network or any other rule acts there, the rule redeems
  Director's Cut through its RedeemVoucher table index when `qualifies` holds: the slot holds `v_directors_cut` with its
  index legal, `dollars - 10 >= 25`, and the game does not own it. Slot and cash holding with the index masked is an
  eligibility-gate failure, logged, never skipped silently. The step is the play loop's ordinary step with rule `DC`,
  outside the 600-step cap as AOV's (`rust_scripted_shop._play_seed`).
- **Reroll (3.2, A1.1).** At blind select with the Boss on deck at Ante 8, in a game whose purchase the rule made: if
  the boss shown is Violet Vessel, Amber Acorn or Crimson Heart, Director's Cut is owned, `boss_rerolled` is false and
  `dollars - 10 >= 0`, the rule issues RerollBoss once through `reroll_step`, a Python scripted step outside
  `native/` and `V2_SOURCES`: one temporary `FactoredAction(action_type=21)` on the live `CompatGymEnv` table, stepped
  at the top of the job's wrapper stack, the cap raised by one, `RunWrapper.scripted` set, both undone in `finally`.
  The predicate runs first; only when it holds is the engine's `type_mask[21]` read, and a false flag then is a logged
  gate failure with no step sent (Sol A1 r1 B1). The network acts next on the observation the step returned.
- **Retcon (3.3).** RedeemVoucher entries of `v_retcon` are masked out of the agent's mask at every decision; each time
  one was legal is a mask event. An executed Retcon redemption is a gate failure.
- **Hidden bit (3.4, A1.3).** `PolicyView` wraps the model: every `predict` reads a copy of the observation whose
  Director's Cut column (found from the voucher order, `DC_COL`) is zeroed. After the purchase each network decision
  is also evaluated with the bit set, same mask, under `isolation_state` (asserted), and whether the greedy action
  differs is logged (the diagnostic, log only).
- **Logging (3.6).** `Tracker`: the purchase, interest at each later cash-out, Retcon mask events, the Ante 8 Boss
  select row, the diagnostic, gate failures, and the per-game `dc` block (`block`).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import voucher_rule as vr
from rust_scripted_shop import VoucherSlot as Slot, voucher_slots  # the slot reader both arms log with

VERSION = 1
RULE = "DC"
DC = "v_directors_cut"
RETCON = "v_retcon"
REDEEM, REROLL_BOSS, SELECT_BLIND = 12, 21, 2
PRICE = 10                     # 3.1 / 3.2: the literal $10 of both conditions (the debit itself is checked live)
FLOOR = 25                     # 3.1: dollars - 10 >= 25
REROLL_ANTE = 8
LISTED = ("bl_final_vessel", "bl_final_acorn", "bl_final_heart")   # F3's deadly list (3.2)
# obs v2 global [90:122]: one bit per owned voucher in the engine's VOUCHER_KEYS order (jackdaw-env observation.rs:68,
# :86-119, :714-721), the 32 keys sorted; voucher_rule's whitelist and excluded list are exactly those 32.
G_VOUCHERS = 90
VOUCHER_KEYS = tuple(sorted(vr.WHITELIST + vr.EXCLUDED))
assert len(VOUCHER_KEYS) == 32 and len(set(VOUCHER_KEYS)) == 32
DC_COL = G_VOUCHERS + VOUCHER_KEYS.index(DC)
BLOCK_KEYS = ("bought", "buy_ante", "buy_visit", "buy_step", "rerolled", "reroll_step", "boss_original",
              "boss_selected", "dc_steps")   # the per-game `dc` block's keys in both arms (rust_scripted_shop)


def module_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def config() -> dict[str, Any]:
    """The DC arm's identity block (never in the control's)."""
    return {"version": VERSION, "price": PRICE, "floor": FLOOR, "reroll_ante": REROLL_ANTE, "listed": list(LISTED),
            "retcon": "masked", "obs_bit": {"hidden": True, "column": DC_COL}, "route": "python scripted step (A1)",
            "module_sha256": module_sha256()}


# --------------------------------------------------------------------------------------------- 3.1 the predicate

@dataclass(frozen=True)
class Purchase:
    qualifies: bool
    gate_failure: bool          # slot and cash hold, not owned, but no legal redeem index (3.1: for diagnosis)
    index: int | None


def qualifies(slots, dollars: int, owned: bool) -> Purchase:
    """THE purchase predicate (3.1), used by the treatment and by the checker's eligibility: `slots` the voucher slot
    (`rust_scripted_shop.VoucherSlot` rows, or (key, legal) pairs), `dollars` the cash at the visit entry, `owned` whether the game owns Director's
    Cut."""
    rows = [s if isinstance(s, Slot) else Slot(str(s[0]), PRICE, None, bool(s[1])) for s in slots]
    dcs = [s for s in rows if s.key == DC]
    if owned or not dcs or int(dollars) - PRICE < FLOOR:
        return Purchase(False, False, None)
    legal = [s for s in dcs if s.legal]
    if not legal:
        return Purchase(False, True, None)
    return Purchase(True, False, legal[0].index)


def owns_dc(d: dict[str, Any]) -> bool:
    return DC in ((d.get("sets") or {}).get("used_vouchers") or [])


# ------------------------------------------------------------------------------------------------ 3.2 the reroll

def reroll_due(d: dict[str, Any]) -> bool:
    """The frozen 3.2 predicate on a game-state dict (`ShopSnapshot.d`). LISTED is read at call time so test D3 alone
    can widen it (the Bell-to-Leaf fixture)."""
    rr, g = d["round_resets"], d["game"]
    listed = LISTED
    return (int(rr["ante"]) == REROLL_ANTE and g["blind_on_deck"] == "Boss" and rr["blind_choices"]["Boss"] in listed
            and owns_dc(d) and not rr.get("boss_rerolled") and int(g["dollars"]) - PRICE >= 0)


def compat_env_of(rw):
    return rw.env


def isolated_enumeration(ce) -> list:
    """A fresh table from the live game and the step's engine mask, on a copy of the env's table generator; the env's
    generator state, last mask and table are left as they were (A1.1 D6)."""
    saved_rng, saved_mask = ce._np_rng, ce.last_mask  # noqa: SLF001
    rng = np.random.default_rng()
    rng.bit_generator.state = saved_rng.bit_generator.state
    ce._np_rng = rng  # noqa: SLF001
    try:
        return ce._enumerate_actions(ce.last_mask, {"game": ce.live_game})  # noqa: SLF001
    finally:
        ce._np_rng, ce.last_mask = saved_rng, saved_mask  # noqa: SLF001


def engine_mask_now(game):
    """A fresh engine mask from the game (vanilla legality, as BalatroEnvironment builds it)."""
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
    _obs, mask, _state, _splits = _rust_view(game._g.env_view("vanilla", True))  # noqa: SLF001
    return _action_mask_to_game(mask)


def table_tuples(table) -> list[tuple]:
    return [(int(f.action_type), f.entity_target, tuple(f.card_target) if f.card_target is not None else None)
            for f in table]


def _same(x, y) -> bool:
    if isinstance(x, dict) or isinstance(y, dict):
        return isinstance(x, dict) and isinstance(y, dict) and set(x) == set(y) and all(_same(x[k], y[k]) for k in x)
    if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
        return np.array_equal(np.asarray(x), np.asarray(y))
    return x == y


def same_engine_mask(a, b) -> bool:
    """Two GameActionMasks field by field (type, card and entity masks, select bounds, forced card)."""
    return type(a) is type(b) and _same(vars(a), vars(b))


class _FreshBase:
    """The CompatGymEnv layer as RunWrapper reads it, over a fresh table: the table prefix as the base mask."""

    def __init__(self, ce, table: list, n: int) -> None:
        self._action_table, self._inner, self._n = table, ce._inner, n  # noqa: SLF001

    def action_masks(self) -> np.ndarray:
        m = np.zeros(self._n, dtype=bool)
        m[:min(len(self._action_table), self._n)] = True
        return m


class _Reference:
    """RunWrapper's own attributes, with `env` replaced by `_FreshBase` (RunWrapper.action_masks runs unchanged)."""

    def __init__(self, rw, base: _FreshBase) -> None:
        self.__dict__["_rw"], self.__dict__["env"] = rw, base

    def __getattr__(self, name):
        return getattr(self.__dict__["_rw"], name)


def reference_policy_mask(rw, table: list) -> np.ndarray:
    """The flat policy mask a fresh enumeration gives at the policy layer (A1.9, review r1 finding 3): the table prefix
    with RunWrapper's restrictions (idle types, forced card, Bell guard, shop08 swaps) applied by RunWrapper's own
    `action_masks`. Every wrapper above RunWrapper passes the mask through."""
    n = int(rw.action_space.n)
    return np.asarray(type(rw).action_masks(_Reference(rw, _FreshBase(compat_env_of(rw), table, n))))


def d6_failures(env, rw) -> list[str]:
    """D6 (A1.1, A1.9): after the reroll step the live table equals an isolated fresh enumeration with no type-21
    entry, the step's engine mask equals a fresh engine mask from the same game, the flat policy mask equals the
    reference built at the policy layer from that enumeration, and the table generator's state is unchanged."""
    ce = compat_env_of(rw)
    bad = []
    st0 = repr(ce._np_rng.bit_generator.state)  # noqa: SLF001
    live = table_tuples(ce._action_table)  # noqa: SLF001
    fresh = table_tuples(isolated_enumeration(ce))
    if any(t[0] == REROLL_BOSS for t in live):
        bad.append("a type-21 entry is left in the live table")
    if live != fresh:
        bad.append("the live table differs from a fresh enumeration")
    if not same_engine_mask(ce.last_mask, engine_mask_now(ce.live_game)):
        bad.append("the step's engine mask differs from a fresh engine mask")
    flat = np.asarray(env.action_masks())
    if not np.array_equal(flat, reference_policy_mask(rw, isolated_enumeration(ce))):
        bad.append("the policy mask differs from a reference built from a fresh enumeration")
    if repr(ce._np_rng.bit_generator.state) != st0:  # noqa: SLF001
        bad.append("the check moved the table generator")
    return bad


def obs_compat_state(ce) -> dict[str, Any]:
    """An independent snapshot of the ObsCompat fields D7b compares (A1.9: `apply` mutates in place)."""
    import copy
    oc = ce.obs_compat
    return copy.deepcopy({k: getattr(oc, k) for k in ("_rec", "_prev", "_post_round", "_last_hand", "_rr", "_rr_read",
                                                      "_active")})


def snapshot_obs(obs: dict) -> dict[str, np.ndarray]:
    return {k: np.array(v, copy=True) for k, v in obs.items()}


D7B_FIXED_GLOBAL = (*range(6, 10), 18, *range(122, 133))    # unchanged by assertion (A1.2 D7b)


def debit_fields(dollars: int, interest_cap: int) -> dict[int, float]:
    """The encoder's cash fields for `dollars` (jackdaw-env observation.rs:450, 568-572, 607-609): `global[12]`
    log_scale(dollars), `[229]` the interest bracket min(dollars // 5, cap // 5) / (cap // 5), `[233]` log_scale of the
    money above the interest floor. No joker column follows cash: Bull and Bootstraps read it at scoring (jackdaw-core
    joker/batch_b.rs:165-205) and the joker rows encode ability fields (observation.rs:717-723)."""
    from obs_compat import _log_scale
    top = int(interest_cap) // 5
    k = min(max(int(dollars), 0) // 5, top)
    return {12: _log_scale(dollars), 229: k / max(top, 1), 233: _log_scale(max(0, int(dollars) - 5 * k))}


def d7b_diff(before: dict, after: dict, cash: tuple[int, int], interest_cap: int) -> tuple[list[str], list[str]]:
    """(fixed-field failures, unattributed differences) between the observations at the same boundary before and after
    the reroll step (A1.2 D7b, review r2 blocker 2). The fixed fields must be equal. A difference is attributed to the
    debit only in `global` 12, 229 and 233, and only when each observation holds the encoder's value for its own cash
    (`cash` = dollars before and after, from the game state); any other difference, a joker column included, and any
    cash field that is not the encoder's value is listed for the report."""
    fixed, other = [], []
    if set(before) != set(after):
        return [f"observation keys differ: {sorted(set(before) ^ set(after))}"], []
    for k in sorted(before):
        a, b = np.asarray(before[k]), np.asarray(after[k])
        if a.shape != b.shape:
            fixed.append(f"{k}: shape {a.shape} -> {b.shape}")
            continue
        diff = np.flatnonzero(~((a == b) | (np.isnan(a) & np.isnan(b)) if a.dtype.kind == "f" else a == b).reshape(-1))
        if k == "global":
            fixed += [f"global[{i}] changed" for i in diff.tolist() if i in D7B_FIXED_GLOBAL]
            other += [f"global[{i}]" for i in diff.tolist() if i not in D7B_FIXED_GLOBAL and i not in (12, 229, 233)]
            for g, dollars in ((a, cash[0]), (b, cash[1])):
                other += [f"global[{i}]" for i, v in debit_fields(dollars, interest_cap).items()
                          if g[i] != np.asarray(v, dtype=g.dtype) and f"global[{i}]" not in other]
        elif k == "joker":
            cols = a.shape[-1]
            other += [f"joker[{i // cols}][{i % cols}]" for i in diff.tolist()]
        elif len(diff):
            fixed.append(f"{k}: {len(diff)} values changed")
    return fixed, other


def reroll_step(env, rw, live_checks: bool = True) -> tuple[dict, dict, bool, bool, dict]:
    """The scripted-only RerollBoss route (A1.1): one temporary type-21 entry, stepped at the top of the job's stack
    (`env`) as a scripted step outside the cap. Returns (obs, info, terminated, truncated, checks). The caller has run
    the pre-check. `checks` holds D6's and D7b's live results (A1.4, A1.10)."""
    from jackdaw.env.game_spec import FactoredAction
    ce = compat_env_of(rw)
    inner = ce._inner  # noqa: SLF001
    import jackdaw.env.gymnasium_wrapper as _jw
    assert len(ce._action_table) < _jw.MAX_ACTIONS, "DC: no room for the scripted entry"  # noqa: SLF001
    oc0 = obs_compat_state(ce) if live_checks else None
    c0 = (inner._step_count, inner._max_steps, rw._agent_steps, getattr(env, "n_steps", None))  # noqa: SLF001
    table = list(ce._action_table)  # noqa: SLF001
    fa = FactoredAction(action_type=REROLL_BOSS)
    ce._action_table = table + [fa]  # noqa: SLF001
    idx = len(table)
    inner._max_steps += 1  # noqa: SLF001 (play_seed restores the cap)
    rw.scripted = True
    try:
        obs, _r, term, trunc, info = env.step(idx)
    finally:
        rw.scripted = False
        t = ce._action_table  # noqa: SLF001
        if idx < len(t) and t[idx] is fa:                   # a successful step already installed the new table
            ce._action_table = t[:idx] + t[idx + 1:]  # noqa: SLF001
    checks = {}
    if live_checks:
        checks["d6"] = d6_failures(env, rw)
        checks["d7b_compat"] = [] if obs_compat_state(ce) == oc0 else ["ObsCompat state changed across the reroll"]
        c1 = (inner._step_count, inner._max_steps, rw._agent_steps, getattr(env, "n_steps", None))  # noqa: SLF001
        want = (c0[0] + 1, c0[1] + 1, c0[2], None if c0[3] is None else c0[3] + 1)
        checks["counters"] = [] if c1 == want else [f"counters {c0} -> {c1}, want {want}"]
    return obs, info, bool(term), bool(trunc), checks


def _label(env, rule: str) -> None:
    if getattr(env, "exec_log", None) is not None:      # the executed-action stream's rule label (rust_shop_panel)
        env.exec_label = rule


def boss_precheck(rw, tracker: "Tracker", phase: str, step: int) -> bool:
    """The production pre-check (A1.1, Sol A1 r1 B1), once per game, in games whose purchase the rule made: at blind
    select with the Boss on deck at Ante 8, the frozen 3.2 predicate first, then (only when it holds) the engine's
    `type_mask[21]`. True: step the reroll. Any other state returns False and changes nothing."""
    import rust_shop_state as rs3
    if not tracker.bought or tracker.boss_checked or phase != "blind_select" or \
            int(rw.cache.state.ante) != REROLL_ANTE:
        return False
    d = rs3.snapshot_of(rw.cache).d
    if d["game"]["blind_on_deck"] != "Boss":
        return False
    tracker.step = step
    return tracker.boss_select(d, lambda: bool(compat_env_of(rw).last_mask.type_mask[REROLL_BOSS]))


def reroll(env, rw, tracker: "Tracker", obs: dict, seed) -> tuple[dict, dict]:
    """Step the reroll (after `boss_precheck` returned True) and record it with its live checks (D6, D7b, counters,
    effects). Returns the observation the step returned and its info; the network acts next on it."""
    import rust_shop_state as rs3
    obs0, cap = snapshot_obs(obs), int(rs3.snapshot_of(rw.cache).raw["interest_cap"])
    _label(env, RULE)
    try:
        obs, info, term, trunc, checks = reroll_step(env, rw)
    finally:
        _label(env, "")
    assert not (term or trunc), f"DC: the reroll ended the episode (seed {seed}, step {tracker.step}, {info})"
    s_r = rs3.snapshot_of(rw.cache)
    fixed, other = d7b_diff(obs0, snapshot_obs(obs), (tracker.reroll["dollars_before"], int(s_r.d["game"]["dollars"])),
                            cap)
    tracker.rerolled(s_r.d, {**checks, "d7b_fixed": fixed, "d7b_other": other}, rs3.boss_target(s_r.raw))
    return obs, info


# ------------------------------------------------------------------------------------------- 3.3 the Retcon mask

def mask_retcon(mask, table: list, raw: dict[str, Any] | None) -> tuple[np.ndarray, list[int]]:
    """The mask with every legal RedeemVoucher entry of `v_retcon` removed, and the indices removed."""
    if raw is None:
        return mask, []
    hit = [s.index for s in voucher_slots(raw, mask, table) if s.key == RETCON and s.legal]
    if not hit:
        return mask, []
    m = np.array(mask, copy=True)
    m[hit] = False
    return m, hit


# --------------------------------------------------------------------------------------- 3.4 the hidden bit

def hide(obs: dict) -> dict:
    """A copy of the observation with the Director's Cut column of `global` zeroed (the arrays are not shared)."""
    out = dict(obs)
    g = np.array(obs["global"], copy=True)
    g[DC_COL] = 0
    out["global"] = g
    return out


def with_bit(obs: dict) -> dict:
    """The diagnostic input: a copy with the Director's Cut column set to 1."""
    out = dict(obs)
    g = np.array(obs["global"], copy=True)
    g[DC_COL] = 1
    out["global"] = g
    return out


class PolicyView:
    """The model as the DC arm's play loop sees it: `predict` reads the hidden-bit copy; after the purchase it also
    runs the set-bit diagnostic (log only) under the isolation assert. Every other attribute is the model's."""

    def __init__(self, model, tracker: "Tracker", rw) -> None:
        self._model, self._tracker, self._rw = model, tracker, rw

    def __getattr__(self, name):
        return getattr(self._model, name)

    def predict(self, obs, action_masks=None, deterministic: bool = True, **kw):
        out = self._model.predict(hide(obs), action_masks=action_masks, deterministic=deterministic, **kw)
        if self._tracker.bought:
            from rust_scripted_shop import isolation_state
            iso, g0 = isolation_state(self._rw), np.array(obs["global"], copy=True)
            alt = self._model.predict(with_bit(obs), action_masks=action_masks, deterministic=deterministic, **kw)
            assert isolation_state(self._rw) == iso and np.array_equal(np.asarray(obs["global"]), g0), \
                "DC: the obs-bit diagnostic changed the game, a generator or the observation"
            self._tracker.diagnostic(int(out[0]), int(alt[0]))
        return out


# --------------------------------------------------------------------------------------------- 3.6 the tracker

class Tracker:
    """Per game (DC arm): the purchase, the reroll, Retcon events, the diagnostic, gate failures; `log` is the event
    stream (`dc_log`), `block` the per-game `dc` block."""

    def __init__(self) -> None:
        self.seed = None
        self.step = 0                     # the play loop's pre-action step of the current decision (set by the loop)
        self.bought = False
        self.buy: dict | None = None
        self._pending: dict | None = None
        self.boss_checked = False
        self.reroll: dict | None = None
        self.dc_steps = 0
        self.retcon_events = 0
        self.diag_decisions = 0
        self.diag_changed = 0
        self.diag_steps: list[int] = []
        self.gate_failures = 0
        self.interest_after: list[int] = []
        self.log: list[dict] = []

    def start(self, seed: int) -> None:
        self.__init__()
        self.seed = seed

    def _event(self, kind: str, **kw) -> None:
        self.log.append({"seed": self.seed, "kind": kind, "step": self.step, **kw})

    def gate_failure(self, what: str, **kw) -> None:
        self.gate_failures += 1
        self._event("gate_failure", what=what, **kw)

    # ---- 3.1
    def purchase(self, raw: dict[str, Any], d: dict[str, Any], mask, table: list, visit: int) -> int | None:
        """At a visit entry: the redeem index if the rule buys here, else None (a gate failure is logged)."""
        if self.bought:
            return None
        slots = voucher_slots(raw, mask, table)
        p = qualifies(slots, int(raw.get("dollars", 0)), owns_dc(d))
        ante = int(raw["round_resets"]["ante"])
        if p.gate_failure:
            self.gate_failure("eligibility", ante=ante, visit=visit, dollars=int(raw.get("dollars", 0)),
                              slots=[[s.key, s.cost, s.index, int(s.legal)] for s in slots])
            return None
        if not p.qualifies:
            return None
        cost = next(s.cost for s in slots if s.index == p.index)
        self._pending = {"ante": ante, "visit": visit, "dollars_before": int(raw.get("dollars", 0)), "cost": cost,
                         "index": p.index}
        return p.index

    def purchased(self, raw_after: dict[str, Any], d_after: dict[str, Any]) -> None:
        """After the redemption step: owned, slot emptied of it, dollars down by its cost (asserted)."""
        p, self._pending = self._pending, None
        assert p is not None, "DC: purchased() without a pending purchase"
        after = int(raw_after.get("dollars", 0))
        left = [vr.card_key(c) for c in raw_after.get("shop_vouchers") or []]
        assert owns_dc(d_after) and DC not in left and after == p["dollars_before"] - p["cost"], \
            f"DC: purchase effects wrong (seed {self.seed}, step {self.step}: {p}, after {after}, slot {left})"
        self.bought = True
        self.dc_steps += 1
        self.buy = {**p, "step": self.step, "dollars_after": after}
        self._event("purchase", **self.buy)

    # ---- 3.2
    def boss_select(self, d: dict[str, Any], engine_flag) -> bool:
        """The once-per-game pre-check at the Ante 8 Boss select (caller: bought games only). `engine_flag` is read only
        when the predicate holds (a callable). True: step the reroll."""
        self.boss_checked = True
        shown = d["round_resets"]["blind_choices"]["Boss"]
        due = reroll_due(d)
        flag = (engine_flag() if callable(engine_flag) else bool(engine_flag)) if due else None
        self.reroll = {"boss_original": shown, "rerolled": 0, "step": self.step,
                       "dollars_before": int(d["game"]["dollars"]), "due": int(due),
                       "engine_flag": None if flag is None else int(flag)}
        if due and not flag:
            self.gate_failure("engine_flag", boss=shown, dollars=int(d["game"]["dollars"]))
            due = False
        if not due:
            self._event("boss_select", **self.reroll)
        return due

    def rerolled(self, d_after: dict[str, Any], checks: dict, target: float) -> None:
        """After the reroll step: the engine's returned boss (from the game state, A1.10), the debit, `boss_rerolled`,
        the replacement's normal target (`target`) and the live checks (D6, D7b, counters); a failed check is a
        gate failure, D7b's other differences are logged for the report."""
        self.dc_steps += 1
        if int(d_after["game"]["dollars"]) != self.reroll["dollars_before"] - PRICE or \
                not d_after["round_resets"].get("boss_rerolled") or \
                d_after["round_resets"]["blind_choices"]["Boss"] == self.reroll["boss_original"]:
            checks = {**checks, "effects": ["the reroll's debit, flag or displayed boss is wrong"]}
        self.reroll.update(rerolled=1, target_want=float(target),
                           boss_returned=d_after["round_resets"]["blind_choices"]["Boss"],
                           dollars_after=int(d_after["game"]["dollars"]),
                           boss_rerolled=int(bool(d_after["round_resets"].get("boss_rerolled"))),
                           **{k: list(v) for k, v in checks.items()})
        for k, v in checks.items():
            if v and k != "d7b_other":
                self.gate_failure(k, detail=list(v))
        self._event("reroll", **self.reroll)

    def after_reroll_decision(self, d: dict[str, Any], phase: str) -> None:
        """D4 live (A1.1, A1.6): the decision right after the reroll is still blind select and shows the replacement."""
        r = self.reroll
        ok = phase == "blind_select" and d["round_resets"]["blind_choices"]["Boss"] == r["boss_returned"]
        r["d4_select"] = int(ok)
        if not ok:
            self.gate_failure("d4_select", phase=phase, shown=d["round_resets"]["blind_choices"]["Boss"])

    def first_hand_decision(self, d: dict[str, Any], glob) -> None:
        """D4 live: at the first hand-play decision after SelectBlind the active blind is the replacement at its normal
        target and the v2 blind-effect columns are the encoder's values for it (A1.9)."""
        import obs_compat
        r = self.reroll
        b = d.get("blind") or {}
        cols = np.asarray(obs_compat.blind_cols_of(b), dtype=np.asarray(glob).dtype)
        got = np.asarray(glob)[list(obs_compat.BLIND_COLS)]
        r["boss_selected_live"] = b.get("key")
        r["d4_hand"] = int(b.get("key") == r["boss_returned"] and float(b.get("chips", -1)) == r["target_want"]
                           and np.array_equal(got, cols))
        if not r["d4_hand"]:
            self.gate_failure("d4_hand", key=b.get("key"), chips=b.get("chips"), want_target=r["target_want"])

    def finish(self, boss_row: dict | None) -> None:
        """Game end: a reroll's D4 checks all ran, and the recorder's Ante 8 Boss row carries the replacement at its
        normal target (A1.1 D4)."""
        r = self.reroll
        if not (r and r.get("rerolled")):
            return
        r["d4_row"] = int(boss_row is not None and boss_row.get("blind_key") == r["boss_returned"]
                          and float(boss_row.get("target", -1)) == r["target_want"])
        if not r["d4_row"]:
            self.gate_failure("d4_row", row=None if boss_row is None else
                              {x: boss_row.get(x) for x in ("blind_key", "target")})
        if missing := [k for k in ("d4_select", "d4_hand") if k not in r]:
            self.gate_failure("d4_missing", missing=missing)
        self._event("reroll_d4", **{k: r.get(k) for k in ("d4_select", "d4_hand", "d4_row", "boss_selected_live")})

    # ---- 3.3 / 3.4 / interest
    def retcon(self, removed: list[int], phase: str) -> None:
        self.retcon_events += 1
        self._event("retcon_masked", indices=list(removed), phase=phase)

    def diagnostic(self, a_hidden: int, a_set: int) -> None:
        self.diag_steps.append(self.step)  # the per-decision record (review r1 should-fix): the play loop's step
        self.diag_decisions += 1
        self.diag_changed += int(a_hidden != a_set)
        if a_hidden != a_set:
            self._event("obs_bit", a_hidden=a_hidden, a_set=a_set)

    def cash_out(self, interest: int) -> None:
        if self.bought:
            self.interest_after.append(int(interest))

    def block(self, boss_row: dict | None) -> dict[str, Any]:
        """The per-game `dc` block (3.6); `boss_row` the recorder's Ante 8 Boss row (None: not reached)."""
        b, r = self.buy or {}, self.reroll or {}
        sel = None if boss_row is None else boss_row.get("blind_key")
        return {"bought": int(self.bought), "buy_ante": b.get("ante"), "buy_visit": b.get("visit"),
                "buy_step": b.get("step"), "rerolled": int(bool(r.get("rerolled"))), "reroll_step":
                r.get("step") if r.get("rerolled") else None, "boss_original": r.get("boss_original", sel),
                "boss_selected": sel, "dc_steps": self.dc_steps, "buy_cost": b.get("cost"),
                "buy_dollars_before": b.get("dollars_before"), "buy_dollars_after": b.get("dollars_after"),
                "boss_returned": r.get("boss_returned"), "reroll_dollars_before": r.get("dollars_before") if r else None,
                "reroll_dollars_after": r.get("dollars_after"), "retcon_events": self.retcon_events,
                "diag_decisions": self.diag_decisions, "diag_changed": self.diag_changed,
                "diag_steps": list(self.diag_steps),
                "gate_failures": self.gate_failures, "interest_after": list(self.interest_after)}
