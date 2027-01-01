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
# SB3 / torch are imported inside the functions that use them (the env workers re-import this file as __mp_main__).

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402


def make_env(index: int, reward_shaping: bool, max_steps: int, wrapped: bool, full_combos: bool = True, hand_features: bool = False,
             scored_menu: bool = False, honest_menu: bool = False, discard_menu: bool = False,
             discard_draws: int = 6, actions: int = 500, seed_prefix: str = "TRAIN", shop_actions: bool = False):
    # Each worker needs its own seed_prefix, otherwise all workers play identical runs. run10 (audit item 9):
    # --seed-in-prefix puts the training seed in it too, so different seeds are dealt different games.
    def _init():
        base = make_base_env(max_steps=max_steps, seed_prefix=f"{seed_prefix}{index}",
                             reward_shaping=reward_shaping, full_combos=full_combos, actions=actions)
        if not wrapped:
            return base
        env = RunWrapper(base, max_agent_steps=None)
        if hand_features or scored_menu or honest_menu:
            from hand_features import HandSummaryWrapper
            env = HandSummaryWrapper(env, scored_menu=scored_menu or honest_menu, honest=honest_menu, discard_menu=discard_menu,
                                     discard_draws=discard_draws)
        if shop_actions:                         # shop02 smoke: obs["shop_actions"] for a ShopHeadPolicy (evaluate.make_env's order)
            from rust_shop_view import ShopActionsWrapper   # 0.2.3: rows from the step's snapshot (first-campaign plan 3a)
            env = ShopActionsWrapper(env)
        return env

    return _init


SHOP_KEYS = ("shop/visits", "shop/scripted_steps", "shop/fallbacks", "run/skips", "run/blind_choices", "run/sells", "run/agent_steps")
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
# v3 (night-1 gate A6, build plan 2.2 and 2.4): states left without a shop reference, subsampled tables, forced shop exits
SHOP_KEYS += ("shop/ref_overflow", "table/subsampled", "run/forced_exits")
# ... and the two that must stay 0 as per-process totals (Astra r2 B3; a 200-episode mean can hide one event)
GATE_TOTAL_KEYS = {"shop/ref_overflow": "balatro/ref_overflow_total", "table/subsampled": "balatro/subsampled_total",
                   "hand/ref_overflow": "balatro/hand_ref_overflow_total",
                   "move/ref_overflow": "balatro/move_ref_overflow_total",
                   "hand_move/ref_overflow": "balatro/hand_move_ref_overflow_total"}
SHOP_KEYS += ("move/moves", "move/undos", "move/cap_hits")
SHOP_KEYS += ("tarot/uses", "tarot/pack_uses", "tarot/held_uses", "tarot/death_uses", "tarot/death_reorders", "tarot/target_steps")
SHOP_KEYS += ("hand_move/moves", "hand_move/undos", "hand_move/cap_hits",
              "hand_move/plays_after_move", "hand_move/play_order_changed",
              "hand_move/held_order_changed", "hand_move/score_improved_plays")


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



def stats_callback(window: int = 200, dead_end_log: Path | None = None, diag_interval: int = 0):
    """BalatroStatsCallback, built here so SB3 is imported only when training (see the import note)."""
    from stable_baselines3.common.callbacks import BaseCallback

    from v3_callbacks import rollout_callback

    @rollout_callback
    class BalatroStatsCallback(BaseCallback):
        """Log jackdaw's episode-end info (ante reached, rounds beaten, won) to TensorBoard."""

        def __init__(self, window: int = 200, dead_end_log: Path | None = None, diag_interval: int = 0):
            super().__init__()
            self.antes: deque[int] = deque(maxlen=window)
            self.rounds: deque[int] = deque(maxlen=window)
            self.wins: deque[int] = deque(maxlen=window)
            self.sells_per_game: deque[int] = deque(maxlen=window)
            self.episodes = 0
            self.dead_ends = 0
            self.truncations = 0                       # episodes cut by the step cap; r_truncation (0) instead of r_loss since wrapper note 8
            self.dead_end_log = dead_end_log
            self.diag_interval = int(diag_interval)
            self._rollout_count = 0
            # v3 gate A6 (Astra r2 B3): per-process totals, so one event is never lost to the 200-episode window
            self.gate_totals: dict[str, int] = {}
            self.shop: dict[str, deque] = {k: deque(maxlen=window) for k in SHOP_KEYS}
            self.action_shares: dict[str, deque] = {k: deque(maxlen=window) for k in ACTION_SHARE_TYPES}
            self._t0 = time.perf_counter()
            self._t0_steps = 0
            self._last = (self._t0, 0)                 # (time, num_timesteps) at the previous rollout end

        def _on_training_start(self) -> None:
            # the per-process cumulative counters start at 0 here, written at the start step, so the stop rules see a
            # truncation in the first rollout and a restarted process even when its first count is not a drop
            # (shop02_checks.increase; first Rust campaign, Sol code review r1 finding 5)
            self._t0 = time.perf_counter()
            self._t0_steps = int(self.num_timesteps)
            self._last = (self._t0, self._t0_steps)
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
                    if counts is not None:
                        self.sells_per_game.append(int(counts.get("SellJoker", 0)))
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
            self.logger.record("time/steps_per_second", (self.num_timesteps - self._t0_steps) / max(elapsed, 1e-9))
            now, (t_prev, n_prev) = time.perf_counter(), self._last
            if self.num_timesteps > n_prev and n_prev > self._t0_steps:
                self.logger.record("time/steps_per_second_window", (self.num_timesteps - n_prev) / max(now - t_prev, 1e-9))
            self._last = (now, self.num_timesteps)
            for k, total in self.gate_totals.items():
                self.logger.record(GATE_TOTAL_KEYS[k], total)
            self._rollout_count += 1
            if self.diag_interval > 0 and (self._rollout_count % self.diag_interval == 0):
                import v3_train as v3t
                for dk, dv in v3t.phase_diagnostics(self.model.policy, self.model.rollout_buffer).items():
                    self.logger.record(dk, dv)
            if not self.antes:
                return
            self.logger.record("balatro/mean_ante_reached", float(np.mean(self.antes)))
            self.logger.record("balatro/max_ante_reached", int(np.max(self.antes)))
            self.logger.record("balatro/mean_rounds_beaten", float(np.mean(self.rounds)))
            self.logger.record("balatro/win_rate", float(np.mean(self.wins)))
            if self.sells_per_game:
                self.logger.record("balatro/sells_per_game", float(np.mean(self.sells_per_game)))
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

    return BalatroStatsCallback(window, dead_end_log, diag_interval)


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
DEFAULT_KEEP_EVERY = 1_000_000


HEALTH_HISTORY = 12                  # updates kept in each milestone sidecar (shop03's update-health rule)
ARTIFACT_LEDGER = "artifacts.jsonl"


