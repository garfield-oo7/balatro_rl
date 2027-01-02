# Retention: the champion and the annealed copies (1 Jan 2027)

Copied, never moved. `archive_copy.py HOME --check` re-reads both sides; it last passed on 1 Jan 2027, 05:06 SGT.

| Archive | Files | Size | Holds |
|---|---:|---:|---|
| `archive/v3_synergy_compact/` | 136 | 2,160.7 MiB | s1-s3 run folders (final, 50M to 200M checkpoints, manifest, `artifacts.jsonl`), every panel, training logs, the pre-launch screens' panels and logs |
| `archive/v3_anneal_200m/` | 57 | 701.9 MiB | s7-s9 run folders, the six-copy V3_DEV panel, training logs |
| `archive/v3_low_rate_tail/` | 112 | 444.6 MiB | the six 250M run folders, both V3_DEV panels, the champion replay with its offer log, logs and launch files |
| `archive/v3_half_lr/` | 127 | 1,366.1 MiB | s13-s18 run folders (50M to 200M checkpoints), both V3_DEV panels, training logs, launch files |
| `archive/v3_copier_facts/` | 140 | 615.8 MiB | the six 250M run folders with the copier facts, both V3_DEV panels, logs and launch files |
| `archive/v3_long_horizon/` | 188 | 1,459.5 MiB | **the champion since 2 Jan**: s19-s24 run folders (50M to 200M checkpoints), both V3_DEV panels, the V3_CONF_1 panel, logs, launch files |

Final networks (sha256, first 12): s1 `909823578d03`, s2 `9b2c0d73c5cd`, s3 `12c99da491a9`, s7 `efb0e2c7e175`,
s8 `edc2fde953cd`, s9 `f68f3d931778`. Half-rate copies: s13 `38e9c28dbead`, s14 `dc1862669314`, s15 `0bb4b34d5436`,
s16 `ecf89da0221d`, s17 `a2d8525cfd47`, s18 `fa4d3806d67b`. Copier facts, 250M: s1 `857198a75a1e`, s2 `e3b87ccee18d`, s3 `662eb5ba3c84`, s7 `9a61132374fb`,
s8 `1491afe6c0d2`, s9 `f0f375c7895f`. Longer horizon: s19 `f6eb9f7ca225`, s20 `901063ca1bc8`,
s21 `f5225ba53e9f`, s22 `e3ee897a5f85`, s23 `8aecf88facf2`, s24 `1bd31858ab2c`. They equal the hashes pinned in the panels.

**These are copies on the same disk.** They protect against a job-folder clean-up, not against losing the Mac.

**Not archived yet:** the networks of `v3_synergy_prior`, `v3_synergy_compact_300m`, `v3_sell_floor_screen`,
`v3_capacity_sell_anneal` and `v3_capacity_lr_screen` still live only under `jobs/`. Their results are in `data/`.

**Deleted on 2 Jan 2027 with the owner's approval:** `jobs/v3_half_lr` (2.3 GB). All 127 files of `archive/v3_half_lr/` were re-read and matched their sha256
first. Only smoke and control runs, their logs and panels, and an empty error log were not in the archive. `archive_copy.py` can no longer re-read that
job folder, so check that archive against its `manifest.sha256.tsv`.

**Nothing else was deleted.** `jobs/v3_low_rate_tail` forks from the archive, not
from the job folders.

The older archives `v3_hand_moves_fork100m` and `v3_synergy_stack_v2` did not keep `artifacts.jsonl`. Keep whole run
folders from now on, as `archive_copy.py` does.
