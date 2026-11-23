# Round 30 freeze-time rescan of 983000-985999: PASS

Plan section 8.1 (`round30_plan.md` v4, sha256 8484b832...) asks for a dated freeze-time rescan with the Track D method
before any Round 30 game. Brief: `round30/rescan_brief.md`. Verdict: **PASS**. On both machines and on all 68 refs,
983000-985999 is still unplayed. Round 30 is the only round that reserves it. No game has run on a deal in the block.

## When (23 Nov 2026)

| Step | UTC | SGT |
|---|---|---|
| Worktree file list built | 01:00:59 | 09:00:59 |
| Linux scan | 01:01:05 to 01:29:56 | 09:01:05 to 09:29:56 |
| Mac scan (second start; see Deviations) | 01:31:26 to 02:08:23 | 09:31:26 to 10:08:23 |
| `git fetch`, refs scan and check | 02:13:17 | 10:13:17 |

## Method

The method is Track D step 1, unchanged (`trackD.md` "Step 1", `trackD_log.tsv` row 3):
- The same `scripts/round30_block_scan.py` (sha256 2e9a0dda..., identical to the copy in the round30-trackD worktree)
  ran on each machine with `nice -n 10`.
- The worktree list was rebuilt with Track D's own command, taken from its session transcript: for every
  `~/.t3/worktrees/balatro_rl/*/`, `git ls-files -z --others` plus `git ls-files -z -m`.
- `scripts/round30_block_check.py` ran unchanged on the two outputs, through the wrapper
  `round30/block_rescan_freeze.py`.

The wrapper does three things the script alone does not:
1. It redirects the check's output to a scratch folder, so Track D's committed `block_check.{json,out}` stay as they are.
   It appends named classes after Track D's `CLASSES`, so Track D's rules still win where they match.
2. It diffs the hits against Track D's `block_check.json` by (host, path, kind, value).
3. It adds a line-level pass. The scanner keeps one context per key, so a new mention in a file Track D already hit adds
   no new key. The pass lists every matching line added after 2026-11-22T12:00Z, 10 hours before Track D's scans
   started:
   - committed text: lines added on each of the 26 refs that moved since that cutoff (`git diff` from each ref's last
     first-parent commit before the cutoff);
   - disk: every matching line of each hit file modified after the cutoff (42 files: 40 on Linux, 2 on the Mac).

Each line goes through the same rules. I read every line outside the F1 voucher list and Track D's own outputs.

## Roots and counts

| Root | Files now | Track D |
|---|---|---|
| Linux home checkout | 39,958 (40.22 GB) | 39,900 (40.21 GB) |
| Linux `~/balatro_backup` | 6,050 | 6,050 |
| Linux systemd user units | 20 | 20 |
| Linux T3 worktrees, untracked, ignored and modified (2,070 paths listed) | 380 text files | 376 |
| Mac home | 67,810 (97.69 GB) | 67,810 |
| Mac `~/balatro_backup` | 12,006 | 12,006 |
| Mac `~/jru` | 6,087 | 6,087 |
| Refs (`git grep`, local and remote-tracking) | 68 | 63 |

The Mac scan output is byte-identical to Track D's `mac.json` (sha256 d92dcd00...). It has the same 399 hits and the
same two unreadable files. Those two files are the truncated gzips that `block_check_resolved.json` resolves. Their
sizes are unchanged (528,959 and 325,336 bytes, modified 9 Nov), so the resolution still applies. No file is unreadable
after resolution.

## New hits by class

There are 6,426 new keys, and the line-level pass found 50,159 new lines. None is unexplained.

