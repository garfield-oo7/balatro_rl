"""shop13 late-game training starts (notes/decisions/rust_port/shop13_plan.md sections 3-4).

A late start is a deterministic replay on the trainer's own vector env: `reset_one(i, deal)` then `step_one(i, a)` for
every recorded action, up to a saved Ante 4+ blind-select decision of a training-only deal. With obs v2 the table RNG
is a constant at every reset (shop09 S9), so the game, the base counters and the whole wrapper state are the recorder's.
Every restore checks the state hash against the bank entry's and raises on a mismatch. Never a reward term: the reward
table is unchanged; only where some training games begin changes.

    PY scripts/late_starts.py record --model ZIP --copy K --games N --out DIR [--n-envs 16] [--first J]
    PY scripts/late_starts.py replaytest --model ZIP --out JSON [deal ...]   # the exact-replay gate (plan 6.1)
    PY scripts/late_starts.py exposure LOG [LOG ...]                         # the exposure gate (plan 5)
    PY scripts/late_starts.py summary DIR                                    # bank ante histogram

Bank deals: 13,000,000 + K x 100,000 + j (never the panel 100000-100299, never shop12's 31K000-31K599, never the
training deals `TRAIN{seed}x{i}_n`, which are strings).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LAYER_VERSION = 1
MIN_ANTE = 4
DEAL_BASE, DEAL_STRIDE = 13_000_000, 100_000
#: the trainer's env flags the bank is recorded under (shop12_mac_lanes.sh TRAIN, train_ppo_baseline defaults)
ENV_FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, max_steps=600, discard_draws=6, shop_actions=True,
                 shop_swaps=False, obs_version="v2")


def deal_of(copy: int, j: int) -> int:
    if not 0 <= j < DEAL_STRIDE:
        raise ValueError(f"bank index {j} out of range")
    return DEAL_BASE + copy * DEAL_STRIDE + j


def late_draw(train_seed: int, env_index: int, episode: int, p: float) -> bool:
    """Whether episode `episode` of env `env_index` starts late: a hash, so a recovery redraws the same."""
    if p <= 0.0:
        return False
    h = hashlib.sha256(f"late:{train_seed}:{env_index}:{episode}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64 < p


def env_flags_of(args) -> dict:
    """The env flags the trainer passes to NativeVecEnv (train_ppo_baseline.native_vec_env), for the bank check."""
    return dict(honest_menu=True, discard_menu=bool(args.discard_menu), actions=int(args.actions),
                max_steps=int(args.max_steps), discard_draws=int(args.discard_draws), shop_actions=bool(args.shop_actions),
                shop_swaps=bool(args.shop_swaps), obs_version=str(getattr(args, "obs_version", "v1") or "v1"))


def make_vec(n: int, prefix: str = "BANK"):
    from native_vec_env import NativeVecEnv
    return NativeVecEnv([f"{prefix}{i}" for i in range(n)], threads=min(n, 4), **ENV_FLAGS)


def ante_of(venv, i: int) -> float:
    return float(json.loads(venv._vec.wrapper_state_json(i))["base"]["ep_max_ante"])


def restore(venv, i: int, entry: dict) -> tuple[dict, dict]:
    """Replay `entry` on env i of `venv` (a NativeVecEnv): (observation arrays, info) of the restored decision. Raises
    when the game ends during the replay or the state hash differs from the entry's."""
    import balatro_native as bn
    raw, info = venv._vec.reset_one(i, int(entry["deal"]))
    obs = bn.as_arrays(raw, venv.envs[i]._shapes)
    for n, a in enumerate(entry["actions"]):
        obs, _r, term, trunc, info = venv.step_one_arrays(i, int(a), context={"late_start": entry["deal"], "replay_step": n})
        if term or trunc:
            raise RuntimeError(f"late start deal {entry['deal']}: the game ended at replay step {n}")
    h = venv._vec.state_hash(i)
    if h != entry["hash"]:
        raise RuntimeError(f"late start deal {entry['deal']}: state hash {h} != bank {entry['hash']} (not an exact replay)")
    return obs, info


# --------------------------------------------------------------------------- the bank

