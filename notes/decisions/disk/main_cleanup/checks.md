# Checks on the proposed trees (17 Dec 2026, SGT evening)

Run on throwaway worktrees of the proposal commits, never on `main`. Tool versions: `.venvs/py-rust023` (jackdaw
0.2.3) for `main`, `.venvs/py-j130` (jackdaw 1.3.0) for a2 and the merges.

| Check | Untouched (`main-cleanup` at b5ac2f67) | Proposed |
|---|---|---|
| Tests collected on `main` | 4,394, 1 collection error (`tests/test_native_W2.py`) | 1a+1b: 1,237; 1a+1b+1c: 851; the same 1 error |
| Every kept test, one by one (`junit_diff.py`, 1,265 tests in the 132 test files 1a+1b keeps) | 674 passed, 571 skipped, 20 failed | 675 passed, 571 skipped, 19 failed. One change: `test_data_csv_gz::test_repo_has_no_unaudited_stream_csv_lines` failed → passed (the allowlist row 1b adds) |
| Minimum test 6 (`gzip_data_csv.py audit`) | 1 unaudited line (`scripts/branch_inventory.py`) | 0 |
| `public_view.digest()` | `72f24886368439636267f22a383fb8626bb5e46f999de71e2f6a39921f572bbc` | unchanged |
| `scripts/build_results_page.py` | builds | builds, byte-identical output |
| Tests collected on a2 / merged with a2 | 5,090 | 1a+1b: 1,926; all three: 1,540; no collection error |
| a2's own 28 changed test files (784 tests) on a2 alone vs merged with 1a+1b | 698 passed, 84 skipped, 2 failed | identical, test by test |
| `git merge-tree` with `a2-two-step-tarot` | | clean for 1a+1b and for 1a+1b+1c |
| Text patches, three-way merge with a2's versions | | clean (a2 does not touch `campaign_protocol.md`, `handoff.md`, `site/index.html`) |
| Removed names in the files a2 adds or changes (one ref, `git grep`) | | code mentions are comments only. The two tests a2's Play-order plan cites (`test_pure_score.py`, `test_rs_c2_inplay.py`) were taken off 1c and are kept |

Logs: `check_pytest_*.txt`. The 20 failures in the untouched tree are the same tests before and after; they are
known failures on `main`, outside this clean-up.
