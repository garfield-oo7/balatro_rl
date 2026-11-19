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
                "table_sha", "state_hash", "table_rng_sha", "prefix_chain", "blinds_done", "budget", "n_copiers", "ao2_status",
                "ao2_chosen", "ao2_vs_ao", "ao2_vs_live", "ao2_idle_ao", "ao2_idle_chosen", "ao2_unsupported", "ao2_n_cands",
                "ao2_lb", "seconds")


def config() -> dict[str, Any]:
    body = {"version": VERSION, "antes": list(ANTES), "rows": "exits with a copier offered or held",
            "prefix": ["agent_steps", "obs", "agent mask", "table", "state hash", "table rng"],
            "snapshots": "pre-exit snapshot at every recorded exit", "labels": "Kk arms: before each K step"}
    body["digest"] = hashlib.sha256(repr(sorted(body.items())).encode()).hexdigest()
    return body


#: the project files a Stage B game runs (Sol r2 M1): their sha256s enter every s26 identity, so a cached game or an
#: expected identity from other code is refused
CODE_FILES = ("balatro_wrappers.py", "blind_recorder.py", "compat_env.py", "copier_trade_rule.py",
              "crash_capture.py", "discard_menu.py", "evaluate.py", "fading_ban_rule.py", "hand_combos.py",
              "hand_features.py", "honest_view.py", "joker_order_rule.py", "lookahead_hand_rule.py", "obs_compat.py",
              "obs_exposure.py", "obs_version.py", "owner_habits_rule.py", "public_view.py", "reevaluate.py",
              "replacement_rule.py", "rust_rng.py", "rust_score.py", "rust_scripted_shop.py", "rust_shop_panel.py",
              "rust_shop_state.py", "rust_shop_view.py", "rust_view.py", "scored_menu.py", "shop26_stage_b.py",
              "shop_head.py", "shop_search_rule.py", "shop_view.py", "slot_head.py", "voucher_rule.py",
              # imported on paths a Stage B game can take but the fixture game did not (review-diff r3)
              "lh_teacher.py", "rust_baselines.py", "rust_deck_value.py", "shop_swap_rule.py",
              "machine.py")                       # sets each worker's torch threads


#: the deals a Stage B cell may play (stageB_prereg.md section 7): the Stage B blocks and the smoke / fixture deals
STAGE_B_DEALS = ((922000, 929999), (972000, 972029))


def check_stage_b_deal(deal: int) -> None:
    if not any(lo <= deal <= hi for lo, hi in STAGE_B_DEALS):
        raise SystemExit(f"shop26: deal {deal} is outside the Stage B blocks {STAGE_B_DEALS}")


def sealed_summary(res: dict) -> dict[str, Any]:
    """What the runner prints for a shop26 cell (Sol r2 M4): counts only, no outcome (no blinds, wins or means)."""
    rows = res["rows"]
    strata: dict[str, int] = {}
    for x in rows:
        if int(x.get("s26_first_eligible_step", -1)) >= 0:
            strata[x["s26_stratum"]] = strata.get(x["s26_stratum"], 0) + 1
    k = [x for x in res.get("k_log", [])]
    return {"agent": res["agent"], "arm": res["arm"], "games": len(rows),
            "deals": f"{min(int(x['seed']) for x in rows)}..{max(int(x['seed']) for x in rows)}" if rows else "",
            "eligible": sum(strata.values()), "strata": dict(sorted(strata.items())),
            "k_fired": len(k), "k_trades": sum(1 for x in k if x.get("outcome") == "trade"),
            "ao2_firings": sum(int(x.get("ao2_firings", 0)) for x in rows),
            "masked_taken": sum(int(x.get("masked_taken", 0)) for x in rows),
            "dead_end": sum(int(x.get("dead_end", 0)) for x in rows)}


DEPS = ("jackdaw", "torch", "numpy", "stable-baselines3", "sb3-contrib", "gymnasium")


