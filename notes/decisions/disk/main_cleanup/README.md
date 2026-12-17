# Main clean-up, 17 Dec 2026: proposal (nothing removed yet)

Owner's order (17 Dec, about 20:20 SGT): GitHub branch clean-up, then this `main` clean-up, then a performance pass,
then the No-AO baseline. Goal: `main` holds only what current and planned work needs, or what keeps recorded results
readable.

## Files

| File | What it is |
|---|---|
| `inventory.py` | Import and file-name graph of every script and test on `main` and `a2-two-step-tarot`, one file at a time (about 80 MB, 7 s). Writes `code_inventory.tsv`, `edges.tsv`, `area_inventory.tsv`. |
| `pool_result.json.gz` | The classification pool's raw output: five Opus 5.5 (high) classifiers and four refuters, one row per file or folder. |
| `consolidate.py` | Merges the pool's classes and the refuters' verdicts into `decisions.tsv`, then keeps any file that a kept file still imports, names in code, or that the CSV-gzip records list. Repeats until the set stops changing. |
| `decisions.tsv` | One row per file or folder: `proposal` (`remove-now`, `second-pass`, `keep-pinned`, `keep`, `keep-for-records`, `unknown`), purpose, evidence, what holds it. |
| `dry_run_pytest.txt` | The full test run on a throwaway tree with every `remove-now` file deleted. |

## Proposal (waits for the owner)

- Batch 1: 235 files with `remove-now` (71 scripts, 164 tests).
- Batch 1b: 11 files held only by rows in `notes/decisions/data_csv_gz/reader_audit.tsv`. They go together with their rows,
  and the commit also adds the row that `scripts/branch_inventory.py` needs (minimum test 6 already fails on `main` without it).
- Second pass after `a2-two-step-tarot` merges: 73 retired files that `v3_train.py` and `v3_eval.py` still import through
  `joker_order_layer`, `rust_scripted_shop` and `rust_shop_panel`.
- Text edits to AGENTS.md, README.md and `notes/campaign_protocol.md`. A three-way merge with a2's AGENTS.md is clean.
- Branches: `main` becomes the only trunk. The 7 record commits on `jackdaw-rust-upgrade` are merged into `main`, then that branch is archived.

## Dry run of Batch 1 (17 Dec, about 21:30 SGT)

Collected tests: 4,394 before, 1,258 after. The full run after the removal: 943 passed, 319 skipped, 14 failed. The
same 14 tests also fail on the untouched commit. `public_view.digest()` is unchanged (`72f24886…72bbc`). The results
page builds byte-identical. `git merge-tree` with `a2-two-step-tarot` is clean.