| Class | New keys | New lines | What it is |
|---|---|---|---|
| `round30_candidate` (Track D) | 6,247 | 48,808 | Round 30's own files under `round30/`, `advisor/round30_*`, `scripts/round30_*`, `tests/test_round30*` |
| `trackD_scan_output` (new) | 122 | 1,047 | Track D's scan outputs in `round30-trackD/jobs/round30_trackD/block_scan/` (`linux.json`, `mac.json`, `probe_*.json`, `check.log`), which quote every hit Track D found |
| `offset_short` (Track D) | 36 | 208 | seed offsets ending before 983000. Almost all are quoted inside Track D's scan outputs; the rest are 2 lines in the home checkout's updated `rust_shop_panel.py` and lab notebook |
| `round30_shared_note` (new) | 8 | 25 | shared-note lines that name Round 30 as the holder: the handoff's reservation, the campaign-log rows (freeze, Track D result, entry 69, delegation), and the shop26 Stage C draft holding the block out for Round 30 |
| `round30_plan` (new) | 4 | 26 | the frozen DC plan, which reserves the block for Round 30's Stage B. Track D's `R30` pattern misses it because it sits outside `round30/` |
| `round30_build_guard` (new) | 4 | 7 | the Round 30 build's code reservation on `t3/round30-shop-build` only: `ROUND30_RESERVED = (983000, 985999)`, the Stage B schedule check and `ROUND30_BLOCK_OFFERED`. `check_deal` refuses deals; it plays nothing |
| `hand_listed` (new) | 4 | 10 | five lines read by hand (listed below) |
| `step_count` (Track D) | 1 | 13 | `check.log` echoes and one updated `results_dashboard.html` line |
| `free_block_scan` (Track D) | 0 | 11 | older free-block lines in files the home checkout updated |
| `byte_count` (Track D) | 0 | 4 | `bytes` in Round 29's B19 `finalized.json`, whose copies on both machines changed after the cutoff |

Within `round30_candidate`, the F1 voucher list `voucher_list_983000_985999.tsv` accounts for 6,004 keys and 48,000
lines (24,000 rows each in git and in the home checkout). Track D's committed `block_check.{json,out}` account for 146
keys and 686 lines. The other 97 keys and 122 lines are Round 30 notes, council files, amendment A1, the build brief
and report, `round30_check.py` and `tests/test_round30.py`.

The voucher list records the voucher each ante's shop offers when the player redeems none. Track D built it with no
agent, after the block check, as the plan's F1 step requires. It is Round 30's own input to Stage B, not a game.
`test_round30.py` calls `check_deal(983001, ...)`, which is the permission check, and its fixtures use only
980000-980999 and probe deal 988006 (amendment A1.10).

### The five lines read by hand

These lines name the block without the words "Round 30" on the same line. Each sits inside a Round 30 section:
- `handoff.md` "Candidate block **983000-985999** unplayed and unreserved": Track D's PASS, in the 08:05 SGT
  "Round 30 (DC) Stage F DONE" section.
- `handoff.md` "Stage B on offered deals of 983000-985999": the current "Round 30 (DC) plan FROZEN" section.
- `handoff.md` "**Freeze-time rescan** of 983000-985999": next step 1 of that section, which is this rescan.
- `lab_notebook.html` "printed the Ante 1 voucher of deal 983000": entry 69 (`round30-dc-facts`) disclosure of
  Track D's early prototype read (`trackD_log.tsv` row 2).
- `lab_notebook.html` "unplayed candidate deals 983000&ndash;985999": entry 69's F1 summary.

### Track D keys not found now

Two keys dropped out. They are `round30-trackD/scripts/round30_block_scan.py` numbers 983000 and 985999. That file was
modified and uncommitted at Track D's scan. It is committed now, so it is no longer in the worktree list, and the refs
scan still finds its text.

## Deviations

- The first Mac scan (started 01:01:08Z) reached the default 30-minute limit of a background job. That stopped the local
  ssh, which left the remote scan with no output pipe. I stopped that remote process and reran the same file, copied to
  the Mac's `/tmp/round30_rescan/` (sha256 checked), under `nohup` with its output to a file there. Only the second run
  counts.
- `round30` moved after this branch's base (0ad0c2630). Amendment A1, the build brief v2 and the build branch now
  exist. The refs scan read their heads after a fresh `git fetch`. A1 keeps 983000-985999 reserved for Round 30.

## Files

- `facts/block_rescan_freeze.out` (readout, with the rerun Track D check output at the end)
- `facts/block_rescan_freeze.json` (all classes, new keys and lines; a group of more than 100 keeps 5 samples and a count)
- `round30/block_rescan_freeze.py` (wrapper; `CLASSES` additions with reasons, `HAND`)
- Raw scan outputs are in the ignored folder `jobs/round30_rescan/block_scan/` of worktree t3-e074621f:
  `linux.json` 6b017e47..., `mac.json` d92dcd00..., `linux_worktree_untracked.lst` eed22a0c..., `times.json`.
