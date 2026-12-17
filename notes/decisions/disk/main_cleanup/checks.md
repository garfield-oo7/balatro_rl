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
| The exact proposed tree (HEAD 63e2fbc1 + 1a + 1b + allowlist edits + all six patches + `requirements.txt` removed) | | `gzip_data_csv.py audit` 0 lines and `check` passes; the 14 test files that read docs, the allowlist or the branch tools: 52 passed, 13 skipped; 1,237 collected; `branch_inventory.py --help` runs; `git merge-tree` with a2 clean |
| 1a independent of 1b | | with 1b kept, `consolidate.py`'s closure gives the same `remove-1a.txt` |
| Batch 1c | | collected only (851), no per-test comparison: deferred |

Logs: `check_pytest_*.txt`. The 20 failures in the untouched tree are the same tests before and after; they are
known failures on `main`, outside this clean-up.

## Applied (17 Dec 2026, 23:44 to 23:57 SGT, after the owner's approval)

Each commit was checked in a throwaway detached worktree (`.venvs/py-rust023`, 1 to 2 cores, about 1 GB each).
The per-test comparison is against the untouched run of the same 1,265 kept tests (`junit_base_ab.xml`).

| Commit | Fingerprint | Results page | `gzip_data_csv.py` | Kept tests, one by one |
|---|---|---|---|---|
| `61a54feb` (fix + 1a) | `72f24886…bbc`, unchanged | builds; the only change is the "updated" date line, the same as a build of `main` today | check passes, audit 0 lines | 675 passed, 571 skipped, 19 failed; one change, minimum test 6 `test_repo_has_no_unaudited_stream_csv_lines` failed → passed |
| `a6d8d3e5` (+ 1b) | unchanged | the same | check passes, audit 0 | the same, one change |
| `286ca01f` (+ text, `jackdaw-rust-upgrade` merge, branch tools) | unchanged | the same | check passes, audit 0 | the same, one change; `test_ao_rule` 13 passed, `test_data_csv_gz` 33 passed; `branch_inventory.py` and `branch_prune.py --help` run |

Other checks at `286ca01f`:
- `git diff proposal/main-cleanup-11db0fa 286ca01f -- scripts tests notes/decisions/data_csv_gz` shows only the two
  branch-tool files.
- `git diff --name-status main 286ca01f`: 185 deletions (1a, 1b, `requirements.txt`). Nothing under `native/` or in
  the 12 `V2_SOURCES` files changed.
- `git merge-tree` is clean with `a2-two-step-tarot` at 2262b705. None of a2's 496 changed paths is removed.
- The merge of `jackdaw-rust-upgrade` brought only its 12 `notes/decisions/disk/mac_cleanup/` files.
- No removed file name appears in AGENTS.md, README.md, `minimum_tests.md` or `campaign_protocol.md`.

Minimum test 2 (the smoke of the real job) was not run: this pass changes no job code, and the owner's brief rules
out smoke runs. Log: `check_pytest_applied_final.txt`.

## History rewrite before the push (18 Dec 2026, about 00:10 SGT)

Astra's verification found that one failing test's assertion output had printed a subprocess environment into
`check_pytest_applied_final.txt` (line 419): it held this session's `CLAUDE_CODE_MESSAGING_TOKEN`. Three older logs
held the same dump without the token but with a T3 host id. None of these commits had been pushed. The local branch
`main-cleanup` was rewritten with `git filter-branch --tree-filter` over `main..main-cleanup`: every `'env': {...}`
dump in `notes/decisions/disk/main_cleanup/*.txt` became `'env': {<environment removed>}`. Nothing else changed:
`git diff 8c9daa96 caad0d4e` touches those four lines only, and the seven `jackdaw-rust-upgrade` commits kept their
ids (`b751e99e` is the merge's second parent). The reviews written before the rewrite name the old ids:

| Old | New | Commit |
|---|---|---|
| 545ba982 | d0b6fb64 | proposal: consolidated decisions, pool output |
| aeecaabd | 0f1908b5 | batches as path lists |
| 99b22ced | ad48ad2c | keep the two tests a2's Play-order plan cites |
| 878af117 | a01e2e13 | proposed text patches and the review brief |
| 335a7576 | 6e89d08a | fixes for the Neon and Astra blockers |
| bea76c71 | 7f0789e1 | Astra re-check fixes |
| 63e2fbc1 | b5a61799 | Neon re-check and Astra final check |
| 3262c92b | 4e563f58 | exact-tree check |
| 515322f2 | fde45e93 | allowlist fix |
| 61a54feb | d284b28d | batch 1a |
| a6d8d3e5 | c0767ecc | batch 1b |
| f5c22758 | 694c8217 | text |
| 8587f40f | b96498c0 | merge of `jackdaw-rust-upgrade` |
| 286ca01f | e3997a94 | branch tools |
| 8c9daa96 | caad0d4e | applied checks and verification brief |

`b5ac2f67` (the inventory) had no log and kept its id. The local `proposal/main-cleanup-*` tags still point at
pre-rewrite commits; they stay local and are never pushed.
