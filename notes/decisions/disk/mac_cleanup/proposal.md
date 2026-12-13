# Mac clean-up: inventory and removal proposal (13 Dec 2026, about 12:05 SGT)

Requested by the owner on 13 Dec, late morning: clean up `~/jru`, the loose files in the Mac home folder (`~`), and
the old job copies under `~/personal_projects/balatro_rl/jobs/`. **Nothing has been removed or moved.** Each list
below waits for the owner's approval of its exact paths (AGENTS.md "Clean-up approvals").

The Mac has 474 GiB free of 926 GiB, so this clean-up frees space but does not urgently need to.

## How each file was checked

`coverage.py` (this folder) walks every regular file under each candidate folder and puts it in one class:

| Class | Meaning |
|---|---|
| `git` | tracked by the folder's own repository, unmodified, at a HEAD that is on `origin`, with no unpushed commits or stashes |
| `gitmeta` | inside such a repository's `.git` folder |
| `cache` | rebuildable: `__pycache__`, `.pytest_cache`, `*.pyc`, venvs, `uvcache`, Rust `target*`, `pyroot*` |
| `mac` | a file with the same sha256 exists on this Mac outside the candidates (`archive/`, `~/balatro_backup/`, the home checkout) |
| `NONE` | no other copy found |

The per-file results (path, bytes, class, sha256, where the other copy is) are in `coverage/<folder>.tsv.gz`, and the
totals are in `coverage/summary.txt`. The run took a few minutes at `nice 19` with 3 processes, while v3.0 was training.

Linux second copies are present by size (`du` of `devbox:~/balatro_backup/from_mac/`, not re-hashed): `round31` 387 MB, `shop26c`
11 GB, `jru` 20 GB. The move thread keeps all of Linux `~/balatro_backup`. The `linux_listed` column in the
per-file results reads only the lists in `disk/backup/` (not the shop26c or round31 lists), so it under-reports.

**Git history outside the files.** `gitmeta` assumes a repository's `.git` holds nothing beyond `origin`, so each
repository was also checked for commits that are not in the home repository (`rev-list --all --reflog --not
--remotes`) and for refs outside `refs/heads` and `refs/remotes`. Every job copy: none. `~/jru/main`: 88 commits,
all of them T3 checkpoint refs (`refs/t3/orchestration-v2/checkpoints/...`, T3's per-turn snapshots for the threads of
the retired project), and nothing else. No repository uses alternates, and no link under the home, `~/.cache`,
`~/.t3`, `~/.claude` or `~/.codex` points into `~/jru`.

**The manifests.** The parts of `~/jru` removed on 18 Nov (`native_obs`, `wt_sapi`, `wheel023`, `pre-rust-port`,
`venvs`, loose files) were archived to `archive/jru/` under `disk/step2,4,5,9_manifest.tsv.gz` and are not touched
here. Only `~/jru/main` remains, and every file in it is in git.

## A. Remove: every file has another copy