def record_artifact(run_dir: Path, rel: str, run: str, sha256: str | None = None) -> None:
    """shop26 Stage C (Sol code review r3 finding 2): one line {"run", "file", "sha256"} appended to the run folder's
    artifacts.jsonl, and flushed to disk, as soon as the trainer has written `rel` (a milestone zip, its sidecar,
    final.zip, the teacher log). The lane and the evaluation admission (shop26_stage_c.lane_copy) check every artifact
    they read against these lines, so a file put in the folder after its save is refused, also before lane_done."""
    import os
    line = json.dumps({"run": run, "file": rel, "sha256": sha256 or zip_sha256(run_dir / rel)}, sort_keys=True)
    with open(run_dir / ARTIFACT_LEDGER, "a+b") as f:
        f.seek(0, os.SEEK_END)
        if f.tell() > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")
        f.write((line + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def milestone_callback(save_dir: Path, anchor: int, every: int = MILESTONE, ledger: str | None = None):
    """Checkpoints at the campaign's milestones anchor + k * every, named by the milestone, whatever the env count
    (a warm start's anchor is the start zip's counter, 1,001,472 for shop02). SB3's CheckpointCallback saves every
    floor(every / n_envs) calls, so with 3, 6 or 7 envs its names drift off the milestones (first Rust campaign, Sol code
    review r1 finding 1). The save happens at the first step at or past the milestone; the sidecar
    ppo_<milestone>_steps.json is written after the zip and holds the actual counter and the last HEALTH_HISTORY updates
    finished before the save: [n_updates, num_timesteps, approx_kl, clip_fraction], read from SB3's logger when the next
    rollout starts (train() records them there; TensorBoard only gets them one rollout later). A recovery reloads the
    history of the checkpoint it resumes, so no update is lost at the boundary (Sol r2 finding 2). With `ledger` (the run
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


def save_final(model, out: Path, ledger: str | None = None) -> None:
    """final.zip; with `ledger` (the run name), it enters artifacts.jsonl (`record_artifact`)."""
    if ledger is None:
        model.save(str(out / "final"))
    else:
        import v3_train as v3t
        record_artifact(out, "final.zip", ledger, v3t.save_zip(model, out / "final.zip"))


def crosses_milestone(previous: int | None, step: int, every: int, anchor: int, at: tuple) -> bool:
    """Periodic milestones are relative to the original start. Named steps are absolute."""
    if any((previous is None or previous < t) and t <= step for t in at):
        return True
    start = anchor if previous is None else max(anchor, previous)
    return every > 0 and (step - anchor) // every > (start - anchor) // every


class V3CheckpointPlan:
    """Retention sets the save schedule only when enabled with a positive interval and no explicit --ckpt-updates."""

    def __init__(self, args, rollout: int):
        self.rollout = rollout
        self.first = max(1, MILESTONE // rollout)
        self.every = getattr(args, "keep_ckpt_every", DEFAULT_KEEP_EVERY)
        self.at = tuple(getattr(args, "keep_ckpt_at", ()))
        aligned = getattr(args, "keep_ckpt", 0) and self.every > 0
        self.updates = getattr(args, "ckpt_updates", None if aligned else self.first)

    def due(self, t: int, anchor: int, prev_t: int | None = None,
            env_t: int | None = None, prev_env_t: int | None = None) -> bool:
        prev = (t - self.rollout) if prev_t is None else prev_t
        if self.updates is not None:
            cur_e = t if env_t is None else env_t
            prev_e = (cur_e - self.rollout) if prev_env_t is None else prev_env_t
            return crosses_milestone(prev_e, cur_e, self.updates * self.rollout, 0, ())
        # Keep the early recovery used by the No-AO smoke. Resume never moves the original anchor.
        early = anchor + self.first * self.rollout
        return (crosses_milestone(prev, t, 0, anchor, (early,))
                or crosses_milestone(prev, t, self.every, anchor, self.at))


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
    previous = None
    for step in done:
        if crosses_milestone(previous, step, keep_every, anchor, keep_at):
            keep.add(step)
        previous = step
    return [s for s in done if s not in keep]


def ckpt_complete(zip_path: Path, sidecar: bool, ledger: dict[str, str] | None = None) -> bool:
    """A save is complete when its zip reads back whole and holds system_info.txt, the member SB3's
    save_to_zip_file writes last (an interrupted save can close the archive with valid CRCs but missing members,
    Sol review r2 finding 1), and, with `sidecar` (the milestone callback, which writes it last), its .json parses."""
    import hashlib
    import io
    import zipfile
    try:
        # A cut v3 save may have two complete files but only one ledger row. It cannot replace a recovery.
        source = zip_path
        if ledger is not None:
            bundle = zip_path.with_suffix(".resume.pkl")
            if ledger.get(f"ckpt/{bundle.name}") != zip_sha256(bundle):
                return False
            data = zip_path.read_bytes()
            if ledger.get(f"ckpt/{zip_path.name}") != hashlib.sha256(data).hexdigest():
                return False
            source = io.BytesIO(data)
        with zipfile.ZipFile(source) as z:
            if "system_info.txt" not in z.namelist() or z.testzip() is not None:
                return False
        if sidecar:
            json.loads(zip_path.with_suffix(".json").read_text())
        return True
    except (OSError, ValueError, zipfile.BadZipFile):
        return False


def ckpt_prune_callback(save_dir: Path, keep_latest: int, keep_every: int, anchor: int, interval: int,
                        sidecar: bool, keep_at: tuple = (), protect: set[int] = frozenset(), require_bundle: bool = False):
    """Runs after the checkpoint callback: removes the saves ckpt_to_prune names. A removed save's files go in the
    order .json, .layer.json, .resume.pkl (v3), .zip, so a half-removed save never looks complete."""
    import re

    from stable_baselines3.common.callbacks import BaseCallback
    pat = re.compile(r"ppo_(\d+)_steps\.zip$")

    from v3_callbacks import rollout_callback

    @rollout_callback
    class PruneCheckpoints(BaseCallback):
        last = -interval                                # scan the folder twice per save interval, not every step
        checked: dict = {}                              # step -> complete, so each zip is read back once

        def _on_step(self) -> bool:
            if self.num_timesteps - self.last < interval // 2 or not save_dir.exists():
                return True
            self.last = self.num_timesteps
            saves = [int(m.group(1)) for f in save_dir.iterdir() if (m := pat.match(f.name))]
            ledger = None
            if require_bundle:
                # If every save would be kept, an incomplete one cannot make another expendable.
                if not ckpt_to_prune(saves, set(saves), keep_latest, keep_every, anchor, keep_at, protect):
                    return True
                run = save_dir.parent
                try:
                    rows = (run / ARTIFACT_LEDGER).read_text().splitlines()
                except OSError:
                    return True  # Preserve every recovery if the ledger is missing.
                ledger = {}
                for row in rows:
                    try:
                        r = json.loads(row)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and r.get("run") == run.name and "file" in r and "sha256" in r:
                        ledger[r["file"]] = r["sha256"]
            for st in saves:
                if not self.checked.get(st):
                    self.checked[st] = ckpt_complete(save_dir / f"ppo_{st}_steps.zip", sidecar, ledger)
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
    p.add_argument("--shop", default="none", choices=["none", "C"], help="retired in the AO cut (18 Dec 2026) and refused; kept so recorded manifests parse. run08: scripted shop C acts in the shop phases during training (scripts/shop_in_loop.py)")
    p.add_argument("--shop-pool", type=int, default=0, help="retired in the AO cut (18 Dec 2026) and refused; kept so recorded manifests parse. helper processes per env for the shop's sampled hands (hand_pool.py; bit-identical); needs --subproc")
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
    p.add_argument("--fork-from", default=argparse.SUPPRESS, help="v3 paired fork: create a NEW run folder restoring a parent v3 checkpoint "
                   "and its .resume.pkl bundle (weights, optimizer, VecNormalize, live games, RNG, step counter), allowing ONLY the entropy "
                   "schedule flags to change while verifying every other flag, LR continuity, and parent ledger sha256")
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
    # shop04 (notes/decisions/shop04_plan.md): the Spectral layer; retired in the AO cut (18 Dec 2026), refused by check_args
    p.add_argument("--spectral-nudge", type=float, default=0.0, help="shop04s: share of training games in which every "
                   "affordable Spectral pack is opened for the agent (0: off); needs --native")
    p.add_argument("--pack-rules", action="store_true", help="shop04s: The Soul from any pack and Black Hole from a "
                   "Celestial pack are taken when legal; needs --native")
    # shop05 (notes/decisions/shop05_plan.md section 2): the AM search rule; retired in the AO cut, refused by check_args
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
    # shop12: LH v2 labels as an auxiliary imitation loss; retired in the AO cut (18 Dec 2026), refused by check_args.
    p.add_argument("--teacher-labels", nargs="+", default=argparse.SUPPRESS, help="shop12: label folders from lh_teacher.py record")
    p.add_argument("--teacher-coef", type=float, default=argparse.SUPPRESS, help="shop12: weight of the imitation loss (default 1.0)")
    p.add_argument("--teacher-steps", type=int, default=argparse.SUPPRESS, help="shop12: imitation steps per PPO update (default 1)")
    p.add_argument("--teacher-batch", type=int, default=argparse.SUPPRESS, help="shop12: labels per imitation step (default 256)")
    p.add_argument("--teacher-target", choices=("v1", "v2"), default=argparse.SUPPRESS,
                   help="shop18: the imitation target, v2 = exact slots the network can see (lh_teacher.teacher_nll_v2); "
                   "absent = v1 (shop12's loss, and the manifest stays shop12's)")
    # shop26 Stage C arm OT: the copier teacher; retired in the AO cut (18 Dec 2026), refused by check_args.
    # Absent from args unless given (plain manifests and the plain trainer unchanged).
    p.add_argument("--shop-teacher", default=argparse.SUPPRESS, metavar="OUT_ROOT", help="shop26 OT: the Stage B out root "
                   "holding KkAO2_{tranche,rest}/side (read-only); the bank is checked against its pins before training")
    p.add_argument("--shop-teacher-lineage", choices=("s1", "s2", "s3"), default=argparse.SUPPRESS,
                   help="shop26 OT: the parent's lineage, whose fitting labels the teacher uses")
    # shop13 (scripts/late_starts.py): late-game training starts by deterministic replay of a bank of Ante 4+ states of
    # training-only deals; never a reward term. Absent from args unless given (plain manifests and the plain trainer unchanged).
    p.add_argument("--late-starts", default=argparse.SUPPRESS, help="shop13: bank folder from late_starts.py record (needs --native, v2/v3)")
    p.add_argument("--late-frac", type=float, default=argparse.SUPPRESS, help="shop13: share of training games started late (default 0.5)")
    p.add_argument("--late-cycle", action="store_true", default=argparse.SUPPRESS, help="C3: deterministically cycle late-start bank across long from-scratch runs")
    # shop19 (notes/decisions/rust_port/shop19_plan.md section 2): the training-deal stream apart from --seed. Absent from
    # args unless given, so every earlier manifest and argument list is unchanged.
    p.add_argument("--deal-seed", type=int, default=argparse.SUPPRESS, help="shop19: with --seed-in-prefix, deal prefix "
                   "TRAIN<deal-seed>x<worker> instead of TRAIN<seed>x<worker> (absent: --seed's)")
    # shop19 (Sol plan r1): MaskablePPO.load restores the zip's own `seed` and seeds torch, numpy and the vector env from
    # it, so --seed never reached a continued model. --reseed makes the load use --seed instead. Absent from args unless
    # given (legacy argument lists, manifests and trajectories unchanged).
    p.add_argument("--reseed", action="store_true", default=argparse.SUPPRESS, help="shop19: with --init-from/--resume, "
                   "seed the loaded model (torch, numpy, the vector env) from --seed, not from the zip's saved seed")
    # shop26 Stage C to A2: the scripted AO joker reorder at shop exits. Retired on 16 Dec 2026 (owner: no scripts in
    # the game); check_args refuses it. Kept as an option so the old runs' recorded command lines still parse.
    p.add_argument("--joker-layer", choices=("ao1", "record"), default=argparse.SUPPRESS, help="retired 16 Dec 2026 "
                   "(the scripted AO joker reorder); refused")
    # v3.0 (notes/decisions/v3/build_plan.md 2.7). Absent from args unless given, so every earlier manifest and argument
    # list is unchanged.
    p.add_argument("--policy", choices=tuple(V3_POLICIES), default=argparse.SUPPRESS, help="v3: V3Policy (scripts/v3_policy.py); "
                   "v31: V31Policy (scripts/v31_policy.py, v3.1 build plan 3); either from scratch, with update-boundary "
                   "resume bundles (scripts/v3_train.py) and the fail-loud checks")
    p.add_argument("--hand-cap", type=int, choices=(8, 32), default=argparse.SUPPRESS, help="v3.1: hand rows of obs v3 "
                   "(32 adds hand_refs; --policy v31 needs 32, --policy v3 takes 8). Absent = 8, and the manifest "
                   "stays as before")
    p.add_argument("--joker-moves", action="store_true", default=argparse.SUPPRESS, help="arm J: 3-step network-learned "
                   "joker reordering (Move -> From -> To) with Rule (d) guard, zero scripted play (obs v3 + --policy v3)")
    p.add_argument("--tarot-steps", action="store_true", default=argparse.SUPPRESS, help="arm T: two-step Tarot/Spectral "
                   "targeting in packs and hand play, shop_head scoring for held consumables, ordered Death (obs v3 + --policy v3)")
    p.add_argument("--hand-moves", action="store_true", default=argparse.SUPPRESS, help="MoveCard: 3-step network-learned "
                   "hand card reordering (MoveCard -> From -> To) with Rule (d) guard, zero scripted play (obs v3 + --policy v3)")
    p.add_argument("--hmove-anchor", action="store_true", default=argparse.SUPPRESS,
                   help="v3 --hand-moves: anchor top-level MoveCard entry logit to lse_real across legal real actions")
    p.add_argument("--hmove-init-bias", type=float, default=argparse.SUPPRESS,
                   help="v3 --hand-moves: initial scalar bias for hmove_out (absent: -4.0 with --hmove-anchor, else 0.0)")
    p.add_argument("--jmove-anchor", action="store_true", default=argparse.SUPPRESS,
                   help="v3 --joker-moves: anchor top-level MoveJoker entry logit to lse_real across legal real actions")
    p.add_argument("--jmove-init-bias", type=float, default=argparse.SUPPRESS,
                   help="v3 --joker-moves: initial scalar bias for move_out (absent: -3.0 with --jmove-anchor, else 0.0)")
    p.add_argument("--move-prior-coef", type=float, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: Reverse-KL weight kappa >= 0 on legal top-level move gate (absent: 0.0 = off)")
    p.add_argument("--move-prior-mode", choices=("two_sided", "floor"), default=argparse.SUPPRESS,
                   help="v3 move exploration prior mode: 'two_sided' (default, symmetric Reverse-KL) or 'floor' (one-sided floor, zero gradient above pi_0, repeat brake kept)")
    p.add_argument("--move-prior-schedule", choices=V3_LR_KINDS, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: anneal --move-prior-coef to --move-prior-final over --move-prior-schedule-steps / --schedule-steps (absent: constant)")
    p.add_argument("--move-prior-final", type=float, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: final weight kappa >= 0 for non-constant --move-prior-schedule")
    p.add_argument("--move-prior-schedule-steps", type=int, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: optional separate step horizon for --move-prior-schedule (absent: uses --schedule-steps)")
    p.add_argument("--jm-prior", type=float, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: target MoveJoker first-entry prob in [0, 0.5) (absent: 0.010 when prior on)")
    p.add_argument("--hm-prior", type=float, default=argparse.SUPPRESS,
                   help="v3 move exploration prior: target MoveCard first-entry prob in [0, 0.5) (absent: 0.005 when prior on)")
    p.add_argument("--sell-prior-coef", type=float, default=argparse.SUPPRESS,
                   help="v3 shop sell exploration floor: one-sided Reverse-KL weight kappa >= 0 on full-board top-level shop SellJoker (absent: 0.0 = off)")
    p.add_argument("--sell-prior", type=float, default=argparse.SUPPRESS,
                   help="v3 shop sell exploration floor: target full-board shop SellJoker conditional prob pi_0 in (0, 0.5) (absent: 0.02 when --sell-prior-coef > 0)")
    p.add_argument("--sell-prior-schedule", choices=V3_LR_KINDS, default=argparse.SUPPRESS,
                   help="v3 shop sell exploration floor: anneal --sell-prior-coef to --sell-prior-final over --sell-prior-schedule-steps / --schedule-steps (absent: constant)")
    p.add_argument("--sell-prior-final", type=float, default=argparse.SUPPRESS,
                   help="v3 shop sell exploration floor: final weight kappa >= 0 for non-constant --sell-prior-schedule")
    p.add_argument("--sell-prior-schedule-steps", type=int, default=argparse.SUPPRESS,
                   help="v3 shop sell exploration floor: optional separate step horizon for --sell-prior-schedule (absent: uses --schedule-steps)")
    p.add_argument("--move-phase-bias", action="store_true", default=argparse.SUPPRESS,
                   help="v3 --joker-moves/--hand-moves: add 4-float phase-indexed entry bias (Blind/Hand/Shop/Pack)")
    p.add_argument("--slot-center", action="store_true", default=argparse.SUPPRESS,
                   help="v3: zero-mean center slot_head outputs across valid Play/Discard slots (< 436)")
    p.add_argument("--compact-actor", action="store_true", default=argparse.SUPPRESS,
                   help="v3: strip MENU_KEYS from V3ActorExtractor and add positional held-joker key_emb (8x8) to actor & critic")
    p.add_argument("--copier-facts", action="store_true", default=argparse.SUPPRESS,
                   help="v3: show shop and move rows what Blueprint and Brainstorm would copy (v3_copier.py); facts only, "
                        "zero at the start, needs --joker-moves --tarot-steps --compact-actor")
    p.add_argument("--slot-act", choices=("tanh", "softsign", "leaky_relu", "hardtanh", "silu"), default=argparse.SUPPRESS,
                   help="v3: hidden activation of slot_head (tanh, softsign, leaky_relu, hardtanh, silu; absent: tanh)")
    p.add_argument("--trunk-width", type=int, choices=(128, 256), default=argparse.SUPPRESS,
                   help="v3: actor and critic trunk width for the 2-layer SiLU MLP (128 or 256; absent: 128)")
    p.add_argument("--head-width", type=int, choices=(64, 128), default=argparse.SUPPRESS,
                   help="v3: hidden width of slot_head, shop_head, move_head, and critic vf_shop_row (64 or 128; absent: 64)")
    p.add_argument("--jm-substep-gamma", type=float, default=argparse.SUPPRESS,
                   help="v3 --joker-moves: GAE gamma on move sub-steps in (0, 1] (absent: 1.0)")
    p.add_argument("--jm-substep-lambda", type=float, default=argparse.SUPPRESS,
                   help="v3 --joker-moves: GAE lambda on move sub-steps in (0, 1] (absent: 1.0)")
    p.add_argument("--jm-ent-move", type=float, default=argparse.SUPPRESS,
                   help="v3 --joker-moves: decoupled MoveJoker entropy tax coefficient >= 0 (absent: equals ent_coef)")
    p.add_argument("--log-interval", type=int, default=argparse.SUPPRESS,
                   help="rollouts between SB3 stdout/TensorBoard dumps (absent: 10 for --policy v3/v31, 1 for legacy)")
    p.add_argument("--gae-lambda", type=float, default=argparse.SUPPRESS, help="GAE lambda (absent: SB3's 0.95)")
    p.add_argument("--lr-schedule", choices=V3_LR_KINDS, default=argparse.SUPPRESS, help="v3: --lr to --lr-final over "
                   "--schedule-steps, keyed on num_timesteps (absent: constant)")
    p.add_argument("--lr-final", type=float, default=argparse.SUPPRESS)
    p.add_argument("--ent-schedule", choices=V3_ENT_KINDS, default=argparse.SUPPRESS, help="v3: --ent-coef to "
                   "--ent-final over --schedule-steps, or 'piecewise' with --ent-knots (absent: constant)")
    p.add_argument("--ent-final", type=float, default=argparse.SUPPRESS)
    p.add_argument("--ent-knots", default=argparse.SUPPRESS, metavar="STEP:VAL,...", help="v3: comma-separated "
                   "piecewise-linear entropy schedule knots (e.g. '0:0.030,50000000:0.0175,200000000:0.005'); "
                   "requires --ent-schedule piecewise")
    p.add_argument("--schedule-steps", type=int, default=argparse.SUPPRESS, help="v3: the planned total the schedules "
                   "run over, the same on every nightly resume")
    p.add_argument("--ent-schedule-steps", type=int, default=argparse.SUPPRESS, help="v3: optional separate step "
                   "horizon for --ent-schedule (absent: uses --schedule-steps)")
    p.add_argument("--norm-reward", action="store_true", default=argparse.SUPPRESS, help="v3: VecNormalize(norm_obs="
                   "False, norm_reward=True, clip_reward=10, gamma=--gamma)")
    p.add_argument("--reward", choices=("legacy", "v3"), default=argparse.SUPPRESS, help="build plan 2.5: the native "
                   "reward mode (needs --native and a module with reward_mode)")
    p.add_argument("--shop-visit-cap", type=int, default=argparse.SUPPRESS, help="build plan 2.4: agent actions per "
                   "shop visit before only the exit is legal (needs --native and a module with shop_visit_cap)")
    p.add_argument("--stop-at", default=argparse.SUPPRESS, metavar="HH:MM", help="v3: at the first update boundary "
                   "after this local time, write the resume bundle and exit 0")
    p.add_argument("--ckpt-updates", type=int, default=argparse.SUPPRESS, help="v3: write a checkpoint and its resume "
                   f"bundle every N updates. The default is {MILESTONE:,} steps rounded down to updates (at least 1). "
                   "With --keep-ckpt and a positive --keep-ckpt-every, the default saves once at that first boundary "
                   "and on the first update to reach each retention milestone.")
    return p


V3_LR_KINDS, V3_ENT_KINDS = ("constant", "linear", "cosine"), ("constant", "linear", "piecewise")
V3_CLIP_REWARD = 10.0
V3_ONLY = ("lr_schedule", "lr_final", "ent_schedule", "ent_final", "ent_knots", "schedule_steps", "ent_schedule_steps",
           "fork_from", "norm_reward", "stop_at", "ckpt_updates",
           "hand_cap", "joker_moves", "tarot_steps", "hand_moves", "jmove_anchor", "jmove_init_bias", "hmove_anchor", "hmove_init_bias",
           "move_prior_coef", "move_prior_mode", "move_prior_schedule", "move_prior_final", "move_prior_schedule_steps",
           "jm_prior", "hm_prior", "sell_prior_coef", "sell_prior", "sell_prior_schedule", "sell_prior_final", "sell_prior_schedule_steps",
           "move_phase_bias", "slot_center", "compact_actor", "copier_facts",
           "slot_act", "trunk_width", "head_width",
           "jm_substep_gamma", "jm_substep_lambda", "jm_ent_move")
# --policy -> (module, class, hand_cap): the two v3-family policies and the obs v3 hand rows each reads
V3_POLICIES = {"v3": ("v3_policy", "V3Policy", 8), "v31": ("v31_policy", "V31Policy", 32)}
RETIRED_TEACHER = ("teacher_labels", "teacher_coef", "teacher_steps", "teacher_batch", "teacher_target")
V3_REFUSED = ("raw", "legacy_encoding", "hand_features", "scored_menu", "shop_swaps", "am_rule", "pack_rules", "freeze_trunk",
              "teacher_labels", "shop_teacher")
# a --resume of a v3 run may change only these; every other flag must equal the first launch's (build plan 2.7)
V3_RESUME_VARYING = frozenset({"timesteps", "resume", "init_from", "fork_from", "stop_at", "torch_threads", "native_threads",
                               "keep_ckpt", "keep_ckpt_every", "keep_ckpt_at", "ckpt_updates", "log_interval"})
# a --fork-from of a v3 run may additionally change ONLY the run name and entropy schedule flags
V3_FORK_VARYING = frozenset({"run_name", "ent_schedule", "ent_final", "ent_schedule_steps", "ent_knots", "ent_coef", "jm_ent_move",
                             "move_prior_coef", "move_prior_mode", "move_prior_schedule", "move_prior_final", "move_prior_schedule_steps",
                             "jm_prior", "hm_prior", "sell_prior_coef", "sell_prior",
                             "sell_prior_schedule", "sell_prior_final", "sell_prior_schedule_steps"})


def is_v3(args) -> bool:
    """--policy v3 or v31: the v3 trainer (bundles, schedules, resume and effective checks)."""
    return getattr(args, "policy", None) in V3_POLICIES


def hand_cap(args) -> int:
    return getattr(args, "hand_cap", 8)


def joker_moves_on(args) -> bool:
    return bool(getattr(args, "joker_moves", False))


def tarot_steps_on(args) -> bool:
    return bool(getattr(args, "tarot_steps", False))


def hand_moves_on(args) -> bool:
    return bool(getattr(args, "hand_moves", False))


def jmove_anchor_on(args) -> bool:
    return bool(getattr(args, "jmove_anchor", False))


def jmove_init_bias_val(args) -> float:
    if hasattr(args, "jmove_init_bias"):
        return float(args.jmove_init_bias)
    return -3.0 if jmove_anchor_on(args) else 0.0


def hmove_anchor_on(args) -> bool:
    return bool(getattr(args, "hmove_anchor", False))


def hmove_init_bias_val(args) -> float:
    if hasattr(args, "hmove_init_bias"):
        return float(args.hmove_init_bias)
    return -4.0 if hmove_anchor_on(args) else 0.0


def move_phase_bias_on(args) -> bool:
    return bool(getattr(args, "move_phase_bias", False))


def slot_center_on(args) -> bool:
    return bool(getattr(args, "slot_center", False))


def compact_actor_on(args) -> bool:
    return bool(getattr(args, "compact_actor", False))


def copier_facts_on(args) -> bool:
    return bool(getattr(args, "copier_facts", False))


def move_prior_coef_val(args) -> float:
    return float(getattr(args, "move_prior_coef", 0.0))


def move_prior_mode_val(args) -> str:
    return str(getattr(args, "move_prior_mode", "two_sided"))


def jm_prior_val(args) -> float:
    if move_prior_coef_val(args) <= 0.0:
        return 0.0
    if hasattr(args, "jm_prior"):
        return float(args.jm_prior)
    return 0.010 if joker_moves_on(args) else 0.0


def hm_prior_val(args) -> float:
    if move_prior_coef_val(args) <= 0.0:
        return 0.0
    if hasattr(args, "hm_prior"):
        return float(args.hm_prior)
    return 0.005 if hand_moves_on(args) else 0.0


def sell_prior_coef_val(args) -> float:
    return float(getattr(args, "sell_prior_coef", 0.0))


def sell_prior_val(args) -> float:
    if sell_prior_coef_val(args) <= 0.0:
        return 0.0
    if hasattr(args, "sell_prior"):
        return float(args.sell_prior)
    return 0.02


def jm_substep_gamma(args) -> float:
    return float(getattr(args, "jm_substep_gamma", 1.0))


def jm_substep_lambda(args) -> float:
    return float(getattr(args, "jm_substep_lambda", 1.0))


def v3_policy_class(args):
    module, name, _ = V3_POLICIES[args.policy]
    return getattr(importlib.import_module(module), name)


def check_v3_args(p, args) -> None:
    """v3.0: the flags the recipe needs, the combinations it refuses, the divisibility check."""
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
    if joker_moves_on(args) and (obs_version(args) != "v3" or args.policy != "v3"):
        p.error("--joker-moves needs --obs-version v3 and --policy v3")
    if tarot_steps_on(args) and (obs_version(args) != "v3" or args.policy != "v3"):
        p.error("--tarot-steps needs --obs-version v3 and --policy v3")
    if hand_moves_on(args) and (obs_version(args) != "v3" or args.policy != "v3"):
        p.error("--hand-moves needs --obs-version v3 and --policy v3")
    if (jmove_anchor_on(args) or hasattr(args, "jmove_init_bias")) and not joker_moves_on(args):
        p.error("--jmove-anchor and --jmove-init-bias require --joker-moves")
    if hasattr(args, "jmove_init_bias"):
        import math as _m
        if not _m.isfinite(float(args.jmove_init_bias)):
            p.error("--jmove-init-bias must be finite")
    if (hmove_anchor_on(args) or hasattr(args, "hmove_init_bias")) and not hand_moves_on(args):
        p.error("--hmove-anchor and --hmove-init-bias require --hand-moves")
    if hasattr(args, "hmove_init_bias"):
        import math as _m
        if not _m.isfinite(float(args.hmove_init_bias)):
            p.error("--hmove-init-bias must be finite")
    if (hasattr(args, "jm_substep_gamma") or hasattr(args, "jm_substep_lambda")) and not (joker_moves_on(args) or hand_moves_on(args)):
        p.error("--jm-substep-gamma and --jm-substep-lambda require --joker-moves or --hand-moves")
    if hasattr(args, "jm_ent_move") and not (joker_moves_on(args) or hand_moves_on(args)):
        p.error("--jm-ent-move requires --joker-moves or --hand-moves")
    if move_phase_bias_on(args) and not (joker_moves_on(args) or hand_moves_on(args)):
        p.error("--move-phase-bias requires --joker-moves or --hand-moves")
    if slot_center_on(args) and args.policy != "v3":
        p.error(f"--slot-center is only supported with --policy v3 (not --policy {args.policy})")
    if compact_actor_on(args) and args.policy != "v3":
        p.error(f"--compact-actor is only supported with --policy v3 (not --policy {args.policy})")
    if copier_facts_on(args) and not (args.policy == "v3" and joker_moves_on(args) and tarot_steps_on(args) and compact_actor_on(args)):
        p.error("--copier-facts requires --policy v3 --joker-moves --tarot-steps --compact-actor")
    if (
        hasattr(args, "move_prior_coef")
        or hasattr(args, "move_prior_mode")
        or hasattr(args, "move_prior_schedule")
        or hasattr(args, "move_prior_final")
        or hasattr(args, "move_prior_schedule_steps")
        or hasattr(args, "jm_prior")
        or hasattr(args, "hm_prior")
    ) and not (joker_moves_on(args) or hand_moves_on(args)):
        p.error("--move-prior-* / --jm-prior / --hm-prior require --joker-moves or --hand-moves")
    import math
    if hasattr(args, "move_prior_coef"):
        if not (math.isfinite(float(args.move_prior_coef)) and float(args.move_prior_coef) >= 0.0):
            p.error("--move-prior-coef must be finite and >= 0")
    if (
        hasattr(args, "move_prior_mode")
        or hasattr(args, "move_prior_schedule")
        or hasattr(args, "move_prior_final")
        or hasattr(args, "move_prior_schedule_steps")
        or hasattr(args, "jm_prior")
        or hasattr(args, "hm_prior")
    ) and move_prior_coef_val(args) <= 0.0:
        p.error("--move-prior-mode / --move-prior-schedule / --move-prior-final / --move-prior-schedule-steps / --jm-prior / --hm-prior require --move-prior-coef > 0")
    mp_kind = getattr(args, "move_prior_schedule", "constant")
    if hasattr(args, "move_prior_final"):
        if not (math.isfinite(float(args.move_prior_final)) and float(args.move_prior_final) >= 0.0):
            p.error("--move-prior-final must be finite and >= 0")
    if (mp_kind != "constant") != hasattr(args, "move_prior_final"):
        p.error("--move-prior-final goes with a non-constant --move-prior-schedule (and only then)")
    if hasattr(args, "move_prior_schedule_steps"):
        if mp_kind == "constant":
            p.error("--move-prior-schedule-steps goes with a non-constant --move-prior-schedule")
        if args.move_prior_schedule_steps <= 0:
            p.error("--move-prior-schedule-steps must be > 0")
    if mp_kind != "constant":
        mp_horizon = getattr(args, "move_prior_schedule_steps", getattr(args, "schedule_steps", 0))
        if mp_horizon <= 0:
            p.error(f"--move-prior-schedule {mp_kind} needs --move-prior-schedule-steps > 0 or --schedule-steps > 0")
    if move_prior_coef_val(args) > 0.0:
        jp = jm_prior_val(args)
        hp = hm_prior_val(args)
        if not (math.isfinite(jp) and 0.0 <= jp < 0.5):
            p.error(f"--jm-prior must be finite in [0, 0.5), got {jp}")
        if not (math.isfinite(hp) and 0.0 <= hp < 0.5):
            p.error(f"--hm-prior must be finite in [0, 0.5), got {hp}")
        if jp + hp >= 0.5:
            p.error(f"--jm-prior ({jp}) + --hm-prior ({hp}) must be < 0.5")
        if hasattr(args, "jm_prior") and not joker_moves_on(args):
            p.error("--jm-prior requires --joker-moves")
        if hasattr(args, "hm_prior") and not hand_moves_on(args):
            p.error("--hm-prior requires --hand-moves")
    if hasattr(args, "sell_prior_coef"):
        if not (math.isfinite(float(args.sell_prior_coef)) and float(args.sell_prior_coef) >= 0.0):
            p.error("--sell-prior-coef must be finite and >= 0")
    if (
        hasattr(args, "sell_prior")
        or hasattr(args, "sell_prior_schedule")
        or hasattr(args, "sell_prior_final")
        or hasattr(args, "sell_prior_schedule_steps")
    ) and sell_prior_coef_val(args) <= 0.0:
        p.error("--sell-prior / --sell-prior-schedule / --sell-prior-final / --sell-prior-schedule-steps require --sell-prior-coef > 0")
    sp_kind = getattr(args, "sell_prior_schedule", "constant")
    if hasattr(args, "sell_prior_final"):
        if not (math.isfinite(float(args.sell_prior_final)) and float(args.sell_prior_final) >= 0.0):
            p.error("--sell-prior-final must be finite and >= 0")
    if (sp_kind != "constant") != hasattr(args, "sell_prior_final"):
        p.error("--sell-prior-final goes with a non-constant --sell-prior-schedule (and only then)")
    if hasattr(args, "sell_prior_schedule_steps"):
        if sp_kind == "constant":
            p.error("--sell-prior-schedule-steps goes with a non-constant --sell-prior-schedule")
        if args.sell_prior_schedule_steps <= 0:
            p.error("--sell-prior-schedule-steps must be > 0")
    if sp_kind != "constant":
        sp_horizon = getattr(args, "sell_prior_schedule_steps", getattr(args, "schedule_steps", 0))
        if sp_horizon <= 0:
            p.error(f"--sell-prior-schedule {sp_kind} needs --sell-prior-schedule-steps > 0 or --schedule-steps > 0")
    if sell_prior_coef_val(args) > 0.0:
        if args.policy != "v3":
            p.error(f"--sell-prior-coef is only supported with --policy v3 (not --policy {args.policy})")
        sp = sell_prior_val(args)
        if not (math.isfinite(sp) and 0.0 < sp < 0.5):
            p.error(f"--sell-prior must be finite in (0, 0.5), got {sp}")
    if not (math.isfinite(float(args.ent_coef)) and float(args.ent_coef) >= 0.0):
        p.error("--ent-coef must be finite and >= 0")
    if hasattr(args, "ent_final") and not (math.isfinite(float(args.ent_final)) and float(args.ent_final) >= 0.0):
        p.error("--ent-final must be finite and >= 0")
    if hasattr(args, "jm_ent_move"):
        if not (math.isfinite(float(args.jm_ent_move)) and float(args.jm_ent_move) >= 0.0):
            p.error("--jm-ent-move must be finite and >= 0")
        if float(args.ent_coef) <= 0.0 or (hasattr(args, "ent_final") and float(args.ent_final) <= 0.0):
            p.error("--jm-ent-move requires finite positive --ent-coef (and --ent-final > 0)")
    if not (math.isfinite(jm_substep_gamma(args)) and 0.0 < jm_substep_gamma(args) <= 1.0):
        p.error("--jm-substep-gamma must be finite in (0, 1]")
    if not (math.isfinite(jm_substep_lambda(args)) and 0.0 < jm_substep_lambda(args) <= 1.0):
        p.error("--jm-substep-lambda must be finite in (0, 1]")
    if hasattr(args, "slot_act") and args.policy != "v3":
        p.error(f"--slot-act is only supported with --policy v3 (not --policy {args.policy})")
    if (hasattr(args, "trunk_width") or hasattr(args, "head_width")) and args.policy != "v3":
        p.error(f"--trunk-width and --head-width are only supported with --policy v3 (not --policy {args.policy})")
    if hasattr(args, "trunk_width") and args.net_arch:
        p.error("--trunk-width cannot be combined with --net-arch")
    if (args.n_envs * args.n_steps) % args.batch_size:
        p.error(f"--policy v3: n_envs x n_steps = {args.n_envs * args.n_steps} is not a multiple of --batch-size "
                f"{args.batch_size} (SB3 would train on a short tail batch)")
    if hasattr(args, "ent_schedule_steps"):
        if getattr(args, "ent_schedule", "constant") != "linear":
            p.error("--ent-schedule-steps goes with a non-constant --ent-schedule (linear only, not piecewise)")
        if args.ent_schedule_steps <= 0:
            p.error("--ent-schedule-steps must be > 0")
    ent_kind = getattr(args, "ent_schedule", "constant")
    knots = None
    if hasattr(args, "ent_knots") and ent_kind != "piecewise":
        p.error("--ent-knots requires --ent-schedule piecewise")
    if ent_kind == "piecewise":
        if not hasattr(args, "ent_knots"):
            p.error("--ent-schedule piecewise requires --ent-knots")
        if hasattr(args, "ent_final"):
            p.error("--ent-final is not used with --ent-schedule piecewise (set the final value in --ent-knots)")
        import v3_train as v3t
        try:
            knots = v3t.parse_ent_knots(args.ent_knots)
        except ValueError as exc:
            p.error(str(exc))
        if knots[0][0] != 0:
            p.error(f"--ent-knots must start at step 0, got {knots[0][0]}")
        if not math.isclose(knots[0][1], float(args.ent_coef), rel_tol=0.0, abs_tol=1e-9):
            p.error(f"--ent-knots step-0 value {knots[0][1]} must equal --ent-coef {args.ent_coef}")
        if hasattr(args, "jm_ent_move") and any(v <= 0.0 for _, v in knots):
            p.error("--jm-ent-move requires all --ent-knots values to be > 0")
    if hasattr(args, "jm_ent_move"):
        if ent_kind == "piecewise":
            min_ent = min(v for _, v in knots)
        elif hasattr(args, "ent_final"):
            min_ent = min(float(args.ent_coef), float(args.ent_final))
        else:
            min_ent = float(args.ent_coef)
        max_scale = float(args.jm_ent_move) / min_ent
        if not (math.isfinite(max_scale) and max_scale <= 1e30):
            p.error(f"--jm-ent-move / min(ent_coef) = {max_scale} overflows safe FP32 scale range (<= 1e30)")
    for kind, final in (("lr_schedule", "lr_final"), ("ent_schedule", "ent_final")):
        if kind == "ent_schedule" and ent_kind == "piecewise":
            continue
        moving = getattr(args, kind, "constant") != "constant"
        if moving != hasattr(args, final):
            p.error(f"--{final.replace('_', '-')} goes with a non-constant --{kind.replace('_', '-')} (and only then)")
        horizon = getattr(args, "ent_schedule_steps", getattr(args, "schedule_steps", 0)) if kind == "ent_schedule" else getattr(args, "schedule_steps", 0)
        if moving and horizon <= 0:
            p.error(f"--{kind.replace('_', '-')} {getattr(args, kind)} needs --schedule-steps > 0")
    if getattr(args, "ckpt_updates", 1) < 1:
        p.error("--ckpt-updates needs N >= 1")
    if hasattr(args, "stop_at"):
        import re
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", args.stop_at):
            p.error(f"--stop-at takes HH:MM (24-hour local time), not {args.stop_at!r}")
    if not 0.0 < getattr(args, "gae_lambda", 0.95) <= 1.0:
        p.error("--gae-lambda is in (0, 1]")


def check_resume_v3(p, args, old_manifest: dict, *, allow_varying=V3_RESUME_VARYING) -> None:
    """v3: every flag the first launch fixed equals this command's (`allow_varying` may differ), and on the native
    route the code it trains on is the first launch's: this checkout's v2 digest (`public_view.digest`, the obs code)
    and the loaded module's `JACKDAW_SHA` equal the first manifest's `engine` block (checkpoint 2 review, Astra:
    v3_eval refuses a copy whose entries disagree, so a resume on other code would cost a night). The module's own
    sha256 is recorded, not compared (decision 2). Refused before the env is built or anything is written."""
    was = old_manifest.get("args") or {}
    now = json.loads(json.dumps(vars(args)))
    bad = {k: (was.get(k), now.get(k)) for k in sorted((set(was) | set(now)) - allow_varying) if was.get(k) != now.get(k)}
    if bad:
        label = "--fork-from" if hasattr(args, "fork_from") else "--resume"
        p.error(f"{label}: flags differ from the first launch (first, now): {bad}")
    if args.native:
        import balatro_native as bn
        import public_view as pv
        eng = old_manifest.get("engine") or {}
        here = {"v2_digest": pv.digest(), "jackdaw_source_commit": bn.JACKDAW_SHA}
        if bad := {k: (eng.get(k), v) for k, v in here.items() if eng.get(k) != v}:
            label = "--fork-from" if hasattr(args, "fork_from") else "--resume"
            p.error(f"{label}: this checkout's code differs from the first launch's (first, now): {bad}; resume on the "
                    f"commit and module the run started on")


def check_resume_jm_ent_mode(p, args, old_manifest: dict) -> None:
    """--joker-moves / --hand-moves: a --resume keeps the entropy bonus and substep discount the run started with."""
    if not (joker_moves_on(args) or hand_moves_on(args)):
        return
    import v3_policy
    old_v3 = old_manifest.get("v3") or {}
    if joker_moves_on(args):
        was = old_v3.get("joker_moves_ent_mode") or ("real" if old_v3.get("joker_moves_ent_mask") else "full")
        if was != v3_policy.JM_ENT_MODE:
            p.error(f"--resume: this run trained with joker-moves entropy mode {was!r}; this code trains with "
                    f"{v3_policy.JM_ENT_MODE!r} (H_eff = (1 - p_M) * H_real). Start a new run, or resume on the commit it "
                    f"started on")
        was_sg = float(old_v3.get("joker_moves_substep_gamma", 1.0))
        was_sl = float(old_v3.get("joker_moves_substep_lambda", 1.0))
        if was_sg != jm_substep_gamma(args) or was_sl != jm_substep_lambda(args):
            p.error(f"--resume: this run trained with substep (gamma, lambda)=({was_sg}, {was_sl}), not "
                    f"({jm_substep_gamma(args)}, {jm_substep_lambda(args)})")
        if not getattr(args, "fork_from", None):
            was_em = old_v3.get("joker_moves_ent_move", None)
            now_em = float(args.jm_ent_move) if hasattr(args, "jm_ent_move") else None
            if was_em != now_em:
                p.error(f"--resume: this run trained with joker_moves_ent_move={was_em!r}, not {now_em!r}")
    if hand_moves_on(args):
        was_hm = old_v3.get("hand_moves_ent_mode")
        if was_hm != v3_policy.JM_ENT_MODE:
            p.error(f"--resume: this run trained with hand-moves entropy mode {was_hm!r}; this code trains with "
                    f"{v3_policy.JM_ENT_MODE!r}")
        was_hsg = float(old_v3.get("hand_moves_substep_gamma", 1.0))
        was_hsl = float(old_v3.get("hand_moves_substep_lambda", 1.0))
        if was_hsg != jm_substep_gamma(args) or was_hsl != jm_substep_lambda(args):
            p.error(f"--resume: this run trained with hand-moves substep (gamma, lambda)=({was_hsg}, {was_hsl}), not "
                    f"({jm_substep_gamma(args)}, {jm_substep_lambda(args)})")


def check_resume_ckpt_in_ledger(p, out: Path, resume: str) -> None:
    """v3 --resume: the zip and its resume bundle must be files this run saved, rows of the run's artifacts.jsonl with
    the same name and sha256. The manifest checks read the --run-name folder's manifest, so without this a checkpoint
    from another run (a Fix A run, or exact vs fast SiLU) would load under the wrong manifest (Astra review, 21 Dec)."""
    import v3_train as v3t
    ledger = out / ARTIFACT_LEDGER
    if not ledger.is_file():
        p.error(f"--resume of a --policy v3 run needs its {ledger}")
    rows = set()
    for line in ledger.read_text().splitlines():      # a torn last line (a save cut by a crash) names no usable file
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("run") == out.name and "file" in r and "sha256" in r:
            rows.add((Path(r["file"]).name, r["sha256"]))
    zp = Path(resume)
    for f in (zp, v3t.bundle_path(zp)):
        if not f.is_file() or (f.name, zip_sha256(f)) not in rows:
            p.error(f"--resume: {f} is not a checkpoint run {out.name} saved (no matching row in {ledger})")


FAST_SILU_FLAGS = (("metal_fast_silu", "BALATRO_METAL_FAST_SILU"), ("amx_fast_silu", "BALATRO_AMX_FAST_SILU"))


def want_fast_silu(p, args, old_v3: dict | None) -> dict[str, bool]:
    """BALATRO_METAL_FAST_SILU / BALATRO_AMX_FAST_SILU ('0' or '1', default 0): the opt-in fast SiLU kernels of the
    --slot-act silu slot head in the Metal trainer and the AMX rollout actor. A new run may set them only with
    --slot-act silu. A --resume must set them as its first manifest recorded them; a manifest without the keys (before
    21 Dec 2026) trained with exact SiLU."""
    import v3_amx
    import v3_metal_train
    env = {"metal_fast_silu": v3_metal_train.metal_fast_silu_enabled(), "amx_fast_silu": v3_amx.amx_fast_silu_enabled()}
    want = {}
    for key, var in FAST_SILU_FLAGS:
        if old_v3 is not None:
            was = bool(old_v3.get(key, False))
            if was != env[key]:
                p.error(f"--resume: this run trained with v3.{key}={was}; {'set' if was else 'unset'} {var}=1 to resume it")
            want[key] = was
        else:
            if env[key] and getattr(args, "slot_act", "tanh") != "silu":
                p.error(f"{var}=1 requires --slot-act silu")
            want[key] = env[key]
    return want


def apply_fast_silu(p, model, manifest: dict, want: dict[str, bool], actual_metal: bool, actual_amx: bool) -> None:
    """Hand the resolved fast-SiLU flags to the Metal trainer and AMX actor and record them in manifest['v3']."""
    have = {"metal_fast_silu": actual_metal, "amx_fast_silu": actual_amx}
    for key, var in FAST_SILU_FLAGS:
        if want[key] and not have[key]:
            backend = "native Metal trainer" if key.startswith("metal") else "AMX rollout actor"
            p.error(f"{var}=1 (v3.{key}) needs the {backend}, which this run does not use")
        setattr(model.policy, f"_balatro_force_{key}", bool(want[key]))
        manifest["v3"][key] = bool(want[key])


def check_effective_v3(model, args, sched) -> dict:
    """v3: what the built or loaded model and env will actually use, against the flags (which a --resume has already
    matched to the first manifest); any difference stops the run. Returns the effective values for the manifest."""
    import v3_train as v3t
    from stable_baselines3.common.vec_env import VecNormalize
    net_arch = importlib.import_module(V3_POLICIES[args.policy][0]).NET_ARCH
    arch = lambda a: {"pi": list(a["pi"]), "vf": list(a["vf"])} if isinstance(a, dict) else {"pi": list(a), "vf": list(a)}  # noqa: E731
    env = model.get_env()
    vn = v3t.layer_of(env, VecNormalize)
    t = int(model.num_timesteps)
    vec, n = v3t.base_of(env)._vec, model.n_envs  # noqa: SLF001 (the native env's own settings, per env)
    have = {"policy": type(model.policy).__name__, "gamma": model.gamma, "gae_lambda": model.gae_lambda,
            "n_steps": model.n_steps, "batch_size": model.batch_size, "n_epochs": model.n_epochs, "n_envs": model.n_envs,
            "learning_rate": model.lr_schedule(1.0), "ent_coef": model.ent_coef, "obs_version": v3t.base_of(env).obs_version,
            "joker_layer": None, "joker_exposure": None,          # the AO layer, retired 16 Dec 2026 (keys kept)
            "net_arch": arch(model.policy.net_arch), "hand_cap": env.observation_space["hand_card"].shape[0],
            "norm_reward": None if vn is None else [vn.norm_obs, vn.norm_reward, vn.clip_reward, vn.gamma],
            "reward_mode": [vec.reward_mode(i) for i in range(n)], "shop_visit_cap": [vec.shop_visit_cap(i) for i in range(n)],
            "max_steps": [int(vec.configured_max_steps(i)) for i in range(n)]}
    if joker_moves_on(args) or getattr(model.policy, "joker_moves", False):
        have["joker_moves"] = [bool(vec.joker_moves(i)) for i in range(n)]
        if jmove_anchor_on(args) or getattr(model.policy, "jmove_anchor", False):
            have["jmove_anchor"] = bool(getattr(model.policy, "jmove_anchor", False))
    if tarot_steps_on(args) or getattr(model.policy, "tarot_steps", False):
        have["tarot_steps"] = [bool(vec.tarot_steps(i)) for i in range(n)]
    if hand_moves_on(args) or getattr(model.policy, "hand_moves", False):
        have["hand_moves"] = [bool(vec.hand_moves(i)) for i in range(n)]
        if hmove_anchor_on(args) or getattr(model.policy, "hmove_anchor", False):
            have["hmove_anchor"] = bool(getattr(model.policy, "hmove_anchor", False))
    want = {"policy": V3_POLICIES[args.policy][1], "gamma": args.gamma, "gae_lambda": getattr(args, "gae_lambda", 0.95),
            "n_steps": args.n_steps, "batch_size": args.batch_size, "n_epochs": args.n_epochs, "n_envs": args.n_envs,
            "learning_rate": sched.lr_at(t), "ent_coef": sched.ent_at(t), "obs_version": obs_version(args),
            "net_arch": arch(policy_kwargs_of(args).get("net_arch", net_arch)), "hand_cap": hand_cap(args),
            "norm_reward": [False, True, V3_CLIP_REWARD, args.gamma] if getattr(args, "norm_reward", False) else None,
            "reward_mode": [getattr(args, "reward", "legacy")] * n, "shop_visit_cap": [getattr(args, "shop_visit_cap", None)] * n,
            "max_steps": [args.max_steps] * n}
    if joker_moves_on(args) or getattr(model.policy, "joker_moves", False):
        want["joker_moves"] = [joker_moves_on(args)] * n
        if jmove_anchor_on(args) or getattr(model.policy, "jmove_anchor", False):
            want["jmove_anchor"] = jmove_anchor_on(args)
    if hand_moves_on(args) or getattr(model.policy, "hand_moves", False):
        want["hand_moves"] = [hand_moves_on(args)] * n
        if hmove_anchor_on(args) or getattr(model.policy, "hmove_anchor", False):
            want["hmove_anchor"] = hmove_anchor_on(args)
    if (joker_moves_on(args) or getattr(model.policy, "joker_moves", False)
            or hand_moves_on(args) or getattr(model.policy, "hand_moves", False)):
        import v3_policy
        have["joker_moves_ent_mode"] = want["joker_moves_ent_mode"] = v3_policy.JM_ENT_MODE
        have["joker_moves_substep_gamma"] = float(getattr(model.rollout_buffer, "substep_gamma", 1.0))
        have["joker_moves_substep_lambda"] = float(getattr(model.rollout_buffer, "substep_lambda", 1.0))
        want["joker_moves_substep_gamma"] = jm_substep_gamma(args)
        want["joker_moves_substep_lambda"] = jm_substep_lambda(args)
        if hasattr(args, "jm_ent_move"):
            have["joker_moves_ent_move_scale"] = float(getattr(model.policy, "_jm_ent_move_scale", 1.0))
            want["joker_moves_ent_move_scale"] = sched.jm_move_scale_at(t)
        if move_prior_coef_val(args) > 0.0 or float(getattr(model.policy, "_move_prior_coef", 0.0)) > 0.0:
            have["move_prior_coef"] = float(getattr(model.policy, "_move_prior_coef", 0.0))
            have["jm_prior"] = float(getattr(model.policy, "_jm_prior", 0.0))
            have["hm_prior"] = float(getattr(model.policy, "_hm_prior", 0.0))
            want["move_prior_coef"] = sched.move_prior_coef_at(t)
            want["jm_prior"] = jm_prior_val(args)
            want["hm_prior"] = hm_prior_val(args)
            if hasattr(args, "move_prior_mode") or str(getattr(model.policy, "_move_prior_mode", "two_sided")) != "two_sided":
                have["move_prior_mode"] = str(getattr(model.policy, "_move_prior_mode", "two_sided"))
                want["move_prior_mode"] = move_prior_mode_val(args)
        if move_phase_bias_on(args) or bool(getattr(model.policy, "use_move_phase_bias", False)):
            have["move_phase_bias"] = bool(getattr(model.policy, "use_move_phase_bias", False))
            want["move_phase_bias"] = move_phase_bias_on(args)
    if sell_prior_coef_val(args) > 0.0 or float(getattr(model.policy, "_sell_prior_coef", 0.0)) > 0.0:
        have["sell_prior_coef"] = float(getattr(model.policy, "_sell_prior_coef", 0.0))
        have["sell_prior"] = float(getattr(model.policy, "_sell_prior", 0.0))
        want["sell_prior_coef"] = sched.sell_prior_coef_at(t)
        want["sell_prior"] = sell_prior_val(args)
    if tarot_steps_on(args) or getattr(model.policy, "tarot_steps", False):
        want["tarot_steps"] = [tarot_steps_on(args)] * n
    if args.policy == "v3":
        import slot_head
        have["slot_act"] = slot_head.slot_act_name(model.policy)
        want["slot_act"] = getattr(args, "slot_act", "tanh")
        if slot_center_on(args) or bool(getattr(model.policy, "slot_center", False)):
            have["slot_center"] = bool(getattr(model.policy, "slot_center", False))
            want["slot_center"] = slot_center_on(args)
        if compact_actor_on(args) or bool(getattr(model.policy, "compact_actor", False)):
            have["compact_actor"] = bool(getattr(model.policy, "compact_actor", False))
            want["compact_actor"] = compact_actor_on(args)
        if copier_facts_on(args) or bool(getattr(model.policy, "copier_facts", False)):
            have["copier_facts"] = bool(getattr(model.policy, "copier_facts", False))
            want["copier_facts"] = copier_facts_on(args)
        if hasattr(args, "head_width") or int(getattr(model.policy, "head_width", 64)) != 64:
            have["head_width"] = int(getattr(model.policy, "head_width", 64))
            want["head_width"] = int(getattr(args, "head_width", 64))
            if int(getattr(model.policy.vf_features_extractor, "vf_row", 64)) != have["head_width"]:
                raise SystemExit(
                    f"--policy v3: critic vf_row {model.policy.vf_features_extractor.vf_row} != head_width {have['head_width']}"
                )
    bad = {k: (want[k], have[k]) for k in want if want[k] != have[k]}
    if bad:
        raise SystemExit(f"--policy {args.policy}: the model or env differs from the flags and manifest (want, have): {bad}")
    return {**have, "num_timesteps": t}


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
    if getattr(args, "log_interval", 1) < 1:
        p.error("--log-interval needs N >= 1")
    if hasattr(args, "deal_seed") and not args.seed_in_prefix:
        p.error("--deal-seed needs --seed-in-prefix (it sets the TRAIN<n>x prefix)")
    if reseeded(args) and not (args.resume or args.init_from):
        p.error("--reseed needs --init-from or --resume (a new model is seeded from --seed already)")
    if hasattr(args, "late_frac") and not hasattr(args, "late_starts"):
        p.error("--late-frac needs --late-starts")
    if hasattr(args, "late_starts"):
        if not args.native or obs_version(args) not in ("v2", "v3"):
            p.error("--late-starts needs --native and --obs-version v2 or v3 (replay is exact only with the S9 table seed)")
        if args.shop_swaps:
            p.error("--late-starts is not combined with the other layers (shop13 changes one thing)")
        if not 0.0 < getattr(args, "late_frac", 0.5) <= 1.0:
            p.error("--late-frac is a probability in (0, 1]")
    if hasattr(args, "joker_layer"):
        p.error("--joker-layer (the scripted AO joker reorder) was retired on 16 Dec 2026: the network orders the jokers "
                "itself")
    if args.native:
        bad = [f for f, on in (("--raw", args.raw), ("--legacy-encoding", args.legacy_encoding), ("--hand-features", args.hand_features),
                                ("--scored-menu", args.scored_menu))
               if on]
        if bad:
            p.error(f"--native ports only the honest-menu recipes; not with {', '.join(bad)}")
        if not (args.honest_menu or args.discard_menu):
            p.error("--native needs --honest-menu or --discard-menu (the run07/run10/shop03 recipes)")
    if args.shop_swaps and not (args.native and args.shop_actions):
        p.error("--shop-swaps needs --native and --shop-actions (the rule and the SWAP column live there)")
    if obs_version(args) in ("v2", "v3") and not args.native:
        p.error(f"--obs-version {obs_version(args)} needs --native (the Python training stack is not wired for it)")
    if (hasattr(args, "reward") or hasattr(args, "shop_visit_cap")) and not args.native:
        p.error("--reward and --shop-visit-cap are native env settings: they need --native")
    if getattr(args, "shop_visit_cap", 1) < 1:
        p.error("--shop-visit-cap needs N >= 1")
    if sum(bool(x) for x in (args.resume, args.init_from, getattr(args, "fork_from", None))) > 1:
        p.error("--resume, --init-from and --fork-from exclude each other")
    if (args.freeze_trunk or args.resume_lr is not None or args.resume_ent_coef is not None) and not (args.resume or args.init_from):
        p.error("--freeze-trunk, --resume-lr and --resume-ent-coef need --resume or --init-from")
    if args.freeze_trunk and not args.shop_actions:
        p.error("--freeze-trunk is for a ShopHeadPolicy model: it needs --shop-actions")
    check_v3_args(p, args)
    retired = [flag for flag, on in (
        ("--shop C", args.shop != "none"), ("--shop-pool", bool(args.shop_pool)), ("--spectral-nudge", bool(args.spectral_nudge)),
        ("--pack-rules", args.pack_rules), ("--am-rule", args.am_rule),
        ("--teacher-*", any(hasattr(args, f) for f in RETIRED_TEACHER)),
        ("--shop-teacher", hasattr(args, "shop_teacher") or hasattr(args, "shop_teacher_lineage"))) if on]
    if retired:
        p.error(f"{', '.join(retired)}: retired in the AO cut (18 Dec 2026) with the scripted shop, the Spectral and AM "
                "layers and the teachers; their modules are gone")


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
                    verbose: int = 0, algo_cls=None, **overrides):
    """MaskablePPO.load (or `algo_cls.load`) with hyperparameter overrides (learning_rate, ent_coef, ...). SB3 applies
    them before _setup_model, so learning_rate reaches the lr schedule that train() applies to the optimizer every update."""
    if algo_cls is None:
        from sb3_contrib import MaskablePPO
        algo_cls = MaskablePPO
    model = algo_cls.load(path, env=env, device=device, tensorboard_log=tensorboard_log, verbose=verbose, **overrides)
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
    if hasattr(args, "slot_act"):
        kw["slot_act"] = args.slot_act
    if hasattr(args, "trunk_width"):
        tw = int(args.trunk_width)
        kw["net_arch"] = [tw, tw]
    if hasattr(args, "head_width"):
        kw["head_width"] = int(args.head_width)
    if jmove_anchor_on(args):
        kw["jmove_anchor"] = True
        kw["jmove_init_bias"] = jmove_init_bias_val(args)
    elif hasattr(args, "jmove_init_bias"):
        kw["jmove_init_bias"] = float(args.jmove_init_bias)
    if hmove_anchor_on(args):
        kw["hmove_anchor"] = True
        kw["hmove_init_bias"] = hmove_init_bias_val(args)
    elif hasattr(args, "hmove_init_bias"):
        kw["hmove_init_bias"] = float(args.hmove_init_bias)
    if move_phase_bias_on(args):
        kw["move_phase_bias"] = True
    if slot_center_on(args):
        kw["slot_center"] = True
    if compact_actor_on(args):
        kw["compact_actor"] = True
    if copier_facts_on(args):
        kw["copier_facts"] = True
    return kw


def obs_version(args) -> str:
    """shop09: the run's obs version. `--obs-version` defaults to argparse.SUPPRESS, so a run that does not pass it has
    no `obs_version` in `vars(args)` and its manifest stays byte-for-byte as before (v1 by absence)."""
    return getattr(args, "obs_version", "v1")


RETIRED_MANIFEST_KEYS = ("shop_arm", "spectral_layer", "search_layer", "teacher", "shop_teacher")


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
    if joker_moves_on(args):
        if "joker_moves" not in params:
            raise SystemExit("--joker-moves: this NativeVecEnv has no joker_moves argument; rebuild native module")
        kw["joker_moves"] = True
    if tarot_steps_on(args):
        if "tarot_steps" not in params:
            raise SystemExit("--tarot-steps: this NativeVecEnv has no tarot_steps argument; rebuild native module")
        kw["tarot_steps"] = True
    if hand_moves_on(args):
        if "hand_moves" not in params:
            raise SystemExit("--hand-moves: this NativeVecEnv has no hand_moves argument; rebuild native module")
        kw["hand_moves"] = True
    return (cls or NativeVecEnv)([f"{prefix}{i}" for i in range(args.n_envs)], honest_menu=True, discard_menu=args.discard_menu,
                        actions=args.actions, max_steps=args.max_steps, discard_draws=args.discard_draws,
                        threads=args.native_threads or min(args.n_envs, 4), shop_actions=args.shop_actions,
                        shop_swaps=args.shop_swaps, **kw, **extra)


def native_provenance(args) -> dict:
    """--native: what the env ran on: the balatro_native module (its file sha256), the repository commit and the tree
    hash of native/ it was built from (and whether native/ has local changes), and the jackdaw source commit the crate
    is pinned to (8a26e59a = v1.3.0 since 17 Dec 2026; cb107f4 = v0.2.3 + score API 597d581 before; native/fetch_jackdaw.sh)."""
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
    return m


def main() -> None:
    import os

    p = build_parser()
    args = p.parse_args()
    check_args(p, args)

    if args.torch_threads:
        os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
        os.environ.setdefault("OMP_NUM_THREADS", "1")

    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.callbacks import CheckpointCallback
    from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

    out = output_dir(args)  # runs/jackdaw_<version>/<name>/: --resume needs it, a new run or --init-from refuses it

    # Wrapped (default): our reward + idle masking; jackdaw's own reward is ignored.
    # Raw: jackdaw's env untouched, with its shaped (or sparse) reward.
    if args.torch_threads:
        import torch
        torch.set_num_threads(args.torch_threads)
    if args.discard_menu:
        args.honest_menu = True
    bundle = None
    first = out / "manifest.json"
    was_policy = (json.loads(first.read_text()).get("args") or {}).get("policy") if args.resume and first.exists() else None
    if was_policy in V3_POLICIES and not is_v3(args):
        p.error(f"--resume: the run was launched with --policy {was_policy}; resume it with the first launch's flags")
    v3_mb = None
    v3_want_mps = False
    v3_want_amx = False
    v3_want_metal = False
    v3_want_metal_fast_tanh = False
    v3_want_metal_na = False
    v3_want_amx_fast_tanh = False
    v3_want_fast_silu = {key: False for key, _ in FAST_SILU_FLAGS}
    v3_resume_manifest = None
    fork_parent_dir = None
    fork_parent_manifest = None
    import v3_metal_train
    metal_na_env = v3_metal_train.metal_na_enabled()
    if metal_na_env and not is_v3(args):
        p.error("BALATRO_METAL_NA=1 requires --policy v3 with the native Metal trainer")
    if is_v3(args):
        import math
        import v3_train as v3t
        import v3_mps
        import v3_amx
        sched = v3t.schedules_of(args)
        if args.resume:                            # refused before the env is built or anything is written
            if not (out / "manifest.json").exists():
                p.error(f"--resume of a --policy v3 run needs its first manifest {out / 'manifest.json'}")
            v3_resume_manifest = json.loads((out / "manifest.json").read_text())
            check_resume_ckpt_in_ledger(p, out, args.resume)
            check_resume_v3(p, args, v3_resume_manifest)
            check_resume_jm_ent_mode(p, args, v3_resume_manifest)
            bundle = v3t.load_bundle(args.resume)
            if bundle["schedules"] != sched.config():
                p.error(f"--resume: the bundle's schedules {bundle['schedules']} are not this command's {sched.config()}")
        elif getattr(args, "fork_from", None):     # paired fork into a new run folder; only entropy schedule may differ
            fk_zip = Path(args.fork_from).resolve()
            fork_parent_dir = fk_zip.parent.parent
            parent_mpath = fork_parent_dir / "manifest.json"
            if not parent_mpath.is_file():
                p.error(f"--fork-from needs the parent run's manifest {parent_mpath}")
            fork_parent_manifest = json.loads(parent_mpath.read_text())
            check_resume_ckpt_in_ledger(p, fork_parent_dir, str(fk_zip))
            check_resume_obs_version(p, args, fork_parent_manifest)
            retired_p = [k for k in RETIRED_MANIFEST_KEYS if fork_parent_manifest.get(k)]
            if retired_p:
                p.error(f"--fork-from: parent run trained with {', '.join(retired_p)}, retired in the AO cut")
            check_resume_deal_seed(p, args, fork_parent_manifest)
            check_resume_reseed(p, args, fork_parent_manifest)
            check_resume_v3(p, args, fork_parent_manifest, allow_varying=V3_RESUME_VARYING | V3_FORK_VARYING)
            check_resume_jm_ent_mode(p, args, fork_parent_manifest)
            bundle = v3t.load_bundle(fk_zip)
            if not math.isclose(sched.lr_at(bundle["num_timesteps"]), float(bundle["lr"]), rel_tol=1e-6, abs_tol=1e-9):
                p.error(f"--fork-from: LR at step {bundle['num_timesteps']} would jump from {bundle['lr']} to "
                        f"{sched.lr_at(bundle['num_timesteps'])}; keep the parent LR schedule identical")
            if args.timesteps <= int(bundle["num_timesteps"]):
                p.error(f"--fork-from: --timesteps {args.timesteps} must exceed checkpoint step {bundle['num_timesteps']}")
            v3_resume_manifest = fork_parent_manifest
        mps_env = os.environ.get("BALATRO_MPS_HYBRID", "1") not in ("", "0", "false", "False")
        amx_env = os.environ.get("BALATRO_AMX_ACTOR", "1") not in ("", "0", "false", "False")
        metal_env = os.environ.get("BALATRO_METAL_TRAIN", "1") not in ("", "0", "false", "False")
        metal_fast_tanh_env = v3_metal_train.metal_fast_tanh_enabled()
        amx_fast_tanh_env = v3_amx.amx_fast_tanh_enabled()
        if v3_resume_manifest is not None:
            old_v3 = v3_resume_manifest.get("v3") or {}
            v3_want_mps = bool(old_v3.get("mps_hybrid", False))
            v3_want_amx = bool(old_v3.get("amx_actor", False))
            v3_want_metal = bool(old_v3.get("metal_train", False))
            v3_want_metal_fast_tanh = bool(old_v3.get("metal_fast_tanh", False))
            v3_want_metal_na = bool(old_v3.get("metal_na", False))
            v3_want_amx_fast_tanh = bool(old_v3.get("amx_fast_tanh", False))
            if v3_want_mps:
                if not mps_env:
                    p.error("--resume: this run trained with v3.mps_hybrid=True; unset BALATRO_MPS_HYBRID=0 to resume it")
                if not v3_mps.mps_hybrid_available():
                    p.error("--resume: this run trained with v3.mps_hybrid=True, which requires MPS with compile_shader")
            if v3_want_amx:
                if not v3_want_mps:
                    p.error("--resume: manifest recorded v3.amx_actor=True without v3.mps_hybrid=True")
                if not amx_env:
                    p.error("--resume: this run trained with v3.amx_actor=True; unset BALATRO_AMX_ACTOR=0 to resume it")
                if not v3_amx.amx_actor_available():
                    p.error("--resume: this run trained with v3.amx_actor=True, which requires Apple Silicon Accelerate AMX")
            if v3_want_metal:
                if not v3_want_mps:
                    p.error("--resume: manifest recorded v3.metal_train=True without v3.mps_hybrid=True")
                if not metal_env:
                    p.error("--resume: this run trained with v3.metal_train=True; unset BALATRO_METAL_TRAIN=0 to resume it")
                if not v3_metal_train.metal_train_available(check_env=False):
                    p.error("--resume: this run trained with v3.metal_train=True, which requires the native Metal trainer")
            if v3_want_metal_fast_tanh:
                if not v3_want_metal:
                    p.error("--resume: manifest recorded v3.metal_fast_tanh=True without v3.metal_train=True")
                if not metal_fast_tanh_env:
                    p.error("--resume: this run trained with v3.metal_fast_tanh=True; set BALATRO_METAL_FAST_TANH=1 to resume it")
            elif metal_fast_tanh_env and v3_want_metal:
                p.error("--resume: this run trained with v3.metal_fast_tanh=False; unset BALATRO_METAL_FAST_TANH=1 to resume it")
            if v3_want_metal_na:
                if not v3_want_metal:
                    p.error("--resume: manifest recorded v3.metal_na=True without v3.metal_train=True")
                if not metal_na_env:
                    p.error("--resume: this run trained with v3.metal_na=True; set BALATRO_METAL_NA=1 to resume it")
            elif metal_na_env:
                p.error("--resume: this run trained with v3.metal_na=False; unset BALATRO_METAL_NA=1 to resume it")
            if v3_want_amx_fast_tanh:
                if not v3_want_amx:
                    p.error("--resume: manifest recorded v3.amx_fast_tanh=True without v3.amx_actor=True")
                if not amx_fast_tanh_env:
                    p.error("--resume: this run trained with v3.amx_fast_tanh=True; set BALATRO_AMX_FAST_TANH=1 to resume it")
            elif amx_fast_tanh_env and v3_want_amx:
                p.error("--resume: this run trained with v3.amx_fast_tanh=False; unset BALATRO_AMX_FAST_TANH=1 to resume it")
        else:
            v3_want_mps = (
                mps_env
                and args.device == "cpu"
                and args.policy == "v3"
                and obs_version(args) == "v3"
                and v3_mps.mps_hybrid_available()
            )
            v3_want_amx = v3_want_mps and amx_env and v3_amx.amx_actor_available()
            v3_want_metal = v3_want_mps and metal_env and v3_metal_train.metal_train_available(check_env=False)
            v3_want_metal_fast_tanh = v3_want_metal and metal_fast_tanh_env
            if metal_na_env and not v3_want_metal:
                p.error("BALATRO_METAL_NA=1 requires the native Metal trainer (BALATRO_MPS_HYBRID=1, BALATRO_METAL_TRAIN=1, --policy v3, --obs-version v3, --device cpu)")
            v3_want_metal_na = v3_want_metal and metal_na_env
            v3_want_amx_fast_tanh = v3_want_amx and amx_fast_tanh_env
        v3_want_fast_silu = want_fast_silu(
            p, args, (v3_resume_manifest.get("v3") or {}) if v3_resume_manifest is not None else None)
    else:
        import v3_amx
        if v3_metal_train.metal_fast_silu_enabled() or v3_amx.amx_fast_silu_enabled():
            p.error("BALATRO_METAL_FAST_SILU / BALATRO_AMX_FAST_SILU require --policy v3 with --slot-act silu")
    fns = [make_env(i, not args.no_shaping, args.max_steps, wrapped=not args.raw, full_combos=not args.legacy_encoding, hand_features=args.hand_features,
                    scored_menu=args.scored_menu, honest_menu=args.honest_menu,
                    discard_menu=args.discard_menu, discard_draws=args.discard_draws, actions=args.actions,
                    seed_prefix=deal_prefix(args), shop_actions=args.shop_actions)
           for i in range(args.n_envs)]
    if args.native:                                # the whole env in Rust (build.md); fns above are never called
        if is_v3(args):                            # every move of the live games recorded
            env = native_vec_env(args, deal_prefix(args), cls=v3t.RecordingNativeVecEnv, deal_log=out / "deals.jsonl")
        else:
            env = native_vec_env(args, deal_prefix(args))
        if args.shop_swaps:                        # per-visit counters only: a recovery restarts episodes, no sidecar
            import shop_swap_rule as ssr
            env = ssr.SwapLayer(env)
        late_layer = None
        if hasattr(args, "late_starts"):            # shop13/C3: late-game starts by replay (scripts/late_starts.py)
            import late_starts as ls
            env = ls.LateStartLayer(env, args.late_starts, getattr(args, "late_frac", 0.5), args.seed,
                                    out / "late_starts.jsonl", env_flags=ls.env_flags_of(args),
                                    cycle=bool(getattr(args, "late_cycle", False)))
            late_layer = env
        if getattr(args, "norm_reward", False):    # v3: return normalisation (build plan 2.7)
            from v3_buffer import FastVecNormalize
            env = FastVecNormalize(env, norm_obs=False, norm_reward=True, clip_reward=V3_CLIP_REWARD, gamma=args.gamma)
    elif args.subproc:
        preload_forkserver()                       # SB3 picks forkserver where available (Linux and macOS)
        env = SubprocVecEnv(fns)
    else:
        env = DummyVecEnv(fns)
    manifest = run_manifest(args)
    if args.shop_swaps:
        from balatro_native import _native as bn      # the swap constants live in the extension (not re-exported)
        import shop_swap_rule as ssr
        manifest["swap_layer"] = {**ssr.CONFIG, "module_sha256": zip_sha256(Path(ssr.__file__)),
                                  "native_swap_rule_version": int(bn.SWAP_RULE_VERSION), "native_max_index": int(bn.SWAP_MAX_INDEX)}
    if hasattr(args, "late_starts"):
        manifest["late_starts"] = late_layer.config()
    old_manifest = None
    if args.resume and (out / "manifest.json").exists():
        old_manifest = json.loads((out / "manifest.json").read_text())   # kept: a recovery appends, never overwrites
        check_resume_obs_version(p, args, old_manifest)
        retired = [k for k in RETIRED_MANIFEST_KEYS if old_manifest.get(k)]
        if retired:
            p.error(f"--resume: this run trained with {', '.join(retired)}, retired in the AO cut (18 Dec 2026)")
        check_resume_deal_seed(p, args, old_manifest)
        check_resume_reseed(p, args, old_manifest)
    if is_v3(args):
        from v3_buffer import V3_MICROBATCH_SIZE, V3MaskablePPO, V3RolloutBuffer
        ref_manifest = old_manifest if old_manifest is not None else fork_parent_manifest
        v3_mb = int((ref_manifest.get("v3") or {}).get("microbatch_size", 0)) if ref_manifest is not None else V3_MICROBATCH_SIZE
        policy_modules = sorted({"v3_policy", V3_POLICIES[args.policy][0]})   # v31_policy builds on v3_policy
        rollout = args.n_envs * args.n_steps
        checkpoints = V3CheckpointPlan(args, rollout)
        manifest["v3"] = {"policy": V3_POLICIES[args.policy][1], "schedules": sched.config(), "rollout": rollout,
                          "ckpt_updates": checkpoints.updates,
                          "norm_reward": ({"clip_reward": V3_CLIP_REWARD, "gamma": args.gamma}
                                          if getattr(args, "norm_reward", False) else None),
                          "bundle_version": v3t.BUNDLE_VERSION, "microbatch_size": v3_mb,
                          "mps_hybrid": False, "amx_actor": False, "metal_train": False,
                          "metal_fast_tanh": False, "metal_na": False, "amx_fast_tanh": False,
                          "metal_fast_silu": False, "amx_fast_silu": False,
                          "module_sha256": {m.__name__: zip_sha256(Path(m.__file__))
                                            for m in (*map(importlib.import_module, policy_modules), v3t)}}
        if checkpoints.updates is None:
            manifest["v3"].update(ckpt_first_update=checkpoints.first, ckpt_every_steps=checkpoints.every)
        if hasattr(args, "trunk_width"):
            manifest["v3"]["trunk_width"] = int(args.trunk_width)
        if hasattr(args, "head_width"):
            manifest["v3"]["head_width"] = int(args.head_width)
        if joker_moves_on(args):
            import v3_policy
            manifest["v3"].update(joker_moves_ent_mask=True, joker_moves_real_steps=True,
                                  joker_moves_ent_mode=v3_policy.JM_ENT_MODE,
                                  joker_moves_substep_gamma=jm_substep_gamma(args),
                                  joker_moves_substep_lambda=jm_substep_lambda(args))
            if hasattr(args, "jm_ent_move"):
                manifest["v3"]["joker_moves_ent_move"] = float(args.jm_ent_move)
            if jmove_anchor_on(args):
                manifest["v3"].update(jmove_anchor=True, jmove_init_bias=jmove_init_bias_val(args))
            elif hasattr(args, "jmove_init_bias"):
                manifest["v3"]["jmove_init_bias"] = float(args.jmove_init_bias)
        if tarot_steps_on(args):
            manifest["v3"].update(tarot_steps=True, tarot_steps_substep_gamma=1.0, tarot_steps_substep_lambda=1.0)
        if hand_moves_on(args):
            import v3_policy
            manifest["v3"].update(hand_moves=True, hand_moves_ent_mode=v3_policy.JM_ENT_MODE,
                                  hand_moves_substep_gamma=jm_substep_gamma(args),
                                  hand_moves_substep_lambda=jm_substep_lambda(args))
            if hmove_anchor_on(args):
                manifest["v3"].update(hmove_anchor=True, hmove_init_bias=hmove_init_bias_val(args))
            elif hasattr(args, "hmove_init_bias"):
                manifest["v3"]["hmove_init_bias"] = float(args.hmove_init_bias)
        if move_prior_coef_val(args) > 0.0:
            manifest["v3"].update(
                move_prior_coef=move_prior_coef_val(args),
                jm_prior=jm_prior_val(args),
                hm_prior=hm_prior_val(args),
            )
            if hasattr(args, "move_prior_mode"):
                manifest["v3"]["move_prior_mode"] = move_prior_mode_val(args)
            if hasattr(args, "move_prior_schedule"):
                manifest["v3"]["move_prior_schedule"] = str(args.move_prior_schedule)
            if hasattr(args, "move_prior_final"):
                manifest["v3"]["move_prior_final"] = float(args.move_prior_final)
            if hasattr(args, "move_prior_schedule_steps"):
                manifest["v3"]["move_prior_schedule_steps"] = int(args.move_prior_schedule_steps)
        if sell_prior_coef_val(args) > 0.0:
            manifest["v3"].update(
                sell_prior_coef=sell_prior_coef_val(args),
                sell_prior=sell_prior_val(args),
            )
            if hasattr(args, "sell_prior_schedule"):
                manifest["v3"]["sell_prior_schedule"] = str(args.sell_prior_schedule)
            if hasattr(args, "sell_prior_final"):
                manifest["v3"]["sell_prior_final"] = float(args.sell_prior_final)
            if hasattr(args, "sell_prior_schedule_steps"):
                manifest["v3"]["sell_prior_schedule_steps"] = int(args.sell_prior_schedule_steps)
        if move_phase_bias_on(args):
            manifest["v3"]["move_phase_bias"] = True
        if slot_center_on(args):
            manifest["v3"]["slot_center"] = True
        if compact_actor_on(args):
            manifest["v3"]["compact_actor"] = True
        if copier_facts_on(args):
            import v3_copier
            manifest["v3"]["copier_facts"] = {"table_sha256": v3_copier.table_sha256()}
    if args.init_from:
        manifest["init_from"] = {"path": args.init_from, "sha256": zip_sha256(args.init_from)}
    if getattr(args, "fork_from", None):
        fk_zip = Path(args.fork_from).resolve()
        manifest["fork_from"] = {
            "parent_run": fork_parent_dir.name,
            "parent_manifest_sha256": zip_sha256(fork_parent_dir / "manifest.json"),
            "checkpoint_path": str(fk_zip),
            "checkpoint_sha256": zip_sha256(fk_zip),
            "bundle_sha256": zip_sha256(v3t.bundle_path(fk_zip)),
            "num_timesteps": int(bundle["num_timesteps"]),
            "parent_schedules": bundle["schedules"],
            "parent_ent_coef": float(bundle["ent_coef"]),
            "new_ent_coef": float(sched.ent_at(int(bundle["num_timesteps"]))),
        }
    if old_manifest is None and not is_v3(args):
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))

    start = args.resume or args.init_from or getattr(args, "fork_from", None)
    hm_expand_payload = None
    if is_v3(args) and args.init_from and hand_moves_on(args):
        from stable_baselines3.common.save_util import load_from_zip_file
        init_p = Path(args.init_from)
        if not init_p.is_file():
            p.error(f"--init-from: checkpoint not found: {init_p}")
        p_data, p_params, _ = load_from_zip_file(init_p, device="cpu")
        p_obs = p_data.get("observation_space")
        if hasattr(p_obs, "spaces") and "hand_pending" not in p_obs.spaces:
            hm_expand_payload = (p_data, p_params)
    buf_kw = {}
    algo_cls = MaskablePPO
    if is_v3(args):
        algo_cls = V3MaskablePPO
        buf_kw["rollout_buffer_class"] = V3RolloutBuffer
        buf_kw["microbatch_size"] = v3_mb
        buf_kw["mps_hybrid"] = v3_want_mps if (start and hm_expand_payload is None) else False
        buf_kw["amx_actor"] = v3_want_amx if (start and hm_expand_payload is None) else False
        if hasattr(args, "trunk_width"):
            manifest["v3"]["trunk_width"] = int(args.trunk_width)
        if hasattr(args, "head_width"):
            manifest["v3"]["head_width"] = int(args.head_width)
        if joker_moves_on(args) or hand_moves_on(args):
            buf_kw["substep_gamma"] = jm_substep_gamma(args)
            buf_kw["substep_lambda"] = jm_substep_lambda(args)
    if start and hm_expand_payload is None:
        overrides = {k: v for k, v in (("learning_rate", args.resume_lr), ("ent_coef", args.resume_ent_coef)) if v is not None}
        overrides.update(buf_kw)
        if reseeded(args):                         # shop19: load's _setup_model seeds from this, not the zip's seed
            overrides["seed"] = args.seed
        model = load_for_resume(start, env, device=args.device, freeze=args.freeze_trunk, tensorboard_log=str(out / "tb"),
                                verbose=1, algo_cls=algo_cls, **overrides)
        if is_v3(args):
            retired = bool(getattr(model, "_mps_retired", False))
            if v3_resume_manifest is not None:
                if v3_want_mps and not retired and not v3_mps.can_use_mps_hybrid(model.policy, model.rollout_buffer):
                    p.error("--resume: this run trained with v3.mps_hybrid=True, but the loaded policy/buffer cannot use the MPS hybrid trainer")
                if v3_want_amx and not retired and not v3_amx.can_use_amx_actor(model.policy, model.rollout_buffer):
                    p.error("--resume: this run trained with v3.amx_actor=True, but the loaded policy/buffer cannot use the AMX rollout actor")
                if v3_want_metal and not retired and not v3_metal_train.can_use_metal_train(model.policy, model.rollout_buffer, check_env=False):
                    p.error("--resume: this run trained with v3.metal_train=True, but the loaded policy/buffer cannot use the native Metal trainer")
                actual_mps = bool(v3_want_mps and not retired)
                actual_amx = bool(v3_want_amx and not retired)
                actual_metal = bool(v3_want_metal and not retired)
                actual_metal_fast_tanh = bool(actual_metal and v3_want_metal_fast_tanh)
                if v3_want_metal_na and not actual_metal:
                    p.error("--resume: this run trained with v3.metal_na=True, but the loaded policy/buffer cannot use the native Metal trainer")
                actual_metal_na = bool(actual_metal and v3_want_metal_na)
                actual_amx_fast_tanh = bool(actual_amx and v3_want_amx_fast_tanh)
            else:
                actual_mps = bool(v3_want_mps and not retired and v3_mps.can_use_mps_hybrid(model.policy, model.rollout_buffer))
                actual_amx = bool(actual_mps and v3_want_amx and v3_amx.can_use_amx_actor(model.policy, model.rollout_buffer))
                actual_metal = bool(actual_mps and v3_want_metal and v3_metal_train.can_use_metal_train(model.policy, model.rollout_buffer, check_env=False))
                if v3_want_metal_na and not actual_metal:
                    p.error("BALATRO_METAL_NA=1 was requested, but the loaded policy/buffer cannot use the native Metal trainer")
                actual_metal_fast_tanh = bool(actual_metal and v3_want_metal_fast_tanh)
                actual_metal_na = bool(actual_metal and v3_want_metal_na)
                actual_amx_fast_tanh = bool(actual_amx and v3_want_amx_fast_tanh)
            model.mps_hybrid = actual_mps
            model.amx_actor = actual_amx
            model.policy._balatro_force_metal_train = actual_metal
            model.policy._balatro_force_metal_fast_tanh = actual_metal_fast_tanh
            model.policy._balatro_force_metal_na = actual_metal_na
            model.policy._balatro_force_amx_fast_tanh = actual_amx_fast_tanh
            manifest["v3"]["mps_hybrid"] = actual_mps
            manifest["v3"]["amx_actor"] = actual_amx
            manifest["v3"]["metal_train"] = actual_metal
            manifest["v3"]["metal_fast_tanh"] = actual_metal_fast_tanh
            manifest["v3"]["metal_na"] = actual_metal_na
            manifest["v3"]["amx_fast_tanh"] = actual_amx_fast_tanh
            apply_fast_silu(p, model, manifest, v3_want_fast_silu, actual_metal, actual_amx)
        remaining = args.timesteps - model.num_timesteps
        manifest["effective"] = {"learning_rate": model.lr_schedule(1.0), "ent_coef": model.ent_coef, "freeze_trunk": args.freeze_trunk,
                                 "trainable": [n for n, q in model.policy.named_parameters() if q.requires_grad]}
        if is_v3(args):
            if bundle is not None:                 # the live games, VecNormalize, _last_obs
                v3t.restore(model, bundle)
            if model.mps_hybrid:
                model._ensure_mps_hybrid()         # fail loudly before recording recovery or advancing if trainer init fails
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
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        mode_lbl = "resuming" if args.resume else ("forking" if getattr(args, "fork_from", None) else "warm start")
        print(f"{mode_lbl} from {start} at {model.num_timesteps} steps; {remaining} to go; lr {model.lr_schedule(1.0)}, "
              f"ent {model.ent_coef}, frozen trunk {args.freeze_trunk}")
    else:
        policy = "MultiInputPolicy"
        if is_v3(args):
            policy = v3_policy_class(args)
        elif args.scored_menu or args.honest_menu:
            from scored_menu import ScoredMenuPolicy
            policy = ScoredMenuPolicy
        model = algo_cls(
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
            **buf_kw,
            **({"gae_lambda": args.gae_lambda} if hasattr(args, "gae_lambda") else {}),
        )
        remaining = args.timesteps
        if hm_expand_payload is not None:
            import v3_policy
            from stable_baselines3.common.vec_env import VecNormalize
            p_data, p_params = hm_expand_payload
            try:
                expand_info = v3_policy.expand_v3_policy_for_hand_moves(
                    parent_obs_space=p_data["observation_space"],
                    parent_action_space=p_data["action_space"],
                    parent_policy_class=p_data["policy_class"],
                    parent_policy_kwargs=p_data.get("policy_kwargs"),
                    parent_state_dict=p_params["policy"],
                    child_policy=model.policy,
                )
            except ValueError as exc:
                p.error(f"--init-from hand_moves warm-start failed: {exc}")
            vn = v3t.layer_of(env, VecNormalize)
            vecnorm_bundle_path = None
            vecnorm_bundle_sha = None
            vecnorm_rms_info = None
            if vn is not None:
                bp = v3t.bundle_path(args.init_from)
                if not bp.is_file():
                    p.error(f"--init-from hand_moves warm-start with --norm-reward needs parent bundle {bp} for VecNormalize ret_rms")
                p_bundle = v3t.load_bundle(args.init_from)
                if p_bundle.get("joker_layer") is not None:
                    p.error("--init-from: parent bundle was written with the retired AO joker layer")
                b_vn = p_bundle.get("vecnorm")
                if b_vn is None:
                    p.error(f"--init-from: --norm-reward is on, but parent bundle {bp} has no vecnorm state")
                if (vn.gamma, vn.clip_reward, vn.epsilon) != (b_vn["gamma"], b_vn["clip_reward"], b_vn["epsilon"]):
                    p.error(f"--init-from: VecNormalize settings {(vn.gamma, vn.clip_reward, vn.epsilon)} differ from parent bundle's "
                            f"{(b_vn['gamma'], b_vn['clip_reward'], b_vn['epsilon'])}")
                b_rms = b_vn["ret_rms"]
                rms_mean = float(b_rms.mean)
                rms_var = float(b_rms.var)
                rms_count = float(b_rms.count)
                if not (math.isfinite(rms_mean) and math.isfinite(rms_var) and math.isfinite(rms_count) and rms_var > 0.0 and rms_count > 0.0):
                    p.error(f"--init-from: parent bundle ret_rms is invalid: mean={rms_mean}, var={rms_var}, count={rms_count}")
                vn.ret_rms.mean = rms_mean
                vn.ret_rms.var = rms_var
                vn.ret_rms.count = rms_count
                vn.returns[:] = 0.0
                vecnorm_bundle_path = str(bp)
                vecnorm_bundle_sha = zip_sha256(bp)
                vecnorm_rms_info = {"mean": rms_mean, "var": rms_var, "count": rms_count}
            manifest["init_from"].update({
                "hand_moves_expand": True,
                "parent_num_timesteps": int(p_data.get("num_timesteps", 0)),
                "expand_info": expand_info,
                "vecnorm_bundle_path": vecnorm_bundle_path,
                "vecnorm_bundle_sha256": vecnorm_bundle_sha,
                "vecnorm_ret_rms": vecnorm_rms_info,
            })
            manifest["milestone_anchor"] = 0
        if is_v3(args):
            actual_mps = bool(v3_want_mps and v3_mps.can_use_mps_hybrid(model.policy, model.rollout_buffer))
            actual_amx = bool(actual_mps and v3_want_amx and v3_amx.can_use_amx_actor(model.policy, model.rollout_buffer))
            actual_metal = bool(actual_mps and v3_want_metal and v3_metal_train.can_use_metal_train(model.policy, model.rollout_buffer, check_env=False))
            if v3_want_metal_na and not actual_metal:
                p.error("BALATRO_METAL_NA=1 was requested, but this policy/buffer cannot use the native Metal trainer")
            actual_metal_fast_tanh = bool(actual_metal and v3_want_metal_fast_tanh)
            actual_metal_na = bool(actual_metal and v3_want_metal_na)
            actual_amx_fast_tanh = bool(actual_amx and v3_want_amx_fast_tanh)
            model.mps_hybrid = actual_mps
            model.amx_actor = actual_amx
            model.policy._balatro_force_metal_train = actual_metal
            model.policy._balatro_force_metal_fast_tanh = actual_metal_fast_tanh
            model.policy._balatro_force_metal_na = actual_metal_na
            model.policy._balatro_force_amx_fast_tanh = actual_amx_fast_tanh
            apply_fast_silu(p, model, manifest, v3_want_fast_silu, actual_metal, actual_amx)
            if actual_mps:
                model._ensure_mps_hybrid()         # verify backend initializes cleanly before writing manifest.json
            manifest["v3"]["mps_hybrid"] = actual_mps
            manifest["v3"]["amx_actor"] = actual_amx
            manifest["v3"]["metal_train"] = actual_metal
            manifest["v3"]["metal_fast_tanh"] = actual_metal_fast_tanh
            manifest["v3"]["metal_na"] = actual_metal_na
            manifest["v3"]["amx_fast_tanh"] = actual_amx_fast_tanh
            v3t.base_of(env)._reset_seeds()        # the first deal of env i is <prefix>i_0, never str(seed + i)
            v3t.apply_schedules(model, sched)
            manifest["effective"] = {"v3": check_effective_v3(model, args, sched)}
            if reseeded(args):
                if model.seed != args.seed:
                    raise SystemExit(f"--reseed: the model's seed is {model.seed}, not --seed {args.seed}")
                manifest["effective"]["seed"] = model.seed
            (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
            if hm_expand_payload is not None:
                print(f"warm start (hand_moves expand) from {args.init_from} (parent step {manifest['init_from']['parent_num_timesteps']}) "
                      f"at 0 steps; {remaining} to go; lr {model.lr_schedule(1.0)}, ent {model.ent_coef}, "
                      f"ret_rms={vecnorm_rms_info}")
    log_interval = getattr(args, "log_interval", 10 if is_v3(args) else 1)
    callbacks = [
        stats_callback(dead_end_log=out / "dead_ends.jsonl", diag_interval=log_interval if is_v3(args) else 0),
    ]
    import os
    if os.environ.get(DEAL_LOG_ENV):                         # shop19 smoke only: the deals played, beside the run
        callbacks.append(deal_log_callback(out / "deal_names.txt", int(os.environ[DEAL_LOG_ENV])))
    anchor = manifest.get("milestone_anchor")                # set by --init-from, kept through recoveries
    # artifacts.jsonl (record_artifact): every v3 run (the supervisors resume from and evaluate only ledger-verified
    # files)
    ledger = out.name if is_v3(args) else None

    def ledger_bundle(t: int, digests: tuple[str, str]) -> None:
        for ext, digest in zip((v3t.BUNDLE_SUFFIX, ".zip"), digests, strict=True):
            record_artifact(out, f"ckpt/ppo_{t}_steps{ext}", ledger, digest)

    if is_v3(args):                                          # update-boundary saves only (build plan 2.7)
        from datetime import datetime
        deadline = v3t.stop_deadline(args.stop_at, datetime.now()) if hasattr(args, "stop_at") else None
        callbacks.insert(0, v3t.boundary_callback(
            out / "ckpt", sched,
            lambda t, prev_t=None, env_t=None, prev_env_t=None: checkpoints.due(t, anchor or 0, prev_t, env_t, prev_env_t),
            deadline, ledger_bundle))
    else:
        callbacks.append(milestone_callback(out / "ckpt", anchor, ledger=ledger) if anchor is not None else
                         CheckpointCallback(save_freq=max(50_000 // args.n_envs, 1), save_path=str(out / "ckpt"), name_prefix="ppo"))
    if getattr(args, "keep_ckpt", 0):                        # opt-in retention, after the save of the same step
        import re
        if is_v3(args):
            interval = checkpoints.updates * rollout if checkpoints.updates is not None else max(rollout, checkpoints.every)
        else:
            interval = MILESTONE if anchor is not None else max(50_000 // args.n_envs, 1) * args.n_envs
        sources = [r.get("checkpoint", {}).get("path") or "" for r in manifest.get("recoveries", [])] + [args.resume or ""]
        protect = {int(m.group(1)) for x in sources if (m := re.search(r"ppo_(\d+)_steps\.zip$", x))}
        callbacks.append(ckpt_prune_callback(out / "ckpt", args.keep_ckpt, getattr(args, "keep_ckpt_every", DEFAULT_KEEP_EVERY),
                                             anchor or 0, interval, sidecar=anchor is not None and not is_v3(args),
                                             keep_at=tuple(getattr(args, "keep_ckpt_at", ())), protect=protect,
                                             require_bundle=is_v3(args)))
    if bundle is not None:                                   # last: building and loading drew from them
        v3t.restore_rng(model, bundle)
    stop_at_boundary = v3t.StopAtBoundary if is_v3(args) else ()   # () catches nothing
    t0 = time.perf_counter()
    try:
        try:
            model.learn(total_timesteps=remaining, callback=callbacks, log_interval=log_interval, tb_log_name="ppo",
                        reset_num_timesteps=(not start) or (hm_expand_payload is not None))
        except stop_at_boundary as stop:       # --stop-at: the bundle of this boundary is written; no final.zip
            print(f"--stop-at {args.stop_at}: stopped at the update boundary {stop.args[0]}; resume from "
                  f"{out / 'ckpt' / f'ppo_{stop.args[0]}_steps.zip'}")
            return
        dt = time.perf_counter() - t0
        if is_v3(args):                                      # the boundary after the last update
            last = out / "ckpt" / f"ppo_{model.num_timesteps}_steps"
            if not last.with_name(last.name + ".zip").exists():
                ledger_bundle(model.num_timesteps, v3t.save_bundle(model, last, sched))
        save_final(model, out, ledger)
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
