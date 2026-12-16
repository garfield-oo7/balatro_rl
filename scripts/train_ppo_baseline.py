"""Baseline run: MaskablePPO on jackdaw's Gymnasium env with its built-in shaped reward.

This is the "does the pipeline work end to end" run, not a serious attempt at the game.
Full runs (Red Deck, White Stake), jackdaw's Discrete(500) action space, jackdaw's
reward_shaping=True table, SB3 defaults otherwise.

Usage (from the project folder):
    .balatro/bin/python scripts/train_ppo_baseline.py --timesteps 300000 --n-envs 8 --run-name first
Then:
    .balatro/bin/tensorboard --logdir runs
"""
from __future__ import annotations

import argparse
import importlib
import json
import time
from collections import deque
from pathlib import Path

import numpy as np
# SB3 / torch are imported inside the functions that use them: hand-pool helpers (scripts/hand_pool.py)
# are spawned from the env workers and re-import this file as __mp_main__; with torch at the top each
# helper held ~225 MB instead of ~50 MB (measured 18 Oct 2026, 32 helpers per run).

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402


def make_env(index: int, reward_shaping: bool, max_steps: int, wrapped: bool, full_combos: bool = True, hand_features: bool = False,
             scored_menu: bool = False, honest_menu: bool = False, shop: str = "none", shop_pool: int = 0, discard_menu: bool = False,
             discard_draws: int = 6, actions: int = 500, seed_prefix: str = "TRAIN", shop_actions: bool = False):
    # Each worker needs its own seed_prefix, otherwise all workers play identical runs. run10 (audit item 9):
    # --seed-in-prefix puts the training seed in it too, so different seeds are dealt different games.
    def _init():
        # with a scripted shop in the loop the cap counts the agent's own decisions (wrapper note 8);
        # the base env's cap then only guards against a runaway controller
        base = make_base_env(max_steps=max_steps * 4 if shop != "none" else max_steps, seed_prefix=f"{seed_prefix}{index}",
                             reward_shaping=reward_shaping, full_combos=full_combos, actions=actions)
        if not wrapped:
            return base
        env = RunWrapper(base, max_agent_steps=max_steps if shop != "none" else None)
        if hand_features or scored_menu or honest_menu:
            from hand_features import HandSummaryWrapper
            env = HandSummaryWrapper(env, scored_menu=scored_menu or honest_menu, honest=honest_menu, discard_menu=discard_menu,
                                     discard_draws=discard_draws)
        if shop != "none":                       # run08: a scripted shop acts in the shop phases (scripts/shop_in_loop.py)
            from shop_in_loop import ScriptedShopWrapper
            env = ScriptedShopWrapper(env, index=index, arm=shop, pool=shop_pool)
        if shop_actions:                         # shop02 smoke: obs["shop_actions"] for a ShopHeadPolicy (evaluate.make_env's order)
            from rust_shop_view import ShopActionsWrapper   # 0.2.3: rows from the step's snapshot (first-campaign plan 3a)
            env = ShopActionsWrapper(env)
        return env

    return _init


SHOP_KEYS = ("shop/visits", "shop/scripted_steps", "shop/fallbacks", "run/skips", "run/blind_choices", "run/sells", "run/agent_steps")
# shop04's Spectral layer (scripts/spectral_layer.py): per-episode readouts, present only when the layer runs
SHOP_KEYS += ("spectral/nudged", "spectral/nudge_opens", "spectral/soul", "spectral/black_hole", "spectral/soul_illegal",
              "spectral/black_hole_illegal", "spectral/agent_opened_spectral", "spectral/agent_spectral_picks",
              "spectral/policy_steps", "spectral/sim_steps")
# shop05's AM search rule (scripts/shop_search_rule.SearchLayer): per-episode readouts, present only when the rule runs
SHOP_KEYS += ("am/bound", "am/visits_bound", "am/reroll", "am/buy", "am/sell_joker", "am/sell_consumable", "am/use",
              "am/open", "am/other")
# per-phase action shares logged every rollout (audit item 14): share of the agent's steps by jackdaw action type
ACTION_SHARE_TYPES = ("PlayHand", "Discard", "SelectBlind", "SkipBlind", "CashOut", "Reroll", "NextRound", "SkipPack", "BuyCard",
                      "SellJoker", "SellConsumable", "UseConsumable", "RedeemVoucher", "OpenBooster", "PickPackCard")
# shop08 (scripts/shop_swap_rule.py): joker swap shares, and per-episode agent swaps / agent steps without swaps, from
# run/action_counts in every run (one completed-episode buffer with run/agent_steps; S2 reads agent_steps_noswap,
# shop02_checks.stop --s2-noswap); the swap layer's own readouts are present only when it runs
ACTION_SHARE_TYPES += ("SwapJokersLeft", "SwapJokersRight")
SWAP_TYPE_NAMES = ("SwapJokersLeft", "SwapJokersRight")
SHOP_KEYS += ("run/agent_swaps", "run/agent_steps_noswap", "swap/agent_swaps", "swap/visits_with_swaps", "swap/visits_at_cap",
              "swap/undos", "swap/over_cap")
# shop26 Stage C (scripts/joker_order_layer.READOUT_KEYS): AO1 in training and copier exposure, present only with the layer
SHOP_KEYS += ("jl/exits", "jl/firings", "jl/changing", "jl/swaps", "jl/would_change", "jl/noop_lt2", "jl/noop_gt6",
              "jl/noop_pinned", "jl/noop_dagger", "jl/noop_baseball", "jl/buy_blueprint", "jl/buy_brainstorm",
              "jl/sell_blueprint", "jl/sell_brainstorm", "jl/pick_blueprint", "jl/pick_brainstorm",
              "jl/exits_holding_copier", "jl/game_held_copier")
# v3 (night-1 gate A6, build plan 2.2 and 2.4): states left without a shop reference, subsampled tables, forced shop exits
SHOP_KEYS += ("shop/ref_overflow", "table/subsampled", "run/forced_exits")
# ... and the two that must stay 0 as per-process totals (Astra r2 B3; a 200-episode mean can hide one event)
GATE_TOTAL_KEYS = {"shop/ref_overflow": "balatro/ref_overflow_total", "table/subsampled": "balatro/subsampled_total",
                   "hand/ref_overflow": "balatro/hand_ref_overflow_total"}   # v3.1: a selected card past hand row 32


FORKSERVER_PRELOAD = ["__main__", "stable_baselines3.common.vec_env.subproc_vec_env"]


def preload_forkserver(start_method: str = "forkserver") -> None:
    """Import SB3's worker module (and so torch) once, in the forkserver, before any env worker exists.

    SB3's SubprocVecEnv runs `_worker` from stable_baselines3.common.vec_env.subproc_vec_env, whose import
    pulls in torch (~450 MB per process, measured 19 Oct 2026 on the Linux box). Forked children share the
    forkserver's pages copy-on-write, so with the preload the eight env workers hold one copy between them
    instead of eight (per-run peak 3.1 GB -> see the audit note for the measured figure). The workers never
    call torch (the hand summary is numpy), so a torch imported-but-idle in the forkserver is safe to fork.
    `__main__` keeps the default preload (this file, imported as __mp_main__ by the children)."""
    import multiprocessing as mp

    if start_method in mp.get_all_start_methods():
        mp.get_context(start_method).set_forkserver_preload(FORKSERVER_PRELOAD)


def nondaemon_subproc_vec_env(env_fns, start_method: str = "forkserver"):
    """SB3's SubprocVecEnv with daemon=False workers, so each worker may own a hand pool (daemonic
    processes cannot start children). Otherwise SB3's own worker loop and protocol."""
    import multiprocessing as mp

    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.vec_env.base_vec_env import CloudpickleWrapper, VecEnv
    from stable_baselines3.common.vec_env.subproc_vec_env import _worker

    preload_forkserver(start_method)
    venv = SubprocVecEnv.__new__(SubprocVecEnv)
    venv.waiting = venv.closed = False
    ctx = mp.get_context(start_method)
    venv.remotes, venv.work_remotes = zip(*[ctx.Pipe() for _ in env_fns], strict=True)
    venv.processes = []
    for work_remote, remote, env_fn in zip(venv.work_remotes, venv.remotes, env_fns, strict=True):
        proc = ctx.Process(target=_worker, args=(work_remote, remote, CloudpickleWrapper(env_fn)), daemon=False)
        proc.start()
        venv.processes.append(proc)
        work_remote.close()
    venv.remotes[0].send(("get_spaces", None))
    observation_space, action_space = venv.remotes[0].recv()
    VecEnv.__init__(venv, len(env_fns), observation_space, action_space)
    return venv


