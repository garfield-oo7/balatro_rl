# data_csv_gz landing at the start of Round 33 (26 Nov 2026): evidence, paused before the merge to main

Owner approval: 26 Nov, about 10:48 SGT (ops-audit thread, `notes/decisions/ops_audit/owner_answers.md` on branch
`ops-audit`, 76f9fa441). Branch `t3/round33-csv-gz`, from `origin/main` = `origin/jackdaw-rust-upgrade` = 4f60b4ee2
(Round 32 close-out head). Linux box only; the Mac was not used.

**State: LANDED 26 Nov 23:52 SGT** at `da06287ff` on `main` and `jackdaw-rust-upgrade` (owner: "can you merge it for me", about 23:35 SGT). Sol review r1 AGREE, no blockers (`../../advisor/data_csv_gz_landing_review_r1.md`). After merging the two new log rows on `jackdaw-rust-upgrade`: `check` and `audit` clean, guard and shop26c tests 112 passed, readers byte-identical to the pre-conversion run. Round 33 Step 1 told. The main checkout (`~/personal_projects/balatro_rl`) was not pulled. Its `data/` shrinks when it next pulls.

Earlier: **paused by the owner (26 Nov 12:46 SGT, relayed by the Ops rules build thread).** The merge, the checks and
the conversion commit are done on this branch. Not done: the fresh Sol review, the Round 33 thread message, the merge
into `main` and `jackdaw-rust-upgrade`, the push, the campaign log row. These wait for the owner's go.

## What was merged and changed (beyond `origin/data-csv-gz`)

1. Plain merge of `origin/data-csv-gz` (d3d8e3960). One conflict, `scripts/rust_shop_panel.py` `record()`: kept both
   sides; the shop26 Stage C streams (merged 25 Nov) are written as `.csv.gz` like every other stream.
2. The guard listed 11 lines, all shop26 Stage C (commit 038187004):
   - `gzip_data_csv.STREAMS` gains the 8 Stage C streams (`c_acq c_sales c_removed c_entries c_shop c_opp c_visits
     c_packs`); `record()` writes them through an f-string, so the stream-list test now also covers
     `shop26_stage_c.STREAMS`.
   - `rust_shop_panel.stage_c_record`: the "holds other deals" refusal read `runs.csv` with a bare `exists()`, so on a
     gzipped cell it would silently skip the refusal. It now reads through `raw_files`. Proof: with the bare
     `exists()` restored, `test_a_second_sample_into_one_destination_is_refused_even_with_overwrite` fails; with the
     fix it passes.
   - `stageC/closeout/failure_facts.py` `rows()`, `tests/test_shop26c_close.py` `_rows()` and the `exists()` asserts in
     `test_shop26c_{close,eval}.py` read through `raw_files`; 10 helper call lines added to `reader_audit.tsv`.
3. `scripts/disk_report.py` counts plain cell CSVs at any depth (shop26c cells are at
   `data/jackdaw_0.2.3/shop26c/<stage>/shop_baseline/<cell>/`, one level deeper than its old check). The conversion's
   folder rule already covered any depth.
4. Already-gzipped cell files (297, e.g. shop26c C1/C2O, gzipped by hand at close-out per `stageC/retention.md`) are
   left as they are; no live route gzips after recording.

## Checks (all on this branch, Linux box)

Models for the recorder and Stage C tests: file symlinks under the git-ignored `runs/` to
`runs/shop02_s1/{final.zip,manifest.json}` (main checkout) and `shop13c_s{1,2,3}` from
`~/balatro_backup/from_mac/shop26c/archive/build/` (s1 sha256 164f0d2c... matches the pins). The same for both runs,
so counts differ from the 24 Nov trial (more tests run).

- **Tests**, 99 files: the 91 of `trial/test_files_91.txt` plus `test_files_new8.txt` (test files merged since
  24 Nov that import a changed script). Before vs after the conversion: 1,971 passed, 25 failed, 308 skipped on both,
  **changed 0** (`junit_compare_before_after.txt`, `junit_before.xml.gz`, `junit_after.xml.gz`). All 25 failures also
  failed in the trial's run of the new code on plain data (`failure_triage.txt`); 5 trial failures now pass.
- **Readers** (`readers.sh`: the trial's readers plus `all_cells_deep` over every cell at any depth and
  `failure_facts.py`): before and after byte-identical (`diff -r`, no output). The trial readers also match the
  24 Nov trial outputs byte for byte; `failure_facts.py` reproduces its committed `.txt`/`.json`; 3,454 logical cell
  files read (`readers_before/`).
- **Conversion**: `inventory` 3,157 files (4,096 MB); `convert --git` 1 min 53 s, 4,096,258,259 -> 205,331,663 bytes;
  `verify`: all 3,157 decompress to their inventoried git blob ids; `check` clean; `du -sm data` 4,188 -> 477 MiB.
- **Results page**: rebuilt byte-identical (`page.txt`).

## To finish after the owner's go

1. Fresh GPT-6.2-Sol review (read-only, high) of `git diff origin/main..t3/round33-csv-gz -- scripts tests notes`
   minus `data/`, and this folder; output `notes/decisions/advisor/data_csv_gz_landing_review.md`.
2. Message the Round 33 Step 1 thread (do not merge main into `round33` until its runs finish; recordings from its
   frozen head write plain cell CSVs; at its close-out merge, commit them plain, then `inventory`/`convert --git`/
   `verify` with `--inventory notes/decisions/<experiment>/csv_gz_inventory.tsv.gz`; the guard will list its new
   readers).
3. Re-fetch; if `main` or `jackdaw-rust-upgrade` moved, plain-merge again, rerun the guard and `gzip_data_csv.py
   check`, convert any new plain cell CSVs with a second inventory.
4. Push to `jackdaw-rust-upgrade`; in the main checkout (clean, on `main`, nothing reading its `data/`):
   `git pull --ff-only && git merge --no-ff origin/jackdaw-rust-upgrade && git push origin main`. Campaign log row.