def code_pins() -> dict[str, str]:
    from pathlib import Path
    here = Path(__file__).resolve().parent
    return {f: hashlib.sha256((here / f).read_bytes()).hexdigest() for f in CODE_FILES}


def dep_versions() -> dict[str, str]:
    import importlib.metadata as md
    import platform
    return {"python": platform.python_version(), **{p: md.version(p) for p in DEPS}}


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
    end: dict = field(default_factory=dict)   # terminal/truncation flags, inner step count, final hash, chain

    def chain_step(self, action: int, state_hash) -> None:
        self.chain = hashlib.sha256(f"{self.chain}|{action}|{state_hash}".encode()).hexdigest()

    def row_fields(self) -> dict[str, Any]:
        return {"s26_copier_held_any": self.copier_held_any, "s26_first_eligible_step": self.first_eligible_step,
                "s26_stratum": self.stratum, "s26_exits_n": len(self.exits), "ao2_firings": self.ao2_firings,
                "ao2_changed": self.ao2_changed, "ao2_swaps": self.ao2_swaps, "ao2_unsupported": self.ao2_unsupported,
                "k_rule_steps": self.k_steps, "k_labels": len(self.labels), "k_labels_illegal": self.labels_illegal,
                **self.end}

    def side(self, seed: int) -> dict[str, Any]:
        return {"deal": seed, "arm": self.arm, "snapshots": self.snapshots, "labels": self.labels}


def stratum_of(keys: list[str]) -> str:
    s = set(keys)
    return "both" if s == {"j_blueprint", "j_brainstorm"} else ("blueprint" if "j_blueprint" in s else "brainstorm")


@dataclass
class ExitResult:
    steps: int = 0                       # scripted steps taken here (K's trade)
    fired: bool = False                  # K fired at this exit (traded or not)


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
    if ctrl.arm == "AO26" and held:              # the scan: AO2's decision in shadow on the AO arm's board (gate inputs)
        row.update(shadow_fields(d))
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
        valid = rec.trade is not None and len(mine) == rec.steps and all(label_ok(lab) for lab in mine) and \
            [lab["kind"] for lab in mine] == (["buy"] if rec.trade.sale is None else ["sale", "buy"])
        for lab in mine:
            lab["pair_valid"] = int(valid)                  # a partial pair never enters fitting or coverage
        ctrl.k_tracker.add(rec)
        res.steps, res.fired = rec.steps, True
        g26.k_steps += rec.steps
    return res


def label_ok(lab: dict[str, Any]) -> bool:
    """A saved K label checked against its own saved boundary (Sol r2 M6): the row is in the saved mask, its table
    kind is the label's kind, and its target in the saved board is the trade's sort id (the copier for a buy, the sold
    joker for a sale). A direct trade gives one valid row; a sale-funded trade both rows or neither (the caller)."""
    t, target, _ = lab["table"][lab["row"]]
    if lab["row"] not in lab["mask_true"] or t != (kr.BUY if lab["kind"] == "buy" else kr.SELL_JOKER) or target is None:
        return False
    area = lab["d"]["areas"]["shop_jokers" if lab["kind"] == "buy" else "jokers"]
    want = lab.get("copier_sid") if lab["kind"] == "buy" else lab.get("sold_sid")
    return target < len(area) and want is not None and int(area[target]["sort_id"]) == int(want)


def shadow_fields(d: dict[str, Any]) -> dict[str, Any]:
    """AO2's decision in shadow on a board holding a copier (prereg section 3, gate inputs): every such board, excluded
    and hidden ones included. `ao2_vs_ao` compares with AO's order on this board, `ao2_vs_live` with the live order."""
    jk = d["areas"]["jokers"]
    dec = jor.decide_v2(d)
    r2 = dec.row
    base = [int(x) for x in str(r2.get("sids_base", "")).split()]
    return dict(ao2_status=r2.get("status", ""), ao2_chosen=r2["chosen"],
                n_copiers=sum(1 for c in jk if c["center"] in jor.COPIERS),
                ao2_vs_ao=int(dec.order != base), ao2_vs_live=int(dec.order != [int(c["sort_id"]) for c in jk]),
                ao2_idle_ao=r2.get("idle_ao", ""), ao2_idle_chosen=r2.get("idle_chosen", ""),
                ao2_unsupported=r2.get("unsupported", ""), ao2_n_cands=r2.get("n_cands_protected", ""),
                ao2_lb=r2.get("lb", ""))


