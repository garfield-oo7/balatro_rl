# Round 32 r3 acceptance tests: red run at add9def31 (24 Nov 2026)

Brief: `round32/test_brief_r3.md` (on `origin/round32`). Review: `advisor/round32_code_review_sol_r3.md`.
Branch `t3/round32-r3tests` from `add9def31`, in the existing `round32-r3` worktree. Only files under `tests/` and
this report changed. Nothing under `scripts/` changed.

## How the red run was made

- Command: `nice -n 10 taskset -c 0-3 /home/lostcase/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32.py tests/test_round32_dispatch.py tests/test_round32_rules.py tests/test_round32_phase1.py`.
  It ran without `-x`, took 534 s, and played no games.
- The code under test is `add9def31`, unchanged. Tests were classified as old or new by function name against the
  `add9def31` test files.
- **Existing tests: 268 passed, 0 failed (measured).**
  - The full four-file run at `c2c9dd3f8` gave 267 old passed and 1 old failed:
    `test_the_write_boundary_runs_the_readers_validator`. A text replacement in my item 2 edit had deleted one line of
    that test; commit `5f6583885` restores it.
  - At the final head I reran the two files changed since then, `tests/test_round32.py` and
    `tests/test_round32_phase1.py`: 112 old passed and 29 new failed. The dispatch and rules test files are unchanged
    since `c2c9dd3f8`, where their 156 old tests passed.
  - The 268 include the five saved-pair tests (`test_code_review_r2_probes_on_the_probes_own_game[...]`), which
    skipped at `add9def31` and now run from the durable saved copy. The baseline at `add9def31` was 263 passed and 5
    skipped.
- **New tests: 70 failed and 3 skipped.** The three skipped tests are the `mac_only` variants, which need real macOS.
  Every failure is an assertion that names the defect. None is an import error or a missing fixture.
- **Saved captures.**
  - The tests read them from `ROUND32_SAVED_SMOKES`. The default is
    `~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes`.
  - `saved_pair()` checks each file against `SHA256SUMS` and fails when the folder is missing. With
    `ROUND32_SAVED_SMOKES=/nonexistent`, the five r2 probe tests fail with "the saved smoke ... is missing". They do
    not skip.
  - After the run, `sha256sum -c SHA256SUMS` is clean and every saved file has the hash it had before the run. The
    campaign `host_ledger.jsonl` has the same sha256 as before. No file was written under `runs/round32_phase1/`.
- Tests that use a saved game assert precomputed booleans with fixed messages, so no saved rule count, exposure or
  gate value is printed.

## New tests, the item each covers, and the red line

Each test checks a control that passes at `add9def31` before it checks the defect.

