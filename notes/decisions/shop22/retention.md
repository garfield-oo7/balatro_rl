# shop22 retention (close-out, 18 Nov 2026; owner approved the storage step about 12:25 SGT)

shop22 trained nothing: no finals or milestone checkpoints. The start models are the shop13c finals, kept where they
were (Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/`,
Mac `archive/jru/shop20_work/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/`; sha256 164f0d2c / e0a25f7e /
68de30e4, `notes/decisions/rust_port/shop22/results/models.sha256`).

## Raw record (kept)
Linux `~/personal_projects/balatro_rl/archive/shop22/` (11 MB), compressed by `scripts/finalize_panel.py` with verified
read-back (`finalized.json` in each folder holds every original file's sha256 and size):

| Folder | Games | results.json.gz sha256 | Original results.json sha256 |
|---|---|---|---|
| `stageA_games_A_961100` | Stage A, 961100-961249, s1-s3, RAO/RBAO, 900 | 2335a474cd7fd4f2edb8c50de137a1f039bc897b38d526c81aafc5448dc1183c | f465c35e5e7799a7fa08253b3918b6d07fae46fd04571768c7a8166c0dd349ff |
| `smoke_games_A_961000` | smoke, 961000-961009, s1, RAO/RBAO, 20 | c61d0c2c188180b147a698b02a3b5b99a6458dd4989ee2d5bba1e6bbd8a7c43d | b560eabd952d9c77... (`results/smoke/results_A.sha256`) |
| `smoke_games_B_961000` | smoke, 961000-961009, s1, LH2RAOa4/LH2RBAOa4, 20 | 0e54f99003229b56749bf3159771064ed2c1226d851041e00fc08bcd003b8b1d | b504bbd6c4e767aa... (`results/smoke/results_B.sha256`) |

Plus the pipeline logs, chunk counts and status files beside them.

**Second copy:** Mac `~/balatro_backup/from_linux/shop22/` (uncompressed originals, 195 MB, 231 files), copied over ssh
with rsync from an explicit file list and checked on arrival: `shasum -a 256 -c SHA256SUMS`, 231 OK, 0 failed.

## Removed (owner approval, 18 Nov about 12:25 SGT)
- Job copies `jobs/shop22/build`, `jobs/shop22/run`, `jobs/shop22/writeup` (git worktrees, 3.7 GB each). Their code is
  on `jackdaw-rust-upgrade` and `main`; the untracked smoke and Stage A outputs in `run` were byte-identical to the
  committed `notes/decisions/rust_port/shop22/results/{smoke,stageA}/` (diff -rq); the model copies in `run` and
  `build` were duplicates of the pinned backups above (sha256 checked).
- Merged local branches `shop22-build` (9edadf477) and `shop22-writeup` (48962db92); never pushed.

## Committed in git
Plan, facts, reviews, smoke and Stage A readouts, validity outputs, pipeline, build report, write-up (entry 62).
`scripts/disk_report.py` after the step: jobs/ 0 GB; 292.30 GB free of 501.81 GB.