def stats_callback(window: int = 200, dead_end_log: Path | None = None):
    """BalatroStatsCallback, built here so SB3 is imported only when training (see the import note)."""
    from stable_baselines3.common.callbacks import BaseCallback

    class BalatroStatsCallback(BaseCallback):
        """Log jackdaw's episode-end info (ante reached, rounds beaten, won) to TensorBoard."""

        def __init__(self, window: int = 200, dead_end_log: Path | None = None):
            super().__init__()
            self.antes: deque[int] = deque(maxlen=window)
            self.rounds: deque[int] = deque(maxlen=window)
            self.wins: deque[int] = deque(maxlen=window)
            self.episodes = 0
            self.dead_ends = 0
            self.truncations = 0                       # episodes cut by the step cap; r_truncation (0) instead of r_loss since wrapper note 8
            self.dead_end_log = dead_end_log
            # v3 gate A6 (Astra r2 B3): per-process totals, so one event is never lost to the 200-episode window
            self.gate_totals: dict[str, int] = {}
            self.shop: dict[str, deque] = {k: deque(maxlen=window) for k in SHOP_KEYS}
            self.action_shares: dict[str, deque] = {k: deque(maxlen=window) for k in ACTION_SHARE_TYPES}
            self._t0 = time.perf_counter()
            self._last = (self._t0, 0)                 # (time, num_timesteps) at the previous rollout end

        def _on_training_start(self) -> None:
            # the per-process cumulative counters start at 0 here, written at the start step, so the stop rules see a
            # truncation in the first rollout and a restarted process even when its first count is not a drop
            # (shop02_checks.increase; first Rust campaign, Sol code review r1 finding 5)
            self.logger.record("balatro/episodes", 0)
            self.logger.record("balatro/truncations", 0)
            self.logger.dump(self.num_timesteps)

        def _on_step(self) -> bool:
            for info in self.locals.get("infos", []):
                if info.get("TimeLimit.truncated", False) and "run/dead_end" not in info:
                    self.truncations += 1
                if "run/dead_end" in info:               # simulator could not continue (wrapper note 4)
                    self.dead_ends += 1
                    if self.dead_end_log is not None:
                        with open(self.dead_end_log, "a") as f:
                            f.write(json.dumps({"num_timesteps": self.num_timesteps, **info["run/dead_end"]}) + "\n")
                if "run/blinds_beaten" in info:          # our wrapper (honest counts)
                    self.antes.append(int(info["run/ante"]))
                    self.rounds.append(int(info["run/blinds_beaten"]))
                    self.wins.append(int(bool(info["run/won"])))
                    self.episodes += 1
                    for k in SHOP_KEYS:
                        if k in info:
                            self.shop[k].append(int(info[k]))
                    for k in GATE_TOTAL_KEYS:
                        if k in info:
                            self.gate_totals[k] = self.gate_totals.get(k, 0) + int(info[k])
                    counts = info.get("run/action_counts")
                    if counts:
                        n = max(sum(counts.values()), 1)
                        for k in ACTION_SHARE_TYPES:
                            self.action_shares[k].append(counts.get(k, 0) / n)
                    if counts is not None and "run/agent_steps" in info:   # shop08: S2 without swaps, same buffer
                        sw = sum(int(counts.get(k, 0)) for k in SWAP_TYPE_NAMES)
                        self.shop["run/agent_swaps"].append(sw)
                        self.shop["run/agent_steps_noswap"].append(int(info["run/agent_steps"]) - sw)
                elif "balatro/ante_reached" in info:     # jackdaw's own (rounds *reached*)
                    self.antes.append(int(info["balatro/ante_reached"]))
                    self.rounds.append(int(info["balatro/rounds_beaten"]))
                    self.wins.append(int(bool(info["balatro/won"])))
                    self.episodes += 1
            return True

        def _on_rollout_end(self) -> None:
            elapsed = time.perf_counter() - self._t0     # throughput first: logged whether or not an episode ended
            self.logger.record("time/steps_per_second", self.num_timesteps / max(elapsed, 1e-9))
            now, (t_prev, n_prev) = time.perf_counter(), self._last   # this rollout's rate (the line above is cumulative,
            if self.num_timesteps > n_prev and n_prev:              # and counts a resumed run's earlier steps)
                self.logger.record("time/steps_per_second_window", (self.num_timesteps - n_prev) / max(now - t_prev, 1e-9))
            self._last = (now, self.num_timesteps)
            for k, total in self.gate_totals.items():
                self.logger.record(GATE_TOTAL_KEYS[k], total)
            if not self.antes:
                return
            self.logger.record("balatro/mean_ante_reached", float(np.mean(self.antes)))
            self.logger.record("balatro/max_ante_reached", int(np.max(self.antes)))
            self.logger.record("balatro/mean_rounds_beaten", float(np.mean(self.rounds)))
            self.logger.record("balatro/win_rate", float(np.mean(self.wins)))
            self.logger.record("balatro/episodes", self.episodes)
            self.logger.record("balatro/dead_ends", self.dead_ends)
            self.logger.record("balatro/truncations", self.truncations)
            for k, d in self.shop.items():                 # run08: what the scripted shop and the agent did per episode
                if d:
                    self.logger.record(k, float(np.mean(d)))
            for k, d in self.action_shares.items():        # audit item 14: per-phase action shares
                if d:
                    self.logger.record(f"actions/{k}", float(np.mean(d)))
            policy = self.model.policy                     # the scored-menu head's learned bias weights (entries 20, 21)
            if getattr(policy, "shop_swap_bias", None) is not None:   # shop08 AM1: the swap-logit scalar, every rollout
                self.logger.record("swap/bias", float(policy.shop_swap_bias.detach()))
            if hasattr(policy, "menu_weights"):
                from scored_menu import WEIGHT_NAMES
                for name, w in zip(WEIGHT_NAMES, policy.menu_weights.detach().tolist()):
                    self.logger.record(f"menu/w_{name}", w)
            elif hasattr(policy, "menu_weight"):
                self.logger.record("menu/w", float(policy.menu_weight))

    return BalatroStatsCallback(window, dead_end_log)


DEAL_LOG_ENV = "BALATRO_DEAL_LOG"     # shop19 smoke: log the first N deals each env plays (read-only; unset = off)


def deal_log_callback(path: Path, per_env: int):
    """shop19 smoke: the game seed each native env plays, read with `game_seed_of` (a getter) after the first reset and
    after every autoreset, first `per_env` per env, appended to `path`. Changes nothing the run does or records."""
    from stable_baselines3.common.callbacks import BaseCallback

    class DealLog(BaseCallback):
        def _vec(self):
            v = self.training_env
            while not hasattr(v, "game_seed_of") and hasattr(v, "venv"):
                v = v.venv
            return v if hasattr(v, "game_seed_of") else None

        def _note(self, i: int, when: str) -> None:
            if self.counts[i] >= per_env:
                return
            self.counts[i] += 1
            with open(path, "a") as f:
                f.write(f"env {i} deal {self.counts[i] - 1} {self._v.game_seed_of(i)} ({when}, num_timesteps {self.num_timesteps})\n")

        def _on_training_start(self) -> None:
            self._v = self._vec()
            self.counts = [0] * self.training_env.num_envs
            if self._v is None:
                with open(path, "a") as f:
                    f.write("no game_seed_of on this vector env (not the native route)\n")
                return
            for i in range(self.training_env.num_envs):
                self._note(i, "first reset")

        def _on_step(self) -> bool:
            if self._v is not None:
                for i, d in enumerate(self.locals.get("dones", [])):
                    if d:
                        self._note(i, "autoreset")
            return True

    return DealLog()


MILESTONE = 50_000


HEALTH_HISTORY = 12                  # updates kept in each milestone sidecar (shop03's update-health rule)
ARTIFACT_LEDGER = "artifacts.jsonl"


