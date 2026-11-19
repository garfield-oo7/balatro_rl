DISAGREE

Fable 5.2 seat, shop26 freeze council of 19 Nov 2026, round 2. Read-only review of commit `671b73574`: the changes since
`0cd1275f5` in `scripts/`, `tests/` and `shop26/stageB_prereg.md` (B below). Two must-fixes, both small. Neither makes a
Stage B number wrong. One stops the smoke at step 5; the other stops step 6 if both K arms were launched into one out.

**Method.** The worktree changed while I reviewed, as in round 1: at 20:12 SGT five files were modified and uncommitted
(`copier_trade_rule.py`, `rust_shop_panel.py`, `shop26_check.py`, `shop26_readout.py`, `tests/test_shop26.py`). I did
not read those edits or Sol's round-2 file. The two files I read whole (`shop26_readout.py`, `shop26_check.py`) had the
committed line count. The partial reads (`rust_shop_panel.py`, `shop26_stage_b.py`, the tests, B) were made while
`git status` still showed those files unmodified, and every line number cited here was rechecked with
`git show 671b73574:`. Every diagnostic below ran on the `671b73574` blobs of `shop26_check.py` and
`shop26_readout.py`, loaded from git in memory (one core, no file written). One earlier run had imported the edited
worktree; I discarded and repeated it. I ran no pytest, because the tests on disk no longer match the commit.

## 1. Round-1 items against the code at 671b73574

| Item | Status | What I checked |
|---|---|---|
| Sol 1, expected identity | OPEN, as planned | A freeze step: generate at the final code and commit. `machine.py` is now in `CODE_FILES`, so any earlier file is void |
| Sol 2, readouts bound to checked evidence | CLOSED for production; it introduced must-fix 1 | `gather` runs `reconcile_cell` on every cell and refuses a cell of another arm. `ao2_rows` compares each control through `compared_streams` and `game_diff` (`offers` included). `side_labels` checks deal, arm, snapshot and label counts and whole label groups before `coverage` and `bank`. `o2` requires the extension record; `k-lists`, `tranche`, `gate` and `bank` require the o2 record, its family and block choice. In memory, a populated cell with a missing recorder row, a first eligible row at another step, or a stray `events` row was refused. Gaps: should-fixes 2 and 4 |
| Sol 3, empty partitions and exact cells | CLOSED; it introduced must-fix 2 | `pairs` reads every given K path and accepts `-` only for an empty list. In memory with no eligible game and `-`: `tranche` printed "unavailable", `gate` reached HOLD, `bank` hashed 0 labels. With eligible games and `-`, `tranche` stopped on 15 missing games. argparse accepts `-` |
| Sol 4, probe comparison | CLOSED by reading | `sale_reaches_buy` compares observation, mask, table, the saved counters on both sides and the one-step delta; the fixture test and `coverage` share it. Flags come from the cell's identity; the three lineages' flags survive JSON unchanged. Not executed by me (it plays a game) |
| Sol S1, STOP and HOLD reports | OPEN in one part | Done: HOLD names the floors. In memory STOP printed sold jokers, removals of trades, resold and otherwise, and the gain still compatible. The no-trade causes are not broken down: should-fix 3 |
| Sol S2, real bank digest test | OPEN | `test_label_bank_replays_independently` still hashes through the local `_bank` |
| Sol S3, schema and restart | OPEN in two parts | Done: `n_trades` required on traded rows, event streams and side types on restart, git return codes, rename paths, `machine.py`. Open: `exit_order` None passes `rank_order` (`x.get("exit_order", "") == ""`); the `BALATRO_SCORE_GUARD`, `_ROUTE` and `_RNG` overrides (`rust_score.py:85-93`) are in no identity |
| Sol S4, smoke timings | OPEN in one part | Done: B section 10 labels per-call times as estimates. Open: the scorer-firing fixture is still unnamed |
| Sol S5, status text | CLOSED | `stone` is in B section 3's status list |
| Fable 1, review `1eb9e2757` | CLOSED by this round | But the worktree moved again: should-fix 7 |
| Fable 2, memory | CLOSED as a plan step | B section 10: peak memory per command in the smoke, projected before step 1. `_LOADED` now reads each out once per process |
| Fable 3, readouts in the smoke, coverage from disk | OPEN in one part | Done: B section 10 runs every readout in the smoke (blocked by must-fix 1), and failed rebuilds are listed by deal. Open: no test reads a side file from disk, and the smoke never runs the rebuild: should-fix 1 |
| Fable 4, STOP text | CLOSED | `stop_report` separates resold from removed |
| Fable 5, cut checkpoint line | OPEN | `run_job` line 307 `json.loads(line)` is unchanged; a line cut by a kill ends in a traceback |
| Fable 6, PASS lines before the JSON | OPEN | `gather` still prints them, and `ao2_rows` now gathers the scan a second time |

