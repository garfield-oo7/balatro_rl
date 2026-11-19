"""shop26 Stage B glue for `rust_scripted_shop._play_seed` (notes/decisions/rust_port/shop26/stageB_prereg.md sections
4-6): the shadow recorder, rule K's firing and the label recorder at the agent's greedy shop NextRound of Antes 1-8,
and AO2's firing. Read-only except K's trade and AO2's swaps, which are scripted steps outside the agent's cap.

Arms (rust_scripted_shop.ARMS): `AO26` (AO + the recorder; the scan), `AO2`, `KkAO2`, `KfAO2`, `KkAO`, `KfAO`.

Per game it yields the row fields `s26_*`, `k_*`, the streams `s26_exits` (one row per exit with a copier offered or
held), `ao2_log` and `k_log`, and a side record (pre-exit snapshots and labels) the panel writes to
`<out>/side/<agent>_<arm>/<deal>.json.gz`.
"""
from __future__ import annotations

import copy
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

import copier_trade_rule as kr
import joker_order_rule as jor
import owner_habits_rule as ohr
import rust_shop_state as rs3

VERSION = 1
ANTES = (1, 2, 3, 4, 5, 6, 7, 8)
EXIT_COLUMNS = ("seed", "step", "visit", "ante", "round", "dollars", "n_jokers", "slots", "free_slots", "held_copiers",
                "offered", "offer_keys", "offer_sids", "offer_costs", "offer_paths", "offer_reasons", "offer_sales",
                "gate", "k_eligible", "eligible_keys", "first_eligible", "agent_steps", "obs_sha", "mask_sha",
                "table_sha", "state_hash", "table_rng_sha", "prefix_chain", "blinds_done", "budget", "ao2_chosen", "ao2_changed", "ao2_idle_ao", "ao2_idle_chosen",
                "ao2_unsupported", "ao2_n_cands", "seconds")


def config() -> dict[str, Any]:
    body = {"version": VERSION, "antes": list(ANTES), "rows": "exits with a copier offered or held",
            "prefix": ["agent_steps", "obs", "agent mask", "table", "state hash", "table rng"],
            "snapshots": "pre-exit snapshot at every recorded exit", "labels": "Kk arms: before each K step"}
    body["digest"] = hashlib.sha256(repr(sorted(body.items())).encode()).hexdigest()
    return body


def in_scope(phase: str, d: dict[str, Any]) -> bool:
    return phase == "shop" and int((d.get("round_resets") or {}).get("ante", 0) or 0) in ANTES


def obs_sha(obs) -> str:
    h = hashlib.sha256()
    if isinstance(obs, dict):
        for k in sorted(obs):
            v = np.ascontiguousarray(obs[k])
            h.update(k.encode() + str(v.dtype).encode() + str(v.shape).encode() + v.tobytes())
    else:
        v = np.ascontiguousarray(obs)
        h.update(str(v.dtype).encode() + str(v.shape).encode() + v.tobytes())
    return h.hexdigest()


def table_rows(table) -> list[tuple]:
    return [(int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
             None if getattr(fa, "card_target", None) is None else tuple(int(x) for x in fa.card_target)) for fa in table]


def _sha(x) -> str:
    return hashlib.sha256(repr(x).encode()).hexdigest()


def obs_lists(obs) -> dict:
    return {k: {"dtype": str(np.asarray(v).dtype), "data": np.asarray(v).tolist()} for k, v in obs.items()} \
        if isinstance(obs, dict) else {"_": {"dtype": str(np.asarray(obs).dtype), "data": np.asarray(obs).tolist()}}