def record_artifact(run_dir: Path, rel: str, run: str) -> None:
    """shop26 Stage C (Sol code review r3 finding 2): one line {"run", "file", "sha256"} appended to the run folder's
    artifacts.jsonl, and flushed to disk, as soon as the trainer has written `rel` (a milestone zip, its sidecar,
    final.zip, the teacher log). The lane and the evaluation admission (shop26_stage_c.lane_copy) check every artifact
    they read against these lines, so a file put in the folder after its save is refused, also before lane_done."""
    import hashlib
    import os
    line = json.dumps({"run": run, "file": rel, "sha256": hashlib.sha256((run_dir / rel).read_bytes()).hexdigest()},
                      sort_keys=True)
    with open(run_dir / ARTIFACT_LEDGER, "a") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def milestone_callback(save_dir: Path, anchor: int, every: int = MILESTONE, layer=None, ledger: str | None = None):
    """Checkpoints at the campaign's milestones anchor + k * every, named by the milestone, whatever the env count
    (a warm start's anchor is the start zip's counter, 1,001,472 for shop02). SB3's CheckpointCallback saves every
    floor(every / n_envs) calls, so with 3, 6 or 7 envs its names drift off the milestones (first Rust campaign, Sol code
    review r1 finding 1). The save happens at the first step at or past the milestone; the sidecar
    ppo_<milestone>_steps.json is written after the zip and holds the actual counter and the last HEALTH_HISTORY updates
    finished before the save: [n_updates, num_timesteps, approx_kl, clip_fraction], read from SB3's logger when the next
    rollout starts (train() records them there; TensorBoard only gets them one rollout later). A recovery reloads the
    history of the checkpoint it resumes, so no update is lost at the boundary (Sol r2 finding 2). With a Spectral
    `layer` (shop04), its sidecar ppo_<milestone>_steps.layer.json (the nudge counters) is written after the zip and
    before the .json, so every finished checkpoint has one (shop04 plan section 10 item 4). With `ledger` (the run
    name; shop26 Stage C), the zip and the sidecar each enter the run folder's artifacts.jsonl once written
    (`record_artifact`)."""
    from stable_baselines3.common.callbacks import BaseCallback

    class MilestoneCheckpoint(BaseCallback):
        def _on_training_start(self) -> None:
            self.next = anchor + ((self.num_timesteps - anchor) // every + 1) * every
            save_dir.mkdir(parents=True, exist_ok=True)
            prev = save_dir / f"ppo_{self.next - every}_steps.json"
            self.history = json.loads(prev.read_text()).get("updates", []) if prev.exists() else []

        def _on_rollout_start(self) -> None:
            v = self.model.logger.name_to_value
            n = int(getattr(self.model, "_n_updates", 0))
            if "train/approx_kl" in v and (not self.history or self.history[-1][0] != n):
                self.history.append([n, int(self.num_timesteps), float(v["train/approx_kl"]), float(v["train/clip_fraction"])])
                self.history = self.history[-HEALTH_HISTORY:]

        def _on_step(self) -> bool:
            if self.num_timesteps >= self.next:
                self.model.save(str(save_dir / f"ppo_{self.next}_steps"))
                if layer is not None:
                    import spectral_layer as sl
                    sl.write_sidecar(layer, save_dir / f"ppo_{self.next}_steps.zip")
                (save_dir / f"ppo_{self.next}_steps.json").write_text(
                    json.dumps({"milestone": self.next, "num_timesteps": self.num_timesteps, "anchor": anchor,
                                "updates": self.history}))
                if ledger is not None:
                    for ext in ("zip", "json"):
                        record_artifact(save_dir.parent, f"{save_dir.name}/ppo_{self.next}_steps.{ext}", ledger)
                while self.next <= self.num_timesteps:
                    self.next += every
            return True

    return MilestoneCheckpoint()


def save_final(model, out: Path, layer=None, ledger: str | None = None) -> None:
    """final.zip (and a Spectral layer's sidecar beside it); with `ledger` (shop26 Stage C), final.zip and the teacher
    log, which is complete once training ends, enter artifacts.jsonl (`record_artifact`)."""
    model.save(str(out / "final"))
    if layer is not None:
        import spectral_layer as sl
        sl.write_sidecar(layer, out / "final.zip")
    if ledger is not None:
        for rel in ("final.zip", "shop_teacher.jsonl"):
            if (out / rel).is_file():
                record_artifact(out, rel, ledger)


def ckpt_to_prune(saves: list[int], complete: set[int], keep_latest: int, keep_every: int, anchor: int,
                  keep_at: tuple = (), protect: set[int] = frozenset()) -> list[int]:
    """--keep-ckpt (disk review, 17 Nov 2026): which saved checkpoints to remove. Only complete saves are ever removed
    or counted. Keeps the newest `keep_latest` complete saves; for each threshold, the first complete save at or past
    it, read from the saves on disk (SB3's CheckpointCallback names drift off round numbers and restart their spacing
    on a resume, so no fixed interval is assumed); the thresholds are anchor + k * keep_every (k >= 1) and the steps
    in `keep_at` (a plan's gates and readouts); and every step in `protect` (recovery sources the manifest names).
    keep_latest 0 keeps all."""
    if keep_latest <= 0:
        return []
    done = sorted(s for s in saves if s in complete)
    if not done:
        return []
    keep = set(done[-keep_latest:]) | set(protect)
    thresholds = set(keep_at)
    if keep_every > 0:
        thresholds |= set(range(anchor + keep_every, done[-1] + 1, keep_every))
    for t in thresholds:
        first = next((s for s in done if s >= t), None)
        if first is not None:
            keep.add(first)
    return [s for s in done if s not in keep]


def ckpt_complete(zip_path: Path, sidecar: bool) -> bool:
    """A save is complete when its zip reads back whole and holds system_info.txt, the member SB3's
    save_to_zip_file writes last (an interrupted save can close the archive with valid CRCs but missing members,
    Sol review r2 finding 1), and, with `sidecar` (the milestone callback, which writes it last), its .json parses."""
    import zipfile
    try:
        with zipfile.ZipFile(zip_path) as z:
            if "system_info.txt" not in z.namelist() or z.testzip() is not None:
                return False
        if sidecar:
            json.loads(zip_path.with_suffix(".json").read_text())
        return True
    except (OSError, ValueError, zipfile.BadZipFile):
        return False


def ckpt_prune_callback(save_dir: Path, keep_latest: int, keep_every: int, anchor: int, interval: int,
                        sidecar: bool, keep_at: tuple = (), protect: set[int] = frozenset()):
    """Runs after the checkpoint callback: removes the saves ckpt_to_prune names. A removed save's files go in the
    order .json, .layer.json, .resume.pkl (v3), .zip, so a half-removed save never looks complete."""
    import re

    from stable_baselines3.common.callbacks import BaseCallback
    pat = re.compile(r"ppo_(\d+)_steps\.zip$")

    class PruneCheckpoints(BaseCallback):
        last = -interval                                # scan the folder twice per save interval, not every step
        checked: dict = {}                              # step -> complete, so each zip is read back once

        def _on_step(self) -> bool:
            if self.num_timesteps - self.last < interval // 2 or not save_dir.exists():
                return True
            self.last = self.num_timesteps
            saves = [int(m.group(1)) for f in save_dir.iterdir() if (m := pat.match(f.name))]
            for st in saves:
                if not self.checked.get(st):
                    self.checked[st] = ckpt_complete(save_dir / f"ppo_{st}_steps.zip", sidecar)
            complete = {st for st in saves if self.checked[st]}
            for st in ckpt_to_prune(saves, complete, keep_latest, keep_every, anchor, keep_at, protect):
                for suffix in (".json", ".layer.json", ".resume.pkl", ".zip"):
                    (save_dir / f"ppo_{st}_steps{suffix}").unlink(missing_ok=True)
                self.checked.pop(st, None)
            return True

    return PruneCheckpoints()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--timesteps", type=int, default=300_000)
    p.add_argument("--n-envs", type=int, default=8)
    p.add_argument("--n-steps", type=int, default=512, help="rollout length per env")
    p.add_argument("--batch-size", type=int, default=1024)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--ent-coef", type=float, default=0.01)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--max-steps", type=int, default=600, help="truncate an episode after this many steps")
    p.add_argument("--no-shaping", action="store_true", help="(raw mode) use jackdaw's sparse ±1 reward instead of its shaped table")
    p.add_argument("--hand-features", action="store_true", help="add the hand-summary observation (scripts/hand_features.py, entry 17)")
    p.add_argument("--scored-menu", action="store_true", help="hand summary + per-slot combo scores with a logit-bias policy head (scripts/scored_menu.py, entry 19)")
    p.add_argument("--honest-menu", action="store_true", help="run07: scored menu from what a player can know (lower/upper bounds, hands left at scoring time, face-down cards hidden; scripts/honest_view.py)")
    p.add_argument("--legacy-encoding", action="store_true", help="jackdaw's 200-combo dropout table (runs 01-03); default is the full 218-combo table (wrapper note 5)")
    p.add_argument("--raw", action="store_true", help="run01 mode: jackdaw env as-is, no RunWrapper (idle actions allowed, jackdaw reward)")
    p.add_argument("--run-name", default="baseline")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--subproc", action="store_true", help="use SubprocVecEnv (default: DummyVecEnv)")
    p.add_argument("--shop", default="none", choices=["none", "C"], help="run08: scripted shop C acts in the shop phases during training (scripts/shop_in_loop.py)")
    p.add_argument("--shop-pool", type=int, default=0, help="helper processes per env for the shop's sampled hands (hand_pool.py; bit-identical); needs --subproc")
    p.add_argument("--torch-threads", type=int, default=0, help="cap torch threads in the learner (0: torch default)")
    p.add_argument("--device", default="cpu", help="torch device for the learner (default cpu: SB3's 'auto' would pick the Linux box's GPU, "
                   "which measured no faster for this MLP and would split the history between CPU and CUDA numerics)")
    p.add_argument("--keep-ckpt", type=int, default=argparse.SUPPRESS, metavar="N", help="keep only the newest N complete "
                   "checkpoints plus the milestones below and the manifest's recovery sources (absent: keep every "
                   "checkpoint, as before, and the manifest's args are unchanged; disk review 17 Nov 2026)")
    p.add_argument("--keep-ckpt-every", type=int, default=argparse.SUPPRESS, help="with --keep-ckpt: also keep the first "
                   "checkpoint at or past every multiple of this many steps from the start or warm-start anchor "
                   "(default 1000000; 0 keeps none)")
    p.add_argument("--keep-ckpt-at", type=int, nargs="+", default=argparse.SUPPRESS, help="with --keep-ckpt: also keep "
                   "the first checkpoint at or past each of these steps (the plan's gates and readouts)")
    p.add_argument("--resume", default=None, help="continue from this checkpoint .zip up to --timesteps total (same run folder and TensorBoard log)")
    p.add_argument("--init-from", default=None, help="warm start: a NEW run folder that starts from this checkpoint .zip (weights, optimizer, "
                   "step counter), trained up to --timesteps total; the zip's sha256 goes in the manifest (first Rust campaign, shop03)")
    # run09 (training-process audit item 6): the network behind the menu head
    p.add_argument("--net-arch", type=int, nargs="+", default=None, help="hidden layer widths for both policy and value nets (SB3 default: 64 64)")
    p.add_argument("--activation", choices=["tanh", "relu"], default="tanh", help="hidden activation (SB3 default: tanh)")
    p.add_argument("--menu-init", type=float, default=None, help="starting sum of the scored-menu head weights (default 1.0; run09 arm B: 6.0)")
    # run10 (audit items 1, 9 and the advisor's discard feature)
    p.add_argument("--discard-menu", action="store_true", help="run10: per-slot discard values on the Discard actions (scripts/discard_menu.py); implies --honest-menu")
    p.add_argument("--discard-draws", type=int, default=6, help="draws per keep-set for the discard menu")
    p.add_argument("--actions", type=int, default=500, help="size of the flat action space (jackdaw MAX_ACTIONS; 640 stops the subsample past 500, audit item 1)")
    p.add_argument("--native", action="store_true",
                   help="native Rust env (balatro_native.NativeVecEnv; notes/decisions/rust_port/native_obs/build.md): the whole "
                        "per-step env in Rust, bit-equal to the Python stack (G3-G9). Replaces --subproc/DummyVecEnv; only the "
                        "honest-menu recipes (run07, run10, shop02/shop03 --shop-actions). Mac only: Linux stays off this route "
                        "until the libm check G6 has run there")
    p.add_argument("--native-threads", type=int, default=0, help="--native: threads stepping the envs (0: min(n_envs, 4))")
    p.add_argument("--seed-in-prefix", action="store_true", help="deal each training seed its own games (seed prefix TRAIN<seed>x<worker>; audit item 9)")
    p.add_argument("--shop-actions", action="store_true", help="shop02 smoke: add obs shop_actions (scripts/shop_view.py) for a "
                   "ShopHeadPolicy model given by --resume (shop01b)")
    p.add_argument("--n-epochs", type=int, default=10, help="PPO epochs per rollout (SB3 default 10; run09 diagnosis)")
    # shop02 (notes/decisions/shop02_facts.md): PPO on the shop head of a shop01b clone, hand play frozen
    p.add_argument("--freeze-trunk", action="store_true", help="shop02: with --resume and --shop-actions, train only the shop head "
                   "and the value branch (hand play stays the zip's bit for bit); pass it again on every resume")
    p.add_argument("--resume-lr", type=float, default=None, help="with --resume: train at this lr (default: the zip's; --lr is ignored on resume)")
    p.add_argument("--resume-ent-coef", type=float, default=None, help="with --resume: this entropy coefficient (default: the zip's)")
    # shop04 (notes/decisions/shop04_plan.md): the Spectral layer around the native vector (scripts/spectral_layer.py)
    p.add_argument("--spectral-nudge", type=float, default=0.0, help="shop04s: share of training games in which every "
                   "affordable Spectral pack is opened for the agent (0: off); needs --native")
    p.add_argument("--pack-rules", action="store_true", help="shop04s: The Soul from any pack and Black Hole from a "
                   "Celestial pack are taken when legal; needs --native")
    # shop05 (notes/decisions/shop05_plan.md section 2): the AM search rule in the training mask
    p.add_argument("--am-rule", action="store_true", help="shop05m: in Ante 4-7 shops, while dollars - reroll price >= 25, "
                   "NextRound is masked for up to 5 actions per visit (scripts/shop_search_rule.py); needs --native")
    # shop08 (notes/decisions/shop08_plan.md 3.2): agent SwapJokersLeft in the shop, capped per visit, the SWAP column
    p.add_argument("--shop-swaps", action="store_true", help="shop08r: SwapJokersLeft legal in the shop (index < 32, at most "
                   "10 agent swaps per visit, scripts/shop_swap_rule.py) and a 63rd SWAP column in obs shop_actions; needs "
                   "--native and --shop-actions; a flag-on mask that fails closed halts the run")
    # shop09 (notes/decisions/shop09_plan.md sections 2, 5): obs v2, the public view, on the native route
    p.add_argument("--obs-version", choices=("v1", "v2", "v3"), default=argparse.SUPPRESS,
                   help="shop09: v2 = the public observation (native public.rs, the mirror of scripts/public_view.py) and the "
                   "S9 table seed at every reset; v3 = v2 plus the v3.0 shapes (notes/decisions/v3/build_plan.md 2.1); "
                   "needs --native. Default v1 (absent from args, so v1 manifests are unchanged)")
    # shop12 (scripts/lh_teacher.py): LH v2 labels as an auxiliary imitation loss after every PPO update; never a reward
    # term. Absent from args unless given, so plain manifests are unchanged and the plain trainer runs as before.
    p.add_argument("--teacher-labels", nargs="+", default=argparse.SUPPRESS, help="shop12: label folders from lh_teacher.py record")
    p.add_argument("--teacher-coef", type=float, default=argparse.SUPPRESS, help="shop12: weight of the imitation loss (default 1.0)")
    p.add_argument("--teacher-steps", type=int, default=argparse.SUPPRESS, help="shop12: imitation steps per PPO update (default 1)")
    p.add_argument("--teacher-batch", type=int, default=argparse.SUPPRESS, help="shop12: labels per imitation step (default 256)")
    p.add_argument("--teacher-target", choices=("v1", "v2"), default=argparse.SUPPRESS,
                   help="shop18: the imitation target, v2 = exact slots the network can see (lh_teacher.teacher_nll_v2); "
                   "absent = v1 (shop12's loss, and the manifest stays shop12's)")
    # shop26 Stage C arm OT (scripts/shop_teacher.py): the copier teacher on the AO1-consistent bank, updates 1-195 only.
    # Absent from args unless given (plain manifests and the plain trainer unchanged).
    p.add_argument("--shop-teacher", default=argparse.SUPPRESS, metavar="OUT_ROOT", help="shop26 OT: the Stage B out root "
                   "holding KkAO2_{tranche,rest}/side (read-only); the bank is checked against its pins before training")
    p.add_argument("--shop-teacher-lineage", choices=("s1", "s2", "s3"), default=argparse.SUPPRESS,
                   help="shop26 OT: the parent's lineage, whose fitting labels the teacher uses")
    # shop13 (scripts/late_starts.py): late-game training starts by deterministic replay of a bank of Ante 4+ states of
    # training-only deals; never a reward term. Absent from args unless given (plain manifests and the plain trainer unchanged).
    p.add_argument("--late-starts", default=argparse.SUPPRESS, help="shop13: bank folder from late_starts.py record (needs --native, v2)")
    p.add_argument("--late-frac", type=float, default=argparse.SUPPRESS, help="shop13: share of training games started late (default 0.5)")
    # shop19 (notes/decisions/rust_port/shop19_plan.md section 2): the training-deal stream apart from --seed. Absent from
    # args unless given, so every earlier manifest and argument list is unchanged.
    p.add_argument("--deal-seed", type=int, default=argparse.SUPPRESS, help="shop19: with --seed-in-prefix, deal prefix "
                   "TRAIN<deal-seed>x<worker> instead of TRAIN<seed>x<worker> (absent: --seed's)")
    # shop19 (Sol plan r1): MaskablePPO.load restores the zip's own `seed` and seeds torch, numpy and the vector env from
    # it, so --seed never reached a continued model. --reseed makes the load use --seed instead. Absent from args unless
    # given (legacy argument lists, manifests and trajectories unchanged).
    p.add_argument("--reseed", action="store_true", default=argparse.SUPPRESS, help="shop19: with --init-from/--resume, "
                   "seed the loaded model (torch, numpy, the vector env) from --seed, not from the zip's saved seed")
    # shop26 Stage C (scripts/joker_order_layer.py): AO1 at every sampled shop exit of Antes 1-8 as a free scripted move
    # (ao1, arms O and OT) or its counters only (record, arm P). Absent from args unless given (manifests unchanged).
    p.add_argument("--joker-layer", choices=("ao1", "record"), default=argparse.SUPPRESS, help="shop26 Stage C: the "
                   "joker reorder layer around the native vector (needs --native; not with the other layers)")
    # v3.0 (notes/decisions/v3/build_plan.md 2.7). Absent from args unless given, so every earlier manifest and argument
    # list is unchanged.
    p.add_argument("--policy", choices=tuple(V3_POLICIES), default=argparse.SUPPRESS, help="v3: V3Policy (scripts/v3_policy.py); "
                   "v31: V31Policy (scripts/v31_policy.py, v3.1 build plan 3); either from scratch, with update-boundary "
                   "resume bundles (scripts/v3_train.py) and the fail-loud checks")
    p.add_argument("--hand-cap", type=int, choices=(8, 32), default=argparse.SUPPRESS, help="v3.1: hand rows of obs v3 "
                   "(32 adds hand_refs; --policy v31 needs 32, --policy v3 takes 8). Absent = 8, and the manifest "
                   "stays as before")
    # v3.1 tests L and S (notes/decisions/v3/v31_tests/hypothesis.md). Absent from args unless given, so every earlier
    # manifest and argument list is unchanged; V31Policy builds exactly as before without them.
    p.add_argument("--v31-latent-norm", action="store_true", default=argparse.SUPPRESS, help="--policy v31: LayerNorm "
                   "on the actor latent before every actor head (arm L)")
    p.add_argument("--v31-shop-direct", action="store_true", default=argparse.SUPPRESS, help="--policy v31: the shop "
                   "head's context reads A2's direct inputs (arm S)")
    p.add_argument("--gae-lambda", type=float, default=argparse.SUPPRESS, help="GAE lambda (absent: SB3's 0.95)")
    p.add_argument("--lr-schedule", choices=V3_LR_KINDS, default=argparse.SUPPRESS, help="v3: --lr to --lr-final over "
                   "--schedule-steps, keyed on num_timesteps (absent: constant)")
    p.add_argument("--lr-final", type=float, default=argparse.SUPPRESS)
    p.add_argument("--ent-schedule", choices=V3_ENT_KINDS, default=argparse.SUPPRESS, help="v3: --ent-coef to "
                   "--ent-final over --schedule-steps (absent: constant)")
    p.add_argument("--ent-final", type=float, default=argparse.SUPPRESS)
    p.add_argument("--schedule-steps", type=int, default=argparse.SUPPRESS, help="v3: the planned total the schedules "
                   "run over, the same on every nightly resume")
    # owner, 16 Dec 2026: continue a v3/v31 run under a new lr or entropy schedule (notes/decisions/v3/resume_new_schedule.md)
    p.add_argument("--resume-new-schedule", action="store_true", default=argparse.SUPPRESS,
                   help="v3, with --resume only: continue the run under THIS command's lr and entropy schedule "
                        "(--lr, --lr-schedule, --lr-final, --ent-coef, --ent-schedule, --ent-final, --schedule-steps) "
                        "instead of refusing the mismatch with the first launch and the checkpoint's bundle. Off by "
                        "default, because a resume is otherwise an exact continuation of one recipe. The new schedule "
                        "is still keyed on the run's absolute num_timesteps and not restarted at the resume step, so "
                        "--schedule-steps stays the planned total and a moving schedule resumed at step T starts at "
                        "the fraction T/--schedule-steps of its path, NOT at --lr: read the value you want off "
                        "v3_train.Schedules.lr_at before launching. Restate all seven flags: one left off falls back "
                        "to its own default (--lr 3e-4, --ent-coef 0.01, the kinds constant) and that counts as part "
                        "of the change. Every other fixed "
                        "flag (gamma, gae_lambda, n_steps, batch_size, n_epochs, policy, obs, reward, caps, the v31 "
                        "arm flags) is still checked and refused on mismatch, and the run's manifest gains a "
                        "schedule_changes entry with the step, the old and new schedule configs, the command line and "
                        "a UTC time. The flag may then stay in a supervisor's fixed argument list: once the change is "
                        "recorded and the checkpoint carries it, a restart on the same list continues the run and "
                        "records nothing more, while a plain --resume that would rewind the run to the schedule of an "
                        "older checkpoint is refused. See notes/decisions/v3/resume_new_schedule.md")
    p.add_argument("--norm-reward", action="store_true", default=argparse.SUPPRESS, help="v3: VecNormalize(norm_obs="
                   "False, norm_reward=True, clip_reward=10, gamma=--gamma) outside the joker layer")
    p.add_argument("--reward", choices=("legacy", "v3"), default=argparse.SUPPRESS, help="build plan 2.5: the native "
                   "reward mode (needs --native and a module with reward_mode)")
    p.add_argument("--shop-visit-cap", type=int, default=argparse.SUPPRESS, help="build plan 2.4: agent actions per "
                   "shop visit before only the exit is legal (needs --native and a module with shop_visit_cap)")
    p.add_argument("--stop-at", default=argparse.SUPPRESS, metavar="HH:MM", help="v3: at the first update boundary "
                   "after this local time, write the resume bundle and exit 0")
    p.add_argument("--ckpt-updates", type=int, default=argparse.SUPPRESS, help="v3: write a checkpoint and its resume "
                   f"bundle every this many updates (absent: every {MILESTONE:,} steps rounded down to updates, at least 1)")
    return p


