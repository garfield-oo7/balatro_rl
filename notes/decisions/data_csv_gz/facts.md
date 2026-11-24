# data/ CSVs gzipped: facts (24 Nov 2026)

Measured on branch `data-csv-gz` at `3f68a6bff` (main), Linux box. Commands are in each line.

## Sizes
- `du -sh data` = 4.0 GiB (4.11 GB of tracked `data/**/*.csv`, 2,954 files).
- Inside `data/**/shop_baseline/<folder>/`: 2,689 tracked CSVs (excluding `._*`), **4,067 MB plain, 200 MB at
  `gzip -9 -n`** (each file compressed separately; `gzip -9 -n -c | wc -c`, per-file list in `gz_sizes.tsv.gz`
  ). Outside `shop_baseline/`: 45.6 MB of CSV in total.
- By file name (all of `data/`): blinds 2,882 MB (166 files), game_end 255, events 212, hands 204, ao_firings 184,
  visits 147, rr_log 56, offers 44, lh_decisions 42, runs 31 (355 files), training_curves 27 (1 file, top level),
  per_seed 8.5 (12 files), everything else under 7.
- Largest CSVs outside `shop_baseline/`: `data/training_curves.csv` 27 MB, `data/jackdaw_0.2.3/per_seed.csv` 2.5 MB,
  the other per_seed files 0.2 to 1.7 MB, `win_panel.csv` 0.7 MB.
- Git pack 554 MB (owner's brief); the cost is in each checked-out worktree. Six worktrees exist today
  (`git worktree list`): main checkout, this one, `round32`, `t3/round32-r3`, `t3/round32-fix-c`, `t3/round32-analysis`.

## What already exists
- 63 `blinds.csv.gz` files are already tracked (shop18_fresh920000, shop19_*, round27_rr78_966000, shop25_rr_964000,
  ...). They were written by post-record loops in `scripts/round27_record.py:273-276` and `scripts/shop25_record.py:139-142`:
  `gzip.compress(b.read_bytes(), mtime=0)` then `unlink`. So mixed folders already exist: `blinds.csv.gz` beside plain
  `events.csv`, `runs.csv`, ...
- `scripts/raw_files.py` (disk review, 17 Nov): `resolve(path)` (falls back to `path.gz`), `read_bytes(path)`
  (decompressed), `gzip_verified(path)` (level 9, mtime 0, no name, read-back sha256 check). Used by
  `finalize_panel.py` for `results.json` and `ckpt/*.jsonl`.
- Readers already gz-aware for blinds only: `boss_list.py` (`*/blinds.csv*`), `shop20_board_facts.py:102`,
  `round30_f4_headroom.py:94`, `round29_check.py:1768`, `round30_check.py:2122`, `tests/test_round29.py:1522`.

## Writers into shop_baseline
- `scripts/rust_shop_panel.py:619 _write_csv` and `record()` (`:633-700`): every stream of a recorded cell (events,
  hand_events, runs, visits, blinds, hands, game_end, af_changes, af_sales, ao_firings, lh_decisions, oh_log, oh_owner,
  rao_*, rb_*, rr_*, b1_*, s26_exits, ao2_log, k_log, swaps, offers).
- `scripts/round27_record.py:269` (`fill.csv`), `scripts/shop19_aov_check.py:279` (`aov_offers.csv`),
  `scripts/scripted_shop.py:1115-1120` and `scripts/shop_log.py:79` (legacy Python-engine L2 writers).

## Readers
- 91 files under `scripts/`, `tests/`, `site/` name a stream file or `shop_baseline`
  (`grep -rlE "shop_baseline|blinds\.csv|events\.csv|..."`); about 45 of them open one (348 candidate lines,
  `read_sites_v0.txt`). Most are per-experiment check scripts (`shopNN_check.py`, `roundNN_check.py`) that re-read old
  folders; a few pin `sha256_file(d / "blinds.csv")` of input files (`shop16_check.py:514`).
- `scripts/build_results_page.py` and `site/` read only top-level tables (`eval_summary`, `eval_histogram`,
  `runs.csv`, `training_curves.csv`, `per_seed.csv`, `round31_ld_980000/pairs.csv`), none under `shop_baseline/`.
- `pd.read_csv` is not used on these files.

## Other
- 138 tracked macOS AppleDouble files `._*` (126 under shop_baseline), about 4 KB each. Not CSV data; out of scope;
  removing them is an owner decision.
- Test baseline: the full suite needs `--continue-on-collection-errors` on Linux because `tests/test_native_W2.py`
  imports `balatro_native`, which the `py-rust023` setup does not install.
- Round 32 is live in three worktrees; owner (24 Nov): this lands at the start of Round 33, no merge and no conversion
  on `main` before then, no steer to Round 32.
