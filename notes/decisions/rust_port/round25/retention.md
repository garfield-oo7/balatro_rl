# shop25 retention (close-out storage step, 20 Nov 2026; removals wait for the owner)

shop25 trained nothing: no finals or milestone checkpoints. The start models are the shop13c finals, kept where they
were (Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/`, Mac
`archive/jru/shop20_work/run/runs/...`; sha256 164f0d2c / e0a25f7e / 68de30e4). The job copies hold duplicates only
(checked 20 Nov: their three `final.zip` match these sha256).

## Raw record (kept)
All panel outputs are compressed by `scripts/finalize_panel.py` with verified read-back (`finalized.json` in each folder
holds every original file's sha256 and size). Recorded cells for the result: `data/shop25_rr_964000/` (git).

| Copy | Where | Files | Size | Integrity |
|---|---|---|---|---|
| Linux (primary for B23-B26, smoke, identity_linux; copy of the Mac chunks) | Linux `archive/shop25/{out,from_mac,logs}` | 1,801 | 117 MB | `archive/shop25/files.txt`, `sha256.txt` |
| Second copy of the Linux archive | Mac `~/balatro_backup/from_linux/shop25/` | 1,801 | 117 MB | rsync by explicit list; `shasum -a 256 -c`: 1,801 OK, 0 failed |
| Mac originals (B01-B22, Stage A, identity, logs) | Mac `archive/shop25/{out,logs}` | 1,520 | 99 MB | `files.txt`, `sha256.txt` there; the 22 Stage B `results.json.gz` equal Linux's `from_mac/` copies (sha256) |

`out/B25_linux_965150` (the excluded first B25 attempt: a FAILED marker only, no game) is kept in the Linux archive.
The Stage B analysis inputs (`round25/stageB/VB.json`) name the files at their old `jobs/shop25/...` paths; the
sha256 there identify them in the archive.

## Proposed removals (need the owner's approval; nothing below is unique)
| Path | Size | Why it is safe |
|---|---|---|
| Linux `jobs/shop25/run` (git worktree at d02654fca) | 3.7 GB | code on `jackdaw-rust-upgrade` and `main`; untracked: the three shop13c `final.zip` (pinned sha256 above) and `__pycache__` |
| Linux `jobs/shop25/rd` | 164 KB | 7 files byte-identical to the committed `round25/stageA/` records |
| Mac `jobs/shop25/run` (APFS clone) | 4.0 GB nominal | clean `git status`; ignored files identical to the home copies; the same three `final.zip` |
| Linux `jobs/round24/run` (git worktree at 96b530936) | 3.7 GB | Round 24 kept record already in `archive/round24/` + Mac backup (Round 24 retention.md) |
| Mac `jobs/round24/run` (APFS clone) | 4.0 GB nominal | as above; its originals were moved to `~/balatro_backup/from_linux/round24/mac_originals/` |

After removal the empty `jobs/shop25` and `jobs/round24` folders go too. `jobs/shop26` belongs to the shop26 threads.

## Committed in git
Plan, amendments A1-A4, manifest, Stage A and Stage B readouts, validity, interim looks, reviews, job scripts
(`round25/stageB_scripts/`), record script and `data/shop25_rr_964000/`, write-up (entry 64).
Disk before removals: Linux 266.46 GB free of 501.81 GB; Mac 615 GiB free of 926 GiB.
