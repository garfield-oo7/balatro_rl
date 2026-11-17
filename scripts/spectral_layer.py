"""The shop04 Spectral layer (shop04 plan sections 2 and 9-10; owner round 5 Q8 8a-8f).

Two parts, both owner-approved for the shop04s arm:

1. **Nudge, training only** (8a = A): at the start of each training episode a draw with probability p (0.25) decides
   whether the game is nudged. In a nudged game, at every shop decision where a Spectral pack is on sale and
   affordable, the layer opens it (the leftmost such pack). Inside the pack the agent chooses.
2. **Pack rules, training and evaluation** (8c, 8d = A, 8f): an opened pack showing The Soul: The Soul is taken (any
   pack). A Celestial pack showing Black Hole: Black Hole is taken. Every other choice is the agent's (Black Hole in a
   Spectral pack, Immolate, Trance, Medium...). With both shown (a Spectral pack), The Soul is taken. A rule fires only
   when its pick is legal (The Soul needs a free joker slot); otherwise the agent chooses and the case is reported.

`pack_rule` and `nudge_choice` are pure functions of (snapshot dict, action table, mask), shared by training (this
module's `SpectralLayer`) and evaluation (`rust_scripted_shop.play_seed`, arm "AS"). Pack kind is the open pack's own
engine metadata (`snapshot["pack"]["kind"]`, set from the booster opened), never inferred from the cards.

**Rollout contract** (plan R1, Sol r1 finding 1, r2 finding 1). `SpectralLayer` wraps `native_vec_env.NativeVecEnv`.
Scripts run only AFTER an executed policy action and BEFORE its resulting observation goes back to PPO: for each env
the layer drains every mandatory scripted step with `step_one`, then returns the state where the agent next decides.
PPO never sees a state a script replaces, and no scripted action or log-probability is ever stored. The scripted
steps' rewards are summed into the same policy transition (one macro transition per policy decision; discounting stays
per policy decision). Each scripted step is an engine step: it carries the native per-step reward (-0.02,
`obscompat.rs:78`) and counts toward the engine's 600-step cap (`env.rs:241`), both disclosed. A scripted step that ends
the game sets done, `terminal_observation` (the final scripted state), `TimeLimit.truncated = truncated and not
terminated` (`native_vec_env.py:161`), the env's episode info, and resets that env with `reset_one(i, None)`, which is
exactly the vector's own autoreset (`vector.rs` `step`). No reward crosses into the next episode. A fresh game starts
at blind select, so no script can run before an episode's first policy decision (asserted).

**Nudge stream** (R4, section 10 item 4): the draw for episode n of env i is `Generator(PCG64(SeedSequence([TAG,
training seed, i, n]))).random() < p`, independent of the game, table/menu and policy generators. The layer owns per-env
logical episode counters (Python), versioned and saved beside each checkpoint (`write_sidecar`,
`<checkpoint>.layer.json`); a recovery restores them before the first resumed draw (`load_sidecar`), the episodes in
flight at the crash are abandoned, and a missing or mismatched sidecar refuses the resume. Native episode counters
restart at zero on a recovery (`env.rs:156`); the nudge counters do not.

Readouts: per episode, `info["spectral/*"]` at the episode's end and one `episode_end` line in the layer log (JSONL):
nudged, nudge opens, rule fires and illegal cases, Spectral packs the agent opened itself, the agent's own picks in
Spectral packs (by key), policy steps and simulator steps.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from stable_baselines3.common.vec_env.base_vec_env import VecEnvWrapper

RULES_VERSION = 1
LAYER_VERSION = 1
TAG = 0x53504543                     # "SPEC": the nudge stream's own entropy word
OPEN, PICK = 13, 14
SOUL, BLACK_HOLE = "c_soul", "c_black_hole"
PACK_KINDS = frozenset({"Spectral", "Celestial", "Arcana", "Buffoon", "Standard"})
MAX_DRAIN = 64                       # scripted steps after one policy step: more means a loop (fail loudly)
RULES_CONFIG = {"version": RULES_VERSION, "soul": "any pack, when legal", "black_hole": "Celestial pack, when legal",
                "both": "The Soul"}


# --------------------------------------------------------------------------- pure selectors (shared by both routes)

def table_tuples(table) -> list[tuple]:
    """(action type, entity, cards or None) for either route's table: FactoredAction objects (the wheel) or native
    tuples/lists. An empty card target is None."""
    out = []
    for fa in table:
        if isinstance(fa, (tuple, list)):
            t, e, c = fa
        else:
            t, e, c = fa.action_type, fa.entity_target, fa.card_target
        out.append((int(t), None if e is None else int(e), tuple(int(x) for x in c) if c else None))
    return out


def _index(table: list[tuple], mask, entry: tuple) -> int | None:
    for i, t in enumerate(table):
        if t == entry:
            return i if (i < len(mask) and bool(mask[i])) else None
    return None


def pack_rule(d: dict, table: list[tuple], mask) -> tuple[int | None, str]:
    """(action index, rule) for an open pack: "soul" / "black_hole" when the rule fires; (None, "soul_illegal") /
    (None, "black_hole_illegal") when the card is shown but its pick is not legal; (None, "") when no rule applies."""
    if d.get("phase") != "pack_opening":
        return None, ""
    kind = (d.get("pack") or {}).get("kind")
    if kind not in PACK_KINDS:
        raise ValueError(f"unknown pack kind {kind!r}")
    cards = [c.get("center") for c in d["areas"]["pack_cards"]]
    for key, rule, applies in ((SOUL, "soul", True), (BLACK_HOLE, "black_hole", kind == "Celestial")):
        if not applies or key not in cards:
            continue
        for k, c in enumerate(cards):
            if c == key:
                i = _index(table, mask, (PICK, k, None))
                if i is not None:
                    return i, rule
        return None, f"{rule}_illegal"
    return None, ""


def nudge_choice(d: dict, table: list[tuple], mask) -> int | None:
    """In the shop: the OpenBooster index of the leftmost Spectral pack that is legal (the engine allows an open only
    when affordable) and affordable (cost <= dollars - bankrupt_at, checked again here); None when there is none."""
    if d.get("phase") != "shop":
        return None
    g = d.get("game") or {}
    spend = int(g.get("dollars", 0)) - int(g.get("bankrupt_at", 0))
    for k, b in enumerate(d["areas"]["shop_booster"]):
        if not str(b.get("center", "")).startswith("p_spectral"):
            continue
        cost = int((b.get("costs") or {}).get("cost", 0))
        i = _index(table, mask, (OPEN, k, None))
        if i is not None and (cost <= 0 or cost <= spend):
            return i
    return None


def nudge_draw(train_seed: int, env_index: int, episode: int, p: float) -> bool:
    if p <= 0.0:
        return False
    if p >= 1.0:
        return True
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([TAG, int(train_seed), int(env_index), int(episode)])))
    return bool(rng.random() < p)


# --------------------------------------------------------------------------- the training layer

class SpectralLayer(VecEnvWrapper):
    """Nudge + pack rules around a NativeVecEnv (see the module docstring). With nudge_p = 0 and pack_rules off it
    returns the wrapped vector's arrays unchanged (only `spectral/*` keys are added to episode-end infos)."""

    def __init__(self, venv, nudge_p: float = 0.0, pack_rules: bool = False, train_seed: int = 0,
                 log_path: str | Path | None = None) -> None:
        super().__init__(venv)
        self.nudge_p, self.pack_rules, self.train_seed = float(nudge_p), bool(pack_rules), int(train_seed)
        self.log_path = None if log_path is None else Path(log_path)
        self.counters = [0] * self.num_envs            # episodes started per env (the next draw's episode number)
        self._ep: list[dict] = [{} for _ in range(self.num_envs)]
        self._pack_seen: list[dict | None] = [None] * self.num_envs   # the pack state the agent acts in next
        self._prev_phase: list[str] = [""] * self.num_envs
        self._script_opened: list[bool] = [False] * self.num_envs
        self.active = self.nudge_p > 0.0 or self.pack_rules

    # ---- sidecar state
    def config(self) -> dict:
        return {"layer_version": LAYER_VERSION, "rules": RULES_CONFIG if self.pack_rules else None,
                "nudge_p": self.nudge_p, "pack_rules": self.pack_rules, "train_seed": self.train_seed,
                "n_envs": self.num_envs}

    def state(self) -> dict:
        return {**self.config(), "counters": list(self.counters)}

    def episode_ids(self) -> list[int]:
        return [e.get("episode") for e in self._ep]

    # ---- episodes
    def _start_episode(self, i: int) -> None:
        n = self.counters[i]
        self.counters[i] += 1
        nudged = nudge_draw(self.train_seed, i, n, self.nudge_p)
        self._ep[i] = {"episode": n, "nudged": nudged, "game_seed": self._game_seed(i), "policy_steps": 0,
                       "sim_steps": 0, "nudge_opens": 0, "soul": 0, "black_hole": 0, "soul_illegal": 0,
                       "black_hole_illegal": 0, "agent_opened_spectral": 0, "agent_picks": Counter(),
                       "scripted_reward": 0.0}
        self._pack_seen[i], self._script_opened[i] = None, False
        self._prev_phase[i] = ""
        if self.active:
            ph = self.venv.phase_of(i)
            assert ph not in ("shop", "pack_opening"), f"env {i} starts in {ph}: a script would run before the first policy decision"
            self._prev_phase[i] = ph

    def _game_seed(self, i: int):
        f = getattr(self.venv, "game_seed_of", None)
        return f(i) if f is not None else None

    def _end_episode(self, i: int, info: dict) -> None:
        e = self._ep[i]
        info.update({"spectral/nudged": int(e["nudged"]), "spectral/nudge_opens": e["nudge_opens"],
                     "spectral/soul": e["soul"], "spectral/black_hole": e["black_hole"],
                     "spectral/soul_illegal": e["soul_illegal"], "spectral/black_hole_illegal": e["black_hole_illegal"],
                     "spectral/agent_opened_spectral": e["agent_opened_spectral"],
                     "spectral/agent_spectral_picks": sum(e["agent_picks"].values()),
                     "spectral/policy_steps": e["policy_steps"], "spectral/sim_steps": e["sim_steps"]})
        self._log({"event": "episode_end", "env": i, **{k: (dict(v) if isinstance(v, Counter) else v) for k, v in e.items()},
                   "blinds": info.get("run/blinds_beaten"), "won": info.get("run/won"),
                   "truncated": bool(info.get("TimeLimit.truncated", False))})

    def _log(self, row: dict) -> None:
        if self.log_path is not None:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(row, default=str) + "\n")

    # ---- VecEnv protocol
    def reset(self):
        obs = self.venv.reset()
        for i in range(self.num_envs):
            self._start_episode(i)
        return obs

    def step_async(self, actions: np.ndarray) -> None:
        if self.active:
            for i in range(self.num_envs):          # the agent's own pick in a pack the layer looked at
                seen = self._pack_seen[i]
                if seen is not None:
                    t = seen["table"]
                    a = int(actions[i])
                    if a < len(t) and t[a][0] == PICK and seen["kind"] == "Spectral":
                        self._ep[i]["agent_picks"][seen["cards"][t[a][1]]] += 1
                self._pack_seen[i] = None
        self.venv.step_async(actions)

    def step_wait(self):
        obs, rew, dones, infos = self.venv.step_wait()
        if not self.active:
            for i in range(self.num_envs):
                self._ep[i]["policy_steps"] = self._ep[i].get("policy_steps", 0) + 1
                self._ep[i]["sim_steps"] = self._ep[i].get("sim_steps", 0) + 1
                if dones[i]:
                    self._end_episode(i, infos[i])
                    self._start_episode(i)
            return obs, rew, dones, infos
        rew64 = rew.astype(np.float64)
        for i in range(self.num_envs):
            e = self._ep[i]
            e["policy_steps"] += 1
            e["sim_steps"] += 1
            if dones[i]:                             # the vector already reset this env
                self._end_episode(i, infos[i])
                self._start_episode(i)
                continue
            self._drain(i, obs, rew64, dones, infos)
        return obs, rew64.astype(np.float32), dones, infos

    # ---- scripts
    def _script(self, i: int) -> tuple[int | None, str]:
        ph = self.venv.phase_of(i)
        prev, self._prev_phase[i] = self._prev_phase[i], ph
        e = self._ep[i]
        if ph == "pack_opening" and self.pack_rules:
            d = self.venv.snapshot_of(i)
            table = table_tuples(self.venv.table_of(i))
            mask = self.venv.mask_of(i)
            kind = (d.get("pack") or {}).get("kind")
            if prev != "pack_opening":               # a new pack
                if kind == "Spectral" and not self._script_opened[i]:
                    e["agent_opened_spectral"] += 1
                self._script_opened[i] = False
            a, rule = pack_rule(d, table, mask)
            if a is None:
                if rule:
                    e[rule] += 1
                    self._log({"event": rule, "env": i, "episode": e["episode"], "sim_step": e["sim_steps"],
                               "kind": kind, "cards": [c.get("center") for c in d["areas"]["pack_cards"]]})
                self._pack_seen[i] = {"table": table, "kind": kind, "cards": [c.get("center") for c in d["areas"]["pack_cards"]]}
            return a, rule
        if ph == "shop" and e["nudged"]:
            d = self.venv.snapshot_of(i)
            a = nudge_choice(d, table_tuples(self.venv.table_of(i)), self.venv.mask_of(i))
            if a is not None:
                self._script_opened[i] = True
                return a, "nudge_open"
        if ph != "pack_opening":
            self._script_opened[i] = False
        return None, ""

    def _drain(self, i: int, obs: dict, rew64: np.ndarray, dones: np.ndarray, infos: list) -> None:
        e = self._ep[i]
        for n in range(MAX_DRAIN + 1):
            a, rule = self._script(i)
            if a is None:
                return
            if n == MAX_DRAIN:
                raise RuntimeError(f"env {i}: more than {MAX_DRAIN} scripted steps after one policy step")
            o, r, term, trunc, info = self.venv.step_one_arrays(i, a, context={"rule": rule, "episode": e["episode"]})
            rew64[i] += r
            e["sim_steps"] += 1
            e["scripted_reward"] += r
            e["nudge_opens" if rule == "nudge_open" else rule] += 1
            self._log({"event": rule, "env": i, "episode": e["episode"], "sim_step": e["sim_steps"], "action": int(a),
                       "reward": r})
            if term or trunc:
                info["TimeLimit.truncated"] = bool(trunc and not term)
                info["terminal_observation"] = o
                o, reset_info = self.venv.reset_one_arrays(i)
                if hasattr(self.venv, "reset_infos"):
                    self.venv.reset_infos[i] = reset_info
                dones[i] = True
                infos[i] = info
                self._splice(obs, i, o)
                self._end_episode(i, info)
                self._start_episode(i)
                return
            self._splice(obs, i, o)
            # a continuing macro transition: the returned info describes the returned state (Sol code r1 finding 2):
            # the last scripted step's keys (action_mask, ...) over the policy step's; the scripts are in the layer log
            infos[i] = {**infos[i], **info}

    @staticmethod
    def _splice(obs: dict, i: int, row: dict) -> None:
        for k in obs:
            obs[k][i] = row[k]


