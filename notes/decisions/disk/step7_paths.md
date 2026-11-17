# Step 7 path list: the Linux box (for the owner's go; nothing removed yet)

Linux has 261 GB free of 468 GB. This step removes about 10 GB.

1. **Checkpoints:** remove 1,022 checkpoint files in `~/personal_projects/balatro_rl/runs` and the worktrees (6.57 GB)
   that no note names, that are not a once-per-million-steps checkpoint, and that have an identical copy on the Mac
   (`archive/jru` or `~/balatro_backup/from_linux`, by sha256). List: `step7_ckpt_drop.tsv.gz`. Their `.json`
   sidecars go with them. Kept: 593 named or once-per-million (2.48 GB), 1,942 with no other copy (4.50 GB), and every
   checkpoint the Mac dropped in step 5 (Linux holds their only copy).
2. **Worktrees** (extra working copies of the repository): remove the 11 old agent worktrees under `.claude/worktrees/`
   and the T3 worktrees `jackdaw-42404f6`, `jackdaw-score-api`, `native-wire`, `pre-rust-port`,
   `analysis-strategy-review-2026-11-09`, `rust-native-obs` (about 3.3 GB). All are clean. First:
   - push the 4 commits that exist only on Linux (`analysis/strategy-review-2026-11-09`: 3, `rust-native-obs`: 1) to
     GitHub as those branch names, so nothing is lost;
   - save the few git-ignored files in them (logs) to `~/balatro_backup/linux_worktree_ignored/` and the Mac archive.
   Kept: the main checkout (on `main`, serves the site) and the `jackdaw-rust-upgrade` worktree (current work).
3. **Bundles:** `~/shop20_facts_base.bundle`, `~/shop20_facts_run.bundle`, `~/.cache/shop19_page_main.bundle`
   (0.45 GB); all heads are on GitHub. The `f1-companion` backups belong to another project and are not touched.

Not in this step: `~/.cache/jru_score_api` (4.3 GB of raw score evidence), the old Rust setups in `~/.cache/jdvenvs`,
and the build cache of the active worktree.

## Done (18 Nov 2026, owner's go)

- The 4 Linux-only commits were pushed to GitHub as `analysis/strategy-review-2026-11-09` and `rust-native-obs`.
- Ignored files from the worktrees (logs of `jackdaw-42404f6`, one error log of `rust-native-obs`) were saved to Linux
  `~/balatro_backup/linux_worktree_ignored/` and the Mac `archive/linux_worktree_ignored/` (sha256 checked).
- 17 worktrees removed (each clean, with nothing unpushed); left: the main checkout and `jackdaw-rust-upgrade`.
- 3 bundles removed. 1,022 checkpoints removed (6.57 GB), each sha256 re-checked on Linux first; sidecars with them.
- Linux free space went from 260.1 to 269.9 GiB (df -k: +10.29 million KiB, about 10.5 GB).
