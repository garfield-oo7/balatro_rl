VERDICT: PASS

Reviewed head `7d01d02c961c7dc3c0bc75a180d39a94995f9e3d` (r33-fix5), checked out detached and clean in this
worktree; it stayed clean (only this review's untracked outputs under `notes/decisions/rust_port/advisor/` were
added). The fix diff is `git diff 19808e5ca 7d01d02c9`: `scripts/round33_run.py`, `scripts/round33_watchdog.py`,
`scripts/round33_i0.py`, the three Round 33 test files, and notes. No 939xxx deal was played (no game at all:
the suites play fixture or synthetic records only); at most 2 CPU cores (`taskset -c 0-1`); no ssh, no Mac, no
`jobs/`, no systemd, no driver run.

## The 13 findings

"Old code" is 19808e5ca's scripts run with the final (7d01d02c9) test files, in a throwaway worktree since
removed. Every red test below was rerun there and failed; all pass at the fix head.

| # | Finding | Fixed? | Where | Proving test (file::name) | Fails on old code? |
|---|---|---|---|---|---|
| 1 | A notes-only commit during I0 blocks admission | Yes, completely: admission compares git trees, never the commit. `i0_price` resolves the report's `git_head` to its `scripts/`/`native/`/`tests/` trees once, checks them against this checkout, and `i0_derived` compares each priced manifest's `trees` to them | [round33_run.py:405-408](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:444-447](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_notes_commit_during_i0_preserves_admission[a/b1/b2]` | Yes (3 failures: the old `i0_derived` compared raw `man["git"]`) |
| 2 | Receipt timing edits can change the I0 price | Yes: `i0_measure` hashes the certified receipt's bytes; the report's per-arm `done_sha256` must equal it, the manifest pins `i0_done_sha256` per arm (Mac outputs as `mac/<arm>`), and admission re-derives everything from the certified output | [round33_run.py:359](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:412](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:542-545](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_i0.py:763](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_i0.py) | `test_round33_run.py::test_i0_price_cannot_be_changed_by_editing_receipt[finish/worker]` (the worker param proves the binding is load-bearing for the price too), `test_round33_run.py::test_the_manifest_pins_the_priced_outputs`, `test_round33_run.py::test_linux_needs_the_mac_report_and_converts_the_cap`, `test_round33_i0.py::test_extension_games_are_priced_and_the_report_binds_each_roster` | Yes (2 failures: the old code admitted the edited receipt and report) |
| 3 | Watchdog lost during admission leaves play unwatched | Yes: the watchdog declares its PID in `ROUND33_WATCHDOG`; `check_watchdog` validates it and requires `os.getppid() == pid` after admission, `play()` re-checks each `WATCHDOG_POLL` (1 s), and the `done.json` rename refuses on a lost parent | [round33_watchdog.py:431-433](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_run.py:742-751](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:841-849](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:917-920](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_watchdog_lost_during_admission_prevents_play`, `test_round33_run.py::test_watchdog_tells_the_child_its_caps`, `test_round33_run.py::test_the_driver_stops_when_its_watchdog_dies` | Yes (the old `check_watchdog` knew no PID and the old test reached play) |
| 4 | Binary float subtraction undercharges a resume gap | Yes: `tail_seconds` and every audit/recover clock comparison use exact `Fraction` arithmetic on the logged decimal strings | [round33_watchdog.py:147-150](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_watchdog.py:229-235](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_watchdog.py:381-384](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py) | `test_round33_run.py::test_rounded_recovery_tail_upper_bounds_true_elapsed[1023.100-1024.100-2]` and `[100.003-160.003-61]` | Yes (both: float subtraction returned 1 and 60) |
| 5 | An operator stop skips further cap checks | Yes: cap checks run for `reason in (None, "signal")` through the grace period and strictly at child exit; a breach upgrades the stop to a cap (`capped.json`, exit 3), and the wait keeps waking at the time-cap boundary | [round33_watchdog.py:451-464](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_watchdog.py:476-482](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py) | `test_round33_run.py::test_caps_still_apply_during_watchdog_stop[disk_while_running/disk_at_exit/time]` | Yes (all three: no cap was recorded during shutdown) |
| 6 | Admission omits `passes_agree`; I0 check (i) accepts missing games | Yes, both halves: `BLOCKING_CHECKS` requires `passes_agree` for AO1C and SHAO1C (b2 keeps RR78AO1C's own), and `check_i` takes the roster, fails a missing game in either pass and any game outside it | [round33_run.py:133-136](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_i0.py:429-442](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_i0.py) | `test_round33_run.py::test_admission_refuses_a_failed_passes_agree` (6 params), `test_round33_i0.py::test_i_requires_the_whole_roster_in_both_passes` | Yes (all 7: the old `BLOCKING_CHECKS` omitted the check and the old `check_i` had no roster) |
| 7 | Certification ignores disk samples and accepts an older exit | Yes: `read_ledger` refuses a negative or unparseable `bytes` sample, and certify checks every audited row's bytes against the manifest's `disk_bytes` and requires the producing segment's exit row to be the ledger's last row | [round33_watchdog.py:178-179](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_run.py:1092-1096](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_certify_refuses_an_over_budget_or_invalid_disk_sample[100000001/1.5/-1]`, `test_round33_run.py::test_certify_requires_the_producing_exit_to_be_last` | Yes (all four: the old certify had no disk check and accepted an older exit) |
| 8 | A resumed final write holds two full result files | Yes: after re-verification the driver withdraws the stale `results.json` before writing the new temporary file, so the two full copies never coexist; a resumed merge's new timing fields are the reason | [round33_run.py:971-974](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_lost_watchdog_resume_after_results_write_fits_disk_cap` (asserts `results.json` is absent at the rename and the tree fits the 1.25x cap) | Yes (the old code renamed over the live file) |
| 9 | A clean Mac stop rounds active time down | Yes: every ledger row rounds the cumulative active total UP to the next millisecond (`ceil(Fraction(str(active)) * 1000)`), so a reloaded total is an upper bound; rounding the cumulative total, not the delta, keeps the error bounded by 1 ms overall | [round33_watchdog.py:337-338](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py) | `test_round33_run.py::test_mac_clean_stop_rounds_active_up` | Yes (`:.3f` rounded 900.0004 down to 900.000) |
| 10 | A wall-clock step makes receipt durations wrong | Yes: `wall_seconds` and `finish_seconds` both come from `time.perf_counter()` | [round33_run.py:960-962](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py), [round33_run.py:978-983](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_finish_and_wall_seconds_ignore_backward_wall_clock_step` | Yes (the old code used `time.time()` and wrote a negative duration) |
| 11 | A stop signal after publication bricks the OUT | Yes, both exits from the stop: a child that exits 0 after the signal certifies by its own exit row (the signal note is written only when `rc != 0`), and a child killed by the stop leaves a `note=signal` exit row, which `run`'s receipt gate treats like a lost watchdog: re-verify, withdraw, republish under the new segment | [round33_watchdog.py:478-482](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py), [round33_run.py:944-952](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_run.py) | `test_round33_run.py::test_child_exit_zero_after_stop_and_done_certifies`, `test_round33_run.py::test_sigterm_after_done_can_resume_and_republish`; `test_noop_recert_probe` keeps guarding the no-op restart (it also passed on the old code, as it should) | Yes (both new tests: the old watchdog wrote 143 even for `rc == 0`, and the old `run` refused any receipt whose segment had closed) |
| 12 | A torn first ledger row lets segment 1 start | Yes: the watchdog refuses before spawning a child or writing anything (exit 4, no `OUT.exit`), because a torn first row has no recovery clock to bound a tail | [round33_watchdog.py:400-401](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/round33_watchdog.py) | `test_round33_run.py::test_watchdog_refuses_a_torn_first_ledger_row` | Yes (the old code ran the child and only `audit` refused later) |
| 13 | The archive refusal test writes plain bytes under a `.gz` name | Yes (a test-only defect): the test now writes valid gzip when the part is compressed and matches the actual part file name in the refusal, exercising the inventory-hash refusal on compressed content; the production reader was already correct | [test_round33_step1.py:1407-1423](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/tests/test_round33_step1.py) | `test_round33_step1.py::test_real_inventory_refuses_a_changed_or_moved_part[real]` and `[synthetic-gzip]` | The finding was the old test failing against the real compressed archive; the new test passes against old and new production code alike, as a test-only fix should |

## New findings

**Tier 1: none.** On a normal, uninterrupted run (one segment, exit 0) I traced the full new-code path -
admission (report binding, `recheck`, receipt hashes), play with the pid checks, merge and verify, the
withdraw (a no-op on a first run), the two atomic writes, the exit row, certify - and found no way the new code
changes a result, certifies a wrong result, or refuses a valid run. The new certify checks (disk samples over
every audited row, the producing exit last) and the new admission strictness (`passes_agree` for the shared
arms, `done_sha256`) only refuse outputs that genuinely fail those conditions; an honest I0 batch and an
honest run satisfy them by construction, and the exact-decimal comparisons (`Fraction(repr(derived))`) hold for
the driver's own rounded outputs.

**Tier 2: none.** Probed with the tests below (all pass at the fix head; the first three also fail on the old
code, proving they probe the fix):

- `test_fix5_glm_probes.py::test_a_crash_in_the_withdraw_window_is_fail_closed_and_recovers` - a driver killed
  between the withdrawal and the rename leaves no `results.json`; the stale `done.json` then certifies nothing
  (the old code fail-open here: the stale receipt plus the stale results certified), and one more segment
  rebuilds, republishes and certifies under a ledger whose segments are a lost watchdog, the crash, and the
  successful resume.
- `test_fix5_glm_probes.py::test_a_signal_stopped_segment_with_an_over_cap_sample_never_certifies` - a receipt
  republished after a signal stop cannot certify when any watched segment's disk sample breached the cap,
  even though the producing segment exited 0 with no `capped.json`.
- `test_fix5_glm_probes.py::test_the_persisted_active_total_is_an_upper_bound_at_the_cap_boundary` - a total
  just under a whole-second cap persists rounded up, so a reloaded total never undercounts elapsed time.
- `test_fix5_glm_probes.py::test_the_resume_gate_reopens_only_unclosed_or_signal_stopped_receipts` - a receipt
  whose segment never closed reopens under a later segment; once its segment closes with a plain (non-signal)
  exit row it is final. A `signal`-noted exit row can only be produced by the watchdog itself (`code` is always
  `128 + signalled` there), and a resume re-runs admission, play, verify and both writes in full, so reopening
  gains nothing that a fresh segment's checks do not still have to pass.
- `test_fix5_glm_probes.py::test_the_done_receipt_refuses_a_dead_watchdog` - the pid gate at the `done.json`
  rename refuses a lost watchdog and leaves no receipt or temporary file. This gate pre-existed fix5 (fix4);
  its only tests need the local model file and skip on this machine, so this probe covers it model-free. It
  passes on the old code too, as expected for a pre-existing gate.

Residual limits I checked and judge acceptable (each needs a deliberate hand edit, or is disclosed):

- A coordinated rewrite of a priced receipt **and** its report (including the report's own `done_sha256`)
  before any manifest exists admits an arbitrary price. Inherent to any local-only check (the Gemini review
  said as much), disclosed in `fix5_report.md`, and closed operationally by logging the report's sha256 before
  any manifest is created. Tier 3 by the severity rules.
- A receipt whose producing segment exited nonzero without a signal (for example an OOM kill after the rename)
  stays final and un-certifiable. Deliberate: `run`'s docstring says only an unclosed or signal-stopped receipt
  reopens, which is A1's conservative recovery (the blind review's bricking finding was about the documented
  operator stop, which is fixed).
- `results.json` and `results.json.gz` coexisting is not refused the way the two checkpoint forms are. Only
  `finalize_panel` writes the `.gz`, on a finished OUT that `run` refuses to touch, so both forms need hand
  action; certify then prefers the plain file, whose bytes the receipt binds. Not worth a finding.
- Pre-existing, unchanged by fix5: an I0 priced output resumed after its unwatched driver was killed records
  `worker_seconds: 0.0` over the cached games, and `i0_measure` refuses it (`worker_seconds` < the games' own
  seconds). That fails closed - the batch stops or the arm errors rather than pricing from nothing - and a
  fresh OUT reprices cleanly. Not a defect; noted so the campaign knows a crashed I0 batch needs a fresh OUT
  for its priced passes, not a resume.

## The frozen parts stay unchanged

`git diff 19808e5ca 7d01d02c9 --stat` touches only the three driver scripts, their tests and notes. Unchanged:
`round33_step1.py` (the allocation and its hash, the gates, `I0_SHA256`, the C2-O inventory pin and reader),
`rust_scripted_shop.py` (the arms: `SHAO1C`, `RAO1C`, `RR78AO1C` all keep `ao=True` with `ao_antes=ANTES_AO1`,
[lines 162-164](/home/lostcase/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775/scripts/rust_scripted_shop.py)), `round33_shadow.py`, `replacement_rule.py`,
`tests/test_ao_rule.py`, and the committed I0 list. Inside `round33_run.py` the frozen values
(`MAC_TIME_CAP`, `A_DISK_CAP`, `DISK_MARGIN`, `MODEL_PINS`, `HOST_PINS`, `ALLOCATION_SHA256`, `PINNED_MAC_RATE`)
are untouched; the only constant changed is `BLOCKING_CHECKS`, the finding-6 fix, a strictness addition that
matches Interface v2 E and the build design's fix5 section. `tests/test_ao_rule.py`: **13 passed** at this
head.

## Verification record

- Fix head: `taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_round33_run.py
  tests/test_round33_i0.py tests/test_round33_step1.py tests/test_round33_shadow.py tests/test_ao_rule.py`
  -> **375 passed, 5 skipped, 0 failed** (344 s; the five skips need
  `runs/jackdaw_0.2.3+scoreapi.597d831/shop26c2p1_s1/final.zip`, absent in this worktree). This matches the
  fixer's reported count exactly.
- Old code (19808e5ca scripts, final tests): the 13 findings' regression tests -> **28 failed, 3 passed**.
  The three passes are exactly the expected ones: `test_noop_recert_probe` (a guard both codes must satisfy)
  and finding 13's two cases (test-only fix; the production reader was already right).
- My probes: `notes/decisions/rust_port/advisor/round33_fix5_glm_tests/test_fix5_glm_probes.py` -> **5 passed**
  at the fix head; 4 of 5 fail on the old code.
- The throwaway old-code worktree was created outside this checkout (a scratch detached worktree, since
  removed with `git worktree remove --force` and pruned); this worktree's tracked files were never modified,
  and nothing was committed or pushed.
