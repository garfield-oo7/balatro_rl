# Round 32 fix report E (24 Nov 2026)

Brief: `round32/fix_brief_E.md` (on `origin/round32`). Review: `advisor/round32_code_review_sol_r3.md`. Tests:
`round32/test_report_r3.md`. Branch `t3/round32-r3fix` from `origin/t3/round32-r3tests` (`ad7f892b0`), in the existing
`round32-r3` worktree.
- No games were played.
- Nothing under `runs/round32_phase1/` was written; the saved smokes were only read.
- No saved rule count, exposure value or gate outcome was printed. The probe checks below print only check names
  with PASS or FAIL; my own checks on the saved games printed booleans.
- r3 test assertions are unchanged (`git diff ad7f892b0 -- tests/` touches only the old tests listed below).

## Items, commits and tests

| Item | Commit | Acceptance test(s) |
|---|---|---|
| Brief 2: one run state (review 1, 5, 7, 8) | `e2eb2bb1e` | `test_one_ledger_state_gives_every_reader_the_same_disposition` (4) |
| 1 (B1): archive rerun, mode/closure/cell/manifest checks | `e2eb2bb1e` | `test_certification_rejects_equal_non_archive_lines_and_stale_or_wrong_mode_stop` (5) |
| 2 (B2): extra against the pinned center; pinned edition kinds | `623cf0418` | `test_public_read_and_write_reject_referenced_unknown_center_extra_and_edition` (12), `test_public_edition_shape_uses_the_pinned_edition_kinds` |
| 3 (B3): one-to-one join; key presence before values | `8ed87d847` | `test_coverage_rejects_unpaired_artifact_record_and_literal_missing_sentinel` (6) |
| 4 (B4, fix A 15): stable codes, shared check, bound absence, list re-hash | `e2eb2bb1e` | `test_unreadable_capture_receipt_survives_publication_and_recheck` (2), `test_changed_fixture_pin_after_gate_precheck_invalidates_pass` (2) |
| 5 (B5): broken pipe and EOF interrupt; settle is terminal | `e2eb2bb1e` | `test_broken_worker_send_interrupts_and_kills_inflight` (2), `..._through_run`, `test_settled_attempt_allows_same_binding_resume_and_final_snapshot` (2) |
| 6 (B5): launcher cap, aggregate disk | `e2eb2bb1e` | `test_stalled_dispatcher_cannot_keep_workers_past_hard_cap`, `test_aggregate_output_growth_cannot_cross_cap_between_checks` |
| 7 (B4): final capped state from a refused resume | `e2eb2bb1e` | `test_interrupted_prefix_requires_cap_refusal_and_uses_latest_attempt` (4) |
| 8 (B1, B5): receipt host, charge amounts, one ledger copy | `e2eb2bb1e` | `test_receipt_cannot_omit_charges_by_substituting_host_or_sibling_ledger` (3) |
| 9 (B6): feasible voucher owner; unknown key; legality first | `8da3143cc` | `test_k11_share_attributes_only_feasible_voucher_at_shared_anchor` (2), `test_k11_unrestricted_skips_illegal_first_slot_and_bounds_unknown` (3) |
| 10 (B7): RR78 stop vs the following AO swap | `8da3143cc` | `test_rr78_stop_does_not_claim_following_ao_swap` (2) |
| 11 (B8): R's best pair against rr_log | `8da3143cc` | `test_r_exit_reconciles_best_pair_identity_and_archived_statistics` (11 rules + 1 saved game) |
| Fix C point 5: the Mac launcher | `e2eb2bb1e` | `test_mac_dead_dispatcher_cannot_leave_surviving_worker`, `test_mac_launcher_enforces_the_active_time_cap`, `test_mac_launcher_bounds_its_output_writes` (`linux_sim`; `mac` variants are `mac_only`) |
| Fix D point 2: coverage recheck by default | `e2eb2bb1e` | `test_production_analysis_rechecks_coverage_by_default_and_records_it` |
| Should-fix: sample `partial` and `omitted` | `8da3143cc` | `test_readout_scope_carries_sample_partial_and_omitted_counts` |

