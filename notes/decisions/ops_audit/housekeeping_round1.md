# Housekeeping round 1: old storage no close-out owns (Linux box)

Prepared 26 Nov 2026. Measured 10:54-11:12 SGT. Nothing has been compressed, moved or removed.
Nothing happens until Agam approves each unit (H1, H2, ...) by number.

This round answers owner answer 6 (`owner_answers.md`): one approval round with exact path lists. It covers three
places on the Linux box:

1. `~/balatro_backup/from_mac/jru`: the Linux second copy of files from the Mac's retired `~/jru`.
2. Old plain (not gzipped) raw outputs in the main checkout `~/personal_projects/balatro_rl`, outside `jobs/`.
3. `~/.cache/jru_score_api`: the score-API build and check folder from 9 Nov.

Every file in these units is listed with its sha256 in `housekeeping_manifest.tsv.gz` (26,258 rows; columns
`sha256, bytes, abs_path, group, second_copy_listed, proposed_action`). The `group` column is the unit number below.

Free space on Linux right now: 58 GB of 468 GB (11:07 SGT). It was 164 GB on 25 Nov. Most of the drop is
`~/personal_projects/balatro_rl/.claude/worktrees` (60 GB, Round 33's agent worktrees, made today). That folder is not in
this round.

## Summary

Sizes are bytes as `stat` reports them (GB = 10^9 bytes). "Frees" uses a gzip -6 measurement of every file in the unit.
The real tool uses gzip -9, so it frees slightly more.

| Unit | Path | Files | Size | Second copy | Proposed | Frees |
|---|---|---:|---:|---|---|---:|
| H1 | `~/balatro_backup/from_mac/jru/**/results.json` | 57 | 10.37 GB | Mac archive listed; Linux re-verified 57/57 | **compress** | 10.05 GB |
| H2 | `~/balatro_backup/from_mac/jru`: 1,043 checkpoints + 1,111 sidecars | 2,154 | 7.66 GB | **none: last copy** | keep | 0 |
| H3 | `~/balatro_backup/from_mac/jru`: everything else (models, labels, wheels, small files) | 8,358 | 2.97 GB | Mac archive or git listed | keep | 0 |
| H4 | `~/personal_projects/balatro_rl/archive/round27` (plain JSON/JSONL over 1 MB) | 235 | 1.13 GB | Mac listed; Linux re-verified 235/235 | keep for now (defer) | (1.06 GB later) |
| H5 | `~/personal_projects/balatro_rl/archive/round28` (plain JSON/JSONL over 1 MB) | 54 | 0.38 GB | Mac listed; Linux re-verified 54/54 | keep for now (defer) | (0.36 GB later) |
| H6 | `~/personal_projects/balatro_rl/runs/*_panel*` (old shop-C and shop01-02 panels) | 132 | 0.52 GB | none listed | **compress** | 0.48 GB |
| H7 | main checkout: other plain files over 1 MB (logs, TensorBoard, round24, round30) | 63 | 0.14 GB | mixed | keep | 0 |
| H8 | `~/.cache/jru_score_api/runs` (plain JSONL over 1 MB) | 48 | 2.53 GB | 26 files none listed, 22 Mac listed | **compress** | 2.42 GB |
| H9 | `~/.cache/jru_score_api/port_612`, `port_api612` | 3,656 | 0.40 GB | in git on GitHub; re-verified | **remove** | 0.40 GB |
| H10 | `~/.cache/jru_score_api`: everything else | 11,501 | 2.80 GB | mixed | keep | 0 |
| | **Total** | 26,258 | 28.90 GB | | | **13.35 GB** |

If you approve H1, H6, H8 and H9, Linux gains about 13.3 GB. H4 and H5 would add 1.4 GB later.

Nothing here removes a last copy: a file with no listed second copy keeps its plain bytes until a verified `.gz` is
on both machines. H9 removes only files that are byte-identical to commits on GitHub.

## Words used here

- **Compress with verified read-back.** Write `file.gz` next to the file. Read the `.gz` back, and check that its
  decompressed sha256 equals the original's. Only then remove the plain file. The tool already exists:
  `scripts/raw_files.py` `gzip_verified` (gzip level 9, fixed header). The Mac disk review used it on 17 Nov (step 3).
  The sha256 of the original stays in this manifest, so a later check can still prove the bytes are the same.
- **Listed.** A sha256 list made earlier says a copy exists on the other machine. The Mac was not checked today.
  The Mac is busy with a Round 33 job, so this round used no ssh.
- **Re-verified now.** I hashed the Linux file today (`nice -n 19 ionice -c3 sha256sum`), and it equals the sha256 in
  the named list. This proves the Linux bytes are unchanged. It says nothing new about the Mac.
- **Last copy.** No list shows a copy anywhere else.

## H1: compress the raw results in `from_mac/jru` (recommended: yes)

- **Paths:** the 57 files named `results.json` under `~/balatro_backup/from_mac/jru/` (group H1 in the manifest).
- **Size:** 10,374,671,652 bytes (10.37 GB), 57 files.
- **What it is:** raw game outputs of old panels (shop04-shop21, the shop07 attic, `wt_launch`). These are the
  Linux backup of the raw games.
- **Second copy:** listed for all 57. 41 are in the Mac `archive/jru/...` (gzipped there; `step3_done.tsv.gz` +
  `step5_manifest.tsv.gz`, 17-18 Nov). The rest are in the Mac `archive/step4_unique/...` (`step4_manifest.tsv.gz`,
  18 Nov). Re-verified now: all 57 Linux files equal `notes/decisions/disk/backup/raw_mac_only.sha256` (17 Nov).
- **Action:** compress each file with verified read-back. Record old and new sha256 in a done list. Then remove the
  plain file.
- **Measured:** gzip -6 of all 57 files gives 324,502,086 bytes (32x). Frees about 10.05 GB.
- **Biggest folders:** `shop19_work` 3.61 GB (4 files), `shop18_work` 2.18 GB (3), `shop20_work` 0.69 GB (6),
  `wt_launch` 0.63 GB (8), `shop15_run` 0.40 GB (1).
- **Risk:** `raw_mac_only.sha256` names the plain paths, so `sha256sum -c` on it fails after compression. The done
  list maps each plain path to its `.gz`. No script or test on `origin/round33` reads these `results.json` files.

## H2: keep the checkpoints that exist only here (recommended: keep)

- **Paths:** group H2 in the manifest. 1,043 checkpoint `.zip` files (7,654,327,797 bytes) and 1,111 small `.json`
  sidecars, under `~/balatro_backup/from_mac/jru/{shop10_run, shop12_run, shop13_run, shop18_work, shop19_work,
  wt_launch, shop04_work, shop12_work, shop13_work}`.
- **Size:** 7,655,179,955 bytes (7.66 GB), 2,154 files.
- **What it is:** training checkpoints that no note names. On 18 Nov the Mac removed its copies (step 5,
  `ckpt_drop_linux_copy` and `ckpt_sidecar_drop`), because this Linux folder held a copy.
- **Second copy: none. This is the last copy.** The 17 Nov Linux hash list shows no other Linux copy. Re-verified
  now: all 1,043 zips equal `backup/mac_only.sha256`.
- **Action:** keep. Zip files do not compress further. Removing them needs a separate decision that these
  checkpoints are not worth keeping at all.

## H3: keep the rest of `from_mac/jru` (recommended: keep)

- **Paths:** group H3. Final models, labels (`.npz`), wheels, `jd_cb107f4.bundle`, manifests and small files.
- **Size:** 2,968,005,605 bytes (2.97 GB), 8,358 files.
- **Second copy:** the Mac archive is listed for almost all of them. Re-verified now: 3,713 files equal
  `mac_only.sha256` or `raw_mac_only.sha256`. 15 small files are in git (blob equal, checked today: 6 shop21
  `blinds.csv.gz` and 9 smoke manifests and deal lists). 3 files are third-party package files from a uv cache.
- **Why keep:** this folder is the Linux copy of the Mac archive, and it is live. The shop13c finals
  (`shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`, sha256 164f0d2c / e0a25f7e /
  68de30e4, all re-verified) are the start models of Rounds 24-28. `tests/test_shop26c_lanes.py` reads them from this
  path.

## H4: `archive/round27`, compress later (recommended: keep for now)

- **Paths:** group H4: the plain `.json` and `.jsonl` files over 1 MB under
  `~/personal_projects/balatro_rl/archive/round27/from_mac/` (232) and `archive/round27/out/identity_linux/` (3).
- **Size:** 1,127,309,871 bytes (1.13 GB), 235 files.
- **Second copy:** listed. The Mac originals are in Mac `archive/round27/out/` (Round 27 `retention.md`, 21 Nov,
  `shasum -c` 618 OK). The 3 `identity_linux` files in this unit are among the 9 Linux-only files in Mac `~/balatro_backup/from_linux/round27/`.
  Re-verified now: all 235 equal `archive/round27/sha256.txt`.
- **Measured:** gzip -6 gives 65,898,188 bytes (17x). Would free 1.06 GB.
- **Why wait:** live code reads these plain files. On `origin/round33`, `scripts/round28_check.py`,
  `scripts/round29_check.py`, `tests/test_round28.py` and `tests/test_round29.py` read `archive/round27`, and they
  check the bytes against `archive/round27/sha256.txt`. After compression, the scripts refuse, and the tests fail or skip. Compress once those readers use `raw_files.read_bytes` (which reads `.gz`), or after Round 33 closes.

## H5: `archive/round28`, compress later (recommended: keep for now)

- **Paths:** group H5: plain `.json`/`.jsonl` over 1 MB under `~/personal_projects/balatro_rl/archive/round28/out/`
  (`stage1a`, `stage1b`, `smoke1`, `smoke1b`, `smoke1c`, `smoke2c`).
- **Size:** 384,321,091 bytes (0.38 GB), 54 files.
- **Second copy:** listed in Mac `~/balatro_backup/from_linux/round28/` (Round 28 `retention.md`, 21 Nov, 128 OK).
  Re-verified now: all 54 equal `archive/round28/sha256.txt`.
- **Measured:** gzip -6 gives 21,603,903 bytes (18x). Would free 0.36 GB.
- **Why wait:** `tests/test_round29.py` on `origin/round33` reads `archive/round28/out/smoke1/results.json`.
  `scripts/round28_record.py` checks the sha256 of the plain `results.json` files. The same rule as H4 applies.

## H6: compress the old panel outputs in `runs/` (recommended: yes)

- **Paths:** group H6: the plain `results.json` and `ckpt/*.jsonl` in 38 folders
  `~/personal_projects/balatro_rl/runs/*_panel`, `runs/shop01_c_replay_s1` and `runs/step0_lookahead_shopC`.
  These are the run08-run10, ft01, gapw01, slot01, teacher01, shop01-shop02 and step-0 lookahead panels. The folder
  list is in the manifest. Only `results.json` and `ckpt/*.jsonl` files are in this unit.
- **Size:** 518,576,457 bytes (0.52 GB), 132 files.
- **What it is:** raw panel outputs from the early experiments (run08 to shop02). Some recorded rows are in git under
  `data/`; I did not check which panels have them.
- **Second copy:** none listed. The disk-review lists cover models and the Mac's raw results, not these files.
  Some of these panels ran on the Mac and may still be in the Mac's `runs/`, but that was not checked.
- **Action:** compress with verified read-back, and copy each `.gz` to Mac `~/balatro_backup/from_linux/` (36 MB in
  all) and check it there before the plain file goes ("How to approve", step 3).
- **Measured:** gzip -6 gives 36,493,877 bytes (14x). Frees 0.48 GB.
- **Risk:** the old shop01 lane scripts (`scripts/shop01_lanes.sh`, `shop01b_lanes.sh`, `shop01c_lanes.sh`,
  `shop01_gates.py`) and the `--record-from runs/...` commands in the lab notebook name the plain paths. No test on
  `origin/round33` reads these real files (the shop01 tests build their own temporary folders). Re-running one of
  those old commands would need a `gunzip -k` first.

## H7: other plain files in the main checkout (recommended: keep)

- **Paths:** group H7: training logs (`logs/run0*`, `logs/run10*`, top-level `runs_run0*.log`), TensorBoard event
  files in `runs/run*/tb` and `runs/shop02_s*/tb`, `archive/round24/analysis_*/exits.jsonl` (3 files, 31 MB) and
  `archive/round30/rescan/.../*.json` (3 files, 4 MB).
- **Size:** 142,263,678 bytes (0.14 GB), 63 files.
- **Why keep:** small. TensorBoard cannot read gzipped event files. The round24 `exits.jsonl` bytes are named by
  `round24/results/c*.sha256`. Round 24 and Round 30 files are re-verified against their archive lists and listed
  on the Mac.

## H8: compress the score-API recordings (recommended: yes)

- **Paths:** group H8: the 48 plain `.jsonl` files over 1 MB in `~/.cache/jru_score_api/runs/`, in 7 folders:
  `final_official_612cb85`, `oracle_localctl_777bb7a`, `oracle_official_777bb7a`, `oracle_patched_api_e547707`,
  `oracle_patched_head_777bb7a` (0.45-0.46 GB each), `STOPPED_final_patched_head_612cb85` (0.21 GB) and
  `INCOMPLETE_oracle_localctl_777bb7a_stopped1320` (0.06 GB).
- **Size:** 2,528,071,551 bytes (2.53 GB), 48 files.
- **What it is:** the oracle recordings from 9 Nov that compared the score-API build of jackdaw with the official
  build (`*.tap.jsonl` test outputs: 35 `c_*`, 7 `suite`, 6 `t`).
- **Second copy:** 22 files are listed in the Mac `archive/step4_unique/wt_sapi/runs/...` (`step4_manifest`, 18 Nov).
  **26 files (1.85 GB) have no second copy listed.** Their `.gz` copies (about 0.08 GB)
  go to Mac `~/balatro_backup/from_linux/` and are checked there before the plain files go ("How to approve", step 3).
- **Measured:** gzip -6 gives 110,935,577 bytes (23x). Frees 2.42 GB.
- **Dependencies:** none found. No Python setup, link or service points into `~/.cache/jru_score_api` (details under
  H10). No script or test on `origin/round33` mentions it.

## H9: remove two code exports in the cache (recommended: yes)

- **Paths:** the 3,656 H9 files of the manifest under `~/.cache/jru_score_api/port_612` and `~/.cache/jru_score_api/port_api612`; each folder goes only once it is empty.
- **Size:** 398,351,918 bytes (0.40 GB), 3,656 files.
- **What it is:** plain exports of two commits, used as code roots for the 9 Nov oracle runs.
  `port_612` is commit 612cb85 and `port_api612` is 90b9564. Both commits are on GitHub (44 remote branches).
- **Second copy: re-verified now.** For every file I compared `git hash-object` with `git ls-tree -r <commit>`.
  `port_612`: 1,777 of 1,777 tracked files equal, plus 83 `__pycache__` files (rebuilt on import). `port_api612`:
  1,794 of 1,794 equal. The two `COMMIT` files hold only the commit name.
- **Risk:** low. `notes/decisions/rust_port/score_api/build/queue_final.sh` rebuilds both exports from git when it
  runs.

## H10: keep the rest of the cache (recommended: keep)

- **Paths:** group H10: `oracle/` (1.14 GB), `oracle612/` (1.22 GB), `port_api/` and `port_head/` (0.20 GB each),
  the small files in `runs/`, `buildvenv/`, `build/` and two freeze lists.
- **Size:** 2,799,317,100 bytes (2.80 GB), 11,501 files.
- **Why keep:**
  - `port_api` (e547707) and `port_head` (777bb7a) match their commits file for file. But those commits are only in
    local T3 checkpoint refs (`refs/t3/orchestration-v2/checkpoints/...`), not on GitHub. Commit d8de635fd, which is on GitHub (`origin/main`), has the same title as e547707, so
    that code likely reached GitHub after a rebase. This was not compared file by file. Remove them only after
    those two commits are pushed somewhere.
  - `oracle/` repeats `oracle612/`: 3,471 of its 3,475 files are byte-identical at the same path. 4 differ
    (`COPIED_AT.txt`, `MANIFEST.sha256`, `jru/stage2_saved/saved.jsonl.gz`, `jru/suite_s2_final.log`). The oracle
    scripts (`oracle_env.sh`, `oracle_record.sh`) default to `oracle/jru`. A later round could merge the two and free
    about 1.1 GB.
  - Most `oracle*/` files are listed in the Mac `archive/step4_unique/wt_sapi/data/` (step 4, 18 Nov).
- **Dependency check (all clean):**
  - The six Python setups in `~/.cache/jdvenvs` (including `py-rust023-scoreapi`) have their `bin/python` and
    `pyvenv.cfg` pointing at the uv Python. Their jackdaw `direct_url.json` points at wheels in `~/.cache/jdrust`.
    No `.pth`, `RECORD` or `pyvenv.cfg` names `jru_score_api`.
  - No symlink in `~/.cache`, `~/.local` or `~/personal_projects` points into the folder.
  - No user systemd unit or crontab line names it, and no process has it open (`lsof`).
  - In the repo, only historical notes and the 9 Nov oracle scripts under
    `notes/decisions/rust_port/score_api/build/` name it.
- **Note:** 12 symlinks inside `oracle*/` point at the removed `jackdaw-rust-upgrade` worktree and at `/tmp/jru`.
  They are broken today, so re-running the oracle already needs repair.

## What this round leaves out, and why

- `~/personal_projects/balatro_rl/jobs/` (all of it): job copies belong to their experiments' close-outs.
- shop26: `archive/shop26`, `archive/shop26c`, `~/balatro_backup/from_mac/shop26c`,
  `~/balatro_backup/shop26c_c2o_linux`. The shop26 Stage C close-out owns them (`retention.md` on
  `origin/shop26-stageC-build`, items F1 and the removal tables).
- Round 32: `runs/round32_phase1`, `runs/round32_phase2` and Round 32 worktrees. The Round 32 close-out owns them.
- Git-tracked files. The `data-csv-gz` landing handles `data/`. Everything else tracked is in git already.
- Model `.zip` files in `runs/` (2,649 files, 7.42 GB): models, which do not compress. Disk step 7 (18 Nov) already
  thinned checkpoints.
- `~/personal_projects/balatro_rl/.claude/worktrees` (60 GB) and everything under `~/.t3/worktrees`: live worktrees.
- The other folders in `~/balatro_backup/from_mac/`: `round27`, `round29`, `round30`, `round31` (closed rounds'
  second copies), `personal_projects` (22 MB) and `python_engine` (1 MB). Also `~/balatro_backup/linux_worktree_ignored`
  (27 MB). They are outside this round's scope and small apart from `round31` (387 MB).
- Plain files under 1 MB in the main checkout.

## What I could not check

- **The Mac side.** Every "listed" Mac copy comes from lists dated 17-21 Nov. The 25 Nov `storage_facts.md` shows the
  Mac `archive` at 11 GB (`jru` 5.9, `step4_unique` 2.6, `round27` 1.2), which agrees. But no Mac file was hashed
  today (no ssh while Round 33 plays there).
- **Whether the Mac's `runs/` still holds the H6 panels.** That would need the Mac.

## How to approve

Reply with each unit and yes or no, for example "H1 yes, H6 yes, H8 yes, H9 yes". The thread that runs an approved
unit works only on that unit's rows in `housekeeping_manifest.tsv.gz`, one file at a time, in this order:

1. Re-hash the file and skip it (logged) if its sha256 differs from the manifest.
2. **Compress (H1, H6, H8):** write the `.gz` with `raw_files.gzip_verified` (read-back check; it removes nothing),
   then `fsync` the `.gz` and its folder.
3. **Second copy, checked on the day:** at a time the Mac is not playing, re-hash the Mac copy the manifest lists
   (its decompressed sha256 for a `.gz`) and compare it with the manifest. Where none is listed (all of H6, and the
   26 H8 files marked "no second copy listed"), or the listed copy is missing or differs, copy the verified `.gz` to
   the Mac (`~/balatro_backup/from_linux/<same path under home>`, explicit file list) and check it there.
4. **Only with two verified copies:** append the file's row (path, sha256, `.gz` sha256, where the second copy was
   checked) to the done list and `fsync` it, then remove the plain file and `fsync` its folder, the same order
   `scripts/finalize_panel.py` uses.
5. **Remove (H9):** remove exactly the manifest's H9 files, then remove each folder only if it is then empty. A file
   that is not in the manifest (new since 26 Nov) stays, and is reported.
6. Write the done list next to this note and record free space before and after.