def sale_reaches_buy(flags: dict, sale: dict[str, Any], buy: dict[str, Any]) -> bool:
    """The chosen-sale comparison (prereg section 6; the 972018 fixture and probe-path coverage use this one test): the
    rebuilt pre-sale state, stepped through K's sale as a scripted step, reproduces the saved buy decision's
    observation, mask, ordered table and counters, and the counters moved as one scripted step (cap +1, base steps +1,
    agent steps unchanged)."""
    import json
    rb = Rebuilt(flags, sale["d"], sale["rebuild"])
    c0 = rb.counters()
    rb.step(sale["row"], scripted=True)
    c1 = rb.counters()
    want = {k: int(buy["rebuild"][k]) for k in ("max_steps", "step_count", "agent_steps")}
    return (obs_sha(rb.obs) == buy["obs_sha"] and np.flatnonzero(rb.mask()).tolist() == list(buy["mask_true"])
            and json.dumps(table_rows(rb.table())) == json.dumps([list(t) if isinstance(t, tuple) else t
                                                                   for t in buy["table"]])
            and c0 == {k: int(sale["rebuild"][k]) for k in want}
            and c1 == want == {"max_steps": c0["max_steps"] + 1, "step_count": c0["step_count"] + 1,
                               "agent_steps": c0["agent_steps"]})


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
    gets AO's own firing (the same record as arm AO); Antes 1-2 non-copier boards get nothing. A face-down joker is
    checked first: Antes 3-8 raise; in Antes 1-2 nothing moves, and a copier board gets an `ao2_log` row `hidden`."""
    d = snap.d
    jk = d["areas"]["jokers"]
    if any(c.get("facing") == "back" for c in jk):    # the public-order guard first, as in decide_v2 and AO
        if int(d["round_resets"]["ante"]) in jor.ANTES:
            raise AssertionError(f"AO2: a joker is face down (seed {seed}, step {step})")
        if any(c["center"] in jor.COPIERS for c in jk):  # Antes 1-2: no move; a copier board is logged `hidden`
            g26h: Game26 = ctrl.g26
            r = {**jor.decide_v2(d).row, "seed": seed, "step": step, "visit": len(ctrl.visits), "swaps": 0, "changed": 0}
            g26h.ao2_log.append({k: r.get(k, "") for k in jor.AO2_COLUMNS})
        return None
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
        base._np_rng.bit_generator.state = rb["table_rng"]                                   # noqa: SLF001
        base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)      # noqa: SLF001
        assert base._np_rng.bit_generator.state == rb["table_rng"], \
            "Rebuilt: enumeration moved the table generator"                                 # Sol r2 M6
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

    def step(self, a: int, scripted: bool = False):
        """One step. `scripted`: a rule's step (K's sale or buy, AO's swap) with the live game's semantics: the cap
        is raised by one and the agent step counter does not move. Otherwise an agent step, as in a game."""
        if not scripted:
            self.obs, *_ = self.py.step(a)
            return self.obs
        self.rw.env._inner._max_steps += 1                                                   # noqa: SLF001
        prev, self.rw.scripted = self.rw.scripted, True
        try:
            self.obs, *_ = self.py.step(a)
        finally:
            self.rw.scripted = prev
        return self.obs

    def counters(self) -> dict[str, int]:
        inner = self.rw.env._inner                                                           # noqa: SLF001
        return {"max_steps": int(inner._max_steps), "step_count": int(inner._step_count),   # noqa: SLF001
                "agent_steps": int(self.rw._agent_steps)}                                    # noqa: SLF001
