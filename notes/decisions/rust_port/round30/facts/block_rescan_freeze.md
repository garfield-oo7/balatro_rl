# Round 30 freeze-time rescan of 983000-985999: PASS

Plan section 8.1 (`round30_plan.md` v4, sha256 8484b832...) asks for a dated freeze-time rescan with the Track D method
before any Round 30 game. Brief: `round30/rescan_brief.md`. Verdict: **PASS**. On both machines and on all 70 refs, no
file shows a game played on a deal in 983000-985999, and no round other than Round 30 reserves it.

The result describes disk state during the scan windows below (plus the delta scan) and the refs as fetched at 02:28Z.

## When (23 Nov 2026)

| Step | UTC | SGT |
|---|---|---|
| Worktree file list built | 01:00:59 | 09:00:59 |
| Linux scan | 01:01:05 to 01:29:56 | 09:01:05 to 09:29:56 |
| Mac scan (second start; see Deviations) | 01:31:26 to 02:08:23 | 09:31:26 to 10:08:23 |
| Delta list built and scanned | 02:19:43 to about 02:31 | 10:19:43 to about 10:31 |
| `git fetch`, refs scan and check | 02:28:22 | 10:28:22 |

## Method

The method is Track D step 1, unchanged (`trackD.md` "Step 1", `trackD_log.tsv` row 3):
- The same `scripts/round30_block_scan.py` (sha256 2e9a0dda..., identical to the copy in the round30-trackD worktree)
  ran on each machine with `nice -n 10`.
- The worktree list was rebuilt with Track D's own command, taken from its session transcript: for every
  `~/.t3/worktrees/balatro_rl/*/`, `git ls-files -z --others` plus `git ls-files -z -m`.
- `scripts/round30_block_check.py` ran unchanged on the two outputs, through the wrapper
  `round30/block_rescan_freeze.py`.

The wrapper adds four things to the script:
1. It redirects the check's output to a scratch folder, so Track D's committed `block_check.{json,out}` stay as they are.
   It appends named classes after Track D's `CLASSES`, so Track D's rules still win where they match.
2. It diffs the hits against Track D's `block_check.json` by (host, path, kind, value).
3. It adds a line-level pass. The scanner keeps one context per key, so a new mention in a file Track D already hit adds
   no new key. The pass lists every matching line added after 2026-11-22T12:00Z, 10 hours before Track D's scans
   started:
   - committed text: lines added on each of the 29 refs that moved since that cutoff (`git diff` from each ref's last
     first-parent commit before the cutoff);
   - disk: every matching line of each hit file modified after the cutoff (39 files on Linux, 1 on the Mac).
4. It adds a delta scan of files that appeared or changed after the main scans started.

Every line goes through the same rules. All new lines were read except two groups. One is the rows of the two no-play
lists, which hold one deal per row. The other is files that only quote earlier scan output: Track D's scan outputs and
this rescan's own committed files.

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
| Refs (`git grep`, local and remote-tracking) | 70 | 63 |

The Mac scan output is byte-identical to Track D's `mac.json` (sha256 d92dcd00...). It has the same 399 hits and the
same two unreadable files. Those two files are the truncated gzips that `block_check_resolved.json` resolves. Their
sizes are unchanged (528,959 and 325,336 bytes, modified 9 Nov), so the resolution still applies. No file is unreadable
after resolution.

## New hits by class

There are 9,546 new keys, and the line-level pass found 75,374 new lines. None is unexplained.

| Class | New keys | New lines | What it is |
|---|---|---|---|
| `round30_candidate` (Track D) | 9,365 | 74,019 | Round 30's own files under `round30/`, `advisor/round30_*`, `scripts/round30_*`, `tests/test_round30*` (breakdown below) |
| `trackD_scan_output` (new) | 122 | 1,047 | Track D's scan outputs in `round30-trackD/jobs/round30_trackD/block_scan/` (`linux.json`, `mac.json`, `probe_*.json`, `check.log`), which quote every hit Track D found |
| `offset_short` (Track D) | 36 | 208 | seed offsets that end before 983000. All 36 keys are quotes inside Track D's scan outputs. Of the lines, 206 are those quotes and 2 are in the home checkout's updated `rust_shop_panel.py` and lab notebook |
| `round30_shared_note` (new) | 8 | 28 | shared-note lines that name Round 30 as the holder: the handoff's reservation, the campaign-log rows (freeze, Track D result, entry 69, delegation), and shop26 Stage C rows that hold the block out for Round 30 |
| `round30_plan` (new) | 4 | 26 | the frozen DC plan, which reserves the block for Round 30's Stage B. Track D's `R30` pattern misses it because it sits outside `round30/` |
| `round30_build_guard` (new) | 6 | 10 | the Round 30 build's code reservation on `t3/round30-shop-build` only: `ROUND30_RESERVED = (983000, 985999)`, the Stage B schedule check, `ROUND30_BLOCK_OFFERED`, and `boss_list.py`'s pinned path for the block's no-play boss list |
| `hand_listed` (new) | 4 | 10 | five lines read by hand (listed below) |
| `step_count` (Track D) | 1 | 13 | `check.log` echoes and one updated `results_dashboard.html` line |
| `free_block_scan` (Track D) | 0 | 11 | older free-block lines in files the home checkout updated |
| `byte_count` (Track D) | 0 | 2 | `bytes` in Round 29's B19 `finalized.json` under `archive/round29/` on both machines |