### Brief item 2: one run state (review items 1, 5, 7, 8)

`round32_check.run_status(out, host_ledger=None)` is the one function. It reads the OUT's files (launch binding,
acceptance ledger, `invalid.json`, manifest) and the bound host ledger. It returns the latest attempt's state with its
host, mode, head, closure (`stop`, `settle` or `refusal`), charge (`charge_seconds`) and cap evidence (`cap`).
- An attempt is a `start` row (a launch) or a `refuse` row (a same-binding resume the caps refused) for this OUT. A
  launch closes with exactly one `stop` or `settle`.
- States:
  - `invalid`.
  - `refused`: evidence that contradicts the binding. Examples: a row of a cell the mode never writes, an attempt at
    another head, mode or host, a launch closed twice, a stop with no start. For identity, also a ledger that is not
    the campaign ledger, or a launch row without its mode.
  - `unlaunched` and `open`.
  - Then, from the latest attempt:
    - `capped`: a refusal, or a stop closed `deadline` or `disk_cap`.
    - `interrupted`: closed `interrupted`, or settled.
    - `inconsistent`: the manifest is another attempt's, or names another closure.
    - `complete` or `incomplete`.
- `disposition` is the state, except that `interrupted` is named `resumable`. A2 item 1 makes such a run resumable
  while the caps permit, so no reader may finalize it.
- `FINAL` is now `("complete", "capped")`; it used to include `interrupted`.
  - The snapshot raises on `invalid`, `refused`, `unlaunched`, `open` and `incomplete`, and reads the other states.
  - Certification, `prefix_report` (so `read_prefix` and `round32_dispatch.py prefix`) and the driver's `adapt`
    refuse every non-final disposition.
- Readers that call it: `accepted_snapshot`, `certification` (through the snapshot), `prefix_report`, `read_prefix`,
  `adapt` (through the snapshot doc), `identity_report`, and `run` (resume and refusal).
  - `identity_report` lost its `status` override. `run` now writes the manifest before it builds the identity report.
  - `accepted_games` reads no host evidence, only `invalid`. The saved smokes therefore stay readable through it.
- Historical `terminated` rows no longer make a run capped. Only the latest attempt counts.

### Item 1 (B1)

- `certification` re-runs `archive_failures` on every accepted line of both cells.
- The state checks the mode of every launch row and the closure. They also check that the manifest is the latest
  attempt's and that the acceptance cells are the mode's.
- The receipt keeps the ledger digest and coverage tally, as before.

### Item 2 (B2)

`ability.extra` is resolved against the pinned center, using the engine's own rule (`snapshot.rs` `extra_from`):
- Source: the center's config extra from the installed engine's `centers.json`, whose sha256 is pinned as
  `CENTERS_SHA256`.
- A center with no config extra needs null, a numeric extra needs a number, and a string extra needs the center's own
  string.
- A table needs exactly the center's keys, each value of the kind (number, string or bool) of the center's value.
- An unknown center fails.
- Edition kinds are the engine's four `EditionKind` names.
- The same `public_schema_failures` runs at the producer (`_row`) and the scorer's reader (`load_public`).