def load_bank(bank_dir: str | Path) -> tuple[dict, list[dict]]:
    d = Path(bank_dir)
    meta = json.loads((d / "complete.json").read_text())
    entries = [json.loads(line) for line in open(d / "bank.jsonl") if line.strip()]
    entries = [e for e in entries if e.get("actions") is not None]
    entries.sort(key=lambda e: e["j"])
    if len(entries) != meta["entries"]:
        raise SystemExit(f"{d}: {len(entries)} entries, complete.json says {meta['entries']}")
    return meta, entries


def bank_sha256(bank_dir: str | Path) -> str:
    return hashlib.sha256((Path(bank_dir) / "bank.jsonl").read_bytes()).hexdigest()


def _stack(rows: list[dict]) -> dict:
    import numpy as np
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}


def record(model_path: str, copy: int, games: int, out: str, n_envs: int = 16, first: int = 0) -> dict:
    """Copy K's greedy games on bank deals; one entry per game that reaches an Ante 4+ blind select (bank.jsonl rows;
    rows with `actions: null` are games without one). Resumes after the last recorded j."""
    import numpy as np
    import balatro_native as bn
    from sb3_contrib import MaskablePPO
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    path = d / "bank.jsonl"
    done = {json.loads(line)["j"] for line in open(path)} if path.exists() else set()
    todo = [j for j in range(first, first + games) if j not in done]
    model = MaskablePPO.load(model_path, device="cpu")
    venv = make_vec(n_envs)
    slots: list[dict | None] = [None] * n_envs
    obs: list[dict | None] = [None] * n_envs

    def start(i: int) -> None:
        if not todo:
            slots[i] = None
            return
        j = todo.pop(0)
        raw, _ = venv._vec.reset_one(i, deal_of(copy, j))
        obs[i] = bn.as_arrays(raw, venv.envs[i]._shapes)
        slots[i] = {"j": j, "deal": deal_of(copy, j), "actions": [], "bounds": [], "blinds": 0}

    for i in range(n_envs):
        start(i)
    with open(path, "a") as f:
        while any(s is not None for s in slots):
            live = [i for i in range(n_envs) if slots[i] is not None]
            for i in live:
                if venv.phase_of(i) == "blind_select":
                    ante = ante_of(venv, i)
                    if ante >= MIN_ANTE:
                        slots[i]["bounds"].append((len(slots[i]["actions"]), ante, venv._vec.state_hash(i)))
            masks = np.stack([venv.mask_of(i) for i in live])
            acts, _ = model.predict(_stack([obs[i] for i in live]), action_masks=masks, deterministic=True)
            for i, a in zip(live, acts):
                s = slots[i]
                o, _r, term, trunc, info = venv.step_one_arrays(i, int(a))
                s["actions"].append(int(a))
                obs[i] = o
                if term or trunc:
                    row = {"j": s["j"], "deal": s["deal"], "blinds": info.get("run/blinds_beaten"),
                           "won": info.get("run/won"), "truncated": bool(trunc and not term),
                           "n_bounds": len(s["bounds"]), "actions": None}
                    if s["bounds"]:
                        t, ante, h = random.Random(f"{copy}:{s['deal']}").choice(s["bounds"])
                        row.update(actions=s["actions"][:t], ante=ante, hash=h)
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    start(i)
    rows = [json.loads(line) for line in open(path)]
    usable = [r for r in rows if r["actions"] is not None]
    meta = {"layer_version": LAYER_VERSION, "copy": copy, "model": model_path,
            "model_sha256": hashlib.sha256(Path(model_path).read_bytes()).hexdigest(), "games": len(rows),
            "entries": len(usable), "env_flags": ENV_FLAGS, "min_ante": MIN_ANTE,
            "ante_hist": dict(sorted(Counter(str(int(r["ante"])) for r in usable).items())),
            "bank_sha256": bank_sha256(d)}
    (d / "complete.json").write_text(json.dumps(meta, indent=1))
    venv.close()
    return meta


# --------------------------------------------------------------------------- the training layer