## 2. Defects these commits introduced

- **Decision records against the smoke (must-fix 1).** `main` applies the production rule under `--smoke`.
- **One arm per out (must-fix 2).** `gather` and `pairs` now refuse an out that holds both K arms.
- **`reconcile_cell`.** In memory, a wrong but nonblank stratum passed. A cell whose first row lacks `s26_exits_n`, or
  with no rows, returned no problem although a stray stream row was present (the early return at line 118 comes before
  the stray check). Should-fix 2.
- **`ao2_rows`, `compared_streams`, `game_diff`.** Correct by reading; the test covers a differing `offers` row. Cost,
  estimated and not measured: `stream_of` scans a whole stream per control and stream, about a minute per readout on
  the production scan.
- **`write_record`, `check_record`.** Correct for production in memory: `o2 --extension` after a record with
  `extend: false` stops, and the reverse. The existence check runs after the readout, so a rerun cannot reprint.
- **STOP report.** Runs; `resold` now reads `k_removed_sold` (an int in the K tracker). See should-fix 3.
- **`rust_shop_panel.py`.** With `-z`, a rename gives the new path with its status and the old path bare; the parser
  keeps both. A checkpoint line always holds `events` and `hand_events` (line 387), so the new restart check cannot
  refuse a good line. `CODE_FILES`: `machine.py` exists and the fresh-process test still passes it as a tool.

## 3. Walk of section 7 and the smoke, with the record files

| Step | Commands at 671b73574 | Result |
|---|---|---|
| 0 | `shop26_expected_identity.py` | Not yet committed (freeze step) |
| 1 | `scan-list --block initial`; runner AO26 `--fresh`; `validity` | Runs |
| 2-3 | `lists` (no record needed); runner AO2; `validity`; `control` | Runs |
| 4 | `extension --record EXT.json`; if `extend`: `scan-list --block extension`, runner, `validity`, `lists --extension --extension-record EXT.json`, runner AO2, `validity`, `control` | Runs. The record is written once; a second run needs a new path |
| 5 | `o2 [--extension] --extension-record EXT.json --record O2.json` | Runs. Stops, as designed, if `--extension` contradicts the record |
| 6 | `k-lists FAMILY --o2-record O2.json`; K runs; `validity`; `pairs`; `rank-order`; `tranche ... --o2-record O2.json` | Runs only with one out per K arm. With both arms in one out, `pairs` fails ("only KkAO cells") and `tranche` stops ("a KfAO cell where only KkAO cells belong"): must-fix 2 |
| 7 | the same per partition; `-` for an empty one | Runs, same condition |
| 8 | `gate ... --o2-record O2.json`; `bank ... --o2-record O2.json` | Runs in memory to HOLD and STOP. The first real probe rebuild happens here |
| Smoke | `lists --smoke`; `extension --smoke --record`; `o2 --smoke`; `k-lists AO2 --smoke`; K arms; `tranche`, `gate`, `bank` | **Stops at `o2 --smoke`**: "does not follow the recorded decision {'extend': (True, False)}". With a hand-made o2 record, `k-lists AO2 --smoke` stops on `{'reorder': ('AO', 'AO2')}`: must-fix 1 |

## MUST-FIX

