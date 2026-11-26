# shop26 retention (Stage B and Stage C close-out storage step; draft 25 Nov 2026, about 23:45 SGT; revised after the Sol trail review, 26 Nov about 00:30 SGT)

Status: **plan and requests only. Nothing has been copied to an archive, compressed or removed yet.** The copies run
when Round 32 releases the Mac (its scoring run holds it until about 06:00 SGT 26 Nov; until then this thread runs
only `ls`, `du` and small `scp` there). Compression and removal wait for Agam's approval of the exact lists below.

Stage C played only on the Mac. Stage B played on Linux; its out has a verified second copy on the Mac. The prereg
(section 9) deferred Stage B's storage to this close-out, so both stages are here.

## Committed record (git, branch shop26-stageC-build)

- Recorded rows: `data/jackdaw_0.2.3/shop26c/C1/` (9 copies x 2,000 games) and `C2O/` (30 copies x 2,000 games):
  eval_summary, eval_histogram, per_seed and the per-copy recorder folders (CSVs over 1 MB gzipped `-n -9`).
- Stage C decisions: `stageC_prereg.md` (frozen, d2e8fd03...), `stageC/freeze_receipt.md`, `seed_slots.tsv`,
  `c1/` (result, readout, probes, manifests, cohort and C2-O eligibility receipts, the OT teacher logs with SHA256SUMS),
  `c2o/` (result, endpoint, manifests, shards, queue script), `closeout/` (failure facts, next-step proposal), this file.
- Stage B: `stageB_prereg.md`, `stageB/` (lists, records, checks), `stageC/storage/stageB_out.sha256.gz` (5,292 files).
- Lab-notebook entries 65 and 72, the results cards, the README rows.

## Raw record and where each copy lives (today)

