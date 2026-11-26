# Round 33 Step 1 driver fixes after r4 and the Gemini reviews

| Finding | Status | Regression tests | Files changed |
|---|---|---|---|
| 1. Notes-only I0 commit blocks admission | Fixed. The priced manifest and the report match by code trees. | `test_notes_commit_during_i0_preserves_admission` | `scripts/round33_run.py`, `tests/test_round33_run.py` |
| 2. Receipt timing can change the I0 price | Fixed. The report and manifest bind each priced receipt's SHA-256. | `test_i0_price_cannot_be_changed_by_editing_receipt`, `test_the_manifest_pins_the_priced_outputs`, `test_extension_games_are_priced_and_the_report_binds_each_roster` | `scripts/round33_run.py`, `scripts/round33_i0.py`, `tests/test_round33_run.py`, `tests/test_round33_i0.py` |
| 3. Loss of the watchdog during admission allows play | Fixed. The driver checks the watchdog's declared PID before and during play and before it publishes the receipt. | `test_watchdog_lost_during_admission_prevents_play`, `test_watchdog_tells_the_child_its_caps`, `test_the_driver_stops_when_its_watchdog_dies` | `scripts/round33_run.py`, `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 4. Binary float subtraction undercharges a resume gap | Fixed. Recovery and audit use exact arithmetic on logged clock values. | `test_rounded_recovery_tail_upper_bounds_true_elapsed` | `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 5. Operator stop skips further cap checks | Fixed. Cap checks continue through the grace period and child exit. A cap takes precedence over a stop signal. | `test_caps_still_apply_during_watchdog_stop` | `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 6. Admission omits verdicts and I0 check (i) accepts missing games | Fixed. Both shared control arms require `passes_agree`. Check (i) checks the AO1C roster in both passes. | `test_admission_refuses_a_failed_passes_agree`, `test_i_requires_the_whole_roster_in_both_passes` | `scripts/round33_run.py`, `scripts/round33_i0.py`, `tests/test_round33_run.py`, `tests/test_round33_i0.py` |
| 7. Certification ignores disk samples and accepts an older exit | Fixed. Each disk sample must be a nonnegative integer within the disk cap. The producing exit must be last. | `test_certify_refuses_an_over_budget_or_invalid_disk_sample`, `test_certify_requires_the_producing_exit_to_be_last` | `scripts/round33_run.py`, `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 8. A resumed final write can hold two full result files | Fixed. After verification, the driver withdraws stale results and publishes the replacement by atomic rename. | `test_lost_watchdog_resume_after_results_write_fits_disk_cap` | `scripts/round33_run.py`, `tests/test_round33_run.py` |
| 9. A clean Mac stop can round active time down | Fixed. The persisted active total rounds up to milliseconds. | `test_mac_clean_stop_rounds_active_up` | `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 10. A wall-clock step can make receipt durations wrong | Fixed. Both durations use a monotonic clock. | `test_finish_and_wall_seconds_ignore_backward_wall_clock_step` | `scripts/round33_run.py`, `tests/test_round33_run.py` |
| 11. A stop signal after publication can make OUT impossible to finish | Fixed. Exit zero can certify. If the watchdog records a nonzero signal stop, a later watched segment can reverify and republish. | `test_child_exit_zero_after_stop_and_done_certifies`, `test_sigterm_after_done_can_resume_and_republish`, `test_noop_recert_probe` | `scripts/round33_run.py`, `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 12. A torn first ledger row allows segment 1 to start | Fixed. The watchdog refuses before spawning a child or writing an exit code. | `test_watchdog_refuses_a_torn_first_ledger_row` | `scripts/round33_watchdog.py`, `tests/test_round33_run.py` |
| 13. The archive refusal test writes plain bytes under a gzip name | Fixed. The fixture writes valid gzip and exercises the inventory hash refusal on compressed content. | `test_real_inventory_refuses_a_changed_or_moved_part` | `tests/test_round33_step1.py` |

## Decisions and limits

- The cached merge computes new timing fields, so resumed results can differ byte for byte. Between withdrawal and the
  atomic rename, `results.json` is absent. A later resume can rebuild it from the checkpoints.
- Receipt provenance starts with the original I0 report hash recorded in the evidence manifest. The receipt hash
  catches a changed measurement against that report. A coordinated rewrite of both before the report is pinned would
  require a trusted earlier copy to detect. Admission requires the new receipt fields in the I0 report and manifest.
- The signal recovery path requires a stop recorded by the watchdog. An ordinary nonzero producer exit still fails
  certification and blocks reuse of its receipt. A cap always blocks certification.
- The test suite uses fixture deals, synthetic records, and reads of the existing archive. It launches no campaign job
  and plays no frozen deal.

## Verification

The regression tests were committed before the fixes. The pre-fix run exposed the admission, shutdown,
certification, recovery and archive failures. The signal-stop resume case was rerun against the old code
with the model pin stubbed and failed at the driver's refusal to reopen the interrupted receipt.

```bash
taskset -c 0-3 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -rs tests/test_round33_*.py tests/test_ao_rule.py
```

Result: 375 passed, 5 skipped, 0 failed. The five skips require
`runs/jackdaw_0.2.3+scoreapi.597d581/shop26c2p1_s1/final.zip`, which is absent in this worktree.
Both inventory cases passed, including the real compressed archive. The joker reorder suite passed.