@dataclass
class Game26:
    """Per-game Stage B state; `reset()` at every game (ShopController.start)."""
    arm: str = ""
    exits: list = field(default_factory=list)
    ao2_log: list = field(default_factory=list)
    snapshots: list = field(default_factory=list)
    labels: list = field(default_factory=list)
    copier_held_any: int = 0
    first_eligible_step: int = -1
    stratum: str = ""
    ao2_firings: int = 0
    ao2_changed: int = 0
    ao2_swaps: int = 0
    ao2_unsupported: int = 0
    k_steps: int = 0
    labels_illegal: int = 0
    chain: str = ""                      # running sha256 over (agent action, state hash after) of every agent step

    def chain_step(self, action: int, state_hash) -> None:
        self.chain = hashlib.sha256(f"{self.chain}|{action}|{state_hash}".encode()).hexdigest()

    def row_fields(self) -> dict[str, Any]:
        return {"s26_copier_held_any": self.copier_held_any, "s26_first_eligible_step": self.first_eligible_step,
                "s26_stratum": self.stratum, "s26_exits_n": len(self.exits), "ao2_firings": self.ao2_firings,
                "ao2_changed": self.ao2_changed, "ao2_swaps": self.ao2_swaps, "ao2_unsupported": self.ao2_unsupported,
                "k_rule_steps": self.k_steps, "k_labels": len(self.labels), "k_labels_illegal": self.labels_illegal}

    def side(self, seed: int) -> dict[str, Any]:
        return {"deal": seed, "arm": self.arm, "snapshots": self.snapshots, "labels": self.labels}


def stratum_of(keys: list[str]) -> str:
    s = set(keys)
    return "both" if s == {"j_blueprint", "j_brainstorm"} else ("blueprint" if "j_blueprint" in s else "brainstorm")


@dataclass
class ExitResult:
    steps: int = 0                       # scripted steps taken here (K's trade)


