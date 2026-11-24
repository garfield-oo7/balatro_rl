# data/ CSVs gzipped: plan v3 (24 Nov 2026, Sol + Opus council round 2)

Goal: cut every checkout and worktree by about 3.9 GB by storing the per-game CSVs gzipped, with no number changing;
add a rule that removes finished worktrees without losing a file. Facts: `facts.md`. Lands at the start of Round 33
(owner, 24 Nov): this branch carries code, tests and docs; no data file is converted on it.
v2 -> v3: the round 1 objections, Sol (S1-S6) and Opus (O1-O10), each mapped below as [S#]/[O#].

## 1. Which files
Rule: **every `*.csv` inside a `data/**/shop_baseline/<cell>/` folder is stored as `<name>.csv.gz`** (gzip level 9,
mtime 0, no file name). 2,689 files, 4,067 MB -> 200 MB. Everything else in `data/` stays plain (`per_seed.csv`,
`eval_summary.csv`, `eval_histogram.csv`, `runs.csv`, `pairs.csv`, `training_curves.csv`, ...: 45.6 MB), the tables
people read on GitHub and the results page reads. Both seats agreed (S6, O-q1). `._*` AppleDouble files are not CSVs
and are skipped everywhere [O7]. `.gitattributes` gets the `*.csv.gz` line beside the old one [O7].
Cost stated [O9]: the git pack grows by about 200 MB of gzip blobs; the old CSV blobs stay in history.

## 2. One helper module (`scripts/raw_files.py`, built test-first)
`open_text(path, **kw)` (same defaults as `open`), `read_bytes(path)`, `content_sha256(path)` (hash of the
decompressed bytes, so hashes pinned on the plain file still match), `csv_files(folder)` (logical `<name>.csv` paths
in either form, replaces `glob("*.csv")`), `write_csv_gz(path, rows, columns)`. **A CSV present both plain and gzipped
is refused** (`FileExistsError`) by every reader helper; the shared `resolve()` keeps its behaviour for other formats
[S3]. Pin test: `write_csv_gz` decompresses to exactly the bytes the old `_write_csv` wrote for the same rows.

## 3. Writers [S3, O5]
- `rust_shop_panel._write_csv` dispatches on the name: `.csv.gz` -> `write_csv_gz`. `record()` names every stream
  `<name>.csv.gz`. The writer removes a plain twin before the new file appears (temp file, unlink plain, rename), so
  an interrupted overwrite leaves a missing file (loud), never stale rows. The offers branch removes both forms.
- `shop19_aov_check.py` `aov_offers` and `aov_redemptions` (both via `_write_csv`), `round27_record.py` `fill.csv`,
  `scripted_shop.py` and `shop_log.py` shop_baseline writes: `.csv.gz`.
- `round27_record.py` / `shop25_record.py` post-record blinds gzip loops are removed (record() already writes gz).
- Tests: plain-to-gz overwrite, offers removed in both forms when the new recording has no offer log.

## 4. Readers [S1, O2, O3, O6]
- Every read of a shop_baseline stream in `scripts/` and `tests/` goes through the helpers. Silent-drop patterns are
  audited explicitly, by a grep over every file that mentions `shop_baseline` or a stream name, plus every generic
  `*.csv` glob/rglob/`endswith(".csv")`/`.suffix` anywhere in `scripts/` and `tests/` (catches `shop07_check.py:160`
  `cmd_same`). Each site gets a disposition in `reader_audit.md`.
- **Static guard** `tests/test_data_csv_gz.py`: in `scripts/` and `tests/`, a file that mentions `shop_baseline` or a
  stream name may not contain a direct `open(`/`read_text(`/`read_bytes(`/`sha256_file(`/`.exists()`/`is_file()`
  /`glob(`/`rglob(` on a stream or `*.csv` pattern, nor `endswith(".csv")`, outside an allowlist of audited lines
  (file, line text, reason). It is what flags a new unmigrated reader at the Round 33 merge.
- **Executables under `notes/` and `logs/`** (49 tracked files name a stream, e.g. `round29/facts/data_facts.py:505`,
  `round24/smoke_compare.py:47`) are frozen evidence: each reproduces a note at the commit that note records. They
  are not migrated; `README.md` here says to run them in a worktree of their recorded commit (before the conversion),
  and lists them. This is the open question for round 2: Sol (S1) asked for an audit of them; Opus (O6) for "say so".

## 5. Conversion tool `scripts/gzip_data_csv.py` [S2, O4, O7]
1. **Inventory first:** list every plain `*.csv` under `data/**/shop_baseline/*/` (not `._*`) with its git blob id,
   size and sha256; write `notes/decisions/data_csv_gz/inventory.tsv.gz` before touching any file. A rerun reuses the
   inventory if present and refuses if it does not match HEAD's tracked set.
2. Convert each file: `raw_files.gzip_verified` (read-back sha256), remove the plain file. `--git` stages the pair
   (`git add -A <dir>`); without it (the trial) git is not touched.
3. **Verify against the inventory, independently of step 2:** every inventory path now exists only as `.csv.gz`;
   decompressing it gives `git hash-object` == the inventory blob id; no other `.csv` remains under shop_baseline;
   no plain/gz pair anywhere. `--check` runs only step 3's tree checks (no plain CSV, no pair under shop_baseline)
   and is added to `notes/minimum_tests.md` and campaign step 7 [O10].
Trial: run on this worktree without `--git`, then restore exactly the inventoried paths with
`git restore --source=HEAD --worktree -- <paths>` and remove exactly the `.csv.gz` files the tool wrote (listed in its
output); never `git clean` [S2].

## 6. Proof the numbers do not change
0. The pin test (section 2).
1. The 51 test files that read `data/` or recorder output (`data_tests.txt`), before and after the trial conversion,
   compared **per test outcome including skips and skip reasons** from junit XML [O2]; tests of the changed files.
   The full suite is too slow on the shared box (9% in 40 min); the subset is the tests that can see the change.
2. Before/after **offline readers on recorded folders**: a fixed list of check scripts that read shop_baseline, each
   run before and after; outputs must be identical, the logical input paths identical, and the baseline must have
   read a non-zero number of files and rows [S1]. Includes `round29_check.py`'s `fill.csv` pin check (hash through a
   variable path) and `shop16_check.py`'s input hashes.
