# data/ CSVs gzipped: plan v2 (24 Nov 2026, for the Sol + Opus council; v2 adds the advisor's points)

Goal: cut every checkout and worktree by about 3.9 GB by storing the per-game CSVs gzipped, with no number changing;
add a rule that removes finished worktrees. Facts: `facts.md`. Lands at the start of Round 33 (owner, 24 Nov).

## 1. Which files
Rule: **every `*.csv` inside a `data/**/shop_baseline/<folder>/` folder is stored as `<name>.csv.gz`** (gzip level 9,
mtime 0, no file name: the bytes are a function of the content). That is 2,689 files, 4,067 MB -> 200 MB.
Everything else in `data/` stays plain: `per_seed.csv`, `eval_summary.csv`, `eval_histogram.csv`, `runs.csv`,
`pairs.csv`, `training_curves.csv` and the other tables (45.6 MB in total). They are the tables people read on
GitHub and the ones `build_results_page.py` reads.
A folder rule, not a size or name list: a reader knows from the path alone which form to expect, and a new stream
needs no list update. Options for the council: (a) also gzip `training_curves.csv` (27 MB); recommended no, it is one
file and the page reads it. (b) leave the small per-folder `runs.csv` plain; recommended no, the rule would then need
a name list.

## 2. One helper module
Extend `scripts/raw_files.py` (already the home of gz handling): `open_text(path, **kw)` returns a text handle of
`path` or `path.gz` with the same defaults as the `open(path)` it replaces (kwargs passed through to `open` or
`gzip.open(..., "rt")`; `_write_csv` writes `\r\n` terminators, so newline handling must not change); `content_sha256(path)` hashes the decompressed bytes, so an input hash pinned in
an older note still matches; `write_csv_gz(path, fieldnames, rows)` writes deterministically through a temp file and
rename. `resolve` and `read_bytes` stay.

## 3. Writers
- `rust_shop_panel.record()`: every stream goes through `write_csv_gz` to `<name>.csv.gz`; a stale plain `<name>.csv`
  from an earlier recording (the `--overwrite` case) is removed; the offers branch handles both forms.
- `round27_record.py` / `shop25_record.py` post-record gzip loops: skip a folder whose `blinds.csv` is already gone.
- `round27_record.py` `fill.csv`, `shop19_aov_check.py` `aov_offers.csv`, `scripted_shop.py`, `shop_log.py`: write
  `.csv.gz` when the target is a `shop_baseline` folder.

## 4. Readers
Every read of a shop_baseline stream goes through `open_text`, `read_bytes` or `content_sha256` (one-line changes,
about 45 files). Hard-coded `blinds.csv.gz` special cases collapse into the helper. Tests that read real data or
recorder output follow.
- **Silent skips.** After conversion `exists()`, `glob("*.csv")`, `rglob`, `.suffix` and `endswith(".csv")` checks do
  not raise, they drop data. A grep audit of those near stream names and `shop_baseline` is part of the change, listed
  in `reader_audit.md` with each site's disposition. Same for any `git show` / `git archive` comparison of old blobs.
- **Never pin `.gz` bytes.** Pins and byte-for-byte checks use decompressed content (the 63 existing files came from
  `gzip.compress`, and the Mac's zlib may differ). The manifest's `gz_sha256` is informational. Check outputs print
  the logical `.csv` name so committed outputs still diff clean.
- **Static guard test** `tests/test_data_csv_gz.py`: fails on a direct `open(`, `read_text(`, `read_bytes(` or
  `sha256_file(` of a shop_baseline stream name in `scripts/` or `tests/` that bypasses `raw_files`. It flags
  unmigrated Round 32 readers at the Round 33 merge.

## 5. Conversion tool
`scripts/gzip_data_csv.py [--check] [ROOT=data]`: for each plain `*.csv` under `ROOT/**/shop_baseline/*/` (skipping
`._*`): `raw_files.gzip_verified` (read-back sha256 equals the original), remove the plain file, `git add -A` on the
pair; append (path, sha256, bytes, gz_sha256, gz_bytes) to `notes/decisions/data_csv_gz/manifest.tsv.gz`.
Idempotent (a run stopped midway resumes). `--check` exits 1 if any plain CSV is left under `shop_baseline`, or a
`.csv` and `.csv.gz` pair exists side by side.

## 6. Proof the numbers do not change (trial in this worktree, conversion not committed)
0. First test, a pin: for the same rows, the decompressed bytes of `write_csv_gz` equal the bytes the old
   `_write_csv` wrote.
1. Pytest before and after a trial conversion: same pass/fail set (baseline recorded on the unconverted tree and
   committed as `pytest_baseline.txt`). The full suite is slow on the shared box; at minimum the tests that read
   `data/` (44 files) and the changed files' tests.
2. `build_results_page.py` output byte-identical to the committed page (weak: it reads nothing under
   `shop_baseline/`; run because the brief asks). The real proof is the round-trip sha256 plus the reader audit and
   the guard test.
3. Before/after output diff of the data-reading check scripts that run offline on recorded folders (a list fixed
   before the trial: `boss_list.py --check`, `round29_check.py` / `round30_check.py` subcommands that read
   `shop_baseline`, `shop20_facts.py`, `shop20_board_facts.py`, `panel_compare.py` tests).
4. Minimum list: unit tests of changed files; one smoke of the real job: `rust_shop_panel.py` on about 10 non-panel
   deals with `--record` into a temp `data`, read back through the readers; `tests/test_ao_rule.py`.
5. `gzip_data_csv.py --check` on the converted tree; `du -sh data` before and after.
The trial runs the tool with `--no-git` (no staging), and `git restore --source=HEAD --staged --worktree data`
plus `git clean -fd data` restores the tree; the branch carries code and docs only. Evidence (size list, reader
audit, baseline test set, before/after outputs) is committed under `notes/decisions/data_csv_gz/`, not left in
scratch. Minimum test 1 says "on the Mac": run the changed-file tests there from a job copy if the Mac is idle and on
AC (it also proves the Mac reads Linux-written gz); otherwise say why in the README.

## 7. Landing at Round 33 (in `notes/decisions/data_csv_gz/README.md`)
Order: merge every Round 32 branch first, then `data-csv-gz` into `jackdaw-rust-upgrade` and `main` (plain
merges). Expected conflicts: `scripts/rust_shop_panel.py` (Round 32 edits `route_records`/`run_job`, this branch edits
`_write_csv`/`record`: separate hunks), `tests/test_ao_rule.py` if touched. Then run the guard test (it lists any
Round 32 reader still opening plain streams; migrate those), then run `gzip_data_csv.py` on the merged tree
(this also converts Round 32's new plain folders); `--check`; pytest; page diff; commit with the manifest; push; then
other worktrees shrink on their next `git pull`/checkout. Round 32's own record script, if it post-gzips `blinds.csv`
like round27_record, must be checked at merge.

## 8. Worktree rule
AGENTS.md (storage section, near "Job copies") and `campaign_protocol.md` step 7: when a thread's work is committed,
pushed, and merged or absorbed into another pushed branch, and no agent or job runs in it, remove its worktree with
`git worktree remove <path>` and delete its local branch (`git branch -d`, never `-D`). Check first:
`git -C <path> status --short` empty, `git branch -r --contains <head>` non-empty, no process with that cwd.

## 9. Out of scope
History rewrite; the 138 `._*` AppleDouble files (an owner decision); `runs/`, `archive/`, `~/balatro_backup`.
