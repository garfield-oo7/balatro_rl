# Per-game CSVs gzipped: hand-off for Round 33 (24 Nov 2026)

Branch `data-csv-gz`, ready to merge. It lands at the start of Round 33 (owner, 24 Nov): no merge and no conversion
on `main` while Round 32 runs. The branch carries code, tests and docs only; no data file is converted on it.

## What it does

1. **Folder rule.** Every CSV in a `data/**/shop_baseline/<cell>/` folder is stored as `<name>.csv.gz` (gzip level
   9, mtime 0, no file name). Everything else in `data/` stays plain: `per_seed.csv`, `eval_summary.csv`,
   `eval_histogram.csv`, `runs.csv`, `pairs.csv`, `training_curves.csv` and the other tables people read on GitHub.
2. **One helper module**, `scripts/raw_files.py`. Code names the logical `<name>.csv`; `open_text`, `exists`,
   `read_bytes`, `content_sha256`, `csv_files`, `csv_tree` accept either form, and refuse a CSV present in both forms
   (one of them is stale). `content_sha256` hashes the decompressed bytes, so every sha256 pinned on a plain file
   still matches. `write_csv_gz` writes the bytes the old plain writer wrote, gzipped, and removes an earlier file in
   either form first, so a failed write leaves the file missing (loud), never stale or mixed.
3. **Writers.** `rust_shop_panel.record()` writes every stream as `.csv.gz` (`_write_csv` dispatches on the name), as
   do `shop19_aov_check.py`, `round27_record.py` (`fill.csv`) and `scripted_shop.py`. The post-record `blinds.csv`
   gzip loops in `round27_record.py` and `shop25_record.py` are gone.