V3_LR_KINDS, V3_ENT_KINDS = ("constant", "linear", "cosine"), ("constant", "linear")
V3_CLIP_REWARD = 10.0
V3_ONLY = ("lr_schedule", "lr_final", "ent_schedule", "ent_final", "schedule_steps", "norm_reward", "stop_at", "ckpt_updates",
           "hand_cap", "resume_new_schedule")
# the flags v3_train.schedules_of reads, and the only ones --resume-new-schedule lets a resume change
V3_SCHEDULE_FLAGS = frozenset({"lr", "lr_schedule", "lr_final", "ent_coef", "ent_schedule", "ent_final", "schedule_steps"})
V31_OPTIONS = {"v31_latent_norm": "latent_norm", "v31_shop_direct": "shop_direct"}   # flag -> V31Policy kwarg
# --policy -> (module, class, hand_cap): the two v3-family policies and the obs v3 hand rows each reads
V3_POLICIES = {"v3": ("v3_policy", "V3Policy", 8), "v31": ("v31_policy", "V31Policy", 32)}
V3_REFUSED = ("raw", "legacy_encoding", "hand_features", "scored_menu", "shop_swaps", "am_rule", "pack_rules", "freeze_trunk",
              "late_starts", "teacher_labels", "shop_teacher")
# a --resume of a v3 run may change only these; every other flag must equal the first launch's (build plan 2.7)
V3_RESUME_VARYING = frozenset({"timesteps", "resume", "init_from", "stop_at", "torch_threads", "native_threads", "keep_ckpt",
                               "keep_ckpt_every", "keep_ckpt_at", "ckpt_updates", "resume_new_schedule"})


def is_v3(args) -> bool:
    """--policy v3 or v31: the v3 trainer (bundles, schedules, resume and effective checks)."""
    return getattr(args, "policy", None) in V3_POLICIES


def hand_cap(args) -> int:
    return getattr(args, "hand_cap", 8)


def v3_policy_class(args):
    module, name, _ = V3_POLICIES[args.policy]
    return getattr(importlib.import_module(module), name)


