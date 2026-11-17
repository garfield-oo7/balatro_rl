# Step 5 path list: archive the old experiment copies and retire them (for the owner's go; nothing removed yet)

21 folders under `~/jru`: `shop10_run`-`shop17_run`, `shop10_work`-`shop21_work`, `wt_launch` (the shop03-shop09
launch copy). After this step `~/jru` holds only `main`, `venvs`, `wheel023`, `wt_sapi` (wheels and engine sources),
`native_obs` (data and kept items), `pre-rust-port` and a few loose scripts; those go when `~/jru` is retired.

## What is kept, in `archive/jru/<path under ~/jru>` (already copied, each file sha256 checked)
- Every file git does not hold (models, finals, manifests, labels, raw results, logs, notes): 12,957 files,
  9.33 GB, stored as 6.05 GB (text gzipped). 424 more already exist in the home or `~/balatro_backup`.
- Checkpoints named anywhere in the project's notes or data (43 distinct steps; the disk-review lists excluded):
  332 files, 1.14 GB.
- Edits to tracked files that were never committed (shop10/11/12 production `data/` CSVs, shop20 `facts/build`
  scripts): saved as patches in `scratch_edits/step5_*`.
- Full record: `step5_manifest.tsv.gz` (path, bytes, sha256, status, where the copy is).

## What is not kept
- 2,131 checkpoint files (7.66 GB) that no note or data file names. Each zip has a copy on Linux (sha256 in the step 1
  lists); their `.json` sidecars go with them. Step 7 (Linux) must check this manifest before thinning Linux
  checkpoints, so these keep one copy.
- 18,897 build and Python-setup files (0.75 GB): Rust `target/`, `__pycache__`, virtual environments, uv cache.
- Everything git holds: all 24 repositories' commits are on GitHub (HEADs, branches, tags; no stashes).

## Also in this step
- Stop the four idle shop19 worker processes (PIDs 73305-73308, started 2 days ago, parent gone, 0% CPU). Their
  working folder is `shop19_work/money/build`.

## Folders
| Folder | du GB |
|---|---:|
| `~/jru/shop10_run` | 0.63 |
| `~/jru/shop11_run` | 0.18 |
| `~/jru/shop12_run` | 1.11 |
| `~/jru/shop13_run` | 1.14 |
| `~/jru/shop14_run` | 0.21 |
| `~/jru/shop15_run` | 0.23 |
| `~/jru/shop16_run` | 0.21 |
| `~/jru/shop17_run` | 0.22 |
| `~/jru/shop10_work` | 3.15 |
| `~/jru/shop11_work` | 0.09 |
| `~/jru/shop12_work` | 0.02 |
| `~/jru/shop13_work` | 0.02 |
| `~/jru/shop14_work` | 0.03 |
| `~/jru/shop15_work` | 0.11 |
| `~/jru/shop16_work` | 0.03 |
| `~/jru/shop17_work` | 0.13 |
| `~/jru/shop18_work` | 2.24 |
| `~/jru/shop19_work` | 7.50 |
| `~/jru/shop20_work` | 10.11 |
| `~/jru/shop21_work` | 4.99 |
| `~/jru/wt_launch` | 4.79 |

## Done (18 Nov 2026, owner's go)

The four idle shop19 workers were stopped, then all 21 folders removed (the first draft of this note said 27; the
list always had 21, and the removal script refused to run until the count was corrected). Free space on the Mac
data volume went from 653.3 to 680.6 GiB (df -k: +27.37 million KiB, about 28 GB).
