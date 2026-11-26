VERDICT: FIX

Reviewed head: `9947fa2ca56e11610015cc794c2fd5b71fa52134` (checked out detached).
Existing Round 33 test suite (`tests/test_round33_*.py`): 332 passed, 5 skipped, 1 failed (see Finding 8).
Reproducing tests: [test_findings.py](/tmp/r33_blind/test_findings.py) (7 passed in 4.55 s, zero 939xxx games played).

## Findings

1. **Disk-cap breach during a `SIGTERM` grace period is not capped, and `certify` never checks the disk cap.**
   - **Severity:** BLOCKING (lets a run exceed its disk budget without `capped.json` being recorded, and certifies a run whose ledger records a disk-cap breach).
   - **File and line:** [round33_watchdog.py:451-466](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_watchdog.py:451-466), [round33_run.py:1058-1068](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:1058-1068).
   - **Mechanism:** Once a stop signal sets `reason = "signal"` in `Watchdog.run`, the guard `if reason is None` skips `self.over(size, ...)` on every remaining grace-period tick and at child exit, so a disk-cap breach is logged in `active_time.tsv` without writing `capped.json` and exits 143 instead of 3. Because `round33_run.certify` checks only `time_seconds` and never checks `man["caps"]["disk_bytes"]` against the ledger's `bytes` column, a subsequent resume after the transient file disappears certifies the run despite the recorded disk-cap breach.
   - **Reproducing test:** `test_f1_disk_cap_exceeded_during_sigterm_grace_not_capped_and_certifies` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.

