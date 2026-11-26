# Storage facts, both machines (ops audit, 25 Nov 2026, measured 23:10-23:35 SGT)

Read-only measurements. Nothing was deleted, moved or compressed. Sizes are `du` unless noted (GB = 10^9 bytes
where a script summed bytes, otherwise `du -h` units).

## 1. Is "every run zipped" on Linux? Partly; the big items are not.

What **is** compressed (checked 23:30 SGT):
- About 14,600 small compressed files (0.8 GB) in the main checkout from earlier passes.
- Round 31's three merged panels were finalized with `finalize_panel.py` (473.5 -> 35.8 MB etc.; campaign log row
  1157, 24 Nov), though its raw shard outputs stay plain.
- shop26 C2-O's 180 recorder CSVs over 1 MB were gzipped when recorded, about 23:19 SGT 25 Nov
  (`shop26c-run/data/jackdaw_0.2.3/shop26c/C2O/shop_baseline/*`; `origin/jackdaw-rust-upgrade` campaign log row 1237).

What is **not** compressed:
- No compression process was running on Linux (`ps`, 23:11 SGT) or on the Mac (`ps`, 23:30 SGT). Apart from those
  180 CSVs, no compressed file was created in the last 6 hours under the main checkout or `~/balatro_backup`.
- The tracked per-game CSVs in `data/` (3.1 GB per checkout). The **`data-csv-gz` branch** (built 24 Nov, last commit
  `d3d8e3960`, 19:41 SGT) converts them (4,067 MB -> 200 MB in its trial), but by design it lands **at the start of
  Round 33**, after Round 32 closes.
- The finished shop26 panels: C2-O (4 x ~1.3-1.5 GB `results.json` + ~1.5 GB ckpt each) and C1 are plain on the
  Mac, and the 11 GB C2-O copy on Linux (`~/balatro_backup/from_mac/shop26c/c2o/`) is plain. The owner asked the run
  thread to compress it before sending; it was too late (copy 9.1 of 11 GB done). Whether to compress the Linux copy
  is a pending question owned by the **shop26 Stage C close-out** thread (campaign log row 1239).
- Free space fell from 174 GB (about 23:10 SGT) to 164-166 GB during the audit: the last ~2 GB of that copy, this
  audit's own new worktree (4.1 GB, created 23:11 SGT: every new Linux worktree costs about 4 GB) and Round 32's work.

## 2. Linux box (ext4, 468 GB, 164 GB free at 23:45 SGT)

| Where | Size | What it is |
|---|---|---|
| `~/.t3/worktrees/balatro_rl` (10 worktrees) | 52 GB | each holds a full 4.0 GB `data/`; `round32` 11 GB (8.4 GB `jobs/`) |
| `~/balatro_backup` | 33 GB | `from_mac/jru` 20 GB, `from_mac/shop26c` 13 GB (C2-O 11 + C1 official 1.7) |
| `~/personal_projects/balatro_rl` (main) | 23 GB | `runs` 8.3, `jobs` 7.6 (`round32/gate` 4.1, `shop26/run` 3.5), `data` 4.0, `archive` 1.9, `.git` 0.9 |
| `~/.cache/jru_score_api` | 4.3 GB | score-API build cache (balatro) |
| `~/.cache/jdvenvs` | 1.3 GB | Python setups |
| Other projects (not balatro) | ~45 GB | `.t3/worktrees/people-of-singapore` 39 GB, other `.cache/pos-*` ~8 GB |

**The biggest lever is the git-tracked `data/` folder.** It is 4.19 GB in 3,389 files, *all* git-tracked (the earlier
"1.2 GB tracked" figure was an `xargs` batching artefact). 3.1 GB of it is `data/jackdaw_0.2.3/shop_baseline/*/*.csv`.
ext4 has no copy-on-write clones, so every checkout pays the full 4 GB. There are 13 full copies on the box: the main
checkout, 10 worktrees, `jobs/round32/gate/data` and `round32/jobs/p2s2a_cr_sol3/tree/data` = **about 52 GB of the same
CSVs**. The `data-csv-gz` branch cuts each copy to about 0.32 GB (its trial: `du -sm data` 4,009 -> 321 MiB).

**Worktrees and whether their work is safe in git (23:30 SGT):**

| Worktree | Branch | Unpushed commits | Uncommitted | State |
|---|---|---|---|---|
| ops-audit | ops-audit | (new) | 0 | this audit |
| round32 | round32 | 0 vs origin/round32 | 102 untracked (`facts/p2s1_cr_sol3/copy-dest-*` test dirs) | live, do not touch |
| shop26c-run, shop26c-log | shop26c-run, jackdaw-rust-upgrade | 0 | 2 / 0 | live, do not touch |
| round32-r3 | t3/round32-p1fix | 0 | 0 | finished? |
| shop26-run-39e6… | shop26-run | 0 | 0 | finished? |
| shop26-stageC-build-f87d… | shop26-stageC-build | 0 (on origin) | 0; ignored `native/target` | finished? |
| shop26-stageC-f8e8… | shop26-stageC | 0 (in origin/jackdaw-rust-upgrade) | 0 | finished? |
| t3-7b5c… | t3/round32-fix-c | 0 | 0; ignored `runs/` 34 MB of smoke output | finished? |
| t3-f495… | t3/round32-analysis | 0 | 0 | finished? |

