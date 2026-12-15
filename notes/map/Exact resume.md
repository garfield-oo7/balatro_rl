---
tags: [concept, operations]
---
# Exact Nightly Resume

Back to [[notes/map/Concepts|Concepts]] · **Built in:** [[notes/map/v3-0|v3.0]] · **Used in:** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]] · **See also:** [[notes/map/Guard and supervisor|Guard and Supervisor (launchd)]], [[notes/map/Automated invariant checks|Automated Invariant Checks]]

## Why It Was Built
A 30M-step training run takes ~10-11 hours on `V3Policy` and ~21 hours on `V31Policy`, longer than a single 9-hour overnight MacBook window ([[notes/map/Compute window|Compute and MacBook Budget]]). In pre-v3, resuming from a checkpoint had two silent bugs: `episode_count` reset to `0` (replaying the same numeric deals on every restart), and `VecNormalize` / optimizer / LR schedules were not preserved seamlessly ([[notes/decisions/v3/ADVICE|ADVICE.md]], [[notes/decisions/v3/build_plan|v3.0 build plan]]).

## How v3 Resume Works
Every checkpoint is saved **only at update boundaries** (rollout start) as a verified pair recorded in `artifacts.jsonl` ([[notes/decisions/v3/build_plan|v3.0 build plan]], v3.1 supervisor (`notes/decisions/v3/v31/supervisor_v31.sh`)):
1. **`ppo_<steps>_steps.zip`:** model weights, optimizer state, and `num_timesteps` (used to drive `--schedule-steps` LR and entropy schedules cleanly across nights).
2. **`ppo_<steps>_steps.resume.pkl`:** explicit `VecNormalize` running stats (`obs_rms`, `ret_rms`, per-env `returns`), torch/numpy/SB3 RNG states, and for each parallel env: its deal prefix, `episode_count`, current in-flight deal, and every agent + `AO1` action taken so far.
3. **Replay on resume:** on `--resume`, each env replays its in-flight game from its deal (verifying the engine state hash), calls native `set_episode_count(i, n)`, sets `_last_obs` / `_last_episode_starts` so `learn()` does not reset, and continues with **0 repeated deals** ([[notes/decisions/v3/build_plan|v3.0 build plan]]).
4. **Fail-loud config checks:** on `--resume`, every fixed CLI flag (`gamma`, `gae_lambda`, `n_steps`, `batch_size`, `n_epochs`, schedules, policy, obs version, reward, caps) must match the run's `manifest.json` or the trainer refuses to start.
5. **Cut-save protection (added in A2 council step 1):** because `save_bundle` writes files non-atomically before appending to `artifacts.jsonl`, [[notes/map/Guard and supervisor|supervisor]] scans checkpoints newest-first and only resumes from a checkpoint where **both** `.zip` and `.resume.pkl` match their sha256 lines in `artifacts.jsonl` (skipping any save cut mid-write by a kill) ([[notes/decisions/v3/ablation_a2/council|A2 council]]).

## Proven in Production, Plus One Honest Caveat
- Used cleanly in [[notes/map/v3-0|v3.0]] (twice: after the 06:12 RSS stop at 12.8M and the morning stop at 25.2M), [[notes/map/Ablation A|Ablation A]] (three early restarts), and [[notes/map/Ablation A2|Ablation A2]] (after the Whisper swap guard stop at ~19.1M: linear LR `1.279e-4` and `VecNormalize` carried over; <50k steps repeated per copy) ([[notes/decisions/v3/night1_report|night1_report.md]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]]).
- **Important caveat (`day1_dead_end.md`):** resuming restores the exact saved state (and single-threaded unit test `N4` matches the next update identically), **but** long multi-threaded continuations on the Mac are *not* bit-for-bit deterministic, small floating-point differences (~5e-7) alter sampled moves after ~0.25M steps (about 2,200 episodes). Also, `deals.jsonl` and `joker_layer.jsonl` contain duplicate rows from any discarded pre-resume tail that analysis scripts must deduplicate ([[notes/decisions/v3/day1_dead_end|day1_dead_end.md]], [[notes/decisions/v3/night1_report|night1_report.md]]).
