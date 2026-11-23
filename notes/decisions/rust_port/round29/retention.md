# Round 29 retention (close-out storage step, 23 Nov 2026 about 04:05 SGT; removals approved and done 10:24 SGT)

Round 29 (LHF, entry 68) trained nothing, so it has no finals or milestone checkpoints. The start models are the
three shop13c finals, kept where they already were: Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (`final.zip` and `manifest.json`), Mac `archive/jru/shop20_work/
run/runs/...` (`final.zip`). Their sha256: `final.zip` 164f0d2c / e0a25f7e / 68de30e4, `manifest.json` 7a0bd584 /
0ff1333a / 83a6cc52. The job copies hold copies of these only (checked below).
`notes/decisions/disk/backup/` (checked 23 Nov): `mac_only.sha256` lists the three `final.zip` (the disk review's
Mac-to-Linux copies, now in the Linux backup above), and the two hash tables hold 12-13 copies of each across both
machines. The manifests are not in those lists; their copies are compared directly below. No list there names a
Round 29 file (they predate it), so this round's lists are added in `disk/backup/round29/`.

This step copied files and removed nothing. The job copies stay in place until the owner approves the list at the
end of this note.

## Committed record (git)

- Stage B pairs: `data/round29_lhf_980000/pairs.csv` (sha256 3dd18b89…, 3,000 rows) and its README, written by
  `scripts/round29_record.py build`. `round29_record.py check` reads only pairs.csv and the readout, and reproduces
  P, the win difference, Delta1, the exposure, the first F fight by boss and the pair counts to 1e-12.
- Panel rows: `data/jackdaw_0.2.3/`, rows `shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4` (from `results.json.gz` sha256
  57781a4d…, panel receipt 493b2335).