def check_v3_args(p, args) -> None:
    """v3.0: the flags the recipe needs, the combinations it refuses, the divisibility check."""
    if getattr(args, "policy", None) != "v31" and [f for f in V31_OPTIONS if hasattr(args, f)]:
        p.error(f"{', '.join('--' + f.replace('_', '-') for f in V31_OPTIONS if hasattr(args, f))} need --policy v31")
    if not is_v3(args):
        if [f for f in V3_ONLY if hasattr(args, f)]:
            p.error(f"{', '.join('--' + f.replace('_', '-') for f in V3_ONLY if hasattr(args, f))} need --policy v3")
        if hasattr(args, "gae_lambda") and (args.resume or args.init_from):
            p.error("--gae-lambda with --resume/--init-from needs --policy v3 (the zip's value would win silently)")
        return
    if not (args.native and args.shop_actions and args.discard_menu and args.seed_in_prefix and obs_version(args) in ("v2", "v3")):
        p.error("--policy v3 needs --native, --shop-actions, --discard-menu, --seed-in-prefix (each copy its own deals) "
                "and --obs-version v2 or v3 (exact replay rests on the S9 table seed)")
    bad = [f for f in V3_REFUSED if getattr(args, f, False)] + [f for f in ("spectral_nudge", "shop_pool") if getattr(args, f)]
    bad += [f for f in ("resume_lr", "resume_ent_coef", "menu_init") if getattr(args, f) is not None]
    if args.shop != "none":
        bad.append("shop")
    if args.activation != "tanh":
        bad.append("activation (V3Policy uses SiLU)")
    if bad:
        p.error(f"--policy v3 is not combined with {', '.join('--' + f.replace('_', '-') for f in bad)}")
    want_cap = V3_POLICIES[args.policy][2]
    if hand_cap(args) != want_cap or (hasattr(args, "hand_cap") and obs_version(args) != "v3"):
        p.error(f"--policy {args.policy} reads obs v3 with --hand-cap {want_cap} (8 is the default); this command has "
                f"--obs-version {obs_version(args)} --hand-cap {hand_cap(args)}")
    if (args.n_envs * args.n_steps) % args.batch_size:
        p.error(f"--policy v3: n_envs x n_steps = {args.n_envs * args.n_steps} is not a multiple of --batch-size "
                f"{args.batch_size} (SB3 would train on a short tail batch)")
    for kind, final in (("lr_schedule", "lr_final"), ("ent_schedule", "ent_final")):
        moving = getattr(args, kind, "constant") != "constant"
        if moving != hasattr(args, final):
            p.error(f"--{final.replace('_', '-')} goes with a non-constant --{kind.replace('_', '-')} (and only then)")
        if moving and getattr(args, "schedule_steps", 0) <= 0:
            p.error(f"--{kind.replace('_', '-')} {getattr(args, kind)} needs --schedule-steps > 0")
    if hasattr(args, "resume_new_schedule") and not args.resume:
        p.error("--resume-new-schedule changes the schedule of a run already on disk: it needs --resume")
    if getattr(args, "ckpt_updates", 1) < 1:
        p.error("--ckpt-updates needs N >= 1")
    if hasattr(args, "stop_at"):
        import re
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", args.stop_at):
            p.error(f"--stop-at takes HH:MM (24-hour local time), not {args.stop_at!r}")
    if not 0.0 < getattr(args, "gae_lambda", 0.95) <= 1.0:
        p.error("--gae-lambda is in (0, 1]")


def check_resume_v3(p, args, old_manifest: dict) -> None:
    """v3: every flag the first launch fixed equals this command's (V3_RESUME_VARYING may differ); refused before
    the env is built or anything is written.

    The seven V3_SCHEDULE_FLAGS leave this check for the schedule check in `main` under --resume-new-schedule, and on
    every later resume of a run whose manifest already records a schedule change: after a change the first launch's
    schedule is no longer the run's, so `main` compares the command against the checkpoint's bundle and the recorded
    change instead."""
    was = old_manifest.get("args") or {}
    now = json.loads(json.dumps(vars(args)))
    varying = V3_RESUME_VARYING
    if hasattr(args, "resume_new_schedule") or old_manifest.get("schedule_changes"):
        varying = varying | V3_SCHEDULE_FLAGS
    bad = {k: (was.get(k), now.get(k)) for k in sorted((set(was) | set(now)) - varying) if was.get(k) != now.get(k)}
    if bad:
        hint = ("; --resume-new-schedule continues under this command's schedule on purpose"
                if set(bad) <= V3_SCHEDULE_FLAGS else "")
        p.error(f"--resume: flags differ from the first launch (first, now): {bad}{hint}")


def check_effective_v3(model, args, sched) -> dict:
    """v3: what the built or loaded model and env will actually use, against the flags (which a --resume has already
    matched to the first manifest); any difference stops the run. Returns the effective values for the manifest."""
    import v3_train as v3t
    from joker_order_layer import JokerOrderLayer
    from stable_baselines3.common.vec_env import VecNormalize
    net_arch = importlib.import_module(V3_POLICIES[args.policy][0]).NET_ARCH
    arch = lambda a: {"pi": list(a["pi"]), "vf": list(a["vf"])} if isinstance(a, dict) else {"pi": list(a), "vf": list(a)}  # noqa: E731
    env = model.get_env()
    vn, jl = v3t.layer_of(env, VecNormalize), v3t.layer_of(env, JokerOrderLayer)
    t = int(model.num_timesteps)
    vec, n = v3t.base_of(env)._vec, model.n_envs  # noqa: SLF001 (the native env's own settings, per env)
    have = {"policy": type(model.policy).__name__, "gamma": model.gamma, "gae_lambda": model.gae_lambda,
            "n_steps": model.n_steps, "batch_size": model.batch_size, "n_epochs": model.n_epochs, "n_envs": model.n_envs,
            "learning_rate": model.lr_schedule(1.0), "ent_coef": model.ent_coef, "obs_version": v3t.base_of(env).obs_version,
            "joker_layer": None if jl is None else jl.mode, "joker_exposure": None if jl is None else jl.exposure,
            "net_arch": arch(model.policy.net_arch), "hand_cap": env.observation_space["hand_card"].shape[0],
            "norm_reward": None if vn is None else [vn.norm_obs, vn.norm_reward, vn.clip_reward, vn.gamma],
            "reward_mode": [vec.reward_mode(i) for i in range(n)], "shop_visit_cap": [vec.shop_visit_cap(i) for i in range(n)],
            "max_steps": [int(vec.configured_max_steps(i)) for i in range(n)]}
    have.update({kw: getattr(model.policy, kw, False) for kw in V31_OPTIONS.values()})
    want = {"policy": V3_POLICIES[args.policy][1], "gamma": args.gamma, "gae_lambda": getattr(args, "gae_lambda", 0.95),
            "n_steps": args.n_steps, "batch_size": args.batch_size, "n_epochs": args.n_epochs, "n_envs": args.n_envs,
            "learning_rate": sched.lr_at(t), "ent_coef": sched.ent_at(t), "obs_version": obs_version(args),
            "joker_layer": getattr(args, "joker_layer", None),
            "joker_exposure": False if getattr(args, "joker_layer", None) else None,      # v3: trimmed AO1 (build_plan 2.8)
            "net_arch": arch(policy_kwargs_of(args).get("net_arch", net_arch)), "hand_cap": hand_cap(args),
            "norm_reward": [False, True, V3_CLIP_REWARD, args.gamma] if getattr(args, "norm_reward", False) else None,
            "reward_mode": [getattr(args, "reward", "legacy")] * n, "shop_visit_cap": [getattr(args, "shop_visit_cap", None)] * n,
            "max_steps": [args.max_steps] * n}
    want.update({kw: hasattr(args, f) for f, kw in V31_OPTIONS.items()})
    bad = {k: (want[k], have[k]) for k in want if want[k] != have[k]}
    if bad:
        raise SystemExit(f"--policy {args.policy}: the model or env differs from the flags and manifest (want, have): {bad}")
    return {**have, "num_timesteps": t}


def check_resume_joker_layer(p, args, old_manifest: dict) -> None:
    """shop26 Stage C: a --resume keeps the first launch's --joker-layer (the same mode, or absent in both)."""
    was, now = (old_manifest.get("args") or {}).get("joker_layer"), getattr(args, "joker_layer", None)
    if was != now:
        p.error(f"--resume: the run was launched with joker layer {was} (None = absent); this command has {now}")


def reseeded(args) -> bool:
    return bool(getattr(args, "reseed", False))


def check_resume_reseed(p, args, old_manifest: dict) -> None:
    """shop19: a --resume keeps the first launch's --reseed (present in both or in neither)."""
    old_args = old_manifest.get("args") or {}
    was = bool(old_args.get("reseed", False))
    if was != reseeded(args):
        p.error(f"--resume: the run was launched with reseed {was}; this command has {reseeded(args)}")
    if not was:
        return
    first = (old_manifest.get("effective") or {}).get("seed", old_args.get("seed"))
    if args.seed != first:                     # Sol plan r2: the reseeded PPO seed and the deal prefix stay the first launch's
        p.error(f"--resume: the run was reseeded with seed {first}; this command has --seed {args.seed}")
    old_prefix = deal_prefix(argparse.Namespace(**{k: old_args[k] for k in ("seed", "seed_in_prefix", "deal_seed") if k in old_args}))
    if deal_prefix(args) != old_prefix:
        p.error(f"--resume: the run trained on deal prefix {old_prefix}; this command would play {deal_prefix(args)}")


def deal_prefix(args) -> str:
    """The training-deal prefix of env i (`f"{prefix}{i}"`): TRAIN<deal seed>x with --seed-in-prefix (shop19: --deal-seed
    when given, else --seed), else TRAIN."""
    if not args.seed_in_prefix:
        return "TRAIN"
    return f"TRAIN{getattr(args, 'deal_seed', args.seed)}x"


def check_resume_deal_seed(p, args, old_manifest: dict) -> None:
    """shop19: a --resume keeps the first launch's --deal-seed exactly, or its absence (refused before anything is written)."""
    was = (old_manifest.get("args") or {}).get("deal_seed")
    now = getattr(args, "deal_seed", None)
    if was != now:
        p.error(f"--resume: the run was launched with deal seed {was} (None = absent); this command has {now}")