# Only callers importing the training layer need SB3. The command line uses the
# bank and report functions directly.
if __name__ != "__main__":
    import numpy as np
    from stable_baselines3.common.vec_env import VecEnvWrapper

    class LateStartLayer(VecEnvWrapper):
        """Around a NativeVecEnv: after an episode ends (the vector already autoreset the env), with probability `frac`
        the fresh game is replaced by the next unused bank entry (replayed). Logs every late start and episode end."""

        def __init__(self, venv, bank_dir: str | Path, frac: float, train_seed: int, log_path: str | Path,
                     env_flags: dict | None = None):
            super().__init__(venv)
            self.meta, self.bank = load_bank(bank_dir)
            if env_flags is not None and env_flags != self.meta["env_flags"]:
                raise SystemExit(f"--late-starts: the trainer's env flags {env_flags} differ from the bank's {self.meta['env_flags']}")
            self.bank_dir, self.frac, self.train_seed = str(bank_dir), float(frac), int(train_seed)
            self.log_path = Path(log_path)
            used = []
            if self.log_path.exists():                       # a recovery: never reuse an entry
                used = [r["bank_index"] for r in map(json.loads, open(self.log_path)) if r.get("event") == "late_start"]
            self.cursor = max(used) + 1 if used else 0
            self.counters = [0] * self.num_envs
            self._late = [False] * self.num_envs
            self._steps = [0] * self.num_envs
            self.total_steps = self.late_steps = 0
            self._n_wait = 0

        def config(self) -> dict:
            return {"layer_version": LAYER_VERSION, "bank": self.bank_dir, "bank_sha256": self.meta["bank_sha256"],
                    "bank_entries": len(self.bank), "frac": self.frac, "train_seed": self.train_seed,
                    "start_cursor": self.cursor, "module_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

        def _log(self, row: dict) -> None:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(row) + "\n")

        def _start(self, i: int, obs: dict) -> None:
            n = self.counters[i]
            self.counters[i] += 1
            self._late[i], self._steps[i] = False, 0
            if not late_draw(self.train_seed, i, n, self.frac):
                return
            if self.cursor >= len(self.bank):
                raise RuntimeError(f"late-start bank exhausted ({len(self.bank)} entries): stop rule (plan section 7)")
            e = self.bank[self.cursor]
            self._log({"event": "late_start", "env": i, "episode": n, "bank_index": self.cursor, "j": e["j"],
                       "deal": e["deal"], "ante": e["ante"], "replay_steps": len(e["actions"])})   # consumed before use (Sol r1 note 7)
            self.cursor += 1
            o, info = restore(self.venv, i, e)
            for k in obs:
                obs[k][i] = o[k]
            if hasattr(self.venv, "reset_infos"):
                self.venv.reset_infos[i] = info
            self._late[i] = True

        def reset(self):
            obs = self.venv.reset()
            for i in range(self.num_envs):
                self._start(i, obs)
            return obs

        def step_async(self, actions: np.ndarray) -> None:
            self.venv.step_async(actions)

        def step_wait(self):
            obs, rew, dones, infos = self.venv.step_wait()
            for i in range(self.num_envs):
                self._steps[i] += 1
                self.total_steps += 1
                self.late_steps += int(self._late[i])
                if dones[i]:
                    infos[i]["late/started_late"] = int(self._late[i])
                    self._log({"event": "episode_end", "env": i, "episode": self.counters[i] - 1, "late": self._late[i],
                               "policy_steps": self._steps[i], "blinds": infos[i].get("run/blinds_beaten")})
                    self._start(i, obs)
            self._n_wait += 1
            if self._n_wait % 1000 == 0:
                self._log({"event": "totals", "total_steps": self.total_steps, "late_steps": self.late_steps,
                           "cursor": self.cursor})
            return obs, rew, dones, infos

        def close(self) -> None:
            self._log({"event": "totals", "total_steps": self.total_steps, "late_steps": self.late_steps, "cursor": self.cursor,
                       "final": True})
            self.venv.close()


def exposure(log_paths: list[str]) -> dict:
    """Share of policy steps taken in late-started games: the last `totals` row of each log (one per process; a
    recovery's log continues the same file, so its rows are summed per process segment)."""
    tot = late = 0
    for p in log_paths:
        seg_t = seg_l = 0
        for r in map(json.loads, open(p)):
            if r.get("event") == "totals":
                if r["total_steps"] < seg_t:              # a new process (recovery): close the previous segment
                    tot, late = tot + seg_t, late + seg_l
                seg_t, seg_l = r["total_steps"], r["late_steps"]
        tot, late = tot + seg_t, late + seg_l
    return {"total_steps": tot, "late_steps": late, "share": late / tot if tot else None}


