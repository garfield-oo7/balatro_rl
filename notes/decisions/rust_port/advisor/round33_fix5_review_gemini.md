VERDICT: FIX

Reviewed detached HEAD `7d01d02c961c7dc3c0bc75a180d39a94995f9e3d` (`origin/r33-fix5`, commits `cf3712267..7d01d02c9` over `19808e5ca`). No tracked files were modified; at most 2 CPU cores (`taskset -c 0-1`) were used; zero frozen `939xxx` deals were played.

**Summary:** 12 of the 13 findings are fixed cleanly and completely, with **zero Tier 1 defects** (a normal, uninterrupted 1-segment run is unaffected and all frozen parts remain intact). Finding 11 is **incomplete** and leaves **1 Tier 2 defect**: when a stop signal hits both the watchdog and the child simultaneously before the watchdog's tick expires (as Linux's `systemctl --user stop` does by default under `KillMode=control-group`), the watchdog omits `note=signal` and permanently bricks the run. Fix is a 1-line edit in [round33_watchdog.py:465](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:465).

---

## 1. Per-finding assessment (13 findings)

| # | Finding | Fixed? | Proving test(s) | Fails on `19808e5ca`? |
|---|---|---|---|---|
| 1 | Notes-only commit during I0 blocks admission | **Yes** — `i0_derived` matches `man.get("trees")` against `git_trees(rep["git_head"])` ([round33_run.py:405](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:405), [round33_run.py:444](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:444)) | `test_notes_commit_during_i0_preserves_admission` (parametrized over `a`, `b1`, `b2`) | **Yes** (`19808e5ca` compared `man["git"] == rep["git_head"]`, refusing `after = "f" * 40`) |
| 2 | Receipt timing (`finish_seconds`, `worker_seconds`) can alter I0 price | **Yes** — `_certify` hashes the exact `done.json` bytes it parses; `round33_i0` records `done_sha256` per arm; `i0_derived` verifies it and `manifest.json` pins `i0_done_sha256` for local and Mac reports ([round33_i0.py:91](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_i0.py:91), [round33_run.py:412](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:412), [round33_run.py:621](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:621), [round33_run.py:1049](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:1049)). Note: as documented in `fix5_report.md`, a coordinated rewrite of both `done.json` and `i0_report.json` *before* `i0_report.json`'s sha256 is externally logged or pinned in `manifest.json` cannot be detected locally. | `test_i0_price_cannot_be_changed_by_editing_receipt` (`finish`, `worker`), `test_the_manifest_pins_the_priced_outputs`, `test_extension_games_are_priced_and_the_report_binds_each_roster` | **Yes** (`19808e5ca` had no `done_sha256` / `i0_done_sha256` checks and admitted the edited receipt) |
| 3 | Watchdog lost during admission leaves play unwatched | **Yes** — watchdog passes `"pid": os.getpid()` in `ROUND33_WATCHDOG` ([round33_watchdog.py:433](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:433)); `check_watchdog` validates `pid` and `os.getppid() == pid` right after `admit()` and before `register(..., launch=True)` / `play()`; `play()` checks before spawning the pool and on every poll tick; `write_atomic(..., "done.json", ..., watchdog_pid)` checks before rename ([round33_run.py:742-751](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:742-751), [round33_run.py:841-851](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:841-851), [round33_run.py:954](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:954)) | `test_watchdog_lost_during_admission_prevents_play`, `test_watchdog_tells_the_child_its_caps`, `test_the_driver_stops_when_its_watchdog_dies` | **Yes** (`19808e5ca` rejected `"pid"` with a different error in `check_watchdog`, did not pass `"pid"` in `ROUND33_WATCHDOG`, and sampled `os.getppid()` only after `admit()`) |
| 4 | Binary float subtraction undercharges a rounded resume gap | **Yes** — `tail_seconds`, `recover`, and `audit` now use exact `fractions.Fraction` arithmetic on logged decimal clock strings ([round33_watchdog.py:150](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:150), [round33_watchdog.py:229-233](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:229-233), [round33_watchdog.py:381](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:381)) | `test_rounded_recovery_tail_upper_bounds_true_elapsed` (`1023.100 -> 1024.100 == 2`, `100.003 -> 160.003 == 61`) | **Yes** (`19808e5ca` returned `1` and `60`) |
| 5 | Operator stop skips further time/disk cap checks | **Yes** — cap checks and time-cap wakeups continue while `reason in (None, "signal")` including on child exit (`strict=rc is not None`), upgrading `reason` to `"time"` or `"disk"` and writing `capped.json` without resetting `deadline` ([round33_watchdog.py:451-473](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:451-473)) | `test_caps_still_apply_during_watchdog_stop` (`disk_while_running`, `disk_at_exit`, `time`) | **Yes** (`19808e5ca` skipped `self.over(...)` once `reason == "signal"` and exited `143` instead of `3`) |
| 6 | Admission omits `passes_agree` for `AO1C`/`SHAO1C`, and `check_i` accepts missing roster games | **Yes** — `BLOCKING_CHECKS` now requires `passes_agree` for `AO1C`, `SHAO1C`, and `RAO1C` ([round33_run.py:133-134](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:133-134)); `check_i` requires the exact `AO1C` roster in both passes (`present(keys, *lines)` and `k not in roster`) ([round33_i0.py:429-442](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_i0.py:429-442)) | `test_admission_refuses_a_failed_passes_agree` (all 3 kinds x `AO1C`/`SHAO1C`), `test_i_requires_the_whole_roster_in_both_passes` | **Yes** (`19808e5ca` admitted failing `passes_agree` for `AO1C`/`SHAO1C` and passed `check_i` with missing games) |
| 7 | `certify` ignores ledger disk samples and accepts a non-final producing exit | **Yes** — `read_ledger` parses `int(row["bytes"]) >= 0` ([round33_watchdog.py:178-179](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:178-179)); `_certify` requires `ends == [last]`, `type(disk_cap) is int`, `all(int(r["bytes"]) <= disk_cap)`, and exact `Fraction(last["active"]) <= time_cap` ([round33_run.py:1091-1096](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:1091-1096)) | `test_certify_refuses_an_over_budget_or_invalid_disk_sample` (`100000001`, `1.5`, `-1`), `test_certify_requires_the_producing_exit_to_be_last` | **Yes** (`19808e5ca` never checked `bytes` and checked `len(ends) == 1` instead of `ends == [last]`) |
| 8 | Resumed final write holds two full `results.json` copies (~1.5x disk > 1.25x cap) | **Yes** — after `verify()` passes, `(out / "results.json").unlink(missing_ok=True)` withdraws stale uncertified results before `write_atomic(out, "results.json", text)` ([round33_run.py:973-974](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:973-974)), and `_certify` raises `SystemExit` cleanly if `results.json` is absent ([round33_run.py:1062-1070](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:1062-1070)) | `test_lost_watchdog_resume_after_results_write_fits_disk_cap` | **Yes** (`19808e5ca` kept `results.json` on disk during `results.json.tmp` write, failing both `not dst.exists()` and `tree_bytes(out) <= disk_cap`) |
| 9 | Clean Mac stop rounds `active` down to `:.3f` (up to 0.5 ms loss per segment) | **Yes** — `Watchdog.write` rounds `s.active` up to the next millisecond via `math.ceil(Fraction(str(s.active)) * 1000)` ([round33_watchdog.py:337-338](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:337-338)); since `time_cap` is an integer in `certify`, an uncapped `s.active <= time_cap` can never round above `time_cap` | `test_mac_clean_stop_rounds_active_up` | **Yes** (`19808e5ca` wrote `900.000`, so `900.000 + 899.9999 <= 1800.0`) |
| 10 | `finish_seconds` and `wall_seconds` use wall-clock `time.time()` | **Yes** — both now use `time.perf_counter()` ([round33_run.py:960-983](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:960-983)); grace deadline in watchdog also moved to `time.monotonic()` ([round33_watchdog.py:450-472](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:450-472)) | `test_finish_and_wall_seconds_ignore_backward_wall_clock_step` | **Yes** (`19808e5ca` computed `(4.0, -1.0)` instead of `(7.0, 2.0)`) |
| 11 | `SIGTERM` arriving around `done.json` permanently bricks an admitted run | **Incomplete (Tier 2 bug)** — works when `SIGTERM` hits only the watchdog and either the child exits `0` or the watchdog's tick fires while `rc is None` (`note=signal` logged, resume republishes under segment 2, `test_noop_recert_probe` still refused). **Fails** when `SIGTERM` reaches both watchdog and child before the watchdog's `proc.wait` tick expires (see Tier 2 finding below). | `test_child_exit_zero_after_stop_and_done_certifies`, `test_sigterm_after_done_can_resume_and_republish`, `test_noop_recert_probe` (existing pass); **fails** new `test_cgroup_sigterm_after_done_can_resume_and_republish` | **Yes** (`19808e5ca` returned `143` on `rc == 0` after stop and refused resume on any `done.json` whose segment had an exit row) |
| 12 | Torn first ledger row allows segment 1 to spawn | **Yes** — `Watchdog.run` refuses before touching `OUT` or `OUT.exit` when `led.last is None and led.torn` ([round33_watchdog.py:400-401](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:400-401)) | `test_watchdog_refuses_a_torn_first_ledger_row` | **Yes** (`19808e5ca` spawned the child and exited `0` instead of `4`) |
| 13 | Archive refusal test writes uncompressed bytes under `.jsonl.gz` | **Yes** — compresses truncated bytes when `src[0].suffix == ".gz"`, matches `src[0].name`, and tests both real and synthetic gzip archives ([test_round33_step1.py:1407-1419](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/tests/test_round33_step1.py:1407-1419)) | `test_real_inventory_refuses_a_changed_or_moved_part` (`real`, `synthetic-gzip`) | **Yes** (`19808e5ca` raised `gzip.BadGzipFile` on the compressed archive) |