| Test (file) | Review item | Failure line at add9def31 |
|---|---|---|
| `test_certification_rejects_equal_non_archive_lines_and_stale_or_wrong_mode_stop[archive, wrong_mode_stop, error_stop, stale_manifest, foreign_cell_row]` (dispatch) | 1 (B1, fix A 14) | `item 1: certification accepts the <case> case` (all 5) |
| `test_public_read_and_write_reject_referenced_unknown_center_extra_and_edition[<edit>-<side>]`: 4 edits (`unlisted_key_in_extra_table`, `table_for_a_scalar_extra`, `extra_value_of_another_shape`, `unlisted_edition_kind`) x 3 sides (`read_fixture`, `read_saved`, `write_fixture`) (capture) | 2 (B2, R2 ruling 1) | `item 2: the scorer's reader admits a referenced joker blob with the <edit> change` (read), `item 2: the producer writes a joker with the <edit> change` (write), all 12 |
| `test_public_edition_shape_uses_the_pinned_edition_kinds` (capture) | 2 (Sol's edition probe) | `item 2: an edition kind outside the pinned set passes the edition shape` |
| `test_coverage_rejects_unpaired_artifact_record_and_literal_missing_sentinel[<edit>-<source>]`: `literal_missing_sentinel`, `orphan_public_record`, `orphan_hidden_record` x `fixture`, `saved` (capture) | 3 (B3) | `item 3: coverage passes the <edit> change` (all 6) |
| `test_unreadable_capture_receipt_survives_publication_and_recheck[malformed_gzip]` (dispatch) | 4 (B4) | `item 4: the coverage recheck of the published game is not its receipt (...)` |
| `test_unreadable_capture_receipt_survives_publication_and_recheck[missing_declared_part]` (dispatch) | 4 (B4) | `item 4: publish aborts on a game whose capture bytes are unreadable (FileNotFoundError)` |
| `test_changed_fixture_pin_after_gate_precheck_invalidates_pass[fixture_read]` (dispatch) | 4 (fix A 15, Sol's probe) | `item 4: the fixture read returns memoized rows of a list whose bytes changed` |
| `test_changed_fixture_pin_after_gate_precheck_invalidates_pass[gate]` (dispatch) | 4 (fix A 15) | `item 4: a list changed between the gate's pin pre-check and the fixture read still passes the gate` |
| `test_broken_worker_send_interrupts_and_kills_inflight[broken_send, idle_worker_eof]` (dispatch) | 5 (B5, A2 item 1) | `item 5: a <case> closes the launch 'worker_exit', not interrupted` |
| `test_broken_worker_send_interrupts_and_kills_inflight_through_run` (dispatch) | 5, through `run` (manifest, run status, host stop row and charge) | `item 5: a broken submission closes the launch 'worker_exit', not interrupted` |
| `test_settled_attempt_allows_same_binding_resume_and_final_snapshot[killed_settled_resumed]` (dispatch) | 5 | `item 5: the settled launch r1 keeps the resumed output from a final snapshot (... launch r1 has no stop row ...)` |
| `test_settled_attempt_allows_same_binding_resume_and_final_snapshot[settled_latest_attempt]` (dispatch) | 5 (Sol's probe) | `item 5: a settled latest attempt does not close the snapshot (... launch settled has no stop row ...)` |
| `test_stalled_dispatcher_cannot_keep_workers_past_hard_cap` (dispatch) | 6 (B5) | `item 6: a stalled dispatcher keeps its worker running past the frozen active-time cap` |
| `test_aggregate_output_growth_cannot_cross_cap_between_checks` (dispatch) | 6 (B5) | `item 6: the host's outputs pass a lowered cap at 8 of 41 cap values` |
| `test_interrupted_prefix_requires_cap_refusal_and_uses_latest_attempt[time_remaining, time_exhausted, disk_exhausted]` (phase1) | 7 (B4, A2 item 1, fix C 6) | `item 7: a resumable interrupted production run is read as {'snapshot': 'interrupted', 'prefix': 'interrupted', 'driver': 'refused'} (checker and driver must both refuse it)` |
| `test_interrupted_prefix_requires_cap_refusal_and_uses_latest_attempt[old_termination_then_incomplete]` (phase1) | 7 | `item 7: an incomplete latest attempt after an old termination reads as {'snapshot': 'capped', 'prefix': 'capped', 'driver': 'capped'}` |
| `test_receipt_cannot_omit_charges_by_substituting_host_or_sibling_ledger[foreign_host, charge_amount, sibling_ledger]` (dispatch) | 8 (B1, B5) | `item 8: the receipt check accepts the <case> case` (all 3) |
| `test_k11_share_attributes_only_feasible_voucher_at_shared_anchor[shared_anchor_owner]` (rules) | 9 (B6, A2 item 6) | `item 9: a candidate that cannot be first at the shared row (v_blank) is attributed exposure` |
| `test_k11_share_attributes_only_feasible_voucher_at_shared_anchor[unknown_key_is_unresolved]` (rules) | 9 | `item 9: exposure of a first voucher with an unknown key falls into 'other', not the unresolved bound` |
| `test_k11_unrestricted_skips_illegal_first_slot_and_bounds_unknown[illegal_first_slot_select]` (rules) | 9 (Sol's probe) | `item 9: the unrestricted voucher walk selects an illegal first slot instead of the first legal one` |
| `test_k11_unrestricted_skips_illegal_first_slot_and_bounds_unknown[illegal_first_slot_share]` (rules) | 9 | `item 9: an illegal L_V voucher in slot 0 takes or suppresses the exposure of the legal off-list voucher` |
| `test_k11_unrestricted_skips_illegal_first_slot_and_bounds_unknown[unknown_legality_bound]` (rules) | 9 | `item 9: a slot-0 L_V voucher of unknown legality is attributed to the list instead of bounding the share` |
| `test_rr78_stop_does_not_claim_following_ao_swap[recorded_decision, firing_records]` (rules) | 10 (B7) | `item 10: RR78's stop row reports the following AO swap as taken by RR78` |
| `test_r_exit_reconciles_best_pair_identity_and_archived_statistics[r, lb, mean_new, mean_old, wins, cost, a, sell_value, same_key_other_slot, nonfinite_other_pair, status_without_passes]` (rules) | 11 (B8) | `item 11: a captured best pair with a changed <edit> reconciles` (all 11) |
| `test_r_exit_reconciles_best_pair_identity_and_archived_statistics` (capture, saved game) | 11, the coverage half | `item 11: coverage passes a changed statistic of the archived best pair` |
| `test_mac_dead_dispatcher_cannot_leave_surviving_worker[linux_sim]` (dispatch) | Fix C point 5 | `fix C point 5: a dead Mac dispatcher leaves its worker running` |
| `test_mac_launcher_enforces_the_active_time_cap[linux_sim]` (dispatch) | Fix C point 5 | `fix C point 5: the Mac launcher lets a stalled run's worker run past the active-time cap` |
| `test_mac_launcher_bounds_its_output_writes[linux_sim]` (dispatch) | Fix C point 5 | `fix C point 5: the Mac launcher lets one output file grow past LOG_LIMIT` |
| the three tests above with `[mac]` (`mac_only`) | Fix C point 5 on real macOS | skipped here; the coordinator runs them on the Mac |
| `test_production_analysis_rechecks_coverage_by_default_and_records_it` (phase1) | Fix D point 2 | `fix D point 2: the production analysis does not re-run coverage by default` |
| `test_readout_scope_carries_sample_partial_and_omitted_counts` (rules) | Should-fix (Fix D interpretations 9-13) | `should-fix: the sample readout scope does not carry its partial flag and omitted-game count` |
| `test_one_ledger_state_gives_every_reader_the_same_disposition[old_termination_then_incomplete]` (phase1) | One state, every reader (item 7) | `one state, every reader: the readers give {'snapshot': 'capped', 'prefix': 'capped', 'driver': 'capped'}` |
| `test_one_ledger_state_gives_every_reader_the_same_disposition[settled_then_resumed]` (phase1) | One state, every reader (item 5) | `... a settled then resumed run reads as {'snapshot': 'refused', 'prefix': 'refused', 'driver': 'refused'}` |
| `test_one_ledger_state_gives_every_reader_the_same_disposition[cap_blocked_final]` (phase1) | One state, every reader (item 7) | `... a cap-blocked interrupted run reads as {'snapshot': 'interrupted', 'prefix': 'interrupted', 'driver': 'refused'}` |
| `test_one_ledger_state_gives_every_reader_the_same_disposition[sibling_ledger]` (phase1) | One state, every reader (items 1 and 8) | `one state, every reader: certification refuses the run, the snapshot reads complete` |

Infrastructure:
- `tests/conftest.py` registers the `mac_only` marker and skips those tests unless the platform is `darwin`.
- The saved-pair helpers `saved_pair`, `SAVED_SMOKES`, `FIXA_SMOKE` and `FIXC_SMOKE` are in `tests/test_round32.py`.
- The dispatcher-output helpers `launch_rows`, `finalize_real`, `accept` and `ident_real` are in
  `tests/test_round32_dispatch.py`. They write host-ledger rows in the form `run` writes: the start row has the mode,
  head, pid, boot_id and unit, and the stop row has the mode, closure and active seconds.

## Interfaces the fix must provide

These tests name things that do not exist at `add9def31`. The spec does not fix the names, so the tests set them:
- **Should-fix:** the readout `sample` scope gets `partial` (a bool) and `omitted` (the games of the 500 deals that
  are outside the scope).
- **Fix D point 2:** the result gets `inputs.snapshot.recheck_coverage` (True by default) and
  `inputs.snapshot.checker_head` (the checkout's `git rev-parse HEAD`). `round32_phase1.main` calls
  `accepted_snapshot(out, recheck_coverage=True)` first, then the rebuild with `recheck_coverage=False`.
- **Item 7:** the final capped state comes from a refused same-binding production resume. This means `run` with no
  time left, or with the disk at the cut-off.
  - After that refusal, every reader reports `capped`.
  - Before it, the snapshot returns (it does not raise, since `probe.py` calls it unguarded on this state) with a
    disposition other than `interrupted`. The prefix reader and the driver both refuse the output.
  - The tests do not fix where the record of the refusal is kept.
- **Item 5:**
  - A settle row is terminal evidence for its attempt.
  - When the latest attempt was settled with no game, the snapshot returns, and the disposition is not `complete`.
  - A killed and settled r1, resumed to completion by r2, gives a `complete` snapshot that lists r1 in its run IDs.
- **Items 6 and C5:** enforcement must sit in the launcher, outside the dispatcher process. The launcher is the
  `launch-linux` systemd unit or the script that `mac-script` writes.
  - The tests run the real launcher around a stand-in dispatcher, a bash script passed as `--python`. It starts one
    worker and then stalls, dies with SIGKILL, or writes too much.
  - A fix that only makes the dispatcher create a bounded worker scope would not pass these tests.
  - The aggregate test lowers the module constants `DISK_CAP`, `DISK_MARGIN`, `FILE_LIMIT`, `FILES_PER_GAME`,
    `LOG_LIMIT` and `DISK_EVERY` with monkeypatch. The fix must keep those names.
- **Sol's probe calls used as API:** `_feasible_first`, `_first_voucher_keys`, `_purchase`, `scripted_decision`,
  `scripted_context`, `anchors_for` and `ledger_failures(path, platform, own)`.
- **Item 1, `foreign_cell_row`:** certification must refuse an identity output whose acceptance ledger holds a row
  of a production cell (`census`). This is my reading of Sol's "match ... acceptance cell to the launch". The
  coordinator may judge it.
- **One state, every reader, `sibling_ledger`:** the snapshot must refuse an identity run whose launch binding names
  a ledger other than the campaign ledger, because certification refuses that run. This is my reading of "every
  reader reaches the same disposition". The coordinator may judge it too strict for the Mac's bound copy of the Linux
  ledger.

## Existing tests a correct fix will have to change

These tests at `add9def31` assert the behaviour the review rules out, or depend on reduced fixtures. Changing them is
not an edit of the r3 assertions:
- `test_an_interrupted_production_run_keeps_its_checked_prefix_and_an_interrupted_identity_never_certifies` asserts
  snapshot disposition `interrupted` and prefix status `interrupted` for a resumable interrupted production run.
  Item 7 forbids both.
- `test_writes_between_disk_samples_are_bounded` asserts the literal source line
  `cutoff = DISK_CAP - DISK_MARGIN * workers - LOG_LIMIT` (item 6). `test_launch_and_settlement_hold_the_host_ledger_lock`
  slices the source of `run` up to `    cutoff = DISK_CAP`, so it breaks if that line moves.
- Tests built on the reduced `finalize()` helper write host rows with no mode and no closure. If the fix checks mode
  and closure against the launch, these tests will need the real row form (the new `finalize_real`):
  - `test_an_empty_acceptance_ledger_never_certifies`;
  - `test_an_empty_or_partial_identity_report_never_certifies`;
  - `test_a_certification_is_rebuilt_from_the_accepted_files`;
  - `test_a_certification_refuses_anything_but_the_frozen_complete_run`;
  - `test_the_receipt_binds_certifications_rebuilt_from_their_files`;
  - `test_the_snapshot_refuses_an_unfinished_or_changed_run`;
  - `test_the_prefix_file_round_trips_through_the_reader`.
- `test_launchers_carry_the_exit_marker` asserts `RuntimeMaxSec=3601` for `linux_unit_cmd(..., 3600.2)`. It changes if
  the fix changes how the unit's runtime limit is passed (item 6).

## What could not be turned into a test, or is only partly covered

- **Item 7, `disk_exhausted`.**
  - At `add9def31` a resume over the disk cut-off already launches, closes `disk_cap` and writes a capped manifest, so
    every reader reports `capped` afterwards. I checked this with a scratch run.
  - This case is red only because it shares the before-refusal check, the same defect as `time_remaining`.
  - The tests cannot see whether the disk evidence and the refused resume are recorded, because the record has no
    agreed format.
- **Item 6, cleanup time.** The tests cannot check that the launcher allows cleanup time after the workers stop: that
  needs the real dispatcher, and the real dispatcher plays games and writes the campaign ledger. Only the stop or
  freeze at the cap is tested.
- **Item 5, verified cleanup.** The termination of in-flight work is tested with the simulated runner. Whether real
  worker processes are gone after a broken pipe is not tested, because that needs real workers.
- **Item 1, host.**
  - Host mismatches are not tested on their own. A Linux certification read on the Mac legitimately names another
    host.
  - A stop row on a different host from its start row is already refused at `add9def31`.
  - "Keep the ledger digest and coverage tally in the receipt" already holds at `add9def31` (`make_receipt`), so it
    has no test.
- **Item 8, "Verify the pre-existing campaign charges before launch".** `run` calls `receipt_failures` before the
  start row, so the receipt tests cover it. There is no separate launch-level test.
- **Item 3, duplicates and order.** I tried a duplicated public record, a duplicated hidden record and a swap of
  the first two artifact records, on the fixture and the saved game. All six are already caught at `add9def31`, so
  they are not kept as new tests. "Verify every reconstructed boundary" has no separate test; the orphan cases cover
  the one-to-one join.
- **Item 11, other pairs.** Per open point Fix C 2, the statistics of pairs other than the archived best pair stay
  capture-sourced. The new tests change only the archived best pair, its identity, or finiteness and status, so they
  agree with the existing `UNCHECKED` set.
- **Accepted points need no test:** Fix C points 7 and 8, Fix D interpretations 1-8, and A2 items 2-5.
- **Sol's probe scripts cannot be rerun unchanged.**
  - `probe.py` hard-codes the removed Fix C worktree path
    (`/home/lostcase/.t3/worktrees/balatro_rl/t3-7b5c985d-50fade9b2edbcbe6/runs/round32_fixc_smoke/walk13`).
    `probe_r2.py` reads the removed `round32` worktree and the Fix A worktree.
  - Both probes write under `/tmp/round32_cr_sol3`.
  - Even with the path changed to the saved copy, `probe.py`'s first call, `accepted_snapshot(S, recheck_coverage=True)`,
    refuses the copy. The saved launch's host-ledger rows name the old output path, so the snapshot cannot match them.
  - The tests read the saved games through `accepted_games` instead, and rebuild the probe's production output in
    `tmp_path`.
  - Before the probes count toward acceptance, the coordinator should point them at the saved copy and a scratch
    folder.