def at_exit(env, rw, ctrl, seed: int, step: int, obs, mask, table, snap, phase: str, on_step) -> ExitResult:
    """The recorder (every s26 arm) and rule K (K arms) at a greedy shop NextRound of Antes 1-8, before the reorder.
    Isolation is asserted around everything except K's executed trade."""
    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    g26: Game26 = ctrl.g26
    d = snap.d
    jk = d["areas"]["jokers"]
    held = [c["center"] for c in jk if c["center"] in jor.COPIERS]
    offered = [c for c in d["areas"]["shop_jokers"] if c.get("center") in jor.COPIERS]
    g26.copier_held_any |= int(bool(held))
    res = ExitResult()
    if not held and not offered:
        return res
    iso = rss.isolation_state(rw)
    facts = kr.live_facts(rw)
    p = kr.paths(*facts)
    elig_keys = sorted({t.key for t in p.trades}) if p.eligible else []
    first = p.eligible and g26.first_eligible_step < 0
    if first:
        g26.first_eligible_step, g26.stratum = step, stratum_of(elig_keys)
    inner = rw.env
    row = {k: "" for k in EXIT_COLUMNS}
    row.update(seed=seed, step=step, visit=len(ctrl.visits), ante=int(d["round_resets"]["ante"]),
               round=int(d["game"]["round"]), dollars=int(d["game"]["dollars"]), n_jokers=len(jk),
               slots=int(d["game"].get("joker_slots", 5)), free_slots=int(d["game"].get("joker_slots", 5)) - len(jk),
               held_copiers=" ".join(held), offered=len(offered),
               offer_keys=" ".join(o["key"] for o in p.offers), offer_sids=" ".join(str(o["sid"]) for o in p.offers),
               offer_costs=" ".join(str(o["cost"]) for o in p.offers),
               offer_paths=" ".join(o["path"] or "-" for o in p.offers),
               offer_reasons=" ".join(o["reason"] or "-" for o in p.offers),
               offer_sales="|".join(o["sales"] for o in p.offers), gate=p.gate, k_eligible=int(p.eligible),
               eligible_keys=" ".join(elig_keys), first_eligible=int(first),
               agent_steps=int(rw._agent_steps), obs_sha=obs_sha(obs),                       # noqa: SLF001
               mask_sha=_sha(np.asarray(mask, dtype=bool).tobytes()), table_sha=_sha(table_rows(table)),
               state_hash=rw.cache.game.state_hash(), table_rng_sha=_sha(repr(inner._np_rng.bit_generator.state)),   # noqa: SLF001
               prefix_chain=g26.chain, blinds_done=ohr.blinds_done(env),
               budget=int(inner._inner._max_steps) - int(inner._inner._step_count))                   # noqa: SLF001
    if ctrl.arm == "AO26" and held:              # the scan: AO2's decision in shadow on the AO arm's board (idle counts)
        dec = jor.decide_v2(d)
        if dec.kind == "copier":
            row.update(ao2_chosen=dec.row["chosen"], ao2_changed=int(dec.order != [int(c["sort_id"]) for c in jk]),
                       ao2_idle_ao=dec.row["idle_ao"], ao2_idle_chosen=dec.row["idle_chosen"],
                       ao2_unsupported=dec.row["unsupported"], ao2_n_cands=dec.row["n_cands_protected"])
    g26.snapshots.append({"step": step, "d": copy.deepcopy(d), "rebuild": rebuild_state(rw)})
    assert rss.isolation_state(rw) == iso, f"shop26 recorder changed the live game or a generator (seed {seed}, step {step})"
    row["seconds"] = round(time.perf_counter() - t0, 4)
    g26.exits.append(row)
    if ctrl.k and not ctrl.k_tracker.spent and p.eligible:
        on_label = None
        if ctrl.k == "Kk":
            def on_label(tbl, a, o, m, _n=[0]):
                fa = tbl[a]
                kind = "buy" if int(fa.action_type) == kr.BUY else "sale"
                legal = bool(a < len(m) and m[a])
                if not legal:
                    g26.labels_illegal += 1
                    return
                alt = [k for k, f in enumerate(tbl) if k < len(m) and m[k] and int(f.action_type) == kr.SELL_JOKER]
                g26.labels.append({"step": step, "k_step": _n[0], "kind": kind, "row": int(a), "obs": obs_lists(o),
                                   "rebuild": rebuild_state(rw), "d": copy.deepcopy(rs3.snapshot_of(rw.cache).d),
                                   "mask_true": np.flatnonzero(np.asarray(m, dtype=bool)).tolist(), "mask_len": len(m),
                                   "table": table_rows(tbl), "alt_sales": alt, "obs_sha": obs_sha(o)})
                _n[0] += 1
        rec = kr.fire(env, rw, seed, step, len(ctrl.visits), ctrl.kfam, facts=facts, on_step=on_step,
                      on_label=on_label, obs=obs)
        for lab in g26.labels:
            if lab["step"] == step and rec.trade is not None:
                lab.update(direct=int(rec.trade.sale is None), copier_sid=rec.trade.sid, copier_key=rec.trade.key,
                           sold_sid=rec.trade.sale_sid, sold_key=rec.trade.sale_key)
        mine = [lab for lab in g26.labels if lab["step"] == step]
        valid = rec.trade is not None and len(mine) == rec.steps and all(lab["kind"] for lab in mine)
        for lab in mine:
            lab["pair_valid"] = int(valid)                  # a partial pair never enters fitting or coverage
        ctrl.k_tracker.add(rec)
        res.steps = rec.steps
        g26.k_steps += rec.steps
    return res


def rebuild_state(rw) -> dict[str, Any]:
    """What a later rebuild of this decision needs beyond the game snapshot (stageB_prereg.md section 5): the table
    generator's state after enumeration, the ObsCompat record (pickled, base64) and the step budget."""
    import base64
    import pickle
    inner = rw.env
    return {"table_rng": inner._np_rng.bit_generator.state,                                        # noqa: SLF001
            "obs_compat": base64.b64encode(pickle.dumps(inner.obs_compat)).decode(),
            "max_steps": int(inner._inner._max_steps), "step_count": int(inner._inner._step_count),  # noqa: SLF001
            "agent_steps": int(rw._agent_steps)}                                                      # noqa: SLF001