| What | Original | Second copy today |
|---|---|---|
| C1 official evaluation outs `c1_s{1,2,3}` (results.json, manifest, 24 ckpt JSONL each), logs, exits, `c1_cohort.json`, SHA256SUMS | Mac `jobs/shop26c/out/c1/official/` (3.2 GB) | Linux `~/balatro_backup/from_mac/shop26c/c1_official/` holds the results.json and manifests plus the receipt (8 files, 1.6 GB; the ckpt JSONL repeat the same games) |
| C1 probe outputs (official venv and the identical first run) | Mac `jobs/shop26c/out/c1/probes_official/`, `probes/` | the readouts are in git (`c1/probes/`) |
| C2-O evaluation outs `c2o_m{1..4}` (results.json, ckpt JSONL), logs, exits, manifests, `c2o_eligibility.json`, `c2o_filelist.txt`, `c2o_SHA256SUMS` | Mac `jobs/shop26c/out/c2o/` and `out/` (11 GB, 262 files) | Linux `~/balatro_backup/from_mac/shop26c/c2o/` (262 files, sha256 checked) |
| 39 trained copies: `shop26c{p,o,ot}_s{1,2,3}` (C1) and `shop26c2{p,o}{1..5}_s{1,2,3}` (C2-O): final.zip, milestone ckpt, manifest, joker_layer, artifacts, tb, OT's shop_teacher.jsonl; and their `.gates` folders | Mac `jobs/shop26c/run/runs/jackdaw_0.2.3+scoreapi.597d581/` (1.9 GB with the three pinned shop13c parents) | Linux this worktree's `runs/` holds the 30 C2-O copies (759 files, sha256 checked) with their 30 `.gates` folders (510 files, each with `lane_done`), and `shop26co_s1` final.zip + manifest only. **The other 8 C1 copies, the 9 C1 `.gates` folders and the C1 milestone checkpoints (incl. OT's update-195 probe checkpoints) are Mac-only.** (Corrected after the Sol trail review: an earlier draft said all `.gates` were Mac-only.) |
| Lane logs (C1 and C2-O training, queue log, exit files) | Mac `jobs/shop26c/run/logs/` (68 MB) and `jobs/shop26c/c2o_queue.sh` | none |
| Stage C training module build: wheels `dist_base`, `dist_c`, `golden_{base,c}.jsonl`, build/run/tests logs, STATUS | Mac `jobs/shop26c/module/` (1.9 GB in all; the rest is `venv`, `uvcache`, `target*`, `pyroot*`, rebuildable from `stageC/build/mac_build.sh`) | none |
| Build smokes | Mac `jobs/shop26c/build/out/` | none |
| Stage B probe-rebuild subset (`KkAO2_rest`, `KkAO2_tranche`) | Mac `jobs/shop26c/kk_out/` (275 MB), a copy of part of Stage B's out | Stage B's out (next row) |
| Stage B out (scan, AO2, Kk and Kf tranche and rest, checks), fixtures, logs | Linux `~/personal_projects/balatro_rl/jobs/shop26/run/` (3.5 GB; out 5,292 files) | Mac `~/balatro_backup/from_linux/shop26_run_out/` (5,292 files, list `stageC/storage/stageB_out.sha256.gz`) |
| The inadmissible first C1 evaluation (local training build of jackdaw; per deal identical to the official run, log row 01:25:38Z 25 Nov; no comparison output committed) | Mac `jobs/shop26c/out/c1/c1_s{1,2,3}` (3.3 GB) | none |
| Partial, unread Linux C2-O shard (320 games, stopped 07:30Z 25 Nov) | Linux `~/balatro_backup/shop26c_c2o_linux/` (31 MB) | none |

## Plan for the copies (no approval needed: copy, never move)

**Gate for every step below (Sol trail review, blocking 4):** before any tree is removed or compressed, write a
source-relative inventory of that tree (path, size, sha256) and mark every file as one of: verified in the archive or
the backup (sha256 equal), reproducible (named recipe), or excluded with evidence. A destination hash list alone is
not enough. Single copies (the refused first C1 evaluation with its manifests, checkpoints and logs; the 320-game
Linux shard and its log) are archived with verified copies, never only replaced by a comparison.

The ops-audit thread's read-only check (25 Nov) added `build/logs/shop26c/`, `build/runs/`, the `kk_out` sha256 check
and the C1 probe logs (now committed with `git add -f` under `c1/probes/`).

1. **Mac archive** `~/personal_projects/balatro_rl/archive/shop26c/` by `cp -c` (APFS clones, no extra space until the
   originals go), then `shasum -a 256` of every file into a list committed under `notes/decisions/disk/backup/shop26c/`:
   `out/c1/official/`, `out/c1/probes_official/`, `out/c1/probes/`, `out/c2o/` and the three `out/c2o*` files,
   the 39 copies and their `.gates` folders from `run/runs/...`, `run/logs/`, `c2o_queue.sh`, the module wheels,
   golden files, logs and STATUS, `build/out/`, `build/logs/shop26c/` (checks, drift readouts, the smoke lane log;
   264 KB), `build/runs/` (`jackdaw_0.2.3/drift_states/s{1,2,3}.npz` and the build-time `shop26cp_s1`; 65 MB). Not archived: `kk_out/` (Stage B's out holds it), the module's venv,
   uvcache, target and pyroot folders (rebuildable), the shop13c parents (in `archive/jru/`), the job copies' code
   (in git).
2. **Linux second copy** of every Mac-only item in step 1 into `~/balatro_backup/from_mac/shop26c/` (models, gates,
   milestone checkpoints, lane logs, module wheels and golden files, build smokes, probe outputs, the C1 ckpt JSONL),
   explicit file list, sha256 checked against the Mac list.
3. **Linux archive** `~/personal_projects/balatro_rl/archive/shop26/stageB/`: a copy of `jobs/shop26/run/` and
   `jobs/shop26/smoke/`; the out checked against `stageB_out.sha256.gz` (5,292 files), and the logs, fixtures and
   smokes against a source sha256 list made before the copy. Second copy of the logs, fixtures and smokes on the Mac
   `~/balatro_backup/from_linux/shop26_stageB_extra/`.
4. **Refused first C1 evaluation** (`out/c1/c1_s{1,2,3}`, with manifests, checkpoints, logs): a committed per-deal
   comparison against the official outs (blinds, won, steps, every recorder stream), so the "identical" line rests on
   a file; then archived on the Mac (`archive/shop26c/out/c1/refused_first_run/`) and second-copied to Linux,
   finalized with the others in F2. The partial Linux shard and its log are archived in Linux
   `archive/shop26c/c2o_l1_partial/` with a Mac second copy.
5. `scripts/disk_report.py` on both machines into the close-out row.

## Compression request (needs Agam's approval: it removes the uncompressed originals after a verified read-back)

`scripts/finalize_panel.py OUT` writes `results.json.gz` and `ckpt/*.jsonl.gz`, reads each back, records the original
sha256 and size in `OUT/finalized.json`, runs the joker-reorder check, and only then removes the uncompressed files.

- **F1 (Linux, can run now):** `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m1`, `c2o_m2`, `c2o_m3`, `c2o_m4`. Frees
  about 10 GB on Linux; the Mac keeps the uncompressed originals until F2. The run thread asked this already and
  recommended yes.
- **F2 (Mac, after step 1 and 2 are verified):** the archive copies `archive/shop26c/out/c1/official/c1_s1`, `c1_s2`,
  `c1_s3` and `archive/shop26c/out/c2o/c2o_m1`, `c2o_m2`, `c2o_m3`, `c2o_m4`.
- Stage B's outs stay uncompressed, an exception to protocol step 7: Stage C's probe rebuilds read them as raw
  files, and they are 3.5 GB. Recorded in the handoff.
- **After F1 and F2 (Sol trail review, blocking 5):** reconcile each compressed output against the original sha256
  (from `finalized.json`, which records each original's sha256 and size, checked against `c2o_SHA256SUMS` and
  `c1/official/SHA256SUMS`), hash the unchanged files, write the new path list (`*.gz`) into
  `notes/decisions/disk/backup/shop26c/`, and only then mark the storage step done or remove any job source.

## Removal request (needs Agam's approval; each item only after its named check passes)

Mac:

| Path | What | Size | Removed only after |
|---|---|---|---|
| `jobs/shop26c/out/c1/c1_s1`, `c1_s2`, `c1_s3` | refused first C1 evaluation | 3.3 GB | step 4's comparison is committed and shows every deal identical, and its archive and Linux copies verify |
| `jobs/shop26c` (everything else: `build`, `kk_out`, `module`, `out`, `run`, `c2o_queue.sh`) | Stage C job copies and raw outs | about 28 GB nominal | step 1's archive list and step 2's Linux copy verify; `run/data/jackdaw_0.2.3/shop26c/` byte-equal to the committed rows; every `kk_out/` file's sha256 found in `stageB_out.sha256.gz`; the source inventory of the whole tree marks every file verified, reproducible or excluded; the three shop13c parents' sha256 found in `archive/jru/`; each job copy's code head on origin (their ignored `logs/run07_s*`, `run08_s*` are clones of the home's logs) |
| `jobs/shop26/build` | Stage B-era Mac build copy (head 0314a13b; its untracked `expected_identity_mac.json` equals the committed file, sha256 1711e0a4...; `runs/` holds the three shop13c parents) | 4.0 GB | head on origin; a source inventory of its ignored files (`runs/`, `logs/`) shows each is in `archive/jru/` or the home by sha256 |

Linux:

| Path | What | Size | Removed only after |
|---|---|---|---|
| `~/personal_projects/balatro_rl/jobs/shop26` | Stage B job copy and out | 3.5 GB | step 3's archive copy verifies: the out against `stageB_out.sha256.gz`, the logs, fixtures and smokes against their source list, with the Mac second copy verified |
| `~/balatro_backup/shop26c_c2o_linux` | partial, unread C2-O shard (320 games) and its log | 31 MB | its archive copy and Mac second copy verify (step 4) |
| worktree `~/.t3/worktrees/balatro_rl/shop26-run-39e6316809111123` (branch shop26-run, b3d53168f) | Stage B run worktree | 4.1 GB | clean, no ignored files besides caches (checked 25 Nov); head in origin/jackdaw-rust-upgrade |
| worktree `~/.t3/worktrees/balatro_rl/shop26-stageC-f8e822f7e1c468e4` (branch shop26-stageC, d8af37cdc) | Stage C planning worktree | 4.1 GB | clean, no ignored files besides caches; head in origin/jackdaw-rust-upgrade |
| worktree `~/.t3/worktrees/balatro_rl/shop26-stageC-build-f87d13dd86fccff2` (branch shop26-stageC-build, 072b924d3) | Stage C build worktree | 4.4 GB | clean; head on origin/shop26-stageC-build; ignored files are `runs/` (the three shop13c parents, in `archive/jru/`) and `native/target`, `native/third_party` (build output) |

Kept: this close-out worktree `shop26c-run` (its `runs/` holds the Linux copy of the C2-O models) and `shop26c-log`
until the Round 33 lever council merges Stage C; branches; the archives and second copies above.

Before any removal: recheck each path against `notes/decisions/disk/backup/` so a last copy is never removed, then
remove exactly the approved list and add a "Removals done" section here.

Approving everything frees about 35 GB nominal on the Mac (less in practice: the job copies are APFS clones) and
about 23 GB on Linux (12.6 GB of worktrees, 3.5 GB of Stage B job copy, about 10 GB from F1, less the 3.5 GB
Stage B archive copy).

## Copies done (Linux-side, 26 Nov 2026 about 00:00 SGT; nothing removed)

- Source inventory of Linux `jobs/shop26` (5,415 files, sha256): `notes/decisions/disk/backup/shop26c/linux_jobs_shop26_source.sha256.gz`.
  Its `run/out` matches `stageC/storage/stageB_out.sha256.gz` (5,292 files, `sha256sum -c` OK).
- Linux `archive/shop26/stageB/{run,smoke}`: copy of `jobs/shop26/run` and `jobs/shop26/smoke`; all 5,415 files verify
  against the source inventory.
- Mac second copies (small, `rsync` then `shasum -c` on the Mac): Stage B logs, fixtures and smokes (119 files) in
  `~/balatro_backup/from_linux/shop26_stageB_extra/` (list `shop26_stageB_extra.sha256` beside it); the Stage B out's
  Mac copy was already in `~/balatro_backup/from_linux/shop26_run_out/`.
- The partial Linux C2-O shard and its log (9 files): Linux `archive/shop26c/c2o_l1_partial/` and Mac
  `~/balatro_backup/from_linux/shop26c_c2o_l1_partial/`, both verified; list
  `notes/decisions/disk/backup/shop26c/linux_c2o_l1_partial_source.sha256.gz`.
- Still to do after the Mac release: Mac archive (step 1), Linux second copies of the Mac-only items (step 2), the
  refused-run comparison and archive (step 4), then F1/F2 and removals as approved.

## Copies done (Mac side and Linux second copy, 26 Nov 2026 about 01:35-02:30 SGT; nothing removed)

- Mac source inventory of `jobs/shop26c` (60,864 files): `notes/decisions/disk/backup/shop26c/mac_jobs_shop26c_source.sha256.gz`.
- Mac `archive/shop26c/` by `cp -c`: the items in `mac_archive_shop26c_items.txt` (all of `out/`, including the
  refused first C1 run and its logs and manifests; `run/logs`; the 39 copies and their `.gates`; the module wheels,
  golden files, logs and STATUS; `build/out`, `build/logs/shop26c`, `build/runs`, `build/native/third_party`;
  `c2o_queue.sh`). 2,736 files, every one equal to the source inventory (`mac_archive_shop26c.sha256.gz`).
- The other 58,128 source files, classified and checked: the module build tree (rebuildable, `stageC/build/mac_build.sh`);
  the build and run code copies (git at 7cbf560a and 072b924d); their ignored or untracked files: the run copy's C1
  rows equal the committed rows after decompression (174 of 174), `logs/run07_s*` and `run08_s*` equal the home's,
  the three shop13c parents equal `archive/jru/shop20_work/...`, `kk_out/` (1,091 files) all in `stageB_out.sha256.gz`
  by path and sha256.
- Refused first C1 run: `closeout/refused_run_compare.{py,json}`: 18,000 games and all 23 streams identical to the
  official run; only the engine build differs.
- Linux second copy: `~/balatro_backup/from_mac/shop26c/archive/` holds every archive file except `out/c2o` (2,474
  files, all equal); `out/c2o` is the existing `~/balatro_backup/from_mac/shop26c/c2o/c2o/` (261 of 262 equal; the
  missing `c2o_paused_pids.txt` was copied and checked).
- The three shop13c parents (in `jobs/shop26/build/runs/`, `jobs/shop26c/run/runs/` and `jobs/shop26c/build/runs/`):
  each `final.zip` equals `archive/jru/shop20_work/run/runs/.../shop13c_sK/final.zip`; each `manifest.json` (7a0bd584...,
  0ff1333a..., 83a6cc52...) equals `archive/jru/shop19_work/aov/runs/.../shop13c_sK/manifest.json` and the copies in
  `archive/shop26c/build/runs/` on the Mac and in Linux `~/balatro_backup/from_mac/shop26c/archive/build/runs/`.
  (Correction: an earlier line above said the parents equal `archive/jru` without naming the manifests; the
  `shop20_work` copy holds `final.zip` only.)
- Mac `jobs/shop26/build` (head 0314a13b on origin/jackdaw-rust-upgrade): its only untracked file equals the committed
  `expected_identity_mac.json`; its ignored files are the parents above (6 files, all checked) and `logs/run07_s*`,
  `run08_s*` (equal to the home's).
- Remaining before any removal: Agam's approval of F1, F2 and the removal list; after F1/F2 the reconciliation gate.

## Approval, F1 done, then paused (26 Nov 2026, about 12:40-13:00 SGT)

- Agam approved F1, F2 and the whole removal list above (replies to the 02:30 SGT status: "yes do this", "yes",
  "yep agreed").
- **F1 done:** `scripts/finalize_panel.py` on Linux `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m1..m4` (exit 0;
  joker-reorder check passed in all four; 11,354 MB -> 562 MB). Reconciled with `closeout/reconcile_finalized.py`
  against `mac_jobs_shop26c_source.sha256.gz`: all 244 compressed files decompress to the inventory sha256 and match
  `finalized.json`; the 4 manifests unchanged; nothing missing (`closeout/reconcile_f1_linux.json`). New path list:
  `notes/decisions/disk/backup/shop26c/linux_c2o_finalized.sha256.gz` (252 files).
- **Paused** at 12:46 SGT by the owner's project-wide pause (relayed by the Ops rules build thread): no compression,
  transfers, removals, merges or Mac jobs until the owner lifts it. Not started: F2 on the Mac (the Mac was on battery
  at 12:45 SGT as well), its reconciliation, every removal, the disk report. The Mac archive and the Mac job copy
  still hold the uncompressed C2-O originals.