1. **The smoke cannot pass its own decision records.** The smoke has at most 30 games. `EXT_TOTAL` is 150, so
   `extension --smoke` always records `extend: true`; `--smoke --extension` is refused, so `o2 --smoke` always stops at
   `main` line 727. `O2_MIN_GAMES` is 150, so `o2` always records `reorder: AO`, and B section 10's `k-lists AO2
   --smoke`, `tranche`, `gate` and `bank` for AO2 stop at line 709. Fix, in `shop26_readout.py`:
   ```python
   def follows(args, path: str, step: str, **decision) -> dict:
       """Production: the record's step, smoke flag and decision. Smoke: the step and the smoke flag only."""
       return check_record(path, step, smoke=args.smoke, **({} if args.smoke else decision))
   ```
   Line 709: `follows(args, args.o2_record, "o2", reorder=args.family, extension=args.extension)`. Line 727:
   `ext = follows(args, args.extension_record, "extension", extend=args.extension)`. Keeping `smoke` in the comparison
   means a smoke record never satisfies a production command. Add to B section 10: the smoke writes and requires the
   records, but 10 deals always record "extend" and "AO", so the smoke does not follow them. B section 10 also runs
   `k-lists AO2 --smoke` and the K arms before `extension` and `o2`; `k-lists` now needs `--o2-record` (parser line
   694), so the text must put `extension` and `o2` first. Add a test that drives `main()` through `extension`, `o2`
   and `k-lists AO2` with `--smoke`.
2. **Say that each K arm runs into its own `--out`, or accept the sibling arm.** Nothing in B, the usage text or the
   tests says so, and both seats' round-1 walks described one launch with both arms, which worked at `0cd1275f5`. A
   played out cannot be split, so the K games would be replayed. Cheapest fix, no code: one sentence in B section 7
   step 6 and section 9, and in the `pairs` and readout usage ("one arm per `--out`; an out holding another arm's
   cells is refused"), and launch the smoke's K arms that way. Code alternative: `gather(outs, arm, siblings=())`
   skips cells whose arm is in `siblings` (`k_cells`, `coverage` and `bank` pass the other K arm), and `pairs` line 277
   allows `arms[1:]` in a K out.

## SHOULD-FIX

1. **The smoke never runs the probe rebuild.** `use_smoke` sets `PROBE = (0, -1)`, so `sale_reaches_buy` is not called;
   B section 10's "(coverage rebuilds from saved side files)" is not true. By reading, the disk round trip is safe:
   `game_from_dict` passes the snapshot through `json.dumps` anyway, the table and counters are normalised, and the
   table generator is PCG64 (`compat_env.py:194`), whose state came back equal from JSON in memory. Add
   one test that reads a written side file and calls `coverage` with `PROBE` on that deal, or correct the sentence.
   Catch an exception from `sale_reaches_buy` in `coverage` and list the deal in `probe_paths_failed` with the error.
2. **`reconcile_cell`.** Compare the stratum with the first eligible row's `eligible_keys` (the rule of
   `shop26_stage_b.stratum_of`). Run the stray-row check before the early return, and treat a row without
   `s26_exits_n` in an s26 cell as a problem.
3. **STOP causes.** `cmd_gate` reads `x.get('unsupported')`, which is not in `copier_trade_rule.LOG_COLUMNS`, so every
   no-trade prints as `no_trade_unsupported: -`. Use `k_scorer_fail` and `n_trades`, which are logged.
4. **Records.** `inputs` is written and never compared. Compare a hash of the parsed rows, not of the file, since
   `finalize_panel.py` changes the file's sha256. Check that the record path is free before the readout runs. Commit
   each record with its sha256 in the campaign log, since a second record can be written at another path.
5. **Left open from round 1:** the bank test through `shop26_readout.bank` (Sol S2); the score overrides in the
   identity, or a refusal to start when one is set (Sol S3); `exit_order` None; the cut checkpoint line (Fable 5).
6. **Text.** The readout's usage docstring lacks `--record`, `--extension-record` and `--o2-record`. `_load`'s
   docstring says the sha256 is kept; it is not. `results_sha` reads each file whole a second time
   (`hashlib.file_digest` avoids it).
7. **Freeze the head that was reviewed.** Two CODE_FILES modules are edited in the worktree now, so the expected
   identities must be generated after the last code change, and that change needs a seat's look first.

## What I did not verify

- The uncommitted worktree edits and Sol's round-2 file. Not read.
- Any game, the smoke, pytest, a build or a live resume. The test results are the build thread's.
- `sale_reaches_buy`, `coverage` and `bank` on real side files; `reconcile_cell` on a real multi-game cell (the
  committed test uses one eligible game); memory and run time at production size.
- Advisor: the built-in Claude Code advisor tool (set to Fable, per `AGENTS.md`). Called before writing: it asked for
  the three extra in-memory checks (populated `reconcile_cell`, the wholly empty family, the STOP report) and for the
  one-out-per-arm check against B and the tests. I ran them on the commit; the results are above. Called again on
  the finished file: it asked for four corrections (section 10's order, the generator state, the status words, the
  method sentence), which I checked and made. It is not independent of my reasoning.
