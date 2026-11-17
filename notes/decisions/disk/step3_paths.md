# Step 3 path list: slim the production copies (for the owner's go; nothing changed yet)

The production copies are the frozen copies the experiments ran in: `shop10_run`-`shop17_run`, `shop18_work/run`,
`shop19_work/{run,aov}`, `shop20_work/run`, `shop21_work/{run,run_b}`, plus shop21's four panel output folders.
The full file list is `step3_list.tsv.gz` (action, path, bytes).

Two actions:
1. **Remove `data/` files that are byte-identical to the same file in the project home** (sha256 compared on every
   file; 39 of them match the home's gzipped copy after decompression). 28,454 files, 35.9 GB. Files in a copy's
   `data/` that differ from the home are kept.
2. **Compress raw panel output in place** (`results.json`, panel `ckpt/*.jsonl`): 1,433 files, 16.8 GB, expected to
   shrink to about 0.5 GB. Each file goes through `raw_files.gzip_verified` (read back and sha256 checked before the
   original is removed). Old and new sha256 go in `step3_done.tsv.gz`. Every raw `results.json` already has a second
   copy on Linux or in git (backup/README.md); the JSONL holds the same games as its `results.json`.

Not in this step: **training checkpoints** (840 files, 6.2 GB). Every checkpoint step in these copies is named
somewhere in the project's tracked notes or data, so trimming needs a per-experiment retention list; that belongs
to step 5 (archive). All of them also have a copy on Linux since step 1.

| Folder under `~/jru` | `data/` identical to the home: remove (GB) | raw output to compress (GB) |
|---|---:|---:|
| `shop10_run` | 0.99 | 0.61 |
| `shop11_run` | 1.11 | 0.34 |
| `shop12_run` | 1.34 | 0.62 |
| `shop13_run` | 1.58 | 0.63 |
| `shop14_run` | 1.69 | 0.63 |
| `shop15_run` | 1.93 | 0.82 |
| `shop16_run` | 1.99 | 0.33 |
| `shop17_run` | 2.18 | 0.67 |
| `shop18_work/run` | 3.74 | 4.15 |
| `shop19_work/run` | 5.04 | 6.21 |
| `shop19_work/aov` | 3.10 | 1.07 |
| `shop20_work/run` | 3.71 | 0.00 |
| `shop21_work/run` | 3.76 | 0.00 |
| `shop21_work/run_b` | 3.76 | 0.00 |
| `shop21_work/smoke_games_A_976020` | 0.00 | 0.00 |
| `shop21_work/smoke_games_B_976020` | 0.00 | 0.00 |
| `shop21_work/stageA_games_A_933150` | 0.00 | 0.17 |
| `shop21_work/stageB_games_B_952000` | 0.00 | 0.56 |
| **Total** | **35.91** | **16.83** |

## Done (17 Nov 2026, owner's go)

Every listed file was handled; none had changed since the list (each `data/` file re-hashed against the home just
before removal). Removed 28,454 identical `data/` files (35.91 GB); compressed 1,433 raw files (16.83 GB), each read
back and sha256 checked before its original went. Record with old and new sha256: `step3_done.tsv.gz`. Free space on
the Mac data volume went from 534.1 to 576.2 GiB (df -k: +42.10 million KiB, about 43 GB). Less than the listed 52 GB
because some of the removed files were clones sharing blocks with copies that remain.
