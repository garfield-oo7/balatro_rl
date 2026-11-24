# Round 31 retention (close-out storage step, 24 Nov 2026, about 10:30-11:20 SGT; copies done on both machines)

Round 31 played only on the Mac. Every raw Round 31 file was Mac-only; the Linux side holds review worktrees and the
seats' scratch folders. Nothing has been removed. The removal request below waits for Agam.

## Committed record (git)

- `data/round31_ld_980000/pairs.csv` (1,305 rows, sha256 140e46d5...) and its README: one row per replayed pair.
- `notes/decisions/rust_port/round31/closeout/closeout_facts.json` (sha256 9d8326c9...), from `scripts/round31_closeout.py`.
- `round31/facts/`: `stageF.md`, `stageF_F3ab.md`, `stageP.md`, `pilot_check.json`, `f6_check.json`, `f5_d16.json`,
  `f8_receipt.json`, `go_rule.py`, `go_rule.out`, `exposure.py/.out`, `candidate_rows.json`, the facts-plan notes.
- `round31/lists/` (the 17 pinned list files and their manifest), the plan, amendment A1, all briefs and advisor notes.
- Lab-notebook entry 71, the results card (read from `pairs.csv`), the README row.

## Raw record (kept, outside git)

| What | Where (originals) | Archive copy | Second copy |
|---|---|---|---|
| Pilot out: 1,305 per-game records, `ledger.jsonl`, `manifest.json`, `power_log.json`, the merged and finalized `panel/` (results.json.gz, three ckpt .jsonl.gz, finalized.json, manifest.json) | Mac `jobs/round31/out/pilot/` | Mac `archive/round31/out/pilot/` | Linux `~/balatro_backup/from_mac/round31/out/pilot/` |
| Shadow out (467 games, `captures/` for F5) and its panel | Mac `jobs/round31/out/shadow/` | Mac `archive/round31/out/shadow/` | Linux `.../from_mac/round31/out/shadow/` |
| Smoke out (36 games) and its panel | Mac `jobs/round31/out/smoke/` | Mac `archive/round31/out/smoke/` | Linux `.../from_mac/round31/out/smoke/` |
| F5 timing (`f5_d16.json`, `f5_work/`), F8 receipt, checker outputs, launch logs, `*.exit`, pmset lines | Mac `jobs/round31/out/` | Mac `archive/round31/out/` | Linux `.../from_mac/round31/out/` |
| Launchers `f5.sh`, `f6.sh`, `f8.sh`, `pilot.sh` | Mac `jobs/round31/` | Mac `archive/round31/` | Linux `.../from_mac/round31/` |
| Close-out working files: sha256 of `out/` before and after the merge, `ao_check.txt`, `finalize.txt` | Mac `jobs/round31/closeout/` | Mac `archive/round31/closeout/` | Linux `.../from_mac/round31/closeout/` |
| Seats' and reviewers' Linux scratch (`/tmp/round31_*`, 302 files, 22 MB; not the `cr_sol4` git checkout) | Linux `/tmp/round31_*` | Linux `archive/round31/linux_tmp/` | Mac `~/balatro_backup/from_linux/round31/linux_tmp/` |

Checks. Mac archive: 2,283 files, 386 MB, `shasum -a 256 -c` all OK; list
`notes/decisions/disk/backup/round31/mac_archive_round31_sha256.txt` (sha256 3644992b...). Linux second copy of it:
2,283 + the list, `sha256sum -c` all OK. Linux `linux_tmp`: 302 files, `sha256sum -c` OK; list
`notes/decisions/disk/backup/round31/linux_archive_linux_tmp_sha256.txt` (sha256 86e25400...); its Mac second copy
`shasum -c` 302 OK. The Mac archive was made with `cp -c` (APFS clones), so it uses no extra space until the originals go.

Merge and finalize (plan section 4: the cells as one panel). Before: sha256 of all 2,256 files under Mac
`jobs/round31/out/`. `round31_dispatch.py merge` on pilot, shadow and smoke; `scripts/ao_check.py` PASS on all three
(pilot 16,383 firings, 1,015 reorder events); `scripts/finalize_panel.py` on the three `OUT/panel/` folders only
(473.5 -> 35.8 MB, 161.3 -> 12.4 MB, 13.4 -> 1.0 MB, read-back verified). After: all 2,256 before-files unchanged; 18
new files, all under `out/*/panel/`. The raw per-game records keep the sha256 their ledgers hold.

Models. No Round 31 model: the pilot used the six pinned shop13c files (`final.zip` and `manifest.json` per copy). The
Mac run copy's `runs/` holds exactly those six; each sha256 is present in Mac `archive/jru/shop20_work/run/runs/` or
`archive/jru/shop19_work/aov/runs/`.

## Removal request (waits for Agam's approval; nothing removed yet)

Mac. Everything below is archived in Mac `archive/round31/` and second-copied to Linux (checks above).

| Path | What | Size | Why safe |
|---|---|---|---|
| Mac `jobs/round31/run` (APFS clone with its own `.git`, c236e8c12) | Round 31 run copy | 4.4 GB | clean; head on `origin/round31` (and on main after the close-out merge); `runs/` = the six pinned model files; `logs/` = byte copies of the home's `logs/` |
| Mac `jobs/round31/out` | raw outs with their panels | 385 MB | archived (OK) and second-copied to Linux (OK) |
| Mac `jobs/round31/closeout` | close-out hash lists and tool output | 0.7 MB | archived and second-copied |
| Mac `jobs/round31/{f5,f6,f8,pilot}.sh` | launchers | 16 KB | archived and second-copied |

Linux. Each worktree is clean and its head is on origin (all four are in `origin/main`); their only ignored files are
`__pycache__` and `.pytest_cache` (checked with `git status --ignored`).

| Path | What | Size | Why safe |
|---|---|---|---|
| `~/.t3/worktrees/balatro_rl/t3-c20f8c85-d5161de4c845ab70` (t3/round31-ld-build f53c8c9f2) | build worktree | 4.1 GB | merged; clean |
| `~/.t3/worktrees/balatro_rl/t3-b4754545-7eccd4a96193b5cd` (t3/round31-ld-fix1 68308bc7e) | fix round 1 | 4.1 GB | merged; clean |
| `~/.t3/worktrees/balatro_rl/t3-ff5350f9-38266c1cdb4e6124` (t3/round31-ld-fix2 ce900b316) | fix round 2 | 4.1 GB | merged; clean |
| `~/.t3/worktrees/balatro_rl/round31-fix3` (t3/round31-ld-fix3 ec42239d8) | fix rounds 3-4 | 4.1 GB | merged; clean |
| `/tmp/round31_cr_sol4/checkout` (git worktree, detached 7fbf31e77) | Sol code review r4 checkout | 234 MB | head on origin; clean; `git worktree remove` |
| `/tmp/round31_*` (14 folders, the rest of `round31_cr_sol4` included) | seats' and reviewers' scratch | 22 MB | archived in `archive/round31/linux_tmp/` (OK) and second-copied to the Mac (OK) |

Branches are kept. Not on the list: this thread's `round31-notes` worktree (it carries the close-out until the merge;
a later removal can follow), and other experiments' folders.

Disk at this step. Linux home (`scripts/disk_report.py`): total 19.25 GB, `jobs/` 3.72 GB (no Round 31 job copy),
`archive/` 2.03 GB, 98.58 GB free of 501.81 GB. Mac home: total 32.09 GB, `jobs/` 9.40 GB, `archive/` 11.67 GB,
649.60 GB free of 994.61 GB. Approving the list frees about 4.8 GB nominal on the Mac and about 16.6 GB on Linux.
