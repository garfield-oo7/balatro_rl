# shop10 blast radius A: the lane, the production launcher and the smoke profile

Scope: `scripts/shop10_mac_lanes.sh` (new, a copy of `scripts/shop08_mac_lanes.sh`),
`notes/decisions/rust_port/shop10/build/launch_mac.sh` (new) and `notes/decisions/rust_port/shop10/build/smoke_lanes.sh`
(new). Plan: `notes/decisions/rust_port/shop09_next_plan.md` sections 3 ("Launcher and recovery", "Pins, in two
stages"), 4.1, 4.2 and 6; Sol r3 finding 6. No trainer edit. No file in `public_view.V2_SOURCES` changes, so the v2
digest stays 7d6e2895. Line numbers refer to commit c3ee263.

## What the trainer does with a v1 zip under `--obs-version v2`

| Step | What happens | Where |
|---|---|---|
| Parse | `--obs-version` defaults to `argparse.SUPPRESS`. A run that passes `v2` has `obs_version` in `vars(args)`, and the manifest `args` record it | `scripts/train_ppo_baseline.py:332-335, 426-429` |
| Route check | v2 needs `--native` (`p.error` otherwise) | `:357-358` |
| Run folder | `--init-from` makes a new folder and refuses an existing one. `--resume` requires the folder to exist | `:369-373`; `scripts/balatro_wrappers.py:492-506` |
| Env | `native_vec_env` passes `obs_version="v2"` to `NativeVecEnv` | `:439-446` |
| Provenance | `native_provenance` refuses a module without `OBS_V2_VERSION` or with a different `S9_SEED`, then records `obs_version`, `obs_v2_version`, `s9_seed` and `v2_digest` (`public_view.digest()`) | `:449-468` |
| Resume version | A `--resume` reads the first manifest and refuses a different obs version (v1 by absence) | `:432-436, 567-570` |
| Load | `load_for_resume` calls `MaskablePPO.load(path, env=env, ...)` with the lr and entropy overrides. SB3 checks that the zip's observation and action spaces equal the env's. The plan says the v1 and v2 spaces come from the same constructor (`scripts/native_env.py:40-55,64-83`; shop09 H7). `n_steps` comes from the zip's `data`; `n_envs` comes from the env. The CLI `--n-steps` is ignored on a load | `:400-408, 579-582` |
| Counter | `remaining = --timesteps - model.num_timesteps`. `learn(..., reset_num_timesteps=False)` runs whole rollouts until the counter reaches the target, so the final counter is C + B x ceil((T - C) / B), with B = loaded `n_steps` x `n_envs` | `:583, 624` |
| Anchor | `--init-from` sets `milestone_anchor` = the start zip's counter. A recovery keeps the first manifest, so the anchor survives | `:586-587, 619-621` |
| Recovery record | Only after a successful load is the new manifest appended to `old_manifest["recoveries"]` (with the checkpoint path, sha256 and counter) | `:588-591` |
| Milestones | `MilestoneCheckpoint` saves at the first step at or past each anchor + k x 50,000, mid-rollout, and writes the sidecar `.json` after the zip. The counter moves by `n_envs` (5) per step, so a save lands exactly on the milestone (shop08c_s1 `ppo_3053392_steps.json`: `num_timesteps` 3053392). A recovery reloads the update history from the previous sidecar | `:226-268` |

Consequences for the lane:

1. The checkpoint counter C is **not** rollout-aligned. A recovery from C = START + 50,000 with T = START + 102,400
   ends at START + 50,000 + 2,560 x ceil(52,400 / 2,560) = START + 103,760, not START + 102,400. The smoke must read
   C from the sidecar's `num_timesteps`.
2. The rollout size B in the frozen counter rule is the **loaded** value. The CLI default (`--n-steps 512`) is not
   proof: a start zip with another `n_steps` would silently change B. The lane therefore reads `n_steps` and `n_envs`
   from each produced zip's `data` (as `start_of` reads `num_timesteps`) and stops the copy unless the product is
   2,560 (Sol r3 finding 6).
3. A trainer that dies before line 591 leaves no trace in `manifest.recoveries`. The lane counts the attempt itself,
   before the spawn, in `shop10v_sK.recovery_attempt` beside the run folder (plan section 3).
4. A `--resume` without `--obs-version v2` is refused by the trainer (`:432-436`). The lane puts the flag inside
   `TRAIN`, so the fresh and the resume command share it.

## What the lane depends on

- `$PY` (the shop10 module venv): `balatro_native` importable, the `_native.abi3.so` sha256 equal to
  `MODULE_SHA256`, jackdaw version `0.2.3+scoreapi.597d581` (it names the run folder).
- `unzip`, `shasum` (BSD, macOS), bash 3.2, `caffeinate` and `nohup` (launcher only).
- The start models `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` and the drift states
  `runs/jackdaw_0.2.3/drift_states/sK.npz`. The drift states are under `runs/jackdaw_0.2.3/`, not under the
  `+scoreapi` folder: that is where `shop05/start_models.sha256` and the lane look for them.
- `scripts/shop02_checks.py` (untrunk, health, stop `--s2-noswap control`) and `scripts/hand_drift.py`
  (monitoring only).
- The trainer's sidecar format `{"milestone", "num_timesteps", "anchor", "updates"}` and its manifest keys
  `recoveries`, `milestone_anchor`, `args.obs_version`, `engine.v2_digest`.

## What could break

| Risk | Effect | Guard |
|---|---|---|
| The v1 zip's spaces differ from the v2 env's | the load fails at the first start | the lane smoke; stop and report, no patch |
| The stop check reads a scalar the v2 route does not log (`run/agent_steps_noswap`) | the stop check is "broken" and the lane exits 1 | the lane smoke runs it at both milestones |
| A lane started with a smoke or recipe override | a wrong production budget | the launcher refuses `LANE_STEPS`, `GATE_EVERY`, `NENVS`, `TORCH_THREADS`, `NATIVE_THREADS`, `ALLOW_RESTART`, `RECOVER` at entry and passes the frozen values under `env -u` |
| A second recovery | an unplanned third training segment | the attempt file (noclobber, under the lock, never removed by the lane) and a refusal before the `lane_done` and `final.zip` branches |
| An attempt that dies before the load | the attempt is invisible in the manifest | the attempt file is written before the spawn |
| A start zip or checkpoint with another rollout size | the frozen counter rule no longer holds | the loaded rollout check on every checkpoint, on the resume checkpoint before the spawn and on `final.zip` |
| The lane writes into a production run folder | mixed artefacts | production runs from the dedicated clone `~/jru/shop10_run`; the launcher refuses any other entry in its run folder; the smoke runs from `~/jru/shop10_work/smoke*` |
| `logs/shop08` reused | shop08's record is overwritten | every path is `logs/shop10/...` |
| A smoke harness that loosens production | a production run on the short budget | the smoke harness is a separate file with its own bound values, refuses to run outside `~/jru/shop10_work/`, and the production launcher has no profile switch |

## Not touched

`scripts/train_ppo_baseline.py`, `scripts/shop08_mac_lanes.sh`, everything under `notes/decisions/rust_port/shop0[0-9]/`,
`native/`, and every file in `public_view.V2_SOURCES`. The files of sub-agent B (registry and readout) are not
touched either.
