# Retention: `jobs/v3_silu_confirm/` (campaign protocol step 7)

Written 22 Dec 2026, about 04:30 SGT. Nothing is deleted. The owner decides on the deletion below.

## What was kept

`launchers/archive_keep.py` copied 385 files (1.64 GB) to `~/personal_projects/balatro_rl/archive/v3_silu_confirm/`
as APFS clones (`cp -c -p`: no extra disk space until either copy changes). Each copy was read back and verified by
sha256 against its source. `archive_manifest.tsv` records sha256, bytes, archive path, and source path for every file.

Kept items:
- `final.zip`, `manifest.json`, `artifacts.jsonl`, `deals.jsonl`, and `tb/` for all 15 non-smoke runs (3 canary copies
  `s1-s3` + 6 `noao_tanh` copies `s7-s12` + 6 `noao_silu` copies `s7-s12`).
- All 4 finalized V3_DEV evaluation panels (`eval/v3_silucf_*_100M_dev/` plus their `.VALID` markers).
- All training, evaluation, and guard logs (`logs/`).
- Chain scripts, plists (including `.unloaded`), `STATE`, `status/`, `launch_log.tsv`, `canary_check.json`,
  `readout.json`, `readout.txt`, chain logs, and the visual report `v3_silu_confirm_report.html`.

## Deletion path list (for the owner)

`delete_paths.txt` lists every path under `jobs/v3_silu_confirm/` that is not kept: 12,297 files, 37.18 GB total
(intermediate 1M-step checkpoints, the two 16,384-step smoke runs and smoke panel, and the detached checkout of pushed
commit `1892563d`).

Proposed step after owner approval: remove `~/personal_projects/balatro_rl/jobs/v3_silu_confirm/` (frees ~37.2 GB;
kept files remain safely in `archive/v3_silu_confirm/`).

Checks:
1. Code commit `1892563d` is pushed to `origin` and merged to `main`.
2. `archive/v3_silu_confirm/` holds the only copy of these models and panels (Linux box retired).
3. `balatro.v3silucf.chain` is unloaded from `launchd` and 0 processes hold files in the folder.
