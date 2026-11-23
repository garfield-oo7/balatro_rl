# Round 28 retention (close-out storage step, 21 Nov 2026; removals wait for the owner)

Round 28 (B1, entry 67) trained nothing: no finals and no milestone checkpoints. It ended at the Stage 1 pilot, so
every Round 28 game was played on Linux. Before this step no Round 28 file existed on the Mac; now the Mac holds only
the backup below. This step copied files and removed nothing.

## Models (not kept again)

The job copy holds the three shop13c finals with their training manifests, copied in for the launch. They are copies
of archived finals and are not archived again.

| File in `jobs/round28/run/runs/jackdaw_0.2.3+scoreapi.597d581/` | sha256 | Other copies with the same sha256 (both checked 21 Nov: `sha256sum` on Linux, `shasum -a 256` on the Mac) |
|---|---|---|
| `shop13c_s1/final.zip` | 164f0d2c... | Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/`; Mac `archive/jru/shop20_work/run/runs/...` |
| `shop13c_s2/final.zip` | e0a25f7e... | as above, `shop13c_s2/` |
| `shop13c_s3/final.zip` | 68de30e4... | as above, `shop13c_s3/` |
| `shop13c_s{1,2,3}/manifest.json` | 7a0bd584... / 0ff1333a... / 83a6cc52... | Linux backup as above. On the Mac, manifests exist only in job copies (Round 27 retention.md, "Model manifests on the Mac") |

## Raw record (kept)

Recorded data: `data/round28_b1_stage1/pairs.csv` (git, 388 rows, sha256 abbee97e...), built by
`scripts/round28_record.py`. Its check reproduces `round28/stage1/stage1_readout.json` to 1e-9. The readout, the
sizing record, the identity report, the Stage 1 list and the archive pins are in git under `round28/stage1/`.

Everything in `jobs/round28/out` (105 files) and `jobs/round28/logs` (23 files) is kept: the Stage 1a and 1b outs
(results.json, manifest.json, 24 ckpt JSONL each), the smoke outs (smoke1, smoke1b, smoke1c, smoke2c) with their
reports and receipts, the Stage 1 list and pins as played, the readout, sizing and identity reports as written, the
pipeline script, its status file and every panel and checker log. 381 MB.

| Copy | Where | Files | Size | Integrity |
|---|---|---|---|---|
| Archive (copy, the originals stay in `jobs/round28` until the owner removes the job copy) | Linux `archive/round28/{out,logs}` | 128 | 381 MB | `archive/round28/files.txt` and `sha256.txt` written from the originals before the copy; after the copy `sha256sum -c`: 128 OK, 0 failed |
| Second copy | Mac `~/balatro_backup/from_linux/round28/` | 128 (+ files.txt, sha256.txt) | 402 MB on APFS | `rsync -a --files-from` (no delete) from the archive; `shasum -a 256 -c sha256.txt`: 128 OK, 0 failed |

The archived `out/stage1a/results.json` (082abb6d...) and `out/stage1b/results.json` (ae3c38ed...) are the readout's
`inputs.rerun` and `inputs.b1`. `round28_record.py build` run on the archive paths gave a `pairs.csv` byte-identical to
the committed one.

**Not compressed.** `scripts/finalize_panel.py` was not run. It needs a deal range (`seed_offset`), and the Stage 1 outs
are list runs with none. Finalizing deletes the uncompressed `results.json`, whose bytes the readout, the record
script's hash guard and `sha256.txt` name. Compressing would save about 0.35 GB on each machine (estimate: 0.37 GB of
uncompressed JSON at the 30-45x ratio finalize_panel.py states), and it would need the lists rewritten.

The committed records (the campaign log, the build report, entry 67, the result reviews) name the files at their
`jobs/round28/...` paths. The same relative paths (`out/...`, `logs/...`) hold the same bytes in both archive copies.

## Proposed removals (need the owner's approval; nothing below is unique)

| Path | Size | Why it is safe |
|---|---|---|
| Linux `~/personal_projects/balatro_rl/jobs/round28/run` (git worktree detached at 550cda510, admin entry `.git/worktrees/run3`; remove with `git worktree remove --force`, which the ignored files need) | 4.1 GB | 550cda510 is on `origin/jackdaw-rust-upgrade`, `origin/main` and `origin/round28`. `git status --porcelain --ignored`: no tracked change and no untracked file; ignored only `.pytest_cache/`, `scripts/__pycache__/`, `tests/__pycache__/` and `runs/` (the six model files above, whose sha256 equal the Linux backup copies) |
| Linux `~/personal_projects/balatro_rl/jobs/round28/out` | 381 MB | every file is in `archive/round28/out` and on the Mac backup, sha256 checked |
| Linux `~/personal_projects/balatro_rl/jobs/round28/logs` | 100 KB | every file is in `archive/round28/logs` and on the Mac backup, sha256 checked |
| Linux `~/.t3/worktrees/balatro_rl/round28-main-merge` (git worktree, detached; made by the close-out thread only to merge `jackdaw-rust-upgrade` into `main`; remove with `git worktree remove`) | 4.0 GB | holds no data: a checkout of a pushed commit on `origin/main`, nothing untracked |

After removal the empty `jobs/round28` folder goes too.

Disk after this step, before removals (`scripts/disk_report.py`, 09:13 UTC): Linux 231.94 GB free of 501.81 GB (home
31.52 GB, jobs 16.34 GB, archive 1.88 GB).

## Removals done (owner's approval, 23 Nov 2026; by the Round 30 thread, 13:30 SGT)
Agam asked in the Round 30 thread to clean up Round 27 and Round 28. Rechecked before removing:
- `archive/round28/sha256.txt` (128 files): `sha256sum -c` OK in the archive and against the originals in
  `jobs/round28`; the file sets are equal; the Mac second copy `~/balatro_backup/from_linux/round28/` `shasum -c` OK.
- `jobs/round28/run` (detached at 550cda510, on origin/main, jackdaw-rust-upgrade and round28): no tracked change, no
  untracked file; ignored `runs/` holds the six shop13c files, each with a sha256-equal copy in
  `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/` (and the final.zip files in
  `notes/decisions/disk/backup/mac_only.sha256`).
- `~/.t3/worktrees/balatro_rl/round28-main-merge` at 7f896b7d1 (on origin/main): no change.
- Removed (Linux): `git worktree remove --force jobs/round28/run`, `jobs/round28/out`, `jobs/round28/logs`, the empty
  `jobs/round28`, `git worktree remove ~/.t3/worktrees/balatro_rl/round28-main-merge`, `git worktree prune`.
  `scripts/disk_report.py`: 165.35 GB free before, 174.34 GB after (jobs/ 8.42 GB -> 3.72 GB).
- Not removed (not on the list): the worktrees `round28-f1bec53789dd735e` and `round28-notes`.
