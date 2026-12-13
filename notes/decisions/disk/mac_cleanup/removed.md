# Mac clean-up: what was removed (13 Dec 2026, about 12:10 SGT)

Owner's approval, 13 Dec (in the Mac home thread), answering `proposal.md`:
- A1-A10, the old project folders: "yes just delete them, they are not from the network, they are just frozen
  network games with script on top".
- B, the four loose files without a git copy: "delete it, not required" (deleted, not moved to the archive).
- The folder names in the pushed history of this note: "leave it for now".

Before removal, `coverage.py` was run again on the same folders (`coverage/summary_recheck.txt`): the same file counts
per class as the first run, and no `NONE` file except the known ones (`round32_p2/tmp/pt`, the 156 shop26c CSVs that
are in git as `.csv.gz`, `~/jru/.DS_Store`). `lsof` showed no open file under the folders.

## Removed

| Item | Paths |
|---|---|
| A2-A7 | `jobs/round31`, `jobs/round32`, `jobs/round32_p2`, `jobs/round34`, `jobs/shop26`, `jobs/shop26c` (`rm -rf`) |
| A8 | `jobs/round24`, `jobs/shop25` (empty, `rmdir`) |
| A9 | worktree `.claude/worktrees/agent-a9b3aca9a585fceaa` (`git worktree remove --force`) and branch `worktree-agent-a9b3aca9a585fceaa` (`git branch -d`, was 7a81dfdc) |
| A10 | `~/shop26c_archive.sha256`, `~/shop26c_source.sha256`, `~/shop26c_archive_items.txt`, `~/refused_run_compare.py`, `~/refused_run_compare.json`, `~/stageB_out.sha256` |
| B | `~/archive_shop26c.sh`, `~/hashtree_shop26c.py`, `~/linux_rows.sha256`, `~/linux_rows_raw.sha256` |

`df -k` on the data volume: available 497,084,020 KB before, 501,102,220 KB after, so **4.0 GB freed**. The `du` total
was about 54 GB; most of the blocks were APFS clones shared with `archive/` and the home checkout, so they stay in use.

## Not yet removed

- **A1 `~/jru`** waits for the T3 project "balatro_rl OLD ~/jru/main (retired, do not use)" to be archived in the T3
  app: `t3_project_list` showed `archivedAt: null` at 12:20 SGT. Approved; remove with `rm -rf ~/jru` once it is
  archived (the owner said "just delete", so the 88 T3 checkpoint refs are not preserved).
- `jobs/v3`, `jobs/v3_diag`: the live v3 work.
