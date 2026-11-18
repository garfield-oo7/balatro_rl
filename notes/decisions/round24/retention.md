# Round 24 retention (close-out storage step, proposed 19 Nov 2026; removals wait for the owner)

Round 24 trained nothing: no finals or milestones. The start models are the shop13c finals, kept where they were
(Linux `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/`, Mac
`archive/jru/shop20_work/run/runs/...`; sha256 164f0d2c / e0a25f7e / 68de30e4). The job copies hold duplicates only.

## Keep (raw record of the facts pass)
| What | Where now | Size | Integrity |
|---|---|---|---|
| Copy 1 replay (results.json, ckpt, 450 sidecars) | Linux `jobs/round24/run/replay_952000/` | about 110 MB | verify 0 bad; `round24/results/c1.sha256` (results, scores) |
| Copies 2-3 replays | Linux `jobs/round24/run/replay_c{2,3}/` (copied from the Mac) | about 230 MB | `round24/results/c{2,3}.sha256`, checked on arrival |
| Scores (exits.jsonl, manifest.json), 3 copies | Linux `jobs/round24/run/analysis_{952000,c2,c3}/` | about 30 MB | as above |
| Smoke outputs | Linux and Mac `jobs/round24/run/smoke/` | under 1 MB each | not needed for the result |

## Proposed steps (need the owner's approval for every removal)
1. `scripts/finalize_panel.py` on `replay_952000`, `replay_c2`, `replay_c3` (compresses results.json and ckpt with
   read-back), then move the three replays, the three analysis folders and `smoke/` to `archive/round24/` on Linux.
2. Second copy: copy-1 replay and analysis to the Mac `~/balatro_backup/from_linux/round24/` (copies 2-3 already have
   their originals on the Mac), sha256 checked.
3. Remove the job copies: Linux `jobs/round24/run` (git worktree, 4.1 GB incl. the copied shop13c_s1 model) and Mac
   `jobs/round24/run` (APFS clone, 4.2 GB nominal; its replay_c2/c3 and analysis_c2/c3 originals, about 250 MB, stay
   until step 2 of the Linux side is verified, then go too).
4. `scripts/disk_report.py` into the close-out log row.

## Done (19 Nov 2026, about 06:30 SGT; owner approved Round 25 Q6 A)
1. `finalize_panel.py` on `replay_952000`, `replay_c2`, `replay_c3` (Linux): 99.6 / 97.1 / 98.5 MB -> 5.4 / 5.2 / 5.2 MB,
   read-back verified; original sha256 in each `finalized.json`.
2. Moved to Linux `archive/round24/`: the three replays, three analyses, `smoke/`, logs, summaries, sha256 lists and the
   two job scripts (1,457 files, 89 MB; `archive/round24/files.txt`, `sha256.txt`).
3. Second copy: the whole folder to the Mac `~/balatro_backup/from_linux/round24/` by explicit list, 1,457 / 1,457
   sha256 OK.
4. The Mac's copy 2-3 originals (replays, analyses, logs, sha256 lists, smoke) moved, not deleted, to the Mac
   `~/balatro_backup/from_linux/round24/mac_originals/` (975 files, 235 MB; `c2.sha256` 477 / 477 OK there).
5. Not done: the job copies (Linux worktree and Mac clone `jobs/round24/run`, about 4 GB each) stay until the Round 25
   plan says it needs nothing from them; their removal needs the owner's approval.