def ao2_exit(env, rw, ctrl, seed: int, step: int, snap) -> jor.Firing | None:
    """AO2 at a greedy shop NextRound of Antes 1-8: a copier board gets AO2's firing; any other board in AO's scope
    gets AO's own firing (the same record as arm AO); Antes 1-2 non-copier boards get nothing."""
    d = snap.d
    jk = d["areas"]["jokers"]
    board = [jor.classify(c, jor.board_ctx(d)) for c in jk]
    copier = any(j.key in jor.COPIERS for j in board) and not jor.noop_reason(board)
    if copier:
        rec, dec = jor.fire_v2(env, rw, seed, step, len(ctrl.visits))
        g26: Game26 = ctrl.g26
        g26.ao2_firings += 1
        g26.ao2_changed += int(rec.changed)
        g26.ao2_swaps += rec.swaps
        g26.ao2_unsupported += int(bool(dec.row["unsupported"]))
        g26.ao2_log.append({k: rec.row.get(k, "") for k in jor.AO2_COLUMNS})
        return rec
    if jor.in_scope("shop", d):
        rec = jor.fire(env, rw, seed, step, len(ctrl.visits))
        ctrl.ao_tracker.add(rec)
        return rec
    return None


# ------------------------------------------------------------------------------------------------ rebuild (probes)
class Rebuilt:
    """A fresh evaluation stack holding a saved decision state (`snapshot` + `rebuild_state`), for the probe tool
    (Stage C) and the rebuild fixture: `obs`, `mask()`, `table()`, `step(a)`. The route is the F4b injector's
    (shop26/facts/buy_probability/buy_probability.py `Stack.inject`) with the saved ObsCompat object and table RNG."""

    def __init__(self, flags: dict, d: dict, rb: dict) -> None:
        import base64
        import pickle

        import rust_score as rs
        from balatro_wrappers import run_wrapper_of
        from evaluate import make_env
        from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
        self.py = make_env(**flags)
        self.py.reset(seed=7)
        self.rw = run_wrapper_of(self.py)
        base, inner = self.rw.env, self.rw.env._inner                                       # noqa: SLF001
        inner._adapter._inner._game = rs.game_from_dict(d)                                  # noqa: SLF001
        game = base.live_game
        base.obs_compat = pickle.loads(base64.b64decode(rb["obs_compat"]))
        obs_, mask_, state_, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))   # noqa: SLF001
        inner._state = state_                                                                # noqa: SLF001
        info = {"game": game, "state": state_, "shop_splits": splits, "observation": obs_, "action_mask": mask_}
        base._hand_memo = None                                                               # noqa: SLF001
        base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)      # noqa: SLF001
        base._np_rng.bit_generator.state = rb["table_rng"]                                   # noqa: SLF001
        inner._max_steps, inner._step_count = rb["max_steps"], rb["step_count"]             # noqa: SLF001
        self.rw._agent_steps = rb["agent_steps"]                                             # noqa: SLF001
        obs = base._output(base._build_obs(obs_.to_game_observation()))                      # noqa: SLF001
        base.obs_compat.apply(obs["global"], base.live_game)
        self.rw.cache.invalidate()
        self.rw._last_obs = obs                                                              # noqa: SLF001
        self.obs = self._augment(obs)

    def _augment(self, obs):
        e, chain = self.py, []
        while e is not None and e is not self.rw:
            chain.append(e)
            e = getattr(e, "env", None)
        for w in reversed(chain):                    # innermost wrapper above the RunWrapper first
            if hasattr(w, "_augment"):
                obs = w._augment(obs)                                                        # noqa: SLF001
        return obs

    def mask(self) -> np.ndarray:
        return np.asarray(self.py.action_masks(), dtype=bool)

    def table(self) -> list:
        return list(self.rw.action_table)

    def step(self, a: int):
        self.rw.env._inner._max_steps += 1                                                   # noqa: SLF001
        self.obs, *_ = self.py.step(a)
        return self.obs
