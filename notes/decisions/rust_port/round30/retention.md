# Round 30 retention (close-out storage step, 23 Nov 2026 about 20:55 SGT; Linux side done, Mac side pending)

Round 30 (DC, entry 70) trained nothing, so it has no finals or milestone checkpoints. The start models are the three
shop13c finals, kept where they already were: Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (`final.zip` and `manifest.json`), Mac `archive/jru/shop20_work/
run/runs/...`. Their sha256: `final.zip` 164f0d2c / e0a25f7e / 68de30e4, `manifest.json` 7a0bd584 / 0ff1333a /
83a6cc52. The job copy `jobs/round30/run/runs/` and the build worktree `t3-2ea02a7f.../runs/` hold copies of these
six files only (sha256 checked 23 Nov against the Linux backup; all six match).

`scripts/finalize_panel.py` already ran on every Round 30 out (smoke and Stage A, both machines; `finalized.json` in
each out). This step copied files and removed nothing. The removal request at the end waits for Agam.

**The Mac was unreachable over ssh during this step** (timeouts from 20:48 SGT on). Its originals, the second copy of
the Linux-only files on the Mac, and the Mac removal items wait until it is back. See "Pending" below.

## Committed record (git)

- Stage A readout `round30/stageA/stageA.json` (sha256 ff7da44a…), sizing record `sizing.json` (72166bda…, go
  false, no launch authority), checker log `stageA_check.txt`, pairs list `pairs.tsv`, the pinned timing and status
  files (`stageA_timing.txt`, `stageA_status.txt`, `stageA_wall.txt`).
- Smoke: `round30/smoke/` (report and receipt cff1586e…).
- Close-out facts: `round30/closeout/closeout_facts.json` from `scripts/round30_closeout.py` (reads the archived
  treatment results below, `data/round29_lhf_980000/pairs.csv` and the F1 voucher list).
- Facts stage: `round30/facts/` (Track D, Track S, voucher lists, block rescans).
- No `data/` export: Stage A is a descriptive spent-deal readout with no panel row, and no Round 30 exporter exists.

## Raw record (kept, outside git)

| Copy | Where | Files | Size | Integrity |
|---|---|---|---|---|
| Linux job outputs: the Linux smoke out and logs (`out/`), the Mac outs pulled to Linux (`from_mac/out`, `from_mac/crash`: smoke_mac, stageA_treatment, stageA_skip, stageA_rerun, their logs, file and sha256 lists, status, timing and wall files), the checker outputs (`check/`), the Linux crash dir | Linux `archive/round30/{out,from_mac,check,crash}` | 174 | 14 MB | `archive/round30/files.txt` and `sha256.txt` (sha256 of the list 2fbe6ab3…) from the originals in `jobs/round30`; after `rsync --files-from`: `sha256sum -c` 174 OK, 0 failed |
| Track D job folder: copied shop19 probe records `shop19_full2/` and the block-scan outputs `block_scan/` | Linux `archive/round30/trackD/` (from `~/.t3/worktrees/balatro_rl/round30-trackD/jobs/round30_trackD/`) | 47 | 4.2 MB | `trackD/files.txt`, `trackD/sha256.txt` (c82a5139…); 47 OK |
| Freeze-time rescan outputs (`round30_rescan/block_scan/`, `delta/`) | Linux `archive/round30/rescan/` (from `t3-e074621f.../jobs/`) | 8 | 4.0 MB | `rescan/files.txt`, `rescan/sha256.txt`; 8 OK |

Key raw files (sha256 as bound in the readout `inputs.outs`): Stage A treatment / skip / rerun `results.json.gz`
1b58d204… / 5446d6ba… / 4198e804… (checked against the archive copies); every checkpoint part file's sha256 is in
`stageA.json` `inputs.timing_files`.

## Pending (Mac back online)