2. **Resuming after a lost watchdog during finalization spikes disk use to ~1.4x–1.5x and wrongly caps runs under the 1.25x disk cap.**
   - **Severity:** BLOCKING (wrongly caps and leaves unresolved a valid run on its documented lost-watchdog finalization recovery path).
   - **File and line:** [round33_run.py:892-908](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:892-908), [round33_run.py:956-957](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:956-957), [round33_watchdog.py:75-87](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_watchdog.py:75-87).
   - **Mechanism:** When a watchdog is lost after `results.json` is written, the resumed segment re-runs `write_atomic(out, "results.json", text)`, which writes and fsyncs `results.json.tmp` alongside the existing `results.json` before replacing it. Because `results.json` is ~40–50% of `ckpt + results.json`, `tree_bytes(out)` temporarily jumps to ~1.4–1.5x steady-state size, exceeding the 1.25x disk cap for (b1) and (b2) (and potentially (a)'s 0.5 GB cap) and causing any watchdog tick during the write/fsync to write `capped.json` and exit 3.
   - **Reproducing test:** `test_f2_lost_watchdog_finalization_resume_caps_on_results_tmp_spike` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.

3. **A normal `SIGTERM` stop arriving around the `done.json` write permanently bricks an admitted run.**
   - **Severity:** BLOCKING (wrongly leaves unresolved a valid, uncapped run after the documented stop-and-resume flow).
   - **File and line:** [round33_watchdog.py:451-470](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_watchdog.py:451-470), [round33_run.py:930-938](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:930-938), [round33_run.py:969-971](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:969-971).
   - **Mechanism:** If an operator `SIGTERM` hits the watchdog after `done.json` is renamed into place (during post-done printing or Python/PyTorch teardown, or right before exit 0 when `reason == "signal"` overrides `rc == 0`), the watchdog logs an `exit` row with `code = 143` for that segment. Certification then refuses (`code != "0"`), resuming under a new watchdog is refused by `round33_run.run` (because `done.json`'s segment already has an `exit` row), and relaunching in a new `OUT` is refused by `round33_launches.tsv`.
   - **Reproducing test:** `test_f3_sigterm_around_done_json_permanently_bricks_run` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.

4. **`i0_derived` compares raw commit SHA (`man["git"] == rep["git_head"]`) instead of git trees, breaking A1.1 tree-based head binding.**
   - **Severity:** BLOCKING (wrongly refuses admitted evidence runs when a non-code commit lands during I0).
   - **File and line:** [round33_run.py:398-401](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:398-401) (contrast [round33_i0.py:695](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_i0.py:695), [round33_i0.py:743-744](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_i0.py:743-744), [round33_run.py:440](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:440), [round33_run.py:585](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:585)).
   - **Mechanism:** Under A1.1 and `build_design.md` ("Head bound by tree"), `round33_i0.run_i0` checks `git_trees()` across the batch so a notes or campaign-log commit mid-I0 still yields a passing clean-tree report at the newer `HEAD`. However, `round33_run.i0_derived` compares raw `man["git"]` against `rep["git_head"]` (and never checks `man["trees"]`), so admission refuses every evidence run when an earlier arm's priced manifest recorded the pre-log commit with identical `scripts/`, `native/`, and `tests/` trees.
   - **Reproducing test:** `test_f4_i0_derived_refuses_non_code_commit_during_i0` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C, I0.

5. **Admission (`i0_price`) omits `passes_agree` for `AO1C` and `SHAO1C`, and `check_i` does not verify roster completeness across both passes.**
   - **Severity:** BLOCKING (can admit evidence runs from an I0 folder whose recomputed gating `passes_agree` check fails).
   - **File and line:** [round33_run.py:132-134](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:132-134), [round33_run.py:463-475](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_run.py:463-475), [round33_i0.py:427-437](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_i0.py:427-437), [round33_i0.py:591-599](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_i0.py:591-599).
   - **Mechanism:** `round33_i0.arm_checks` computes `passes_agree` as a gating check for all four arms, but `round33_run.BLOCKING_CHECKS` checks only `("i",)` for `AO1C` and `("ii",)` for `SHAO1C`. Because `check_ii` never reads `SHAO1C`'s priced output and `check_i` never checks that all roster games exist in `AO1C`'s trace checkpoints, `i0_price` admits all three evidence runs even when `round33_i0.recheck` recomputes `passes_agree=False` for `SHAO1C` or `AO1C`.
   - **Reproducing test:** `test_f5_admission_ignores_failing_passes_agree_for_shao1c_and_ao1c` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C, I0.

6. **`tail_seconds` uses binary float subtraction and can undercharge an exact-integer decimal resume gap by up to 1 ms.**
   - **Severity:** Non-blocking.
   - **File and line:** [round33_watchdog.py:145-148](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_watchdog.py:145-148).
   - **Mechanism:** `math.floor(float(now_clock) - float(last_clock)) + 1` evaluates `"160.003" - "100.003"` as `59.999999999999986` in IEEE-754 float and returns `60` instead of `61`, which undercharges a true elapsed interval up to `60.000999` s by under 1 ms. Using `Fraction(now_clock) - Fraction(last_clock)` makes the upper bound exact.
   - **Reproducing test:** `test_f6_tail_seconds_float_undercharges_integer_decimal_gap` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.

7. **`Watchdog.run` does not refuse up front when segment 1's first ledger line is torn (`led.last is None and led.torn`).**
   - **Severity:** Non-blocking.
   - **File and line:** [round33_watchdog.py:392-424](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/scripts/round33_watchdog.py:392-424).
   - **Mechanism:** If a crash tears the initial `spawn` row before any complete row exists, `read_ledger` returns `Ledger(0, 0.0, None, torn=True, rows=[])` and `Watchdog.run` starts segment 1 anyway because it checks only `led.last is not None`. The child runs to completion and registers the launch, but `audit()` and `certify()` later refuse the ledger because the torn line is followed by `spawn` rather than `crash_tail`.
   - **Reproducing test:** `test_f7_torn_first_ledger_row_runs_to_completion_then_fails_certify` in [test_findings.py](/tmp/r33_blind/test_findings.py).
   - **Arms affected:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.

8. **Existing test `test_real_inventory_refuses_a_changed_or_moved_part` fails against the compressed `.jsonl.gz` archive.**
   - **Severity:** Non-blocking (test bug only; production archive reader handles `.jsonl.gz`).
   - **File and line:** [test_round33_step1.py:1414-1417](/home/lostcase/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5/tests/test_round33_step1.py:1414-1417).
   - **Mechanism:** The test writes uncompressed bytes under `src[0].name`, which is `.jsonl.gz` on disk, raising `gzip.BadGzipFile` instead of `SystemExit` matching `part0of8\.jsonl: sha256`.
   - **Reproducing test:** `~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider tests/test_round33_step1.py -k test_real_inventory_refuses_a_changed_or_moved_part`.
   - **Arms affected:** I0 / (a) / (b1) / (b2) test suite only.

## Areas checked and found sound

- **Frozen allocations, model pins, host pins, and I0 list hashes:** `ALLOCATION_SHA256`, `I0_SHA256`, `INVENTORY_SHA256`, `MODEL_PINS`, `SLOT1`, and `HOST_PINS` match across `round33_step1.py`, `round33_run.py`, and the frozen plan.
- **C2-O archive authentication:** `iter_copy` pins the Stage C inventory hash, enforces exact part-set membership per copy, refuses dual `.jsonl`/`.jsonl.gz` forms, hashes decompressed bytes once, and parses from those same hashed bytes.
- **Gate 1, Gate 2, Gate 3, and conflict arithmetic:** `classify`, `could_hide_positive`, `fully_scored_negative`, `check_r33_row`, `gates_12`, `gate3`, `within_lineage`, and `conflict` match prereg section 6, Q1/Q2, and Interface v2 C (exact `Fraction` math on Gate 3 and the conflict line, `current_mean > 0` for `U`, strict confirmed negatives for `N`, `N` never borrowing from `U`).
- **Identity comparators and prefix cuts (I1–I4):** `compare`, `first_scripted_row`, `a_first_pass`, `b1_first_trade`, `i3`, and `validity` match prereg section 4 and bind cuts to `events_before`, `visit`, `blinds_done`, and exact frozen rosters.
- **Verdict and gate binding:** `identity_verdict`, `i3_verdict`, `verdict_problems`, and `gates` bind every verdict to `round33_run.certify`'s `ckpt_set_sha256`, the frozen roster hash, and `archive_sha256`, refusing uncertified or mismatched outputs.
- **Shadow hook and Round 33 arms:** `SHAO1C`, `RAO1C`, and `RR78AO1C` all keep `ao=True` (`ANTES_AO1`) and pass `test_ao_rule.py`; `round33_shadow.shadow_exit` shares `replacement_rule.decide` with (b1), enforces live policy-mask equality, rebuilt post-sale base/policy mask assertions, and RNG/game isolation.
- **I0 trace marking and rebuild check:** `RuleMarks` tracks live `fire`/`fire_rr` trace indices cleanly, `check_iii` binds the first mark to `first_scripted_row`, `check_iv` verifies every executed R/RR swap via `sale_reaches_buy`, and `RR78AO1C` failures isolate to (b2) only.
- **Linux eligibility and cap conversion math:** `i0_envelope` enforces the Mac fit formula (with final write), floors the converted Linux cap, enforces the Linux fit formula under the floored cap, restricts the pinned fallback reference to (a) only, and requires `W <= games` and `chunks >= W`.
- **Launch registry concurrency and watchdog locking:** `register` holds a single `fcntl` lock across read and append; `Watchdog.run` holds an exclusive lock on `OUT/watchdog.lock` and refuses before writing anything if another watchdog runs, a child group is alive, or the last exit code is 0.
