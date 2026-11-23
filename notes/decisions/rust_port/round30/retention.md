# Round 30 retention (close-out storage step, 23 Nov 2026: Linux side about 20:55 SGT, Mac side about 21:55 SGT; both done)

Round 30 (DC, entry 70) trained nothing, so it has no finals or milestone checkpoints. The start models are the three
shop13c finals, kept where they already were: Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (`final.zip` and `manifest.json`), Mac `archive/jru/shop20_work/
run/runs/...`. Their sha256: `final.zip` 164f0d2c / e0a25f7e / 68de30e4, `manifest.json` 7a0bd584 / 0ff1333a /
83a6cc52. The job copy `jobs/round30/run/runs/` and the build worktree `t3-2ea02a7f.../runs/` hold copies of these
six files only (sha256 checked 23 Nov against the Linux backup; all six match).

`scripts/finalize_panel.py` already ran on every Round 30 out (smoke and Stage A, both machines; `finalized.json` in
each out). This step copied files and removed nothing. The removal request at the end waits for Agam.

The Mac was unreachable over ssh from 20:48 SGT; it answered again at 21:50 SGT (on AC, idle) and its half of this
step followed (section "Mac side and second copies").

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
| Mac originals: `jobs/round30/{check,crash,out}` (every out, crash marker, log, status, timing and wall file, `mac_tests.log` and `mac_tests_FAILED`, the DONE markers) and the Stage A launcher `stageA.sh` as run | Mac `archive/round30/` | 155 | 13 MB | `files.txt`, `sha256.txt` (4086e2c7…) from the originals; after `rsync --files-from`: `shasum -a 256 -c` 155 OK, 0 failed |
| Mac rescan scratch `/tmp/round30_rescan/` (`mac.json`, `mac.err`, `round30_block_scan.py`, start/end/exit files) | Mac `archive/round30/tmp_rescan/` | 6 | 188 KB | `tmp_rescan/sha256.txt` (62c2ae87…); 6 OK |

Key raw files (sha256 as bound in the readout `inputs.outs`): Stage A treatment / skip / rerun `results.json.gz`
1b58d204… / 5446d6ba… / 4198e804… (checked against the archive copies); every checkpoint part file's sha256 is in
`stageA.json` `inputs.timing_files`.

## Mac side and second copies (done 23 Nov about 21:55 SGT)

- Both machines' lists were joined on (relative path, sha256), mapping Linux `from_mac/<p>` to Mac `<p>`. 161 Mac
  files, 229 Linux files; **no path holds different bytes on the two machines.**
- **Mac only (16):** `out/mac_tests.log`, `out/mac_tests_FAILED`, `out/smoke_mac_DONE`, `out/smoke_mac_nohup.log`,
  `out/stageA_DONE`, `out/stageA_nohup.log`, the three Stage A `_finalize.log` files, `stageA.sh`, and the six
  `tmp_rescan/` files. Second copy: Linux `~/balatro_backup/from_mac/round30/` (`files.txt`, `sha256.txt` 7fc34e85…;
  `sha256sum -c` 16 OK).
- **Linux only (84):** the Linux smoke out and logs, `check/`, `crash/smoke_linux`, the pull lists, and the Track D
  (47) and rescan (8) archives. Second copy: Mac `~/balatro_backup/from_linux/round30/` (`files.txt`, `sha256.txt`
  3426c9d1…; `shasum -a 256 -c` 84 OK).
- Lists in git: `notes/decisions/disk/backup/round30/` (`linux_archive.sha256`, `mac_archive.sha256`,
  `mac_archive_tmp_rescan.sha256`, `from_mac.sha256`, `from_linux.sha256`).
- The Mac run copy `jobs/round30/run` (git worktree at d75ca286b, clean) holds only the six pinned model files in
  `runs/` (sha256 checked) and six ignored `logs/run0{7,8}_s*.log` that are byte copies of the home's `logs/`.
- `smoke.sh` as run is the committed `round30/smoke.sh` at d75ca286b (run from the run copy).

## Removal request (waits for Agam's approval; nothing removed yet)

Linux. The local archive, model checks and cross-machine copies passed (above). Every item is clean against git. Each worktree head is on origin. Its ignored files are copies of pinned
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

Mac (inventoried, archived and second-copied above):

| Path | What | Size | Why safe |
|---|---|---|---|
| Mac `jobs/round30/run` (git worktree, detached d75ca286b) | Mac run copy | 4.4 GB | clean; head on origin; `runs/` = six pinned models; `logs/` = copies of the home's logs |
| Mac `jobs/round30/{check,crash,out}` and `jobs/round30/stageA.sh` | Mac outs, logs, launcher | 13 MB | archived in Mac `archive/round30/` (155 OK); one-machine files second-copied to Linux |
| Mac `/tmp/round30_rescan/` | rescan scratch | 188 KB | archived in Mac `archive/round30/tmp_rescan/` (6 OK); second-copied to Linux |

Left alone and not on the list: the prunable worktree under `/tmp/claude-1000/...jackdaw-rust-upgrade/.../a1test.Bcpo`
(another session's scratch; `git worktree prune` would drop its record), and this thread's own `round30-notes`.

Disk at this step (Linux, `scripts/disk_report.py` on the home): total 27.96 GB, `jobs/` 12.48 GB, `archive/`
2.01 GB, 138.1 GB free of 501.8 GB.

## Removals done (23 Nov 2026, about 22:45 SGT, on Agam's approval)

Agam approved the removal request as written. Checked first: every Linux worktree clean (`git status --porcelain`
empty) with its head on origin; `archive/round30/sha256.txt` passed `sha256sum -c` on Linux and Mac
`archive/round30/sha256.txt` passed `shasum -a 256 -c` on the Mac.

- Linux: `git worktree remove --force` on `jobs/round30/run`, `jobs/round30/checker`, and the seven worktrees
  `round30-trackD`, `round30-trackS`, `t3-2ea02a7f-fbf73408ad0ca5ba`, `t3-437c7532-4a9418a3cfa723ea`,
  `t3-43a467e1-15e31a760945a06b`, `t3-017d596b-ac33f44f61464eb1`, `t3-e074621f-d0730a5cff2dcec0` (branches kept);
  `rm -rf jobs/round30/{out,from_mac,check,crash}`; `jobs/round30/` removed. Free space on the home 116 GB -> 153 GB.
- Mac: `jobs/round30/run` was an APFS clone with its own `.git` (not a registered worktree, so the table's
  "git worktree" label was wrong); clean, head d75ca286b on origin; removed with `rm -rf`. Then
  `jobs/round30/{check,crash,out}`, `jobs/round30/stageA.sh`, `jobs/round30/` and `/tmp/round30_rescan/`. Mac free
  space 600 GiB.
- Not touched: the `round30-notes` worktree (branch round30) and everything under `archive/` and `~/balatro_backup/`.

## Correction (24 Nov 2026)

The first paragraph puts the Mac's start models in `archive/jru/shop20_work/run/runs/...`. Only the three `final.zip`
files are there. Their training `manifest.json` files are in `archive/jru/shop19_work/aov/runs/
jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (sha256 7a0bd584 / 0ff1333a / 83a6cc52, checked on the Mac 24 Nov).
Found when the Round 31 Mac job copy lacked them and its model tests failed; they were copied from there.