# --------------------------------------------------------------------------- recovery sidecar

def sidecar_path(zip_path: str | Path) -> Path:
    p = Path(zip_path)
    return p.with_name(p.name[:-4] + ".layer.json" if p.name.endswith(".zip") else p.name + ".layer.json")


def write_sidecar(layer: SpectralLayer, zip_path: str | Path) -> Path:
    path = sidecar_path(zip_path)
    path.write_text(json.dumps(layer.state(), indent=1))
    return path


def load_sidecar(layer: SpectralLayer, zip_path: str | Path) -> dict:
    """Restore the nudge counters saved beside `zip_path` before the first resumed draw; refuse (SystemExit) a missing
    sidecar or one written with another configuration."""
    path = sidecar_path(zip_path)
    if not path.exists():
        raise SystemExit(f"no layer sidecar {path}: a Spectral-layer run resumes only from a checkpoint with its sidecar")
    d = json.loads(path.read_text())
    want = layer.config()
    got = {k: d.get(k) for k in want}
    if got != want:
        raise SystemExit(f"layer sidecar {path} does not match this run: saved {got}, running {want}")
    layer.counters = [int(c) for c in d["counters"]]
    layer._log({"event": "resume", "sidecar": str(path), "counters": layer.counters})
    return d


def native_layer_methods() -> dict[str, Any]:
    """Names the layer calls on the wrapped vector besides the VecEnv protocol (documentation and the contract test)."""
    return {"phase_of": "phase name of env i", "snapshot_of": "snapshot dict", "table_of": "action table tuples",
            "mask_of": "bool mask", "game_seed_of": "deal of the current episode",
            "step_one_arrays": "(obs arrays, reward, terminated, truncated, info) of env i alone, no autoreset",
            "reset_one_arrays": "(obs arrays, info) after reset_one(i, None)"}