def check_args(p: argparse.ArgumentParser, args) -> None:
    if (hasattr(args, "keep_ckpt_every") or hasattr(args, "keep_ckpt_at")) and not hasattr(args, "keep_ckpt"):
        p.error("--keep-ckpt-every and --keep-ckpt-at need --keep-ckpt")
    if getattr(args, "keep_ckpt", 1) < 1:
        p.error("--keep-ckpt needs N >= 1 (leave it out to keep every checkpoint)")
    if hasattr(args, "deal_seed") and not args.seed_in_prefix:
        p.error("--deal-seed needs --seed-in-prefix (it sets the TRAIN<n>x prefix)")
    if reseeded(args) and not (args.resume or args.init_from):
        p.error("--reseed needs --init-from or --resume (a new model is seeded from --seed already)")
    if hasattr(args, "late_frac") and not hasattr(args, "late_starts"):
        p.error("--late-frac needs --late-starts")
    if hasattr(args, "late_starts"):
        if not args.native or obs_version(args) != "v2":
            p.error("--late-starts needs --native and --obs-version v2 (replay is exact only with the S9 table seed)")
        if args.spectral_nudge or args.pack_rules or args.am_rule or args.shop_swaps:
            p.error("--late-starts is not combined with the other layers (shop13 changes one thing)")
        if not 0.0 < getattr(args, "late_frac", 0.5) <= 1.0:
            p.error("--late-frac is a probability in (0, 1]")
    if hasattr(args, "joker_layer"):
        if not args.native:
            p.error("--joker-layer wraps the native vector: it needs --native")
        if args.spectral_nudge or args.pack_rules or args.am_rule or args.shop_swaps or hasattr(args, "late_starts"):
            p.error("--joker-layer is not combined with the Spectral layer, --am-rule, --shop-swaps or --late-starts")
    teacher = [f for f in ("teacher_coef", "teacher_steps", "teacher_batch", "teacher_target") if hasattr(args, f)]
    if teacher and not hasattr(args, "teacher_labels"):
        p.error("--teacher-coef/-steps/-batch/-target need --teacher-labels")
    if hasattr(args, "teacher_labels") and not (args.resume or args.init_from):
        p.error("--teacher-labels needs --init-from or --resume (shop12 continues trained copies)")
    if hasattr(args, "shop_teacher") != hasattr(args, "shop_teacher_lineage"):
        p.error("--shop-teacher and --shop-teacher-lineage go together")
    if hasattr(args, "shop_teacher") and (args.resume or not args.init_from or hasattr(args, "teacher_labels")):
        p.error("--shop-teacher needs --init-from, and refuses --resume (a lane restarts from its parent) and --teacher-labels")
    if args.native:
        bad = [f for f, on in (("--raw", args.raw), ("--legacy-encoding", args.legacy_encoding), ("--hand-features", args.hand_features),
                                ("--scored-menu", args.scored_menu), ("--shop C", args.shop != "none"), ("--shop-pool", bool(args.shop_pool)))
               if on]
        if bad:
            p.error(f"--native ports only the honest-menu recipes; not with {', '.join(bad)}")
        if not (args.honest_menu or args.discard_menu):
            p.error("--native needs --honest-menu or --discard-menu (the run07/run10/shop03 recipes)")
    if (args.spectral_nudge or args.pack_rules) and not args.native:
        p.error("--spectral-nudge and --pack-rules wrap the native vector: they need --native")
    if args.am_rule and not args.native:
        p.error("--am-rule wraps the native vector: it needs --native")
    if args.am_rule and (args.spectral_nudge or args.pack_rules):
        p.error("--am-rule and the Spectral layer are not combined (shop05 drops the Spectral arm)")
    if args.shop_swaps and not (args.native and args.shop_actions):
        p.error("--shop-swaps needs --native and --shop-actions (the rule and the SWAP column live there)")
    if args.shop_swaps and (args.am_rule or args.spectral_nudge or args.pack_rules):
        p.error("--shop-swaps is not combined with --am-rule or the Spectral layer (shop08 changes one thing)")
    if obs_version(args) in ("v2", "v3") and not args.native:
        p.error(f"--obs-version {obs_version(args)} needs --native (the Python training stack is not wired for it)")
    if (hasattr(args, "reward") or hasattr(args, "shop_visit_cap")) and not args.native:
        p.error("--reward and --shop-visit-cap are native env settings: they need --native")
    if getattr(args, "shop_visit_cap", 1) < 1:
        p.error("--shop-visit-cap needs N >= 1")
    if not 0.0 <= args.spectral_nudge <= 1.0:
        p.error("--spectral-nudge is a probability")
    if args.resume and args.init_from:
        p.error("--resume (crash recovery, same run folder) and --init-from (warm start, new run folder) exclude each other")
    if (args.freeze_trunk or args.resume_lr is not None or args.resume_ent_coef is not None) and not (args.resume or args.init_from):
        p.error("--freeze-trunk, --resume-lr and --resume-ent-coef need --resume or --init-from")
    if args.freeze_trunk and not args.shop_actions:
        p.error("--freeze-trunk is for a ShopHeadPolicy model: it needs --shop-actions")
    check_v3_args(p, args)


def output_dir(args, root=None):
    """The run folder: `--resume` continues in an existing one (a mistyped name fails: Stage 1 Q-R3); a new run and a
    `--init-from` warm start make a new one and refuse an existing folder."""
    from balatro_wrappers import RUNS_ROOT, run_dir
    return run_dir(args.run_name, root if root is not None else RUNS_ROOT, resume=bool(args.resume))


