"""shop26 Stage C: the joker reorder AO1 inside training, as a free scripted move (`stageC_prereg.md` section 3; plan
`shop26_plan.md` section 5; build design `shop26/stageC/build/design.md` W1).

`JokerOrderLayer` wraps `native_vec_env.NativeVecEnv`. When the action PPO sampled for an env is NextRound in a shop
of Antes 1-8 (`joker_order_rule.in_scope(..., ANTES_AO1)`), the layer, before the vector's batch step:
1. reads the env's live snapshot and calls `joker_order_rule.decide` once (imported, never copied; no-ops included);
2. in mode `ao1`, plays each move through `NativeVecEnv.step_one_scripted` (SwapJokersLeft chosen by the moving
   joker's current index, the native step checks its sort id, the base mask, the move, a zero reward and no episode
   end; no step cost, no agent step, the step cap raised by one), then checks the board equals the decision's target;
3. re-resolves NextRound in the final table (`joker_order_rule.next_round_index`, legal in the agent's mask) and
   puts that index into the layer's own copy of the actions.
PPO keeps what it sampled: `step_async` stores a copy of the action array (MaskablePPO stores its own array in the
rollout buffer after `env.step`), the mask and observation it sampled from are untouched, and the scripted swaps add
no transition, reward or observation. The evaluation route plays the same rule the same way
(`rust_scripted_shop.py` AO exit: `jor.fire`, `play_moves`, `next_round_index`).

Mode `record` (arm P): the same counters and the same `decide` call, nothing stepped, no generator read.

A `reset()` between `step_async` and `step_wait` drops the queued actions (`step_wait` then raises). Any failed guard
raises; the training lane stops.

Readouts, per episode: `info[k]` for `READOUT_KEYS` on the done step (then cleared) and one JSONL line per finished
episode (env, deal, counters, blinds, won, truncated). AO1: shop exits in scope, firings (decisions acted on), firings
that changed the order, swaps played, decisions that would move, no-op reasons. Copier exposure (Blueprint,
Brainstorm): the agent's shop buys, pack picks and sales of each (read from the pre-step snapshot of the sampled
BuyCard / PickPackCard / SellJoker), exits holding a copier, and whether the game held one (an exit holding one, or an
acquisition or sale of one).

v3 (`exposure=False`, build_plan.md 2.8): no copier-exposure counters and no snapshot for them. A sampled shop
NextRound with fewer than 2 jokers skips the snapshot too: the table's SwapJokersLeft entries number jokers - 1, and the
ante is `global[10] * 8` of the observation the action was sampled from (used only while the env's step counter still
equals the one that observation was read at, so a step taken behind the layer falls back to the snapshot). Such an exit
counts as `decide` counts it (exit, `noop_lt2`, a firing in mode ao1) and plays the sampled NextRound, re-resolved as
before. AO1's decisions do not change (tests/test_v3_ao1.py, lockstep against the base layer).
"""
from __future__ import annotations

import hashlib
import json
from collections import namedtuple
from pathlib import Path
from typing import Any

import numpy as np
from stable_baselines3.common.vec_env.base_vec_env import VecEnvWrapper

import joker_order_rule as jor

LAYER_VERSION = 1
MODES = ("ao1", "record")
SHOP = "shop"
BUY, SELL_JOKER, PICK = 8, 9, 14
AREA = {BUY: "shop_jokers", SELL_JOKER: "jokers", PICK: "pack_cards"}
KIND = {BUY: "buy", SELL_JOKER: "sell", PICK: "pick"}
COPIER_NAMES = {jor.BLUEPRINT: "blueprint", jor.BRAINSTORM: "brainstorm"}
AO_COUNTERS = ("exits", "firings", "changing", "swaps", "would_change", *(f"noop_{r}" for r in jor.NOOP_REASONS))
COPIER_COUNTERS = (*(f"{k}_{c}" for k in KIND.values() for c in COPIER_NAMES.values()), "exits_holding_copier",
                   "game_held_copier")
COUNTERS = (*AO_COUNTERS, *COPIER_COUNTERS)
G_ANTE = 10                                            # obs["global"][10] = round_resets.ante / 8 (jackdaw observation.rs)
READOUT_KEYS = tuple(f"jl/{k}" for k in COUNTERS)
Entry = namedtuple("Entry", "action_type entity_target card_target")   # what `jor.next_round_index` reads


def _number(obj: dict) -> Any:
    return float(obj["$f"]) if len(obj) == 1 and "$f" in obj else obj