1. Inventory and hash both Mac sources, `jobs/round30/` and `/tmp/round30_rescan/`. Check every source file against a
   retained copy by path and SHA-256. Archive any unique file in Mac `archive/round30/` with its relative path and
   checksum (`files.txt`, `sha256.txt`, checked with `shasum -a 256 -c`). Verify the Mac archive and the cross-machine
   backup before putting either source tree on the removal request.
2. Find the one-machine-only files by joining both machines' lists on (relative path, sha256), not on the hash alone.
   Copy the Mac-only files to Linux `~/balatro_backup/from_mac/round30/` and the Linux-only files (at least
   `out/smoke_linux*`, `check/`, `crash/smoke_linux`, the Track D and rescan archives) to Mac
   `~/balatro_backup/from_linux/round30/`, each with its sha256 list, and record the lists in
   `notes/decisions/disk/backup/round30/`.
3. Include `mac_tests.log` (the Mac minimum-tests log, log lines 1085 and 1087; it exists only on the Mac, inside
   `jobs/round30/`), the launchers `stageA.sh` and `smoke.sh` as run, and every status file.
4. Add the Mac rows to the table above, then put the Mac items on the removal request.

## Removal request (waits for Agam's approval; nothing removed yet)

Linux. The local archive and model checks passed. The cross-machine copy required by protocol step 7 is pending.
Remove the listed job copies only after the copy is verified and Agam approves. Every item is clean against git. Each worktree head is on origin. Its ignored files are copies of pinned
models, `__pycache__`, or folders archived above.

| Path | What | Size | Why safe |
|---|---|---|---|
| `jobs/round30/run` (git worktree, detached d75ca286b) | Round 30 run copy | 4.1 GB | head on origin; `runs/` = the six pinned model files |
| `jobs/round30/checker` (git worktree, detached 9c0f6be65) | the run-once Stage A checker copy | 4.1 GB | head on origin; no ignored files |
| `jobs/round30/{out,from_mac,check,crash}` | raw outs and checker outputs | 14 MB | archived (174 files, sha256 OK) |
| `~/.t3/worktrees/balatro_rl/round30-trackD` (branch round30-trackD 6e5b0be5e) | Track D worktree | 4.1 GB | merged; `jobs/` archived |
| `~/.t3/worktrees/balatro_rl/round30-trackS` (ac0644196) | Track S worktree | 4.1 GB | merged |
| `~/.t3/worktrees/balatro_rl/t3-2ea02a7f-fbf73408ad0ca5ba` (t3/round30-shop-build a821a5a2b) | build worktree | 4.1 GB | merged; `runs/` = pinned models |
| `~/.t3/worktrees/balatro_rl/t3-437c7532-4a9418a3cfa723ea` (t3/round30-build-implementation 28e00b1f8) | stopped build v1 | 4.1 GB | head on origin |
| `~/.t3/worktrees/balatro_rl/t3-43a467e1-15e31a760945a06b` (t3/round30-a2-timing 0094b0a49) | A2 checker build | 4.1 GB | merged |
| `~/.t3/worktrees/balatro_rl/t3-017d596b-ac33f44f61464eb1` (detached f4649386e) | A2 fix round 1 | 4.1 GB | merged |
| `~/.t3/worktrees/balatro_rl/t3-e074621f-d0730a5cff2dcec0` (t3/round30-trackd-block-rescan 7cf09bf7e) | freeze-time rescan | 4.1 GB | merged; `jobs/` archived |

Mac candidates pending inventory and backup: `jobs/round30/` and `/tmp/round30_rescan/`. Request approval with the
verified path list after the pending steps.

Left alone and not on the list: the prunable worktree under `/tmp/claude-1000/...jackdaw-rust-upgrade/.../a1test.Bcpo`
(another session's scratch; `git worktree prune` would drop its record), and this thread's own `round30-notes`.

Disk at this step (Linux, `scripts/disk_report.py` on the home): total 27.96 GB, `jobs/` 12.48 GB, `archive/`
2.01 GB, 138.1 GB free of 501.8 GB.
