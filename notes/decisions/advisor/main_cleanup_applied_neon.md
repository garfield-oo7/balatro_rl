PASS

Independent verification (blockers only) by Gemini 4 Neon (read-only) of the applied `main` clean-up on branch `main-cleanup` (`HEAD` `8c9daa96`) in `/Users/garfield007/.t3/worktrees/balatro_rl/main-cleanup-7a393836c3df22e7` against `main` (`2bd9b28b` == `origin/main`), `jackdaw-rust-upgrade` (`b751e99e` == `origin/jackdaw-rust-upgrade`), `a2-two-step-tarot` (`e2bfe7bb` locally, plus `2262b705` and `origin/a2-two-step-tarot` `680be479`), and `notes/decisions/disk/main_cleanup/verify_brief.md`.

## Blockers

None.

## Checked and fine

1. **Exact lists (`git diff --no-renames --name-status main main-cleanup`):**
   - Exactly **185 deletions** = `remove-1a.txt` (172) ∪ `remove-1b.txt` (12) ∪ `requirements.txt` (1, `proposed_text/remove_with_text.txt`), with 0 extras, 0 omissions, and 0 overlap between 1a and 1b.
   - **Batch 1c (`remove-1c.txt`, 60 paths):** 0 removed, 0 modified.
   - **8 modifications:** the 5 approved text files (`AGENTS.md`, `README.md`, `notes/campaign_protocol.md`, `notes/decisions/handoff.md`, `site/index.html`), `notes/decisions/data_csv_gz/reader_audit.tsv` (`+1` row for `scripts/branch_inventory.py` in `515322f2`, `-40` rows for 1b in `a6d8d3e5`), and `scripts/branch_inventory.py`, `scripts/branch_prune.py` (`286ca01f`).
   - **45 additions:** 12 `notes/decisions/disk/mac_cleanup/` files (`8587f40f`), 28 `notes/decisions/disk/main_cleanup/` files, and 5 `notes/decisions/advisor/` review files.
   - **Protected areas untouched:** 0 changes under `native/`, `jobs/`, `data/`, or the 12 `V2_SOURCES` files in `scripts/public_view.py`; `public_view.digest()` is unchanged at `72f24886368439636267f22a383fb8626bb5e46f999de71e2f6a39921f572bbc`. `site/project_overview.html` and `site/step1_simulator.html` are present and unchanged. Local annotated tag `archive/main-pre-cleanup-2026-12-17` is type `tag` and peels to `2bd9b28b`. Stale worktree `wt-a2` (`v3-a2`) is untouched.

2. **The tested trees:**
   - `git diff proposal/main-cleanup-11db0fa 286ca01f -- scripts tests notes/decisions/data_csv_gz` (and to `8c9daa96`) shows only `M scripts/branch_inventory.py` and `M scripts/branch_prune.py`.
   - Each of the 5 text files at `f5c22758` matches its patch in `notes/decisions/disk/main_cleanup/proposed_text/` applied to `3262c92b` byte-for-byte, with no changes to those 5 files (or `requirements.txt`) outside `f5c22758`.
   - `scripts/branch_inventory.py` and `scripts/branch_prune.py` at `286ca01f` match `8587f40f` + `proposed_text/branch_tools_after_topology.patch` byte-for-byte.

3. **The merge (`8587f40f`):**
   - Parents are `f5c22758` and `b751e99e` (`origin/jackdaw-rust-upgrade`).
   - `git diff --name-status f5c22758 8587f40f` shows only the 12 added `notes/decisions/disk/mac_cleanup/` files, byte-identical to `b751e99e` (`git diff b751e99e 8587f40f -- notes/decisions/disk/mac_cleanup` is empty) and matching `git diff $(git merge-base main origin/jackdaw-rust-upgrade) origin/jackdaw-rust-upgrade`; nothing from `main` was dropped.
   - `git merge-base --is-ancestor origin/jackdaw-rust-upgrade main-cleanup` exits 0 (all 7 commits in `main..origin/jackdaw-rust-upgrade` are ancestors of `main-cleanup`).