Evidence: every center on the saved smoke games (140 centers) matched its center's extra shape exactly, and the
unmodified fixture and saved documents pass (the tests' controls). The other open values were justified, not closed:
- `center` is now effectively closed, because an unknown center fails its extra check.
- Seal, suit, blind key, tag key and pack kind are string values, not key sets. The `boundary` field re-imports the
  state into the engine, whose importer refuses unknown names.

### Item 3 (B3)

- A decision row's key set is compared with its rebuild before any value. An undeclared or missing key fails, and no
  sentinel stands in for a missing key.
- The ordered decision keys must equal the public and the hidden artifact record keys. An orphan, duplicate or
  reordered record fails `decisions` (public) or `hidden`.
- With the join one to one, `_boundary` covers every record.

### Item 4 (B4, fix A point 15)

- `load_capture` failures carry stable codes that name the part and its relative file, never the folder.
- `coverage_receipt` is the one check behind both the gate (`game_checker`) and the snapshot's recheck.
- `publish` binds a declared part missing from staging as `absent` in the acceptance row and still accepts the game.
  `accepted_games` requires such a part to stay absent and its receipt to fail every field.
- `rust_scripted_shop.round32_list` reads and hashes the file at every call. Only the parse of the pinned bytes is
  memoized. The fixture read (`anchors_for`) therefore refuses a list that changed after the pre-check.

### Item 5 (B5, A2 item 1)

- The Round 32 `Dispatcher._worker_exit` closes `interrupted` and terminates in-flight work at once. It covers a broken
  submission pipe and a worker EOF with no game in flight. It overrides Round 31's `worker_exit`; `round31_dispatch.py`
  is unchanged.
- An interrupted launch is charged as a settled one: the wall time since its start row, never below its active time.
- A `settle` row is terminal host evidence: the state is `interrupted` (resumable), and a same-binding resume proceeds.

### Item 6 (B5) and fix C point 5

- `guard_shell` is one bash guard, used by both the Linux unit and the Mac script:
  - `ulimit -f LOG_LIMIT`.
  - At the frozen cap, with no grace, it freezes every worker again each second. A worker is a process in the
    dispatcher's process group, or a worker group listed in `OUT.workers` whose command line names OUT.
  - STOP_GRACE seconds later it kills the whole run.
  - When the dispatcher exits, however it died, it kills every worker.
- The dispatcher is never frozen, so it stops at its own deadline and writes its stop row and manifest (cleanup after
  the workers stop). It closes `deadline`, not `interrupted`, because frozen workers send no EOF.
- The Linux unit keeps LimitFSIZE, `KillMode=control-group` and `RuntimeMaxSec` = cap + STOP_GRACE as backups. The Mac
  script runs `caffeinate -i -w <dispatcher>`.
- The Round 32 `Runner` writes `OUT.workers`. `host_outputs` counts it.
- The cut-off is `DISK_CAP - DISK_MARGIN * workers - LOG_LIMIT * TAIL_FILES`. TAIL_FILES (8) counts the files that may
  grow after the last disk sample, each held to LOG_LIMIT by the launcher: the launcher log and exit marker, the
  manifest, the power log, the acceptance ledger, the host ledger, `invalid.json`, and the last checked game's receipt.

### Item 7 (B4, A2 item 1, fix C point 6)

`run` checks the caps before a launch:
- When a same-binding resume of a launched OUT has games left and no time (deadline ≤ 0) or the disk at the cut-off, it
  writes a `refuse` row and exits. The row holds the frozen cap, the prior charge, the deadline, the disk bytes and the
  cut-off.
- That attempt moves the run to `capped`, which every reader reads.
- A new OUT exits without a row when the caps refuse it. With no time this is as before. A new OUT already at the
  disk cut-off now exits without launching; it used to launch and close `disk_cap`.
- A resume under another binding is rejected before the check, so its disposition is untouched.

### Item 8 (B1, B5)

- The receipt must name the real launch host.
- `charged` lists the host's charge rows with their amounts (`charge_rows`), compared both ways.
- `ledger_failures` accepts, for another machine's certification, only `LEDGER_COPY` (`host_ledger_<platform>.jsonl`)
  beside the campaign ledger. Certification passes that copy to the snapshot as its ledger.

### Items 9-11 and the should-fix

- **Item 9.**
  - `_first_voucher_keys` attributes a voucher only when its candidate can own a feasible first row
    (`_feasible_first`).
  - An unrecorded key is None, and any None makes the game `unresolved` (bounded), never `other`.
  - The K11_any walk picks the first legal voucher in displayed order. When an earlier voucher's legality is unknown,
    the row is unresolved.
- **Item 10.** At an RR78 point, a resolved action labelled by another helper (AO) is `excluded` for RR78. RR78's own
  steps carry `RR` or `RAO`.
- **Item 11.**
  - `round32_capture.best_pair_failures` reconciles R's best pair with the archived rr_log row: the sell index, buy
    slot, both sort IDs and keys, and every reported scalar, with the means at 6 places.
  - It requires finite statistics and `passes` equal to status `pass` on every scored pair.
  - Coverage (`firings`, every evaluation) and `exit_record` both call it. An unreconciled exit withholds its R
    metrics.
  - The exit record says that only the best pair's statistics are archived.
- **Fix D point 2.**
  - `round32_phase1.py` re-runs coverage by default. The old `--recheck-coverage` flag is replaced by
    `--no-recheck-coverage`.
  - It records `inputs.snapshot.recheck_coverage` and `checker_head`.
  - The second read rebuilds without coverage.
- **Should-fix.** The sample scope carries `partial` (prefix < 500 deals) and `omitted`.

## Test results (at `8da3143cc`)

Command: `nice -n 10 taskset -c 0-3 /home/lostcase/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider
tests/test_round32.py tests/test_round32_dispatch.py tests/test_round32_rules.py tests/test_round32_phase1.py
tests/test_ao_rule.py tests/test_round31_dispatch.py tests/test_round31.py tests/test_round30.py -rfEs`.

**539 passed, 0 failed, 3 skipped, in 1,252 s (measured).** The 3 skips are the `mac_only` variants (`conftest.py`:
needs real macOS). There are no other skips. The saved-pair tests ran from the durable saved copy.

## Follow-ups after the full run (commit after `756fd0a1d`)

- **Assertions unchanged (measured).** `git diff ad7f892b0 -- tests/` touches only `tests/test_round32_dispatch.py`,
  and every hunk lies above line 1010, where its r3 section starts.
- **Real-worker guard branch (measured, no games).**
  - The check used a scratch stand-in whose worker runs `setsid` in its own session, with OUT in its command line
    and its PID in `OUT.workers`, under the `mac-script` guard on Linux.
  - The worker was frozen 7.5 s after a 7.2 s cap, and killed when its dispatcher died.
  - `launch-linux` and `mac-script` now resolve OUT to one absolute path (against the repo root, or `--home`) before
    they build both the dispatcher argv and the guard. The guard's match and the worker list therefore never miss on
    a relative, `..` or symlinked path.
- **Mac production receipt.** For another platform's identity, `make_receipt` now reads that machine's ledger from
  `LEDGER_COPY`, as `receipt_failures` expects. I traced this; it was not run, because a Mac `run_status` needs
  `sys.platform == "darwin"`.
- **Center-table pin.** `center_pin_failures()` re-hashes the engine's `centers.json`. `run` checks it before launch,
  and the dispatcher re-checks it at every worker error. A Mac wheel whose table differs is then a pin failure, never
  a resumable crash.
- After these changes: `test_round32_dispatch.py`, `test_round32_phase1.py` and `test_round31_dispatch.py` gave 183
  passed and 3 skipped (`mac_only`).

## Sol r3's probe scripts on the saved copies

The probes are `facts/cr_sol3/` on `origin/round32`.
- They were copied to scratch with only their paths changed: the saved smokes folder, a scratch work folder, and the
  copied `cr_sol2_probe.py`.
- They ran under `PYTHONPATH=scripts:tests`, `nice -n 10` and `taskset -c 0-3`.

| Probe | Result |
|---|---|
| `probe_dispatch.py` | 9 of 9 PASS |
| `probe_r2.py` | 6 of 6 PASS |
| `probe.py` | Stops at line 1, `accepted_snapshot(S, recheck_coverage=True)`: the saved copy's campaign-ledger rows name its removed path (test report). |
| `probe.py` with line 16 replaced by `real = {'games': {c: C.accepted_games(S, c) for c in ('off', 'on')}}` | 15 of 16 PASS; `reject_changed_r_pair_statistic` FAIL (open point 2) |

## Old tests changed (all in `tests/test_round32_dispatch.py`)

1. `finalize()` writes host rows in `run`'s form: the mode on start and stop, and `closed` on the stop. The one state
   reads both.
2. `test_an_empty_or_partial_identity_report_never_certifies` no longer passes a status override; `identity_report`
   has none. It finalizes a smoke binding with a complete stop instead, and patches `HOST_LEDGER`.
3. `test_an_empty_acceptance_ledger_never_certifies`: patches `HOST_LEDGER`, because an identity run is read from the
   campaign ledger only.
4. `test_a_certification_is_rebuilt_from_the_accepted_files`: the same reason.
5. `test_a_certification_refuses_anything_but_the_frozen_complete_run`: the same reason.
6. `test_an_interrupted_production_run_keeps_its_checked_prefix_and_an_interrupted_identity_never_certifies`: asserts
   item 7's reading. A crash-closed production run is `resumable`, and its prefix is refused until a refused resume
   caps it. The identity run is refused as `resumable`.
7. `test_the_snapshot_refuses_an_unfinished_or_changed_run`: the second `finalize` is launch `r2`. A resume is a new
   attempt, and one run ID closed twice is refused.
8. `test_launch_and_settlement_hold_the_host_ledger_lock`: the source slice ends at `def log`, because the cut-off line
   moved above the lock.
9. `test_writes_between_disk_samples_are_bounded`: the cut-off literal now ends in `LOG_LIMIT * TAIL_FILES`.
10. `test_launchers_carry_the_exit_marker`: the guard writes `echo $rc`, freezes at `cap=3600;`, and `RuntimeMaxSec` is
    the cap plus STOP_GRACE.

## New or changed constants and formats

1. `round32_check.MODE_CELLS`: the cells each mode writes.
2. `round32_check.FINAL` is now `("complete", "capped")`; it used to include `interrupted`.
3. `round32_check.RUN_STATES`: the states listed above.
4. `round32_check.DISPOSITION`: `interrupted` is shown as `resumable`.
5. `round32_check.RAISES`: the states the snapshot refuses outright.
6. `round32_dispatch.TAIL_FILES = 8`.
7. `round32_dispatch.LEDGER_COPY = "host_ledger_{own}.jsonl"`.
8. `round32_dispatch.STOP_GRACE` has a new meaning: the cleanup seconds after the workers are frozen at the cap. Its
   value is unchanged.
9. `round32_capture.CENTERS_SHA256 = 6de51cf3…` (jackdaw 0.2.3 `engine/data/centers.json`).
10. `round32_capture.EDITION_KINDS = ("foil", "holo", "polychrome", "negative")`.
11. `round32_capture.R_BEST_FIELDS`, `R_MEAN_PLACES = 6`, `R_STATS` and `R_RANK_STATS`.
12. `round32_rules.RR_LABELS = ("RR", "RAO")`.
13. Formats:
    - host-ledger event `refuse`, holding `why`, `previous` and `cap`;
    - acceptance-row key `absent`;
    - snapshot doc key `closure`;
    - launcher file `OUT.workers`;
    - exit-record key `pair_statistics`.

## `mac_only` tests for the coordinator to run on the Mac

- `tests/test_round32_dispatch.py::test_mac_dead_dispatcher_cannot_leave_surviving_worker[mac]`
- `tests/test_round32_dispatch.py::test_mac_launcher_enforces_the_active_time_cap[mac]`
- `tests/test_round32_dispatch.py::test_mac_launcher_bounds_its_output_writes[mac]`

The guard relies on bash 3.2 features (`set -m`, `SECONDS`, `kill -- -pgid`), `pgrep -g`, `ps -o command=` and
`caffeinate -w`, all present on macOS. None of this was run on a Mac (no Mac access in this brief).

## Open points

1. **`probe.py` line 1 cannot run on the saved copy.** The saved identity OUT's campaign-ledger rows name its removed
   worktree path, so `accepted_snapshot` finds no launch of the copy and refuses it (as the test report said).
   - The rest of the probe ran with one line changed (table above). The change reads the pair through
     `accepted_games`, which the snapshot itself uses.
   - Decide whether that counts as "repointed only at the saved copies".
2. **Probe line `reject_changed_r_pair_statistic` FAILs.** It sets `r` on `r_pairs[0]`. On the saved game that pair is
   scored but is *not* the archived best pair of its evaluation (checked as a boolean).
   - The review's ruling on fix C point 2 is to accept other pairs' statistics as capture-sourced: the archive has
     no per-pair score.
   - The best-pair edit is caught in both coverage and the readout: `test_r_exit_reconciles_...` on the saved game,
     and the probe's own `reject_changed_best_pair_stat_in_readout` PASS.
   - I also checked R's own `passes` definition (`r >= margin and lb > 0 and a >= reserve`, default CONFIG). It holds
     on every clean scored pair of both saved games, but it would *not* flag this edit. So no sound check catches it
     without per-pair archived scores.
   - Decide whether the probe line is out of scope or needs a plan change.
3. **Strictness split between modes (judgment).** `run_status` requires, for identity only, the campaign ledger (or
   `LEDGER_COPY`) and a mode on every launch row.
   - For production, a row without a mode is accepted, and a mode that is present must match.
   - Sol's probe builds a production OUT on a scratch ledger with rows that have no mode
     (`real_payload_adapter_and_load`). A blanket rule would break that line.
   - Real `run` always writes the mode and binds the campaign ledger.
4. **A manifest that disagrees with the latest stop row is returned as `inconsistent` (non-final), not raised.** Sol's
   probe calls the snapshot unguarded on that state (`checker_rejects_unapproved_interrupted_prefix`). Every reader
   still refuses it, as `inconsistent` is not final.
5. **K11 itself still picks its first displayed L_V voucher before legality.** I changed only the unrestricted K11_any
   walk, as review item 9 scopes it. Changing the frozen K11 rule's walk the same way would change a frozen rule;
   decide whether it should.
6. **Item 10 reading.**
   - At an RR78 point, only an action labelled by another helper (AO) is `excluded` for RR78.
   - An RR-labelled NextRound at a stop row stays RR78's. That is the fix D semantics the r3 review accepted, and
     the old test asserts it.
   - An empty or missing label falls back to the old index match.
7. **The disk cut-off is lower.**
   - At 8 workers it is now 1e9 − 8 × 32 MB − 8 × 16 MB ≈ 616 MB. It was ≈ 728 MB.
   - TAIL_FILES × LOG_LIMIT is the cost of bounding every unsampled tail file by the launcher's limit.
   - Check it against the reprice's bytes per game before production. Lowering LOG_LIMIT would shrink the reserve,
     but I left the frozen constants' values alone.
8. **Run the center pin on the Mac before launch:** `python -c "import sys; sys.path.insert(0,'scripts'); import
   round32_dispatch as D; print(D.center_pin_failures())"` must print `[]`. `run` refuses otherwise.
9. **The Mac launcher's cap is computed when `mac-script` runs**, from `--host-ledger` and this host's name.
   - Generate the script on the Mac so it subtracts the Mac's charges.
   - The guard uses wall time, so battery pauses count against the cap. That is conservative.
   - Nothing was run on a Mac; see the `mac_only` list.
10. **An interrupted launch is now charged** max(active, wall time since its start row), as `settle` charges. The
   through-`run` test needs a positive charge after an instant broken pipe. Battery pauses inside an interrupted Mac
   launch are overcharged.
11. **Real worker cleanup after a broken pipe is untested.** The simulated runner covers the termination. In real runs,
    the guard kills the worker groups listed in `OUT.workers` when the dispatcher exits.
12. **Two readings of the test writer are implemented as they read them:**
    - `foreign_cell_row`: a production-cell row refuses an identity OUT;
    - `sibling_ledger`: the snapshot refuses an identity OUT bound to a file beside the campaign ledger.
    On the Mac, the Linux certification must be read through `host_ledger_linux.jsonl` (`LEDGER_COPY`), named by the
    receipt's identity entry.
