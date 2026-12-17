PASS

GitHub's `main` matches the reviewed clean-up and the final README update. No blockers.

## Checked and fine

- `git ls-remote origin`, `origin/main`, and the home checkout all give `9d3f651d`. Its only parent is `22a97ba1`, whose parents are `2bd9b28b` and `7d2ffa2f` in that order. `git diff --quiet 7d2ffa2f 22a97ba1` exited 0. The final commit changed only `notes/decisions/disk/main_cleanup/README.md`.
- The Result section matches the changes. The five text edits, 40 removed audit rows, one added row, and main-only branch rules match the approved scope. Batch 1c, the second pass, and both retained site pages are unchanged. The registered `wt-a2` still exists.
- I walked each tree in `git rev-list 2bd9b28b..origin/main` with `git ls-tree -rz` and read each distinct blob with `git cat-file --batch`. Neither requested marker appeared in the 27 trees, 8,042 raw blobs, or 3,078 decompressed gzip streams. I scanned the plain-text `existing.json.gz` as raw bytes. `git merge-base --is-ancestor 8c9daa96 origin/main` exited 1.
- The old branch is absent locally and on GitHub. The remote archive tags for `jackdaw-rust-upgrade` and `main-pre-cleanup-2026-12-17` peel to `b751e99e` and `2bd9b28b`. `git rev-list --count b751e99e --not origin/main` returned 0. All four proposal tags remain local only. The two test merges each retain their sole ref.
- Home is clean on `main` tracking `origin/main`. The 185 deletions match batches 1a and 1b plus `requirements.txt` exactly. None exists on disk. Git ignores `jobs/` and `archive/`. Every file and directory status change in both trees predates the switch in the HEAD reflog. The three supervisor plists at the paths reported by `launchctl print` exist under `jobs/v31/`, `jobs/v31t/`, and `jobs/v3a2/`.
- `git merge-tree --write-tree origin/main a2-two-step-tarot` exited 0 at a2 commit `e2bfe7bb` and produced tree `c2f548b9`.