4. **`a2-two-step-tarot` compatibility:**
   - Local `a2-two-step-tarot` advanced 1 commit beyond `2262b705` to `e2bfe7bb` (1-line edit to `notes/decisions/v3/decisions.md`). Tested all three refs (`680be479`, `2262b705`, `e2bfe7bb`):
     - `git merge-tree --write-tree main-cleanup <ref>` exits 0 (clean merge) on all three (`AGENTS.md` and `README.md` are the only files modified on both sides and merge cleanly).
     - 0 of a2's 496 changed paths are removed in `main..main-cleanup`.
     - 0 Python files added or modified on a2 import any removed module (at module level or inside blocks/functions); 0 kept `scripts/` or `tests/` Python files on `main-cleanup` import any removed module.

5. **The push plan (`verify_brief.md:39-56`):**
   - Order is safe and loses no commit, branch, or file.
   - `git -C ~/personal_projects/balatro_rl status` confirms the home checkout is clean on `jackdaw-rust-upgrade` at `b751e99e`. `.gitignore` is identical across `b751e99e`, `2bd9b28b`, and `8c9daa96`, and none of the files added in `b751e99e..2bd9b28b` or `b751e99e..8c9daa96` match `.gitignore`, so switching to `main` and merging `main-cleanup` will not touch ignored paths (`jobs/`, `archive/`, `runs/`, `.venvs`, `.claude/`).
   - `main` (`2bd9b28b`) == `origin/main` is a direct ancestor of `main-cleanup` (`8c9daa96`), so `git merge --no-ff main-cleanup` cannot conflict and yields an empty `git diff main-cleanup main`.
   - `git push origin main` (non-force) fails safely if `origin/main` moved; `origin/main` containment of `b751e99e` and remote peeling (`^{}`) of both annotated tags (`archive/main-pre-cleanup-2026-12-17` -> `2bd9b28b`, `archive/jackdaw-rust-upgrade` -> `b751e99e`) are checked before remote deletion with `--force-with-lease=jackdaw-rust-upgrade:b751e99e` and local deletion with `git branch -d`.
   - The four local `proposal/main-cleanup-*` tags (`11db0fa0`, `f721e53f`, `97f4f3f7`, `cc0f4660`) are throwaway pre-approval dry-run commits; deleting them loses nothing irreplaceable.
   - Operational note (non-blocker): `notes/decisions/advisor/main_cleanup_applied_{neon,astra}.md` live in the `main-cleanup` worktree, so commit them on `main-cleanup` before step 3 or include them in step 13 if you want both verification reviews recorded on `main`.

6. **Checks (`notes/decisions/disk/main_cleanup/checks.md`, section "Applied"):**
   - Claims are supported by the committed logs and independent read-only checks:
     - `check_pytest_untouched_same_files.txt:544` (`19 failed, 674 passed, 571 skipped, 1 error` -> 674/571/20 under `junit_diff.py:10`, 1,265 tests across the 132 kept `test_*.py` files) vs `check_pytest_applied_final.txt:530` (`18 failed, 675 passed, 571 skipped, 1 error` -> 675/571/19): exact delta is only `tests/test_data_csv_gz.py::test_repo_has_no_unaudited_stream_csv_lines` failed -> passed, with 0 regressions.
     - `scripts/gzip_data_csv.py check` passes, `scripts/gzip_data_csv.py audit` reports 0 unaudited lines, `allowlist == audit` (0 stale rows in `reader_audit.tsv`), and all 31 paths in `frozen.tsv` exist.
     - `scripts/branch_inventory.py --help` and `scripts/branch_prune.py --help` exit 0.
     - No removed filename appears in `AGENTS.md`, `README.md`, `notes/minimum_tests.md`, `notes/campaign_protocol.md`, or `site/index.html`.
