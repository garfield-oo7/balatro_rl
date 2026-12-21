# Retention: `jobs/v3_act_jm_sweep/` (campaign protocol step 7)

Written 21 Dec 2026, about 20:15 SGT. Nothing is deleted. The owner decides on the deletion below.

## What was kept

`launchers/archive_keep.py` copied 677 files (3.43 GB) to `~/personal_projects/balatro_rl/archive/v3_act_jm_sweep/`
as APFS clones (`cp -c -p`: the copy shares the source's disk blocks until one of them changes, so the copy took no
extra space). Each copy was read back and its sha256 matched its source. `archive_manifest.tsv` lists sha256, bytes,
archive path and source path for every file.

| Kept | Files | Size |
| --- | --- | --- |
| `final.zip` of the 15 runs that finished (4 No-AO activations x 3, `jm_softsign` x 3), with each run's `manifest.json`, `artifacts.jsonl`, `deals.jsonl` | 78 | 1.87 GB |
| Checkpoints a 30M or 60M panel loaded (path from its `v3_eval.json`), the newest checkpoint of the stopped `jm_tanh` and `jm_leaky_relu` runs, and `jm_tanh`'s checkpoint nearest 15M (the canary calibration's Fix A reference) (`.zip` and `.resume.pkl`) | 66 | 0.95 GB |
| TensorBoard logs (`tb/`) of every run | 21 | 0.15 GB |
| The 13 finalized V3_DEV panels (`eval/`: 5 at 100M, 8 at 30M and 60M) | 208 | 0.31 GB |
| Training, evaluation and guard logs (`logs/`) | 279 | 0.14 GB |
| The chain's scripts, plists, state, `status/` markers and logs | 25 | < 0.01 GB |

The `jm_tanh` s1 checkpoint at 35.0M (`ppo_35002048_steps.zip`) is the one `tests/test_v3_jm_heff.py` reads (it looks in
`archive/` first); the 15M ones by `silu_confirm/launchers/canary_calibration.py`, which also looks in `archive/` first.

## Deletion path list (for the owner)

`delete_paths.txt` lists every path under `jobs/v3_act_jm_sweep/` that is not kept: 12,533 files, 48.78 GB, one line
per file or per directory that holds no kept file. In summary:

| Not kept | Size |
| --- | --- |
| The other 1M-step checkpoints of the 21 runs, and the two smoke runs | 47.36 GB |
| The job's repository checkout (`run/.git`, `data/`, `notes/`, `native/`, `scripts/`, `tests/`, `site/`, top-level files) | 1.42 GB |
| The smoke panel `eval/smoke_actjm_jm_tanh_smoke/` | < 0.01 GB |

Proposed step, after approval: remove the whole folder `~/personal_projects/balatro_rl/jobs/v3_act_jm_sweep/`. That
frees about 48.8 GB; the kept files stay in `archive/`, because their clones keep the blocks in use.

Checks before the deletion:
1. **The job's code is not on the remote yet.** The checkout is at `d05902b1`, which only the local branches
   `perf-100k-neon`, `v3-act-jm-sweep` and `v3-jm-heff-and-silu-build` contain (`origin/perf-100k-neon` is at
   `902c860f`). Pushing `v3-jm-heff-and-silu-build` (or `perf-100k-neon`) puts it on the remote. Delete only after that
   push.
2. **One copy only.** The Linux box is retired, so `archive/` holds the only copy of these models and panels. The
   models the notes cite (the finals, the 30M/60M checkpoints, the `jm_tanh` checkpoint) are all in `archive/`.
3. Nothing runs from the folder: `launchctl list` shows no `balatro.v3actjm.*` job (both chains were unloaded at
   close-out), and no process holds a file in it (`lsof +D` before deleting).

Not proposed for deletion here: `archive/`, every other `jobs/` folder, and the reference panels of the `tanh` runs
(`jobs/v3noao100m*`), which the close-out statistics read.