3. `build_results_page.py` byte-identical (weak: reads nothing under shop_baseline; run because the brief asks).
4. Inventory blob-id check (section 5 step 3) over all 2,689 files: the content proof that does not depend on the
   conversion code.
5. Minimum list: one smoke of `rust_shop_panel.py --record` on about 10 non-panel deals into a temp `data`, read back
   through the readers; `tests/test_ao_rule.py`. Mac run of the changed-file tests from a job copy if the Mac is idle
   and on AC; otherwise the README says why.
6. `du -sh data` before and after the trial.

## 7. Landing at Round 33 (`notes/decisions/data_csv_gz/README.md`) [S5, O8]
After Round 32 has closed and merged its own close-out head into `main` and `jackdaw-rust-upgrade`: merge
`data-csv-gz` into both (plain merges; expected conflict only `scripts/rust_shop_panel.py`, separate hunks: Round 32
edits `route_records`/`run_job`, this branch `_write_csv`/`record`); run the guard test (migrate any reader it flags);
run `gzip_data_csv.py --git`; the section 6 checks on that integrated tree; commit with the inventory; push. Other
worktrees shrink on their next checkout of the new head.

## 8. Worktree rule [S4, O1]
AGENTS.md (Storage and housekeeping) and `campaign_protocol.md` step 7. A worktree may be removed when all hold:
1. Its branch head is contained in a durable pushed branch (`main`, `jackdaw-rust-upgrade`, or the branch the hand-off
   names): `git branch -r --contains <head>` lists it. A remote copy of the worktree's own branch alone does not count.
2. `git -C <path> status --short` is empty, and `git -C <path> status --short --ignored` lists nothing outside the
   allowed list (`__pycache__/`, `.pytest_cache/`, `.venvs` symlink). Anything else (`runs/`, `jobs/`, logs, models)
   goes through the step-7 retention flow first (archive or copy to the other machine, sha256 checked), or to the
   owner as a path list.
3. No process has its cwd or an open file in it, and no systemd unit, timer or scheduled task references its path.
Then `git worktree remove <path>` (never `--force`) and `git branch -d <branch>` (never `-D`); prefer the T3 worktree
tools when the worktree belongs to a T3 thread. The owner's 24 Nov brief is the standing approval for removing a
worktree that passes these checks; it does not cover ignored files outside the allowed list.

## 9. Out of scope
History rewrite; deleting the 138 `._*` files (owner decision); `runs/`, `archive/`, `~/balatro_backup`.