4. **Readers.** Every shop_baseline reader in `scripts/` and `tests/` goes through `raw_files` (about 25 scripts, 10
   test files), including the silent-skip cases (`exists()` guards in `shop06_check`, `shop_offers_check`,
   `shop20_board_facts`, `shop20_facts`, `panel_compare`; `shop07_check`'s `rglob("*.csv")` byte comparison; the
   input hashes in `shop09/10/16_check` and `round29_check`'s `fill.csv` pins).
5. **Guard.** `tests/test_data_csv_gz.py` scans `scripts/`, `tests/` and the executables under `notes/` and `logs/` for
   string literals naming a shop_baseline stream CSV or a `*.csv` pattern. A line passes when it reads through
   `raw_files` (with no bare `exists`/`glob`/`open` beside it) or is in `reader_audit.tsv` with its disposition. A new or
   edited line fails, so a reader merged later (Round 32's included) is caught. `scripts/gzip_data_csv.py audit` prints
   the unaudited lines.
6. **Frozen scripts.** 31 executables (`frozen.tsv`, with a mechanical `outside_inputs` column: 29 under `notes/` and
   `logs/`, plus `scripts/shop01_lanes.sh` and `shop01b_lanes.sh`, which run `logs/shop01_readouts.py`) reproduce old
   notes and read plain CSVs. They are pinned by git blob id and not migrated. To rerun one, check out its
   `last_commit` (or any commit before the conversion commit) in a job copy; some also need retained inputs outside
   git (Round 28's `data_facts.py` reads `runs/` outputs and named refs). Editing one removes it from the frozen set
   and puts it under the guard. Two AO-cut records (18 Dec 2026) are pinned the same way:
   `notes/decisions/v3/ao_cut/deletion/kept_edits.patch` and `edit_subcommands.py`, already applied and not run again.
7. **Conversion tool**, `scripts/gzip_data_csv.py`: `inventory` (every tracked plain cell CSV with its HEAD blob id,
   written atomically before any change; refuses a locally modified file or an existing `.csv.gz`), `convert [--git]`
   (verified gzip, then the plain file is removed; `--git` stages exactly those pairs; a rerun resumes), `verify`
   (each file decompresses to its inventoried git blob id: a proof independent of the conversion code), `check` (no
   plain CSV, no pair, no leftover temp file under shop_baseline), `rollback` (refuses unless every surviving file still
   matches the inventory).
8. **Rules.** AGENTS.md "Storage and housekeeping" gains "Per-game CSVs gzipped" and "Finished worktrees" (the owner's
   rule, with the checks that keep git-ignored files such as `runs/` from being removed with a worktree);
   `notes/campaign_protocol.md` step 7 runs `gzip_data_csv.py check` and removes finished worktrees;
   `notes/minimum_tests.md` item 6. `scripts/disk_report.py` now counts plain CSVs in shop_baseline cells.

Plan and council: `plan.md` (v4, section 10 holds the final amendments), `facts.md`, `../advisor/data_csv_gz_council_r{1,2,3}.md`.
Round 3 ended Opus AGREE, Sol DISAGREE on two defects; both were fixed (the conservative option, logged in r3).

## Measured sizes (Linux box, 24 Nov 2026, trial 18:32-18:36 SGT)

| | before | after the trial conversion |
|---|---|---|
| CSVs in shop_baseline cells (2,689 files) | 4,067 MB | 200 MB |
| `du -sm data` | 4,009 MiB | 321 MiB |
| one worktree | about 4.1 GB | about 0.45 GB |

So each checkout saves about 3.7 GiB (3.9 GB); the six checkouts on the Linux box today would save about 23 GB. The
git pack grows once by about 200 MB (the new gzip blobs); the old CSV blobs stay in history. Conversion takes about 4
minutes, `verify` 13 seconds. Raw figures: `trial/du.txt`, `gz_sizes.tsv.gz`.

## Proof the numbers do not change (trial on this branch, then rolled back)

Which commit each piece was taken at: the Linux trial (conversion, verify, the 91-file comparisons, readers before
and after, results page, first smoke, rollback) at `aa6f2a23c`. Review fixes followed (`3151b8754`, `438e01e6c`:
`_write_csv` now always writes gzip, `rollback` also unstages, `disk_report`, guard checks), so at the final head
`438e01e6c` these were rerun: the smoke (`trial/smoke_record_output_final.txt`, same 10 games and blinds), the
recorder and guard tests (76 passed), the readers on the plain tree (byte-identical to `trial/readers_before/`), and
the 91 files on the Mac (`trial/junit_mac_final.xml.gz`: 0 changed against the old code). `convert`, `verify` and the
readers' code paths did not change after the trial.

- **Tests**, 91 files (`trial/test_files_91.txt`: the 51 that read `data/` or recorder output, plus every test file
  importing a changed script), compared per test including skip reasons (`trial/junit_compare.py`,
  `trial/junit_comparisons.txt`):
  - new code, plain data vs new code, converted data: 1,350 passed, 30 failed, 413 skipped on both; 0 changed.
  - old code vs new code on the 51 data test files (plain data): 0 changed.
  - Mac, old code vs new code (job copy, on AC): 1,312 passed, 38 failed, 414 skipped on both; 0 changed; the new
    test file adds 29 passes, so the Mac reads gzip written by this code.
  - Every Linux failure also fails on the Mac at the old commit `3f68a6bff`: none is caused by this change. The full
    suite takes hours on the shared box (9% in 40 minutes), so the 91 files are the ones that can see the change.
- **Offline readers** before and after conversion (`trial/readers_before_after.sh`, outputs in
  `trial/readers_before/` and `readers_after/`), byte-identical. Readers that need raw results or models outside git
  (`shop_offers_check`, `shop06_check`'s exposure line, `shop20_facts records`) are not in this list; they are covered
  by the guard and by their tests in the 91-file comparison (`panel_compare` also ran on a real gz recording, below).
  The ones that ran: `boss_list.py --check` (3,785 boss pairs agree),
  `shop16_check.py obelisk`, `shop20_board_facts.py` (1,361-line board table), `round29_check` repo pins (the pinned
  `fill.csv` hashes match through `content_sha256`), and a pass reading every cell CSV (2,752 logical files, same
  paths, row counts and row hashes). The `._*` AppleDouble files are skipped by design; a raw `glob("*.csv")` also
  listed them.
- **Content proof**: `verify` found all 2,689 files decompress to their HEAD git blob ids.
- **Results page**: `build_results_page.py` on the converted tree wrote a byte-identical page (it reads nothing under
  shop_baseline, so this is a weak check).
- **Smoke of the real job** (`trial/smoke_record.py`, `trial/smoke_record_output.txt`): 10 non-panel deals
  (796990-796999) played with `shop02_s1`, recorded by `record()` into a temp `data`: every stream `.csv.gz`, no plain
  file, `panel_compare.compare_job` identical to the played games. The recorder tests that need `runs/shop02_s1` (43)
  passed on the converted tree. The `shop07_check` G0 test needs `runs/shop04c_s*` models, which are not on the Linux
  box, so it skipped; its readers are covered by the guard and the 91-file comparison.
- **Rollback**: `gzip_data_csv.py rollback` restored all 2,689 files; `git status` showed `data/` clean.

## Landing at the start of Round 33

Do it in a worktree of its own (the main checkout stays on `main` and serves `site/`), on the Linux box, after Round 32
has closed and merged its own close-out head into `main` and `jackdaw-rust-upgrade`. Report times in SGT.

**1. Merge** (in a fresh worktree on a branch from `origin/jackdaw-rust-upgrade`, e.g. `t3/round33-csv-gz`):

```bash
git fetch origin
R32=$(git rev-parse origin/jackdaw-rust-upgrade)  # the Round 32 close-out head; goes in the commit message
git merge --no-ff origin/data-csv-gz              # plain merge; expected conflict at most scripts/rust_shop_panel.py
                                                  # (Round 32 edits route_records/run_job, this branch _write_csv/record)
ln -s ~/.cache/jdvenvs .venvs                     # this worktree's Python (Mac: the home's .venvs)
export PY=.venvs/py-rust023/bin/python T=notes/decisions/data_csv_gz/trial OUT=/tmp/csv_gz_landing
$PY -m pytest -q tests/test_data_csv_gz.py        # the guard: migrate any Round 32 reader it lists, commit, rerun
```

**2. Before the conversion**, on the merged tree (about 45 minutes):

```bash
$T/readers_before_after.sh $OUT/before
$PY -m pytest -q -p no:cacheprovider --junitxml=$OUT/before.xml $(cat $T/test_files_91.txt)
du -sm data
```

**3. Convert** (about 4 minutes):

```bash
$PY scripts/gzip_data_csv.py inventory            # writes notes/decisions/data_csv_gz/inventory.tsv.gz
$PY scripts/gzip_data_csv.py convert --git        # stages exactly the converted pairs
$PY scripts/gzip_data_csv.py verify               # every file decompresses to its inventoried git blob id; then check
du -sm data
```

If `inventory` refuses, nothing was changed: fix what it names (a locally modified CSV, an existing `.csv.gz`) and
rerun it. If anything after `convert` fails, `$PY scripts/gzip_data_csv.py rollback` restores the plain files and the
index from the inventory, and refuses if any file no longer matches it.

**4. After the conversion**, the same checks must match:

```bash
$T/readers_before_after.sh $OUT/after && diff -r $OUT/before $OUT/after          # no output
$PY -m pytest -q -p no:cacheprovider --junitxml=$OUT/after.xml $(cat $T/test_files_91.txt)
python3 $T/junit_compare.py $OUT/before.xml $OUT/after.xml                       # changed 0
$PY scripts/build_results_page.py && git diff --quiet -- site/ && echo page identical
```

**5. Commit and land** (one conversion commit, on both branches):

```bash
git add notes/decisions/data_csv_gz/inventory.tsv.gz
git commit -m "Convert shop_baseline CSVs to .csv.gz (data_csv_gz), on Round 32 close-out $R32"
git push origin HEAD:jackdaw-rust-upgrade
cd ~/personal_projects/balatro_rl                 # main checkout, on main
git pull --ff-only && git merge --no-ff origin/jackdaw-rust-upgrade && git push origin main
```

Other checkouts shrink when they check out the new head. A recording made after the landing from an older job copy
may still write plain CSVs; `gzip_data_csv.py check` (minimum tests item 6, campaign step 7) finds them; commit them
plain, then convert them with `inventory`, `convert --git` and `verify`, each with
`--inventory notes/decisions/<experiment>/csv_gz_inventory.tsv.gz` (the first inventory stays as the record).

After landing, remove finished worktrees by AGENTS.md "Finished worktrees", the landing worktree included. On 24 Nov
the Round 32 worktrees `round32-r3` and `t3/round32-fix-c` held git-ignored `runs/` files, which go through
retention first.

## Notes

- `write_csv_gz` encodes UTF-8; the old writer used the locale encoding, which is UTF-8 on both machines. The pin test
  includes a non-ASCII row.
- `open_text` takes keyword arguments only (`open_text(p, newline="")`), so a migrated `open(p, "r")` drops the mode.
- Never pin or compare `.gz` bytes: zlib differs between machines. Pin content with `content_sha256`.
- 138 tracked macOS `._*` AppleDouble files (126 in shop_baseline cells) are left alone; removing them is an owner
  decision.