The `round30_candidate` hits break down as follows:

| Source | Keys | Lines |
|---|---|---|
| F1 voucher list `voucher_list_983000_985999.tsv` (24,000 rows each in git and the home checkout) | 6,004 | 48,000 |
| No-play boss list `boss_list_983000_985999.tsv` (build branch only) | 3,002 | 24,000 |
| Track D's committed `block_check.{json,out}` | 146 | 686 |
| This rescan's first push (`block_rescan_freeze.*`) | 111 | 1,202 |
| Round 30 notes, council files, amendment A1, build brief and report, `round30_check.py`, `tests/test_round30*.py` | 102 | 131 |

Neither list is a game:
- The voucher list records the voucher each ante's shop offers when the player redeems none. Track D built it with no
  agent, after its block check, as plan F1 requires.
- `boss_list.py` builds the boss list without playing a hand. Its engine method edits a fresh snapshot to "boss just
  defeated" and steps `CashOut`, and its replica computes the list from the seed string. The plan asks for this list in
  sections 6 and 11.
- `check_deal` in the build's tests only refuses deals; it plays nothing. The build's fixtures use only 980000-980999
  and probe deal 988006 (amendment A1.10). Amendment A1 keeps 983000-985999 reserved for Round 30.

### The five lines read by hand

These lines name the block without the words "Round 30" on the same line. Each sits inside a Round 30 section:
- `handoff.md` "Candidate block **983000-985999** unplayed and unreserved": Track D's PASS, in the 08:05 SGT
  "Round 30 (DC) Stage F DONE" section.
- `handoff.md` "Stage B on offered deals of 983000-985999": the current "Round 30 (DC) plan FROZEN" section.
- `handoff.md` "**Freeze-time rescan** of 983000-985999": next step 1 of that section, which is this rescan.
- `lab_notebook.html` "printed the Ante 1 voucher of deal 983000": the disclosure in entry 69 (`round30-dc-facts`) of
  Track D's early prototype read (`trackD_log.tsv` row 2).
- `lab_notebook.html` "unplayed candidate deals 983000&ndash;985999": entry 69's F1 summary.

Each campaign-log and Stage C line was also read at the block mention itself, not only at the start of the row.

### Track D keys not found now

Two keys dropped out. They are `round30-trackD/scripts/round30_block_scan.py` numbers 983000 and 985999. That file was
modified and uncommitted at Track D's scan. It is committed now, so it is no longer in the worktree list, and the refs
scan still finds its text.

## Delta scan

The build worktree `t3-2ea02a7f` (branch `t3/round30-shop-build`) was created at 01:51Z, after the worktree list was
built. The delta scan covered it and everything else that appeared or changed during the scans:
- worktree paths missing from the 01:00:59Z list (107 paths, rebuilt with the same command);
- files under the three Linux roots with an mtime or ctime after 01:01:05Z (16 files, all notes the home checkout picked
  up from main);
- on the Mac, files under the three roots with an mtime or ctime after 01:31:26Z (0 files).

The scan read 23 text files and found nothing unexplained. Most hits (3,050) are `rescan_own_output`, this rescan's own
raw outputs in `jobs/round30_rescan/`. The rest are 22 `offset_short` quotes in those outputs, 12 `round30_candidate`,
4 `round30_shared_note` and 1 `free_block_scan`. The build worktree's own 11 files (pytest cache and three copied
models) hold no block number.

Removed during the scans: `jobs/round29` (33 hit files), the Round 29 job copy, removed during that round's close-out. A
removal cannot add a play.

## Deviations

- The first Mac scan (started 01:01:08Z) reached the default 30-minute limit of a background job. That stopped the local
  ssh, which left the remote scan with no output pipe. The remote process was stopped, and the same file, copied to the
  Mac's `/tmp/round30_rescan/` (sha256 checked), ran again under `nohup` with its output to a file there. Only the
  second run counts.
- `round30` and the build branch moved during the rescan: amendment A1, build brief v2, and the build's code and lists.
  The refs scan read their heads after a fresh `git fetch` at 02:28Z.

## Files

- `facts/block_rescan_freeze.out`: the readout, with the rerun Track D check output at the end.
- `facts/block_rescan_freeze.json`: all classes, new keys and lines. A group of more than 100 keeps 5 samples and a
  count.
- `round30/block_rescan_freeze.py`: the wrapper, with the `CLASSES` additions and their reasons, and `HAND`.
- Raw scan outputs are in `jobs/round30_rescan/` of worktree t3-e074621f, a git-ignored folder: `block_scan/linux.json`
  (6b017e47...), `block_scan/mac.json` (d92dcd00...), `block_scan/linux_worktree_untracked.lst` (eed22a0c...),
  `block_scan/times.json`, and `delta/linux_delta2.{lst,json}`. They are not committed, so they go when that worktree
  is removed.