def zip_sha256(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


VALUE_BRANCH = ("mlp_extractor.value_net.", "value_net.")


def freeze_trunk(policy) -> list[str]:
    """shop02: requires_grad off on every parameter but the shop head's (ShopHeadPolicy.head_parameters) and the value
    branch's (mlp_extractor.value_net, value_net). The features extractor has no parameters and the two MLP branches are
    separate, so the critic trains while every logit outside the shop and pack phases stays the zip's. The optimizer is
    left as built (Adam over every tensor, skipping those whose grad is None), so a checkpoint's optimizer state loads
    into any later --resume. requires_grad is not saved: every resume must freeze again. Returns the trainable names."""
    head = {id(q) for q in policy.head_parameters()}
    trainable = []
    for name, q in policy.named_parameters():
        keep = id(q) in head or name.startswith(VALUE_BRANCH)
        q.requires_grad_(keep)
        if keep:
            trainable.append(name)
    return trainable


def load_for_resume(path: str, env, *, device: str = "cpu", freeze: bool = False, tensorboard_log: str | None = None,
                    verbose: int = 0, **overrides):
    """MaskablePPO.load with hyperparameter overrides (learning_rate, ent_coef, ...). SB3 applies them before
    _setup_model, so learning_rate reaches the lr schedule that train() applies to the optimizer every update."""
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(path, env=env, device=device, tensorboard_log=tensorboard_log, verbose=verbose, **overrides)
    if freeze:
        freeze_trunk(model.policy)
    return model


def policy_kwargs_of(args) -> dict:
    """SB3 policy_kwargs from the run09 flags; empty for the recipes before run09 (SB3 defaults)."""
    kw: dict = {}
    if args.net_arch:
        kw["net_arch"] = dict(pi=list(args.net_arch), vf=list(args.net_arch))
    if args.activation == "relu":
        import torch
        kw["activation_fn"] = torch.nn.ReLU
    if args.menu_init is not None:
        if not (args.scored_menu or args.honest_menu):
            raise SystemExit("--menu-init needs a scored-menu recipe (--scored-menu or --honest-menu)")
        kw["menu_w_init"] = float(args.menu_init)
    kw.update({k: True for f, k in V31_OPTIONS.items() if hasattr(args, f)})
    return kw


def obs_version(args) -> str:
    """shop09: the run's obs version. `--obs-version` defaults to argparse.SUPPRESS, so a run that does not pass it has
    no `obs_version` in `vars(args)` and its manifest stays byte-for-byte as before (v1 by absence)."""
    return getattr(args, "obs_version", "v1")


def check_resume_teacher(p, args, old_manifest: dict) -> None:
    """shop12 (Sol plan r1 finding 4): a recovery keeps the first launch's teacher exactly (labels digest, coef, steps,
    batch) or its absence; refused before anything is written."""
    first = (old_manifest.get("teacher") or [None])[0]
    has = hasattr(args, "teacher_labels")
    if first is None and not has:
        return
    if first is None or not has:
        p.error("--resume: the teacher flags must match the first launch (present in both or in neither)")
    import lh_teacher
    now = {"digest": lh_teacher.labels_digest(args.teacher_labels), **teacher_settings(args)}
    bad = {k: (first[k], now[k]) for k in now if first[k] != now[k]}
    if teacher_target(first) != getattr(args, "teacher_target", "v1"):        # shop18: the target is pinned too
        bad["target"] = (teacher_target(first), getattr(args, "teacher_target", "v1"))
    if bad:
        p.error(f"--resume: teacher settings differ from the first launch: {bad}")


def teacher_target(entry: dict) -> str:
    """shop18: a manifest teacher entry's target; an entry without one (shop12, or no --teacher-target) is v1."""
    return entry.get("target", "v1")


def teacher_settings(args) -> dict:
    import lh_teacher
    return {"coef": getattr(args, "teacher_coef", lh_teacher.DEFAULT_COEF), "steps": getattr(args, "teacher_steps", lh_teacher.DEFAULT_STEPS),
            "batch": getattr(args, "teacher_batch", lh_teacher.DEFAULT_BATCH)}


def check_resume_obs_version(p, args, old_manifest: dict) -> None:
    """shop09: a --resume keeps the obs version the run was launched with (v1 by absence from the first manifest)."""
    was = (old_manifest.get("args") or {}).get("obs_version", "v1")
    if was != obs_version(args):
        p.error(f"--resume: the run was launched with obs version {was}; pass --obs-version {was} (now {obs_version(args)})")


NATIVE_ENV_ARGS = (("reward", "reward_mode"), ("shop_visit_cap", "shop_visit_cap"))   # v3 flag -> NativeVecEnv argument


def native_vec_env(args, prefix: str, cls=None, **extra):
    """--native: the training vector (`native_vec_env.NativeVecEnv`, or `cls`), `obs_version` forwarded (v1 passes
    nothing new); --reward and --shop-visit-cap only when given, refused when this NativeVecEnv lacks the argument."""
    import inspect

    from native_vec_env import NativeVecEnv
    kw = {} if obs_version(args) == "v1" else {"obs_version": obs_version(args)}
    params = inspect.signature(NativeVecEnv.__init__).parameters
    for flag, name in NATIVE_ENV_ARGS:
        if hasattr(args, flag):
            if name not in params:
                raise SystemExit(f"--{flag.replace('_', '-')}: this NativeVecEnv has no {name} argument (build plan S0 "
                                 "not in this checkout); refusing rather than ignoring it")
            kw[name] = getattr(args, flag)
    if hand_cap(args) != 8:                        # v3.1: only when not 8, so every earlier call is unchanged
        if "hand_cap" not in params:
            raise SystemExit("--hand-cap: this NativeVecEnv has no hand_cap argument (v3.1 Track N not in this "
                             "checkout); refusing rather than ignoring it")
        kw["hand_cap"] = hand_cap(args)
    return (cls or NativeVecEnv)([f"{prefix}{i}" for i in range(args.n_envs)], honest_menu=True, discard_menu=args.discard_menu,
                        actions=args.actions, max_steps=args.max_steps, discard_draws=args.discard_draws,
                        threads=args.native_threads or min(args.n_envs, 4), shop_actions=args.shop_actions,
                        shop_swaps=args.shop_swaps, **kw, **extra)


def native_provenance(args) -> dict:
    """--native: what the env ran on: the balatro_native module (its file sha256), the repository commit and the tree
    hash of native/ it was built from (and whether native/ has local changes), and the jackdaw source commit the crate
    is pinned to (cb107f4 = v0.2.3 + score API 597d581, native/fetch_jackdaw.sh)."""
    import hashlib
    import subprocess

    import balatro_native as bn
    from balatro_native import _native
    run = lambda *cmd: subprocess.run(cmd, capture_output=True, text=True).stdout.strip()  # noqa: E731
    prov = {"route": "native", "module_version": bn.__version__, "module_sha256": hashlib.sha256(Path(_native.__file__).read_bytes()).hexdigest(),
            "repo_commit": run("git", "rev-parse", "HEAD") or None, "native_tree": run("git", "rev-parse", "HEAD:native") or None,
            "native_dirty": bool(run("git", "status", "--porcelain", "native")), "jackdaw_source_commit": bn.JACKDAW_SHA,
            "threads": args.native_threads or min(args.n_envs, 4)}
    if obs_version(args) != "v1":                  # shop09 plan 5: versions in identity only for v2 (v1 by absence)
        import public_view as pv                   # the v2 digest binds the Python and native v2 sources (plan 5)
        if not (hasattr(_native, "OBS_V2_VERSION") and int(_native.S9_SEED) == pv.S9_SEED):
            raise SystemExit("--obs-version v2: the balatro_native module has no obs v2 (rebuild it from this commit)")
        prov.update(obs_version=obs_version(args), obs_v2_version=int(_native.OBS_V2_VERSION), s9_seed=int(_native.S9_SEED),
                    v2_digest=pv.digest())
        if obs_version(args) == "v3":              # v3 build plan: the native v3 implementation's version
            if not hasattr(_native, "OBS_V3_VERSION"):
                raise SystemExit("--obs-version v3: the balatro_native module has no obs v3 (rebuild it from this commit)")
            prov["obs_v3_version"] = int(_native.OBS_V3_VERSION)
    return prov


def run_manifest(args) -> dict:
    """What this run was made with, next to the model (training-process audit, 19 Oct 2026): the flags,
    the git and jackdaw commits, and the things that change the trajectory without being flags: device,
    torch threads, the VecEnv kind, the enumeration cache, torch version and platform. Earlier runs
    wrote this only with --shop."""
    import os
    import platform
    import subprocess

    import torch

    from balatro_wrappers import engine_provenance
    from reevaluate import jackdaw_commit
    run = lambda *cmd: subprocess.run(cmd, capture_output=True, text=True).stdout.strip()  # noqa: E731
    m = {"args": vars(args), "git_commit": run("git", "rev-parse", "HEAD"),
         "scripts_dirty": bool(run("git", "status", "--porcelain", "scripts")), "jackdaw_commit": jackdaw_commit(), "engine": engine_provenance(),
         "device": args.device, "torch_threads": args.torch_threads or torch.get_num_threads(),
         "vec_env": "NativeVecEnv" if getattr(args, "native", False) else ("SubprocVecEnv" if args.subproc else "DummyVecEnv"),
         "fast_enum": os.environ.get("BALATRO_FAST_ENUM", "1") not in ("", "0"),
         "torch": torch.__version__, "python": platform.python_version(), "platform": platform.platform()}
    import balatro_wrappers as bw                      # shop05: the crash guard version the env applies
    m["bell_guard"] = bw.BELL_GUARD_VERSION if bw.BELL_GUARD else 0
    if getattr(args, "native", False):                # the native route applies the module's own guard
        import balatro_native as bn
        m["bell_guard"] = int(getattr(bn, "BELL_GUARD_VERSION", 0))
    if getattr(args, "native", False):                # the native route: crate commit and jackdaw source, not the wheel
        m["engine"] = native_provenance(args)
    if args.shop != "none":                            # pin the training shop on disk next to the model
        from dataclasses import asdict

        import scripted_shop as ss
        m.update(shop_arm=args.shop, shop_thresholds=asdict(ss.ARM_THRESHOLDS[args.shop]), n_hands=ss.N_HANDS)
    return m


def main() -> None:
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.callbacks import CheckpointCallback
    from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

    p = build_parser()
    args = p.parse_args()
    check_args(p, args)

    out = output_dir(args)  # runs/jackdaw_<version>/<name>/: --resume needs it, a new run or --init-from refuses it

    # Wrapped (default): our reward + idle masking; jackdaw's own reward is ignored.
    # Raw: jackdaw's env untouched, with its shaped (or sparse) reward.
    if args.torch_threads:
        import torch
        torch.set_num_threads(args.torch_threads)
    if args.discard_menu:
        args.honest_menu = True
    bundle = None
    schedule_change = None                         # --resume-new-schedule: the manifest row written once the run starts
    first = out / "manifest.json"
    was_policy = (json.loads(first.read_text()).get("args") or {}).get("policy") if args.resume and first.exists() else None
    if was_policy in V3_POLICIES and not is_v3(args):
        p.error(f"--resume: the run was launched with --policy {was_policy}; resume it with the first launch's flags")
    if is_v3(args):
        import v3_train as v3t
        sched = v3t.schedules_of(args)
        if args.resume:                            # refused before the env is built or anything is written
            if not (out / "manifest.json").exists():
                p.error(f"--resume of a --policy v3 run needs its first manifest {out / 'manifest.json'}")
            man = json.loads((out / "manifest.json").read_text())
            check_resume_v3(p, args, man)
            bundle = v3t.load_bundle(args.resume)
            new_sched, want = getattr(args, "resume_new_schedule", False), sched.config()
            last = (man.get("schedule_changes") or [None])[-1]   # the run's last recorded schedule change, if any
            # What this command changes the run away from: the checkpoint's schedules, or the recorded schedule when
            # the checkpoint is from before the change (a rewind). None when the command changes neither of them, so
            # schedule_changes[-1]["to"] is always the schedule the accepted launch trains.
            was = next((s for s in (bundle["schedules"], last["to"] if last else None) if s is not None and s != want), None)
            if was is not None:
                if not new_sched:
                    why = (f"the bundle's schedules {bundle['schedules']} are not this command's {want}"
                           if bundle["schedules"] != want else
                           f"the run's schedule changed at step {last['at_step']} to {last['to']}, which is not this "
                           f"command's {want}, and this checkpoint is from before that change")
                    p.error(f"--resume: {why}; --resume-new-schedule continues under this command's schedule on purpose")
                import shlex
                from datetime import datetime, timezone
                schedule_change = {"at_step": int(bundle["num_timesteps"]), "checkpoint": str(args.resume),
                                   "from": was, "to": want, "command": shlex.join(sys.argv),
                                   "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
                print(f"--resume-new-schedule at step {schedule_change['at_step']}: "
                      + ", ".join(f"{k} {was[k]} -> {v}" for k, v in want.items() if was[k] != v))
            elif new_sched and last is None:
                p.error(f"--resume-new-schedule: this command's schedules {want} are already the "
                        "checkpoint's; drop the flag to resume the run unchanged")
            elif new_sched:                            # a restart of a changed run on its own argument list
                print(f"--resume-new-schedule: {want} is already the run's schedule, recorded at step "
                      f"{last['at_step']}; continuing unchanged")
    fns = [make_env(i, not args.no_shaping, args.max_steps, wrapped=not args.raw, full_combos=not args.legacy_encoding, hand_features=args.hand_features,
                    scored_menu=args.scored_menu, honest_menu=args.honest_menu, shop=args.shop, shop_pool=args.shop_pool,
                    discard_menu=args.discard_menu, discard_draws=args.discard_draws, actions=args.actions,
                    seed_prefix=deal_prefix(args), shop_actions=args.shop_actions)
           for i in range(args.n_envs)]
    if args.shop_actions and args.shop != "none":
        p.error("--shop-actions is for a policy that plays its own shop; --shop C takes the shop phases")
    if args.shop_pool and not args.subproc:
        p.error("--shop-pool needs --subproc (one pool per env worker)")
    layer = None
    if args.native:                                # the whole env in Rust (build.md); fns above are never called
        if is_v3(args):                            # every move of the live games recorded, below the joker layer
            env = native_vec_env(args, deal_prefix(args), cls=v3t.RecordingNativeVecEnv, deal_log=out / "deals.jsonl")
        else:
            env = native_vec_env(args, deal_prefix(args))
        if args.spectral_nudge or args.pack_rules:
            import spectral_layer as sl
            env = layer = sl.SpectralLayer(env, nudge_p=args.spectral_nudge, pack_rules=args.pack_rules,
                                           train_seed=args.seed, log_path=out / "spectral_layer.jsonl")
            if args.resume:                        # the nudge counters of the checkpoint, before the first draw
                sl.load_sidecar(layer, args.resume)
        if args.am_rule:                           # per-visit counters only: a recovery restarts episodes, no sidecar
            import shop_search_rule as sr
            env = sr.SearchLayer(env)
        if args.shop_swaps:                        # per-visit counters only: a recovery restarts episodes, no sidecar
            import shop_swap_rule as ssr
            env = ssr.SwapLayer(env)
        if hasattr(args, "late_starts"):            # shop13: late-game starts by replay (scripts/late_starts.py)
            import late_starts as ls
            env = ls.LateStartLayer(env, args.late_starts, getattr(args, "late_frac", 0.5), args.seed,
                                    out / "late_starts.jsonl", env_flags=ls.env_flags_of(args))
        if hasattr(args, "joker_layer"):            # shop26 Stage C: AO1 in training (per-episode counters, no sidecar)
            import joker_order_layer as jol
            env = joker = jol.JokerOrderLayer(env, args.joker_layer, out / "joker_layer.jsonl",
                                              exposure=not is_v3(args))   # v3: no copier-exposure decode (build_plan 2.8)
        if getattr(args, "norm_reward", False):    # v3: return normalisation outside AO1 (build plan 2.7)
            from stable_baselines3.common.vec_env import VecNormalize
            env = VecNormalize(env, norm_obs=False, norm_reward=True, clip_reward=V3_CLIP_REWARD, gamma=args.gamma)
    elif args.subproc:
        preload_forkserver()                       # SB3 picks forkserver where available (Linux and macOS)
        env = nondaemon_subproc_vec_env(fns) if args.shop_pool else SubprocVecEnv(fns)
    else:
        env = DummyVecEnv(fns)
    manifest = run_manifest(args)
    if layer is not None:
        import spectral_layer as sl
        manifest["spectral_layer"] = {**layer.config(), "module_sha256": zip_sha256(Path(sl.__file__))}
    if args.am_rule:
        import shop_search_rule as sr
        manifest["search_layer"] = {**sr.CONFIG, "module_sha256": zip_sha256(Path(sr.__file__))}
    if args.shop_swaps:
        from balatro_native import _native as bn      # the swap constants live in the extension (not re-exported)
        import shop_swap_rule as ssr
        manifest["swap_layer"] = {**ssr.CONFIG, "module_sha256": zip_sha256(Path(ssr.__file__)),
                                  "native_swap_rule_version": int(bn.SWAP_RULE_VERSION), "native_max_index": int(bn.SWAP_MAX_INDEX)}
    if hasattr(args, "late_starts"):
        manifest["late_starts"] = env.config()
    if hasattr(args, "joker_layer"):
        manifest["joker_layer"] = joker.config()
    if is_v3(args):
        policy_modules = sorted({"v3_policy", V3_POLICIES[args.policy][0]})   # v31_policy builds on v3_policy
        rollout = args.n_envs * args.n_steps
        ckpt_updates = getattr(args, "ckpt_updates", max(1, MILESTONE // rollout))
        manifest["v3"] = {"policy": V3_POLICIES[args.policy][1], "schedules": sched.config(), "rollout": rollout, "ckpt_updates": ckpt_updates,
                          "norm_reward": ({"clip_reward": V3_CLIP_REWARD, "gamma": args.gamma}
                                          if getattr(args, "norm_reward", False) else None),
                          "bundle_version": v3t.BUNDLE_VERSION,
                          "module_sha256": {m.__name__: zip_sha256(Path(m.__file__))
                                            for m in (*map(importlib.import_module, policy_modules), v3t)}}
    old_manifest = None
    if args.resume and (out / "manifest.json").exists():
        old_manifest = json.loads((out / "manifest.json").read_text())   # kept: a recovery appends, never overwrites
        check_resume_obs_version(p, args, old_manifest)
        check_resume_teacher(p, args, old_manifest)
        check_resume_deal_seed(p, args, old_manifest)
        check_resume_reseed(p, args, old_manifest)
        check_resume_joker_layer(p, args, old_manifest)
    if args.init_from:
        manifest["init_from"] = {"path": args.init_from, "sha256": zip_sha256(args.init_from)}
    if args.shop != "none" and not manifest["git_commit"]:
        p.error("--shop runs must be launched from the repository (the manifest pins the git commit)")
    if old_manifest is None:
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))

    start = args.resume or args.init_from
    if start:
        overrides = {k: v for k, v in (("learning_rate", args.resume_lr), ("ent_coef", args.resume_ent_coef)) if v is not None}
        if reseeded(args):                         # shop19: load's _setup_model seeds from this, not the zip's seed
            overrides["seed"] = args.seed
        model = load_for_resume(start, env, device=args.device, freeze=args.freeze_trunk, tensorboard_log=str(out / "tb"),
                                verbose=1, **overrides)
        remaining = args.timesteps - model.num_timesteps
        manifest["effective"] = {"learning_rate": model.lr_schedule(1.0), "ent_coef": model.ent_coef, "freeze_trunk": args.freeze_trunk,
                                 "trainable": [n for n, q in model.policy.named_parameters() if q.requires_grad]}
        if is_v3(args):
            if bundle is not None:                 # the live games, VecNormalize, the joker layer, _last_obs
                v3t.restore(model, bundle)
            v3t.base_of(env)._reset_seeds()        # load's set_random_seed queued numeric deals (VecEnv.seed)
            v3t.apply_schedules(model, sched)
            manifest["effective"]["v3"] = check_effective_v3(model, args, sched)
        if reseeded(args):
            if model.seed != args.seed:
                raise SystemExit(f"--reseed: the loaded model's seed is {model.seed}, not --seed {args.seed}")
            manifest["effective"]["seed"] = model.seed
        if args.init_from:
            manifest["milestone_anchor"] = model.num_timesteps
        if old_manifest is not None:              # crash recovery: the first launch's record stays; this one is appended
            manifest["checkpoint"] = {"path": args.resume, "sha256": zip_sha256(args.resume), "num_timesteps": model.num_timesteps}
            old_manifest.setdefault("recoveries", []).append(manifest)
            manifest = old_manifest
            if schedule_change is not None:       # --resume-new-schedule: where the run's schedule changed, and to what
                manifest.setdefault("schedule_changes", []).append(schedule_change)
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        print(f"{'resuming' if args.resume else 'warm start'} from {start} at {model.num_timesteps} steps; {remaining} to go; lr {model.lr_schedule(1.0)}, "
              f"ent {model.ent_coef}, frozen trunk {args.freeze_trunk}")
    else:
        policy = "MultiInputPolicy"
        if is_v3(args):
            policy = v3_policy_class(args)
        elif args.scored_menu or args.honest_menu:
            from scored_menu import ScoredMenuPolicy
            policy = ScoredMenuPolicy
        model = MaskablePPO(
            policy,
            env,
            n_steps=args.n_steps,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            ent_coef=args.ent_coef,
            gamma=args.gamma,
            n_epochs=args.n_epochs,
            seed=args.seed,
            verbose=1,
            tensorboard_log=str(out / "tb"),
            device=args.device,
            policy_kwargs=policy_kwargs_of(args) or None,
            **({"gae_lambda": args.gae_lambda} if hasattr(args, "gae_lambda") else {}),
        )
        remaining = args.timesteps
        if is_v3(args):
            v3t.base_of(env)._reset_seeds()        # the first deal of env i is <prefix>i_0, never str(seed + i)
            v3t.apply_schedules(model, sched)
            manifest["effective"] = {"v3": check_effective_v3(model, args, sched)}
            (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    if hasattr(args, "teacher_labels"):                  # shop12: the imitation step after every PPO update
        import lh_teacher
        ts = teacher_settings(args)
        teach = lh_teacher.attach(model, args.teacher_labels, ts["coef"], ts["steps"], ts["batch"], args.seed, out / "teacher.jsonl",
                                  target=getattr(args, "teacher_target", None))
        first = (manifest.get("teacher") or [None])[0]
        if first is not None and (any(first[k] != teach[k] for k in ("digest", "coef", "steps", "batch"))
                                  or teacher_target(first) != teacher_target(teach)):
            raise SystemExit(f"--teacher-*: a recovery must use the first launch's labels and settings ({first}), not {teach}")
        if args.resume and first is None:
            raise SystemExit("--teacher-labels on --resume of a run that trained without a teacher")
        manifest.setdefault("teacher", []).append({**teach, "at": int(model.num_timesteps)})
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        print(f"teacher: {teach['n_train']} training labels, {teach['n_heldout']} held out, digest {teach['digest'][:12]}")
    elif manifest.get("teacher"):
        raise SystemExit("this run trained with a teacher: a recovery needs the same --teacher-* flags")
    if manifest.get("shop_teacher"):                     # shop26 OT: --resume is refused, so this is a recovery attempt
        raise SystemExit("this run trained with the shop teacher: an OT lane restarts from its parent, never resumes")
    if hasattr(args, "shop_teacher"):                    # the bank is checked (pins, floors, every label) before learn
        import shop_teacher
        manifest["shop_teacher"] = shop_teacher.attach(model, args.shop_teacher, args.shop_teacher_lineage, args.seed,
                                                       out / "shop_teacher.jsonl")
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        print(f"shop teacher: {manifest['shop_teacher']['n_labels']} labels of {args.shop_teacher_lineage}, "
              f"updates 1-{shop_teacher.LAST_UPDATE}, bank {manifest['shop_teacher']['sha256']['fit'][:12]}")
    callbacks = [
        stats_callback(dead_end_log=out / "dead_ends.jsonl"),
    ]
    import os
    if hasattr(args, "joker_layer"):                         # each env's first deal, after learn()'s first reset
        callbacks.append(jol.first_deals_callback(joker, out / "manifest.json"))
    if os.environ.get(DEAL_LOG_ENV):                         # shop19 smoke only: the deals played, beside the run
        callbacks.append(deal_log_callback(out / "deal_names.txt", int(os.environ[DEAL_LOG_ENV])))
    anchor = manifest.get("milestone_anchor")                # set by --init-from, kept through recoveries
    ledger = out.name if hasattr(args, "joker_layer") else None   # shop26 Stage C: artifacts.jsonl (record_artifact)

    def ledger_bundle(t: int) -> None:
        if ledger is not None:
            for ext in (v3t.BUNDLE_SUFFIX, ".zip"):
                record_artifact(out, f"ckpt/ppo_{t}_steps{ext}", ledger)

    if is_v3(args):                                          # update-boundary saves only (build plan 2.7)
        from datetime import datetime
        deadline = v3t.stop_deadline(args.stop_at, datetime.now()) if hasattr(args, "stop_at") else None
        callbacks.insert(0, v3t.boundary_callback(out / "ckpt", sched, ckpt_updates, rollout, deadline, ledger_bundle))
    else:
        callbacks.append(milestone_callback(out / "ckpt", anchor, layer=layer, ledger=ledger) if anchor is not None else
                         CheckpointCallback(save_freq=max(50_000 // args.n_envs, 1), save_path=str(out / "ckpt"), name_prefix="ppo"))
    if getattr(args, "keep_ckpt", 0):                        # opt-in retention, after the save of the same step
        import re
        interval = (ckpt_updates * rollout if is_v3(args) else
                    MILESTONE if anchor is not None else max(50_000 // args.n_envs, 1) * args.n_envs)
        sources = [r.get("checkpoint", {}).get("path") or "" for r in manifest.get("recoveries", [])] + [args.resume or ""]
        protect = {int(m.group(1)) for x in sources if (m := re.search(r"ppo_(\d+)_steps\.zip$", x))}
        callbacks.append(ckpt_prune_callback(out / "ckpt", args.keep_ckpt, getattr(args, "keep_ckpt_every", 1_000_000),
                                             anchor or 0, interval, sidecar=anchor is not None,
                                             keep_at=tuple(getattr(args, "keep_ckpt_at", ())), protect=protect))
    if bundle is not None:                                   # last: building and loading drew from them
        v3t.restore_rng(model, bundle)
    stop_at_boundary = v3t.StopAtBoundary if is_v3(args) else ()   # () catches nothing
    t0 = time.perf_counter()
    try:
        try:
            model.learn(total_timesteps=remaining, callback=callbacks, tb_log_name="ppo", reset_num_timesteps=not start)
        except stop_at_boundary as stop:       # --stop-at: the bundle of this boundary is written; no final.zip
            print(f"--stop-at {args.stop_at}: stopped at the update boundary {stop.args[0]}; resume from "
                  f"{out / 'ckpt' / f'ppo_{stop.args[0]}_steps.zip'}")
            return
        dt = time.perf_counter() - t0
        if is_v3(args):                                      # the boundary after the last update
            last = out / "ckpt" / f"ppo_{model.num_timesteps}_steps"
            if not last.with_name(last.name + ".zip").exists():
                v3t.save_bundle(model, last, sched)
                ledger_bundle(model.num_timesteps)
        save_final(model, out, layer, ledger)
    finally:
        # ends the workers and their hand pools, also after a crash: non-daemon workers would
        # otherwise keep a crashed run alive with no progress (run08 review, A1)
        try:
            env.close()
        except Exception:                            # a dead worker breaks close(): do not wait on the rest
            for proc in getattr(env, "processes", []):
                if proc.is_alive():
                    proc.terminate()
    print(f"done: {remaining} steps in {dt/60:.1f} min ({remaining/dt:.0f} steps/s incl. training); model at {out/'final.zip'}")


if __name__ == "__main__":
    main()