def decode(text: str) -> dict:
    """A native snapshot (`NativeVecEnv._vec.snapshot(i)`) as `Game.to_dict()` gives it on the evaluation route:
    jackdaw's `_from_json` (a one-key `{"$f": ...}` object is a non-finite float) applied while parsing, which is
    several times faster than its recursive pass over the parsed snapshot (T7 checks the two dicts are equal)."""
    return json.loads(text, object_hook=_number)


def snapshot_of(venv, i: int) -> dict:
    """Env i's live snapshot, decoded as the evaluation route's `to_dict()`."""
    return decode(venv._vec.snapshot(i))  # noqa: SLF001


def sha256_of(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class JokerOrderLayer(VecEnvWrapper):
    """AO1 at every sampled in-scope shop exit (`ao1`), or the counters only (`record`). See the module docstring."""

    def __init__(self, venv, mode: str, log_path: str | Path | None = None, *, exposure: bool = True) -> None:
        from native_vec_env import NativeVecEnv
        if mode not in MODES:
            raise ValueError(f"joker layer mode {mode!r} not in {MODES}")
        if not isinstance(venv, NativeVecEnv):
            raise TypeError(f"JokerOrderLayer wraps a NativeVecEnv directly, not {type(venv).__name__} (no other layer)")
        if any(getattr(e, "shop_swaps", False) for e in venv.envs):
            raise ValueError("JokerOrderLayer needs shop_swaps off (the policy mask stays the idle mask)")
        super().__init__(venv)
        self.mode = mode
        self.exposure = exposure
        self.counters = COUNTERS if exposure else AO_COUNTERS
        self.log_path = None if log_path is None else Path(log_path)
        self._queued: np.ndarray | None = None
        self._counts = [dict.fromkeys(self.counters, 0) for _ in range(self.num_envs)]
        self._ante: list[tuple[int, int] | None] = [None] * self.num_envs   # (step count, ante) of the last observation
        self._deal: list[str | None] = [None] * self.num_envs
        self._episode = [0] * self.num_envs
        self.first_deals: list[str] | None = None

    def config(self) -> dict:
        return {"layer_version": LAYER_VERSION, "mode": self.mode, **({} if self.exposure else {"exposure": False}),
                "rule": jor.config(jor.ANTES_AO1),
                "n_envs": self.num_envs, "module_sha256": {"joker_order_layer": sha256_of(__file__),
                                                           "joker_order_rule": sha256_of(jor.__file__)}}

    # ---- VecEnv protocol
    def reset(self):
        obs = self.venv.reset()
        self._queued = None                             # a reset between step_async and step_wait drops the batch
        for i in range(self.num_envs):
            self._counts[i] = dict.fromkeys(self.counters, 0)
            self._deal[i] = self.venv.game_seed_of(i)
        self._note_antes(obs)
        if self.first_deals is None:
            self.first_deals = list(self._deal)
        self._log({"event": "reset", "deals": list(self._deal)})
        return obs

    def step_async(self, actions: np.ndarray) -> None:
        self._queued = np.array(actions, copy=True)     # PPO's own array is stored in the rollout buffer: never written

    def step_wait(self):
        if self._queued is None:
            raise RuntimeError("JokerOrderLayer.step_wait without a queued batch (a reset dropped it, or no step_async)")
        acts, self._queued = self._queued, None
        for i in range(self.num_envs):
            self._before_step(i, acts)
        self.venv.step_async(acts)
        obs, rewards, dones, infos = self.venv.step_wait()
        for i in np.flatnonzero(dones):
            self._end_episode(int(i), infos[int(i)])
        self._note_antes(obs)
        return obs, rewards, dones, infos

    def _note_antes(self, obs) -> None:
        """Each env's ante as the observation it will act on shows it, with the step count it was read at."""
        if self.exposure:
            return
        g = obs["global"]
        for i in range(self.num_envs):
            self._ante[i] = (self.venv._vec.step_count(i), int(round(float(g[i][G_ANTE]) * 8)))  # noqa: SLF001

    # ---- the sampled action
    def _before_step(self, i: int, acts: np.ndarray) -> None:
        types = self.venv._vec.table_types_one(i)  # noqa: SLF001 (one byte per table entry)
        a = int(acts[i])
        if a >= len(types):
            return
        t = types[a]
        if t in AREA:                                   # a sale can come in any phase, a buy or a pick in the shop
            if self.exposure:
                self._exposure(i, snapshot_of(self.venv, i), t, a)
        elif t == jor.NEXT_ROUND and self.venv.phase_of(i) == SHOP:
            if not self.exposure and jor.SWAP_LEFT not in types:   # fewer than 2 jokers: decide's lt2 no-op
                ante = self._ante[i]
                if ante is not None and ante[0] == self.venv._vec.step_count(i):  # noqa: SLF001
                    if ante[1] in jor.ANTES_AO1:
                        acts[i] = self._exit_lt2(i)
                    return
            d = snapshot_of(self.venv, i)
            if jor.in_scope(SHOP, d, jor.ANTES_AO1):
                acts[i] = self._exit(i, d)

    def _exposure(self, i: int, d: dict, t: int, a: int) -> None:
        e = self.venv.table_of(i)[a][1]
        cards = d["areas"][AREA[t]]
        name = COPIER_NAMES.get(cards[e]["center"]) if e is not None and e < len(cards) else None
        if name is not None:
            c = self._counts[i]
            c[f"{KIND[t]}_{name}"] += 1
            c["game_held_copier"] = 1

    def _exit(self, i: int, d: dict) -> int:
        """One in-scope shop exit: one decision, its moves (ao1), the NextRound index to play."""
        c = self._counts[i]
        c["exits"] += 1
        if self.exposure and any(j["center"] in jor.COPIERS for j in d["areas"]["jokers"]):
            c["exits_holding_copier"] += 1
            c["game_held_copier"] = 1
        dec = jor.decide(d)
        if dec.reason:
            c[f"noop_{dec.reason}"] += 1
        c["would_change"] += int(bool(dec.moves))
        if self.mode == "record":
            return jor.next_round_index(self._table(i), self.venv.mask_of(i))
        c["firings"] += 1
        cur = [j.sid for j in dec.board]
        for direction, sid in dec.moves:
            if direction != "L":
                raise AssertionError(f"env {i}: AO1 planned a {direction} move (AO1 moves left only)")
            k = cur.index(sid)
            idx = [x for x, (t, e, _) in enumerate(self.venv.table_of(i)) if t == jor.SWAP_LEFT and e == k]
            if len(idx) != 1:
                raise AssertionError(f"env {i}: SwapJokersLeft {k} not in the table once ({idx})")
            self.venv.step_one_scripted(i, idx[0], sid, context={"layer": "joker_order", "deal": self._deal[i]})
            cur[k - 1], cur[k] = cur[k], cur[k - 1]
            c["swaps"] += 1
        if dec.moves:
            final = [int(j["sort_id"]) for j in snapshot_of(self.venv, i)["areas"]["jokers"]]
            if final != dec.target_sids:
                raise AssertionError(f"env {i}: board {final} is not AO1's target {dec.target_sids}")
            c["changing"] += int(final != [j.sid for j in dec.board])
        return jor.next_round_index(self._table(i), self.venv.mask_of(i))

    def _exit_lt2(self, i: int) -> int:
        """`_exit` on a board of 0 or 1 jokers, without the snapshot: `decide` would return the lt2 no-op."""
        c = self._counts[i]
        c["exits"] += 1
        c["noop_lt2"] += 1
        if self.mode == "ao1":
            c["firings"] += 1
        return jor.next_round_index(self._table(i), self.venv.mask_of(i))

    def _table(self, i: int) -> list:
        return [Entry(*e) for e in self.venv.table_of(i)]

    # ---- episodes
    def _end_episode(self, i: int, info: dict) -> None:
        c = self._counts[i]
        info.update({f"jl/{k}": int(v) for k, v in c.items()})
        self._log({"event": "episode_end", "env": i, "episode": self._episode[i], "deal": self._deal[i], **c,
                   "blinds": info.get("run/blinds_beaten"), "won": info.get("run/won"),
                   "truncated": bool(info.get("TimeLimit.truncated", False))})
        self._counts[i] = dict.fromkeys(self.counters, 0)
        self._episode[i] += 1
        self._deal[i] = self.venv.game_seed_of(i)       # the vector already reset this env

    def _log(self, row: dict) -> None:
        if self.log_path is not None:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(row, default=str) + "\n")


def first_deals_callback(layer: JokerOrderLayer, manifest_path: str | Path):
    """Trainer callback: after `learn()`'s first reset, write each env's first deal into this launch's manifest
    record (`joker_layer.first_deals`; on a recovery, the last `recoveries` entry)."""
    from stable_baselines3.common.callbacks import BaseCallback

    class FirstDeals(BaseCallback):
        def _on_training_start(self) -> None:
            path = Path(manifest_path)
            m = json.loads(path.read_text())
            rec = (m.get("recoveries") or [m])[-1]
            rec.setdefault("joker_layer", {})["first_deals"] = layer.first_deals
            path.write_text(json.dumps(m, indent=2))

        def _on_step(self) -> bool:
            return True

    return FirstDeals()