- Receipts and readouts: `round29/smoke/`, `round29/stageA/`, `round29/stageB/` (readoutB.json d99bef1c…, HELPS
  receipt d6ac05f9…, every chunk's list, receipt and check log), `round29/panel/`.

## Raw record (kept, outside git)

| Copy | Where | Files | Size | Integrity |
|---|---|---|---|---|
| Linux originals copied: the 40 Stage B outs (pulled from the Mac, same bytes), the panel out, the smoke outs of both machines, the Stage A outs, the Linux status, deploy and check logs, the deployed committer script | Linux `archive/round29/{out,logs,stageB}` | 824 | 104 MB | `archive/round29/files.txt` and `sha256.txt` (sha256 of the list c323383a…) taken from the originals in `jobs/round29`; after `rsync --files-from`: `sha256sum -c` 824 OK, 0 failed; 824 files found |
| Mac originals copied: every Mac out, status file, marker, token, list, log and launcher | Mac `archive/round29/{out,panel,stageB}` and `archive/round29/stageA.sh` | 972 | 103 MB | `files.txt` and `sha256.txt` (ac2a6d43…) from the originals; after the copy `shasum -a 256 -c` 972 OK, 0 failed; 972 files found |
| Second copy of the Linux-only files | Mac `~/balatro_backup/from_linux/round29/` | 73 | 1.0 MB | rsync by explicit list (`files.txt` there); `shasum -a 256 -c sha256.txt` (3a266b9a…) 73 OK, 0 failed |
| Second copy of the Mac-only files | Linux `~/balatro_backup/from_mac/round29/` | 221 | 0.9 MB | rsync by explicit list (`files.txt` there); `sha256sum -c sha256.txt` (56bbc4aa…) 221 OK, 0 failed |

How the one-machine-only files were found: both machines' job folders were hashed. A file counted as present on the
other machine only when the same relative path held the same sha256. A join on the hash alone would count every
empty `*_DONE` and `*_TOKEN` marker as copied. 751 paths are on both machines with the same bytes. No path holds
different bytes on the two machines.

- **Linux only (73):** `out/smoke_linux/` (15 files) and `out/smoke_linux{.log,.sha256,_DONE,_finalize.log,
  _status.txt}`, the 40 `out/B??_{control,treatment}.files` and `out/panel_LHF2RR78AOa4.files` (file lists of the
  pulls; the `.sha256` lists are on both machines), `out/STAGEB_ALL_DONE`, `out/sizing.json`, `out/smoke.json`,
  `out/stageA.json`, `out/smoke_check.log`, `out/stageA_check.log`, `out/panel_export.log`, `out/pin_archive.log`,
  `out/pins.sha256`, `logs/stageB_linux_status.txt`, `logs/stageB_deploy.files`, `stageB/stageB_linux.sh`.
- **Mac only (221):** per chunk the `_TOKEN`, `_list.txt`, `_list.receipt.json`, `_control.log`, `_treatment.log`,
  `_control_DONE`, `_treatment_DONE` and the two `_finalize.log` files; the panel, smoke and Stage A logs and markers;
  `out/stageB_status.txt`; `panel/` (the launcher and its copies of the readout and receipt); `stageB/` (the
  dispatcher, the schedule, the 20 control lists, the sizing record); `stageA.sh`.

Key raw files and their sha256 (results files, as bound in the receipts and readouts):

| Out | results.json.gz sha256 |
|---|---|
| 40 Stage B outs `B00`-`B19` `_control` / `_treatment` | as listed in `round29/stageB/readoutB.json` `chunks` (for example B00 afabb72e… / 5dd2aed6…) |
| `panel_LHF2RR78AOa4` | 57781a4dbee348631ca5b57cc469f4a4d405d36e62a18952a6ad00473e5e0b98 |
| `smoke_mac` / `smoke_linux` | 38ac360a3338638b56824a6b2819668ee9bf9b1fff5175b58ceec324b24b2f49 / 7d23f462355434f7fae3b68a01d0df98c41119d19c6d7ba0c4e88fcb6c2c78aa |
| `stageA_treatment` / `stageA_rerun` | a7ec9849d0bad281e1a35f19255d61837c8d703246fa54e8b79a78b7f8dfad64 / dc0bb2b12bbf211e5a23fe1f8afce900c7efed16d18930f1e5e1651b18478982 |

**The record rebuilds from the archive.** `round29_record.py build --raw ~/personal_projects/balatro_rl/archive/
round29/out` into a scratch folder gave a pairs.csv and README byte-identical to the committed ones, and its check
passed.

**Already finalized; not finalized again.** Every out on both machines has `finalized.json`: the operator scripts
finalized each job right after it ended (`round29/stageB/README.md` item 4). The receipts bind those bytes, and
finalizing again would change them. `finalize_panel.py` was not run in this step.

The committed records (`progress.tsv`, the receipts, the campaign log, entry 68, the council notes) name the files at
their `jobs/round29/...` paths and the lists at their `round29-sched` paths. The sha256 lists in each archive identify
the same files under `archive/round29/`.

## Removal request (needs Agam's approval)

**Before approving: what stops working after the removals.** `round29/stageB/progress.tsv` names the outs by their
absolute `jobs/round29/out/...` paths and the lists and receipts by their `round29-sched` paths, and the readout binds
that table by sha256 (`inputs.chunks_tsv_sha256` a8f804d3), so it cannot be edited to point elsewhere. After the
removals, `round29_check.py stage-b` (and `chunk`) no longer find their inputs. To rerun them later, recreate the old
paths first (added 23 Nov after the Sol trail review):
1. Recreate the parent folder, which the removals also take away: `mkdir -p ~/personal_projects/balatro_rl/jobs/round29`.
2. Link the archived outs (the same bytes, sha256-checked):
   `ln -s ~/personal_projects/balatro_rl/archive/round29/out ~/personal_projects/balatro_rl/jobs/round29/out`.
3. From the home checkout `~/personal_projects/balatro_rl`, recreate the lists checkout at the commit `progress.tsv`
   was written against: `git worktree add --detach ~/.t3/worktrees/balatro_rl/round29-sched 0777730e7`. Its
   `notes/decisions/rust_port/round29/stageB/lists/` is byte-identical to the committed folder. At any other commit,
   check the list and receipt sha256 against `progress.tsv` and `readoutB.json` before use.

Reproducing the statistics from the committed pairs (`round29_record.py check`) needs none of these paths. The record
needs no workaround:
`scripts/round29_record.py build --raw ~/personal_projects/balatro_rl/archive/round29/out` (its default `--raw` is the
job folder), and `check` reads only git.

The four sha256 lists (both archives and both second copies) are also committed in
`notes/decisions/disk/backup/round29/` (`linux_archive.sha256`, `mac_archive.sha256`, `from_mac.sha256`,
`from_linux.sha256`), the folder AGENTS.md says to check before any removal.

Nothing below is a last copy. Each row names where the second copy lives. Checked 23 Nov about 04:00 SGT, after a
`git fetch`. No Round 29 systemd unit or process is running on Linux, and no panel process on the Mac.

| Path | Size | Second copy, and why it is safe |
|---|---|---|
| Linux `~/personal_projects/balatro_rl/jobs/round29/run` (git worktree at e1bb69cf9, admin entry `.git/worktrees/run`; remove with `git worktree remove`) | 4.0 GB (4,203,844 KB) | e1bb69cf9 is on `origin/jackdaw-rust-upgrade`. `git status --porcelain --ignored`: no tracked change, no untracked file; ignored only `scripts/__pycache__/` and `runs/.../shop13c_s{1,2,3}/{final.zip,manifest.json}`, whose sha256 equal the Linux backup copies named above |
| Linux `~/personal_projects/balatro_rl/jobs/round29/out` | 103 MB (105,508 KB) | every file in Linux `archive/round29/out` (824-file list, sha256 checked); Mac-only and Linux-only files also in the backups above |
| Linux `~/personal_projects/balatro_rl/jobs/round29/logs` | 20 KB | Linux `archive/round29/logs`; Mac `~/balatro_backup/from_linux/round29/logs` |
| Linux `~/personal_projects/balatro_rl/jobs/round29/stageB` (the deployed `stageB_linux.sh`) | 20 KB | Linux `archive/round29/stageB`; Mac `~/balatro_backup/from_linux/round29/stageB/stageB_linux.sh`; git `round29/stageB/stageB_linux.sh` (byte-identical) |
| Mac `~/personal_projects/balatro_rl/jobs/round29/run` (APFS clone with its own `.git`, detached HEAD e1bb69cf9) | 4.3 GB nominal (4,532,752 KB; an APFS clone, so less is freed) | `git status --porcelain --ignored`: no tracked change, no untracked file; ignored only `__pycache__` folders, `logs/run0{7,8}_s{1,2,3}.log` (sha256 equal to the Mac home `logs/`) and the six model files (`final.zip` equal to the Mac archive copies, `manifest.json` equal to the Linux backup). Local branches `exp/run04-run05-5M` aec88ded, `jackdaw-rust-upgrade` e1bb69cf, `main` 9ef99c07, `worktree-agent-a9b3aca9a585fceaa` 7a81dfdc are all on origin branches; no stash |
| Mac `~/personal_projects/balatro_rl/jobs/round29/out` | 103 MB (105,272 KB) | Mac `archive/round29/out` (972-file list, sha256 checked); Mac-only files also in Linux `~/balatro_backup/from_mac/round29/` |
| Mac `~/personal_projects/balatro_rl/jobs/round29/panel` | 44 KB | Mac `archive/round29/panel`; Linux `~/balatro_backup/from_mac/round29/panel` |
| Mac `~/personal_projects/balatro_rl/jobs/round29/stageB` | 168 KB | Mac `archive/round29/stageB`; Linux `~/balatro_backup/from_mac/round29/stageB`; the scripts and lists also in git |
| Mac `~/personal_projects/balatro_rl/jobs/round29/stageA.sh` | 4 KB | Mac `archive/round29/stageA.sh`; Linux `~/balatro_backup/from_mac/round29/stageA.sh`; git `round29/stageA.sh` |
| Linux `~/.t3/worktrees/balatro_rl/round29-sched` (git worktree, detached HEAD 0777730e7, admin entry `.git/worktrees/round29-sched`; remove with `git worktree remove`) | 4.1 GB (4,254,188 KB) | 0777730e7 is on `origin/jackdaw-rust-upgrade`. `git status --porcelain --ignored`: clean, ignored only `scripts/__pycache__/`. `notes/decisions/rust_port/round29/` there is identical to the committed folder (`diff -rq`: no difference), so the lists and receipts that `progress.tsv` names by their `round29-sched` paths are in git with the same bytes |

After removal the empty `jobs/round29` folders go too.

**Mac model manifests.** The Mac archive holds the three shop13c `final.zip` but no `manifest.json`. On the Mac the
manifests exist only in job copies: `jobs/round27/{run,panel}`, `jobs/round29/run` and `jobs/shop26/build`. Removing
`jobs/round29/run` leaves the others, and the Linux backup holds all three. If every Mac job copy is removed later,
copy the three manifests into the Mac archive first if a Mac copy is wanted.

**Also present, not on this list.** Other Round 29 worktrees on Linux, all clean with their heads on origin: the
thread's own `round29-d0b6d924b04f5652` (branch `round29`), `round29-notes` (detached at 79bf09ba4), and the T3 child
worktrees of the branches `round29-stageB`, `round29-panel` and `round29-secondaries` (4.0 GB each). They belong to
running or finished T3 threads, and the brief did not ask for them. The owner or the Round 29 thread decides on them.

## Disk after this step, before removals (`scripts/disk_report.py`)

- Linux: 187.70 GB free of 501.81 GB; home 28.16 GB (jobs 12.83 GB, archive 1.99 GB).
- Mac: 645.90 GB free of 994.61 GB; home 40.00 GB (jobs 17.82 GB, archive 11.26 GB).

## Removals done (owner approval, 23 Nov 2026)

Agam approved the whole removal list above ("yes remove it", 23 Nov). Done at 10:24 SGT (02:24Z), after these
checks were run again just before removing:
- Archives and second copies still intact: Linux `archive/round29` 824 OK and `~/balatro_backup/from_mac/round29` 221 OK;
  Mac `archive/round29` 972 OK and `~/balatro_backup/from_linux/round29` 73 OK; 0 failed in each.
- No Round 29 process or unit running on either machine.
- Both git worktrees were still clean at e1bb69cf9 and 0777730e7, which are on `origin/jackdaw-rust-upgrade`. The Mac
  `run` had no tracked change, no untracked file and no stash.
- The ignored model files in both `run` copies matched the kept copies by sha256: `final.zip` 164f0d2c / e0a25f7e /
  68de30e4 and `manifest.json` 7a0bd584 / 0ff1333a / 83a6cc52. The Mac `logs/run0{7,8}_s*.log` matched the Mac home
  `logs/`.

Removed:
- Linux: `git worktree remove jobs/round29/run`, `git worktree remove ~/.t3/worktrees/balatro_rl/round29-sched`,
  `rm -r jobs/round29/{out,logs,stageB}`, `rmdir jobs/round29`.
- Mac: `rm -rf jobs/round29/{run,out,panel,stageB}`, `rm jobs/round29/stageA.sh`, `rmdir jobs/round29`.

Nothing else was removed. The other Round 29 worktrees (`round29-d0b6d924b04f5652`, `round29-notes` and the T3 child
worktrees) remain as before. The Round 27 and Round 28 cleanups are still unapproved.
To rerun `round29_check.py stage-b` or `chunk` later, recreate the old paths first; the three steps are under
"Removal request" above.

Disk afterwards (`scripts/disk_report.py`). Free space also moves with the Round 30 jobs running at the same time, so
compare the home and jobs figures, not free space:
- Linux: home 23.86 GB (was 28.16), jobs 8.42 GB (was 12.83); the `round29-sched` worktree (4.1 GB) was outside the
  home. 165.51 GB free of 501.81 GB.
- Mac: home 35.26 GB (was 40.00), jobs 13.07 GB (was 17.82; nominal, the `run` copy was an APFS clone). 643.80 GB
  free of 994.61 GB.
