# Round 27 retention (close-out storage step, 21 Nov 2026; removals wait for the owner)

Round 27 (RR78, entry 66) trained nothing: no finals or milestone checkpoints. The start models are the shop13c
finals, kept where they were (Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/
shop13c_s{1,2,3}/`, Mac `archive/jru/shop20_work/run/runs/...`; `final.zip` sha256 164f0d2c / e0a25f7e / 68de30e4).
The job copies hold duplicates only (checked 21 Nov, below).

## Raw record (kept)

Recorded cells for the result: `data/round27_rr78_966000/` (git). Panel rows: `data/jackdaw_0.2.3/` (git), rows
`shop13c_s{1,2,3}+ov2+shopLH2RRAOa4` (0c958d2f0) and `+shopLH2RR78AOa4` (64a65a84e).

| Copy | Where | Files | Size | Integrity |
|---|---|---|---|---|
| Linux: second copy of every Mac out (`from_mac/`), the Linux identity games and markers (`out/`), the Linux scripts, status and transfer lists (`logs/`) | Linux `archive/round27/{from_mac,out,logs}` | 530 | 1.2 GB | `archive/round27/files.txt`, `sha256.txt` written before the move; after the move `sha256sum -c`: 530 OK, 0 failed; 530 files found |
| Mac originals: every Mac out, status file, marker, token, list, log and launcher | Mac `archive/round27/{out,logs}` | 618 | 1.2 GB | `files.txt`, `sha256.txt` written before the move; after the move `shasum -a 256 -c`: 618 OK, 0 failed; 618 files found |
| Second copy of the Linux-only files | Mac `~/balatro_backup/from_linux/round27/` | 9 | 13 MB | rsync by explicit list (`files.txt` there); `shasum -a 256 -c sha256.txt`: 9 OK, 0 failed |
| Second copy of the Mac-only files | Linux `~/balatro_backup/from_mac/round27/` | 97 | under 1 MB | rsync by explicit list (`files.txt` there); `sha256sum -c sha256.txt`: 97 OK, 0 failed |

How the one-machine-only files were found: both machines' `out`, `logs` (and Linux `from_mac`) were hashed, and a
file counted as present on the other machine only when the same relative path (Mac `out/X` and `logs/X` against
Linux `from_mac/X`, `out/X`, `logs/X`) held the same sha256. A join on the hash alone would have counted every empty
`*_DONE` and `*_TOKEN` marker as copied. No path held different bytes on the two machines.

- **Linux only (9):** `out/identity_linux/` (results.json, manifest.json, two ckpt JSONL), `out/identity_linux_DONE`,
  `out/STAGEB_ALL_DONE`, `logs/identity_linux.sh`, `logs/stageB_linux.sh`, `logs/stageB_linux_status.txt`.
- **Mac only (97):** per chunk `B01`-`B12` the `_TOKEN`, `_list.txt`, `_control.log`, `_treatment.log`,
  `_control_DONE` and `_treatment_DONE` files (72); `smoke*.log`, `smoke.sh`, `smoke_DONE`; `stageA*.log`,
  `stageA*.sh`, `stageA_DONE`, `stageA_rerun.txt`, `stageA_treatment.txt`; `stageB_mac.{sh,log}`,
  `stageB_status.txt`, `stageB_games_DONE`; `panel_rr{,78}.{sh,log}`.
- Already on both before this step: the Mac game outs (Linux `from_mac/`, pulled with the `xfer*.sha256` lists) and
  the per-chunk transfer lists (`logs/xfer_B*`, the same bytes on both).

**Not used:** `out/identity_linux` (40 games, deals 968000-968019, LH2RRAOa4 and LH2RR78AOa4 on copy 1). The owner
cancelled the Linux-Mac comparison at 14:32 SGT 20 Nov; the Mac half never ran. Kept and labelled, as entry 66 says.

**Not compressed.** `scripts/finalize_panel.py` needs a range (`seed_offset`); the list runs (`B*_treatment`,
`smoke_treatment`, `stageA_treatment`, `stageA_rerun`) have none and stay as written. The range runs
`B*_control` and `out/identity_linux` were also left uncompressed: the `B*_control` bytes are the ones the
`xfer_B*.sha256` lists name, and finalizing deletes the uncompressed file, which this step did not do. Finalizing
later also changes bytes listed in `archive/round27/sha256.txt` (and, for `identity_linux`, the Mac backup's list), so
those lists would need rewriting. The two panels and `smoke_control` were finalized on the Mac before transfer. Compressing the rest would save
about 1.1 GB on each machine (estimate: 1.15 GB of uncompressed JSON at the 30-45x ratio finalize_panel.py states); it needs a list-run finalizer and the owner's approval.

The committed records (`round27/stageB/chunks.tsv`, the campaign log, `handoff.md`, entry 66, the result reviews) name the files at
their old `jobs/round27/...` paths; the sha256 lists in each archive identify them there.

## Proposed removals (need the owner's approval; nothing below is unique)

| Path | Size | Why it is safe |
|---|---|---|
| Linux `~/personal_projects/balatro_rl/jobs/round27/run` (git worktree at 2342c2b9f, admin entry `.git/worktrees/run2`; remove with `git worktree remove`) | 3.9 GB | 2342c2b9f is on `origin/jackdaw-rust-upgrade`, `origin/main` and `origin/round27`. `git status --porcelain --ignored`: no tracked change, no untracked file; ignored only `scripts/__pycache__/` and `runs/.../shop13c_s{1,2,3}/{final.zip,manifest.json}`, whose sha256 equal the Linux backup copies above (manifests 7a0bd584 / 0ff1333a / 83a6cc52) |
| Mac `~/personal_projects/balatro_rl/jobs/round27/run` (APFS clone with its own `.git`, HEAD 2342c2b9f) | 4.1 GB nominal | `git status --porcelain --ignored`: no tracked change, no untracked file; ignored only `logs/run0{7,8}_s{1,2,3}.log` (sha256 equal to the Mac home `logs/`) and the same six model files (`final.zip` equal to the Mac archive copies). Local branches `exp/run04-run05-5M` aec88ded, `jackdaw-rust-upgrade` 91cf3f0a, `main` 9ef99c07, `worktree-agent-a9b3aca9a585fceaa` 7a81dfdc are all contained in origin branches (checked on Linux after a fetch); no stash |
| Mac `~/personal_projects/balatro_rl/jobs/round27/panel` (APFS clone, HEAD 91cf3f0a, the LH2RRAOa4 panel's job copy) | 4.1 GB nominal | as Mac `run`: same refs, same ignored files with the same sha256; 91cf3f0a is on `origin/jackdaw-rust-upgrade` and `origin/main` |

After removal the empty `jobs/round27` folders go too. The outs, logs and status files are no longer in `jobs/round27`;
they are in the archives above.

**Model manifests on the Mac.** The Mac archive holds the three shop13c `final.zip` but no `manifest.json`. On the Mac
the manifests exist only in job copies: `jobs/round27/{run,panel}`, `jobs/shop25/run`, `jobs/round24/run` (s2, s3) and
`jobs/shop26/build`. The Linux backup copies match, so no removal here loses a last copy. If every Mac job copy is
removed, the Mac keeps no manifest; copy the three into the Mac archive next to the `final.zip` first if a Mac copy
is wanted.

Disk after this step, before removals (`scripts/disk_report.py`): Linux 246.04 GB free of 501.81 GB (home 30.42 GB,
jobs 15.73 GB); Mac 649.81 GB free of 994.61 GB (home 43.45 GB, jobs 21.61 GB).

## Removals done (owner's approval, 23 Nov 2026; by the Round 30 thread, 13:30 SGT)
Agam asked in the Round 30 thread to clean up Round 27 and Round 28. Rechecked before removing:
- Linux `jobs/round27/run`: already gone before this step (not in `git worktree list`; nothing to remove).
- Mac `jobs/round27/run` (HEAD 2342c2b9) and `jobs/round27/panel` (HEAD 91cf3f0a): no tracked change, no untracked file,
  no stash; every local branch (aec88ded, 91cf3f0a, 9ef99c07, 7a81dfdc) and both HEADs contained in origin branches; the
  six ignored logs equal the Mac home `logs/` by sha256; each `final.zip` equals the Mac archive copy
  (`archive/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`, 164f0d2c / e0a25f7e /
  68de30e4). The three `manifest.json` (7a0bd584 / 0ff1333a / 83a6cc52) had no Mac archive copy, so they were first
  copied next to those `final.zip` files (sha256 checked); Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/...`
  also holds them.
- Removed: Mac `jobs/round27/run`, `jobs/round27/panel` and the empty `jobs/round27`. Mac disk after: 599 GiB free.