| # | Path | Size (du) | What it is | Where the copies are |
|---|---|---:|---|---|
| A1 | `~/jru` | 4.3 GB | The old checkout `~/jru/main` (retired 18 Nov, `retire_jru_paths.md`), clean at b101cccb on `jackdaw-rust-upgrade`; 3.5 GB of it is git-tracked `data/` | git (6,192 files) and `.git`; only `__pycache__` and one `.DS_Store` are untracked. The 88 T3 checkpoint commits exist only here: proposed to keep them by fetching them into the home repository under a local ref namespace (`git fetch ~/jru/main 'refs/t3/*:refs/jru-archive/t3/*'`, not pushed) before removal. **First, the owner archives the T3 project "balatro_rl OLD ~/jru/main (retired, do not use)" in the T3 app** |
| A2 | `jobs/round31` | 4.8 GB | Round 31 run copy (c236e8c12), `out/`, `closeout/`, launchers | run: git. 2,295 untracked files (0.43 GB): same sha256 in `archive/round31` (2,274) and others in `archive/`; Linux `from_mac/round31`. This is the removal request in `rust_port/round31/retention.md` (24 Nov) |
| A3 | `jobs/round32` | 8.8 GB | Round 32 Phase 1 copies `run` (cb467126a) and `analysis` (5f4c3b9e3) | git. The 18 untracked files are the pinned shop13c models (same sha256 in `archive/`). Caveat: the Round 32 records give absolute model paths under `jobs/round32/run/runs/`; those paths will no longer resolve, but the same files are in `archive/jru/shop20_work/run/runs/` (`round32/closeout/retention.md`, removal item 5) |
| A4 | `jobs/round32_p2` | 4.4 GB | Round 32 Phase 2 copy `run` (55c1d1178) and `tmp/` | git. 1,743 untracked files in `archive/` (mostly `from_linux_2026-12-13`). **`tmp/pt` (797 files, 34 MB) has no other copy: it is the pytest scratch folder (basetemp), which every test run creates again.** Listed for removal in the Round 32 retention note |
| A5 | `jobs/round34` | 1.3 GB | Round 34 run copy (da134013e, on `origin/round34-run`); `out/` is empty | git. The 18 untracked files are the shop13c models, which are in `archive/`. The owner closed Round 34 on 12 Dec (v3 decision D5) |
| A6 | `jobs/shop26` | 4.0 GB | shop26 Stage B build copy (0314a13b2) | git. The 13 untracked files are in `archive/` |
| A7 | `jobs/shop26c` | 31 GB | shop26 Stage C: `build`, `run`, `module`, `out`, `kk_out`, `c2o_queue.sh` | git 8.7 GB. 3,340 untracked files (20.7 GB) are in `archive/shop26c` (1,981 files, 20.4 GB) or elsewhere in `archive/`. The 156 `NONE` files (1.2 GB) are uncompressed CSVs under `run/data/jackdaw_0.2.3/shop26c/`; all 156 match, byte for byte, the decompressed `.csv.gz` rows in git (`origin/main`). 41,495 cache files (1.9 GB: venv, uvcache, target) can be rebuilt from `stageC/build/mac_build.sh`. Linux `from_mac/shop26c`. This is the removal request in `shop26/stageC/retention.md` |
| A8 | `jobs/round24`, `jobs/shop25` | 0 | Empty folders | none needed |
| A9 | `.claude/worktrees/agent-a9b3aca9a585fceaa` in the home, and its branch `worktree-agent-a9b3aca9a585fceaa` | 9.8 MB | A leftover agent worktree from 16 Oct, at 7a81dfdc (on `origin`) | git. Its only untracked files are 67 copies of `.claude/` skill files, all identical to the home's `.claude/` |
| A10 | `~/shop26c_archive.sha256`, `~/shop26c_source.sha256`, `~/shop26c_archive_items.txt`, `~/refused_run_compare.py`, `~/refused_run_compare.json`, `~/stageB_out.sha256` | 10.1 MB | shop26 close-out working files (25 Nov) | identical copies in git: `disk/backup/shop26c/` (the two hash lists, as `.gz`, and the items list), `rust_port/shop26/stageC/closeout/` (the comparison script and its output), `stageC/storage/stageB_out.sha256.gz` |

**Space.** The `du` total is about 59 GB, but APFS clones share blocks. `archive/shop26c` was made with `cp -c` from
`jobs/shop26c`, and each job copy started as a clone of the home checkout, so removing them frees less than 59 GB:
for `jobs/shop26c`, probably about 10 GB rather than 31. `df` will be recorded before and after.

## B. Move into the archive: no copy in git

| # | Path | Size | What it is | Proposed place |
|---|---|---:|---|---|
| B1 | `~/archive_shop26c.sh`, `~/hashtree_shop26c.py` | 2 KB | The scripts that built `archive/shop26c` and its hash lists | `archive/shop26c/home_loose/` |
| B2 | `~/linux_rows.sha256`, `~/linux_rows_raw.sha256` | 187 KB | sha256 lists of the shop26c C1 data rows as they stood on Linux on 25 Nov (747 files each; one list for `.csv`, one for `.csv.gz`). They match git only in part (279 and 45 rows), so they record an intermediate state. No note refers to them | `archive/shop26c/home_loose/` |

## C. Keep (no action proposed)

- `jobs/v3/` and `jobs/v3_diag/`: the Linux thread's live v3 work (training, and the dead-end replay folder).
- `archive/` (about 75 GB, including `from_linux_2026-12-13` 44 GB, the copy made by the Linux move): this is the
  kept record.
- `~/balatro_backup/from_linux` (13 GB): the Mac's second copies of former Linux-only models and results. The Linux
  project home is being removed and its data now sits in `archive/from_linux_2026-12-13`, on the same disk. Keep
  this folder until the move thread has closed and someone has checked which files still have two separate copies.

## D. Not project files: for the owner to sort

Non-project folders in `~` (other projects' scratch, personal folders, Downloads and the like): listed to the
owner in the thread, not here. I did not open them.

## Procedure once approved

1. Run `df -h ~`, then run `coverage.py` again on the approved folders. Stop if any `NONE` file appears other than
   the known ones (`round32_p2/tmp/pt`, the 156 shop26c CSVs, `~/jru/.DS_Store`), or if a job copy's HEAD or
   status has changed.
2. A1 only after the T3 project is archived (`t3_project_list` shows `archivedAt` for it): fetch the T3 checkpoint
   refs as above and check that all 88 resolve in the home repository, then check that no process has files open under it (`lsof +D ~/jru`), then
   `rm -rf ~/jru`.
3. A2-A8: `rm -rf` each approved `jobs/<name>` folder, one at a time, never `jobs/v3*`.
4. A9: `git worktree remove --force` (force only because of the untracked skill copies), then `git branch -d`.
5. A10 and B: B first (`mkdir -p archive/shop26c/home_loose && mv ...`), then remove A10.
6. Record what was removed, `df` before and after, and `scripts/disk_report.py` in `removed.md` next to this note.