# --------------------------------------------------------------------------- the exact-replay test

def _digest(o: dict) -> str:
    import numpy as np
    h = hashlib.sha256()
    for k in sorted(o):
        h.update(k.encode())
        h.update(np.ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()[:16]


def replaytest(model_path: str, deals: list[int]) -> list[dict]:
    """For each deal: env A plays greedily to the end; a bank entry is cut at its first Ante 4+ blind select; env B
    (env 1 of another vector, dirtied by a few steps of another deal) is restored by `restore` and continues with A's
    actions. Hash, observation, reward, terminated/truncated and mask must equal A's at every step."""
    import numpy as np
    from sb3_contrib import MaskablePPO
    import balatro_native as bn
    model = MaskablePPO.load(model_path, device="cpu")
    out = []
    for deal in deals:
        va = make_vec(1)
        raw, _ = va._vec.reset_one(0, deal)
        o = bn.as_arrays(raw, va.envs[0]._shapes)
        acts, trace, cut = [], [], None
        while True:
            if cut is None and va.phase_of(0) == "blind_select" and ante_of(va, 0) >= MIN_ANTE:
                cut = (len(acts), va._vec.state_hash(0), _digest(o), va.mask_of(0).tobytes())
            a, _ = model.predict(_stack([o]), action_masks=va.mask_of(0)[None], deterministic=True)
            a = int(a[0])
            o, r, term, trunc, _ = va.step_one_arrays(0, a)
            acts.append(a)
            trace.append((va._vec.state_hash(0), _digest(o), r, term, trunc, va.mask_of(0).tobytes()))
            if term or trunc:
                break
        if cut is None:
            out.append({"deal": deal, "reached": False})
            continue
        t, h, dg, mk = cut
        vb = make_vec(2)
        vb._vec.reset_one(1, deal + 1)
        for _ in range(5):
            vb.step_one_arrays(1, int(np.flatnonzero(vb.mask_of(1))[0]))
        ob, _ = restore(vb, 1, {"deal": deal, "actions": acts[:t], "hash": h})
        bad = [] if (_digest(ob) == dg and vb.mask_of(1).tobytes() == mk) else ["boundary"]
        for n in range(t, len(acts)):
            ob, r, term, trunc, _ = vb.step_one_arrays(1, acts[n])
            got = (vb._vec.state_hash(1), _digest(ob), r, term, trunc, vb.mask_of(1).tobytes())
            if got != trace[n]:
                bad.append(n)
        out.append({"deal": deal, "reached": True, "cut": t, "continued": len(acts) - t, "mismatches": bad})
        va.close()
        vb.close()
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--model", required=True)
    r.add_argument("--copy", type=int, required=True)
    r.add_argument("--games", type=int, required=True)
    r.add_argument("--first", type=int, default=0)
    r.add_argument("--n-envs", type=int, default=16)
    r.add_argument("--out", required=True)
    t = sub.add_parser("replaytest")
    t.add_argument("--model", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("deals", nargs="*", type=int)
    e = sub.add_parser("exposure")
    e.add_argument("logs", nargs="+")
    s = sub.add_parser("summary")
    s.add_argument("dir")
    a = p.parse_args()
    if a.cmd == "record":
        import torch
        torch.set_num_threads(2)
        print(json.dumps(record(a.model, a.copy, a.games, a.out, a.n_envs, a.first)))
    elif a.cmd == "replaytest":
        res = replaytest(a.model, a.deals or list(range(990101, 990111)))
        Path(a.out).write_text(json.dumps(res, indent=1))
        ok = all(x["reached"] is False or not x["mismatches"] for x in res) and sum(x["reached"] for x in res) >= 5
        print(json.dumps(res))
        print("REPLAYTEST", "PASS" if ok else "FAIL")
        sys.exit(0 if ok else 1)
    elif a.cmd == "exposure":
        print(json.dumps(exposure(a.logs)))
    else:
        print(json.dumps(load_bank(a.dir)[0], indent=1))


if __name__ == "__main__":
    main()