---

## 2. New findings by tier

### Tier 1
None. On a normal, uninterrupted single-segment run (exit 0, no stop signal, no crash, no commit during I0, no hand edits), none of the changes introduce a wrong result, certify a wrong result, or wrongly refuse a valid run.

### Tier 2

#### T2-1: Simultaneous/cgroup `SIGTERM` to watchdog and child after `done.json` omits `note=signal` and permanently bricks the run
- **Where:** [round33_watchdog.py:465](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:465) (interacts with [round33_watchdog.py:478](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:478) and [round33_run.py:944-949](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_run.py:944-949)).
- **Mechanism:** On Linux, evidence runs launch as systemd user units (`step1_prereg.md` section 8). Under systemd's default `KillMode=control-group`, `systemctl --user stop` delivers `SIGTERM` simultaneously to both `round33_watchdog.py` and its child `round33_run.py` (the child's `start_new_session=True` creates a new session, not a new cgroup). The same occurs with any stop that signals both processes while the watchdog is inside `proc.wait(timeout=10.0)` (because the watchdog's signal handler only sets `self.signalled`, PEP 475 retries sleeps inside `proc.wait` until `wait` expires or the child exits).
  If `done.json` has already been renamed into place (driver in post-done printing or Python/PyTorch teardown):
  1. Watchdog records `self.signalled = 15`.
  2. Child dies immediately from `SIGTERM`, so `proc.wait` returns `rc = -15` (`rc is not None`).
  3. Line 465 checks `elif reason is None and self.signalled and rc is None:` — which is **False** because `rc` is `-15`, not `None`.
  4. `reason` stays `None`, so line 478 (`elif reason == "signal" and rc != 0:`) is **False**; line 481-482 logs the `exit` row with `code=143` and `note=""`.
  5. `certify(out)` refuses (`last["code"] != "0"`).
  6. Resuming under a new watchdog is refused by `round33_run.run` at line 947 (`r["event"] == "exit" and r["segment"] == str(seg) and r["note"] != "signal"`).
  7. Launching a fresh `OUT` for the same evidence kind is refused by `round33_launches.tsv`.
  The valid, uncapped run is permanently bricked.
- **Proving test:** `test_cgroup_sigterm_after_done_can_resume_and_republish` in [test_round33_fix5_review.py](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/notes/decisions/rust_port/advisor/round33_fix5_gemini_tests/test_round33_fix5_review.py) (fails on `7d01d02c9`: segment 1 logs `code=143, note=''` and segment 2 exits `1` refusing to reopen `done.json`).
- **Smallest fix:** At [round33_watchdog.py:465](/home/lostcase/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86/scripts/round33_watchdog.py:465), change:
  ```python
  elif reason is None and self.signalled and rc is None:
  ```
  to:
  ```python
  elif reason is None and self.signalled:
  ```
  Check of all branches after this 1-line change:
  - Cap breach on exit (`self.over(size, strict=True)` at line 462) runs first and still takes precedence (`code = 3, note = ""`).
  - Child exits `0` during a watchdog stop: `reason` becomes `"signal"`, line 467 (`if reason is not None and rc is None:`) does not signal anything, line 478 (`reason == "signal" and rc != 0`) is False, so line 481 logs `code = 0, note = ""` and the run certifies.
  - Child killed nonzero during a watchdog/cgroup stop: line 478 logs `code = 128 + sig, note = "signal"`, so resume re-verifies and republishes cleanly under the next segment.
  - Child fails nonzero with no watchdog stop (`self.signalled == 0`, e.g. `test_noop_recert_probe`): `reason` remains `None`, `note = ""`, and both certification and resume remain refused.

### Tier 3
None.

---

## 3. Frozen parts check

Verified against `19808e5ca` and `step1_prereg.md` v3 + `amendment_a1.md`:
- **Untouched files:** `git diff 19808e5ca 7d01d02c9` has zero diff in `scripts/round33_step1.py`, `scripts/rust_scripted_shop.py`, `scripts/round33_shadow.py`, `scripts/replacement_rule.py`, `notes/decisions/rust_port/round33/i0_list.tsv`, and `tests/test_ao_rule.py`.
- **Gates:** `GATE1_P=180`, `GATE1_FIT=30`, `GATE1_PROBE=15`, `GATE1_NEG=15`, `GATE2_P=264`, `GATE3_MIN=Fraction(6, 25)`, `CONFLICT_D=Fraction(317, 1000)` unchanged.
- **Allocation & I0 list:** `ALLOCATION_SHA256 == ALLOC_SHA256 == 2470e6fe4ddd0a4cf9fdbdb670fb0138e7bb330a12a85e72dfd03169df59e809`; `notes/decisions/rust_port/round33/i0_list.tsv` sha256 `60364ca0d2e70ac20d0484620e92e46004be78e2be2f4434e3250b56b517816f` unchanged.
- **Arms:** `AO1C`, `SHAO1C`, `RAO1C`, `RR78AO1C` all keep `ao=True` (`ANTES_AO1`); `tests/test_ao_rule.py` passes.
- **Caps & pins:** `MAC_TIME_CAP == {"a": 1800, "b1": 9000, "b2": 5400}`, `A_DISK_CAP == 500_000_000`, `DISK_MARGIN == Fraction(5, 4)`, `PINNED_MAC_RATE == {"a": Fraction(11, 7)}`, `HOST_PINS` and all 15 `MODEL_PINS` (`== S.PINS`) unchanged.

---

## 4. Test runs

Executed with `taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest` (no `939xxx` games played):
- `tests/test_round33_run.py tests/test_round33_i0.py tests/test_round33_step1.py tests/test_ao_rule.py`: **355 passed, 5 skipped, 0 failed** (the 5 skips require the absent local model `shop26c2p1_s1/final.zip`).
- `tests/test_round33_shadow.py`: **20 passed, 0 failed**.
- Combined existing suite (`tests/test_round33_*.py tests/test_ao_rule.py`): **375 passed, 5 skipped, 0 failed**.
- New review probe (`notes/decisions/rust_port/advisor/round33_fix5_gemini_tests/test_round33_fix5_review.py`): **1 failed** (`test_cgroup_sigterm_after_done_can_resume_and_republish`, proving Tier 2 finding T2-1).