Six worktrees look finished with everything pushed (about 25 GB). Whether their threads are done is for the owner /
coordinator to confirm.

**Uncompressed raw outputs (text files over 1 MB, outside `data/`):** main checkout 5.9 GB (878 files; largest
`jobs/shop26/run/out/scan_initial/results.json` 1.34 GB, `archive/round27` 0.5 GB), `~/balatro_backup` 23.4 GB (308
files: C2-O 11.3, `from_mac/jru/shop19_work` 3.6, `shop18_work` 2.2, C1 1.7), Round 32 job outputs 0.6 GB.

## 3. MacBook (APFS, 926 GiB, 574 GiB free; Data volume 349 GB used, mostly not this project)

| Where | `du` size | Note |
|---|---|---|
| `~/personal_projects/balatro_rl/jobs` | 53 GB | `shop26c` 31 (`out` 17: C2-O 11, C1 6.4; `run` 7.4; `build` 4.5; `module` 1.9), `round32` 8.8, `round31` 4.8, `round32_p2` 4.4, `shop26` 4.0 |
| `archive` | 11 GB | `jru` 5.9, `step4_unique` 2.6, `round27` 1.2 |
| `runs` / `data` / `.git` | 5.7 / 3.9 / 0.3 GB | |
| `~/balatro_backup` | 13 GB | `from_linux/...` |
| `~/jru` (retired) | 4.0 GB | |

- **Job copies are APFS clones** (`notes/decisions/disk/move_home.md:29-40`, `cp -cR`): each `jobs/*/run|build` shows
  about 4.4 GB in `du`, but its unchanged files share blocks with the home, so `du` overstates the real cost. About
  8 code copies x 4.4 GB = 35 GB of the 53 GB is mostly shared blocks.
- Real unique bulk is the raw outputs: **20.8 GB of uncompressed text over 1 MB** in the home (1,080 files), of
  which shop26c `out` is 17 GB, plus 4.3 GB in `~/balatro_backup`.
- **C1 exists twice on the Mac:** `jobs/shop26c/out/c1/c1_s{1,2,3}` and `out/c1/official/c1_s{1,2,3}` (sizes differ,
  556,981,191 vs 556,981,038 bytes for s1; the official set is the later run; the first run was launched in the wrong Python setup and rejected, campaign log rows 1213-1214). About 3.2 GB including ckpt. The first run exists **only on the Mac** (Linux mirrors only `c1_official`).
- The Mac has no space problem: 574 GiB free.

## 4. Compression measurements (Linux, one core, `nice -n 19`)

| Sample | gzip -6 | zstd -3 | zstd -12 | xz -6 |
|---|---|---|---|---|
| C2-O `c2o_m1/results.json`, first 200 MB | 32x, 1.0 s | 37x, 0.2 s | 57x, 1.9 s | 56x, 13.6 s |
| C2-O `ckpt/..._part3of8.jsonl` (26 MB) | 13.8x | 34.7x | 51.9x | |

`finalize_panel.py` uses gzip -9 (Python stdlib). For results.json that is about 30x; for the ckpt jsonl gzip is
only about 14x while zstd -3 is 35x and 5x faster. Python 3.13 has no stdlib zstd (`compression.zstd` arrives in
3.14); it would need the `zstandard` wheel. So C2-O's 11 GB becomes about 0.4-0.6 GB after `finalize_panel.py`.

`results.json` and `ckpt/*.jsonl` hold the same games (a finished panel keeps both).

## 5. What compression and clean-up could recover (estimates)

| Action | Linux | Mac |
|---|---|---|
| Land `data-csv-gz` (Round 33), then every checkout's `data/` 4.0 -> 0.3 GB | ~48 GB over 13 copies | small (clones), ~3.7 GB in the home |
| Remove the 6 finished, fully pushed worktrees (owner approval, path list) | ~25 GB (overlaps the row above) | n/a |
| `finalize_panel.py` on finished panels (C2-O, C1, scan_initial, older backups) | ~20 GB of 23 GB in backup + ~5 GB in main | ~19 GB |
| Gzip retired backup trees (`from_mac/jru` 20 GB, mostly text) | ~15 GB | n/a |
| Rejected C1 first run (`out/c1/c1_s*`): **Mac-only, the only copy**; needs a second copy or an explicit owner decision to discard | n/a | ~3 GB |

Every removal still needs the second-copy check against `notes/decisions/disk/backup/*.sha256` and the owner's
approval of an exact path list (AGENTS.md "Clean-up approvals").
