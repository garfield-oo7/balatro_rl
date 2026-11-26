VERDICT: FIX — Recommend Option (A)

Reviewed head: `9947fa2ca56e11610015cc794c2fd5b71fa52134` (checked out and confirmed clean in this worktree; no tracked files modified, no 939xxx games played, at most 2 CPU cores used).

Existing suite (`tests/test_round33_*.py` and `tests/test_ao_rule.py`): 345 passed, 5 skipped (local model path), 1 test-only failure (`test_real_inventory_refuses_a_changed_or_moved_part` writes uncompressed bytes to a `.jsonl.gz` filename because the local C2-O archive is now gzipped). All 7 probes in Sol r4's suite reproduced on this head (`/tmp/test_sol_r4_check.py`). Five additional defects reproduced in [test_round33_review_gemini.py](/tmp/test_round33_review_gemini.py).

---

## 1. Assessment of the previous reviewer's five findings

### Finding 1 — Notes-only commit during I0 blocks launch
- **Real:** Yes.
- **Severity under A1.1:** **BLOCKING** (refuses runs that v3 + A1.1 admit).
- **Where:** [round33_i0.py:743-744](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_i0.py:743), [round33_run.py:398-401](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:398).
- **Affected arms:** I0, (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_notes_commit_during_i0_preserves_admission` in `/tmp/test_sol_r4_check.py` (failed for `a`, `b1`, `b2`).
- **Mechanism:** `run_i0` checks `git_trees()` unchanged and records `git_head` at the end of the batch. `i0_derived` then compares each priced manifest's exact commit `man["git"]` against `rep["git_head"]` instead of comparing git trees. A notes-only commit made during I0 passes I0, then fails admission for every arm.
- **Smallest correct fix:** In [round33_run.py:398-399](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:398), compare `man["trees"]` against `git_trees(rep["git_head"])` instead of `man["git"]` against `rep["git_head"]`.

### Finding 2 — I0 admission accepts an edited `finish_seconds` in `done.json` + `i0_report.json`
- **Real:** Yes (and the same applies to `worker_seconds` overhead above `in_game` seconds).
- **Severity under A1.1:** **BLOCKING** under r3 property 3 / tamper-evidence (can admit an arm whose final-write time fails the cap if both `done.json` and `i0_report.json` are edited to agree). **Non-blocking** under an honest-operator model (an unmodified I0 run writes matching measured values).
- **Where:** [round33_run.py:380-383](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:380), [round33_run.py:1052-1057](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:1052).
- **Affected arms:** I0, (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_i0_final_write_price_cannot_be_changed_by_editing_receipt` in `/tmp/test_sol_r4_check.py` (failed).
- **Mechanism:** `finish_seconds` cannot be derived from checkpoint or result bytes. `certify` binds `ckpt/` and `results.json`, not `done.json` itself, and `i0_report.json` does not pin `done.json`'s sha256. Note: no pure local code check can defeat a coordinated rewrite of *all* local I0 files without an external pin (a logged sha256).
- **Smallest correct fix:** Record `done_sha256` per arm in `i0_report.json` ([round33_i0.py:758](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_i0.py:758)), verify it in `i0_derived` ([round33_run.py:396](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:396)) and pin `i0_done_sha256` in `manifest.json`, and log the sha256 of `i0_report.json` and each priced `done.json` before creating any manifest.

### Finding 3 — Watchdog lost during admission leaves play unwatched
- **Real:** Yes.
- **Severity under A1.1:** **BLOCKING** (lets play run unwatched without live time or disk enforcement).
- **Where:** [round33_run.py:939-943](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:939), [round33_run.py:828-838](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:828), [round33_watchdog.py:421-422](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:421).
- **Affected arms:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_watchdog_lost_during_admission_prevents_play` in `/tmp/test_sol_r4_check.py` (failed).
- **Mechanism:** `admit()` takes several seconds (hashing 15 models and running `recheck`). `run()` and `play()` sample `os.getppid()` only *after* `admit()`. If the watchdog dies during startup or `admit()`, the driver is reparented to PID 1 (or the subreaper), treats that PID as the watchdog, and plays unwatched. (Note: `certify` still rejects that segment because the ledger has no `exit` row, so it cannot silently certify in 1 segment.)
- **Smallest correct fix:** Put `"pid": os.getpid()` into `ROUND33_WATCHDOG` in [round33_watchdog.py:421](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:421). Validate `"pid"` and require `os.getppid() == w["pid"]` in `check_watchdog` ([round33_run.py:733-738](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:733)), and pass `w["pid"]` into `play()` and `write_atomic(..., "done.json")`.

### Finding 4 — Rounded crash-tail charge can fall below true elapsed time
- **Real:** Yes.
- **Severity under A1.1:** **BLOCKING** (violates A1's crash-recovery upper bound; can undercount a resume gap by up to ~1 ms at an integer-second boundary).
- **Where:** [round33_watchdog.py:145-148](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:145).
- **Affected arms:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_rounded_recovery_tail_upper_bounds_true_elapsed` in `/tmp/test_sol_r4_check.py` (failed: charged `1` s for `1.0008` s).
- **Mechanism:** `float("1024.100") - float("1023.100")` evaluates to `0.9999999999998863` in binary floating point, so `math.floor(...) + 1` returns `1` instead of `2`.
- **Smallest correct fix:** Compute the difference with `decimal.Decimal`: `return math.floor(Decimal(now_clock) - Decimal(last_clock)) + 1` in [round33_watchdog.py:148](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:148) (and compare clocks with `Decimal` at lines 225, 229, 373).

### Finding 5 — Disk (or time) overrun during watchdog signal shutdown does not cap and can certify after resume
- **Real:** Yes.
- **Severity under A1.1:** **BLOCKING** (certifies a run whose earlier segment exceeded its disk cap).
- **Where:** [round33_watchdog.py:451-466](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:451).
- **Affected arms:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_disk_budget_still_applies_during_watchdog_stop` in `/tmp/test_sol_r4_check.py` (failed).
- **Mechanism:** Once a signal sets `reason = "signal"`, `if reason is None and ...` skips `self.over(...)` on every remaining shutdown tick and on child exit. If disk exceeds `disk_cap` during shutdown, the watchdog writes no `capped.json` and exits `128 + sig`. After the temporary file disappears, a resumed segment exits 0 and certifies.
- **Smallest correct fix:** Keep checking `self.over(size, strict=rc is not None)` while `reason in (None, "signal")` in [round33_watchdog.py:451-461](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:451), upgrading `reason` to `"time"` or `"disk"`, calling `self.cap(r, size)` without resetting `deadline`, and changing `elif deadline is not None` to `if deadline is not None`. Also enforce the disk cap in `certify` (New Finding 7 below).

---

## 2. New defects found in this review

### Finding 6 — `BLOCKING_CHECKS` omits `passes_agree` for `SHAO1C` and `AO1C`
- **Severity under A1.1:** **BLOCKING** (admission gap under r3 property 3: `SHAO1C`'s priced output is never checked against `SHAO1C`'s verified trace output or C2-O by `i0_price`).
- **Where:** [round33_run.py:132-134](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:132), [round33_run.py:464-471](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:464).
- **Affected arms:** I0, (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_shao1c_passes_agree_failure_ignored_by_admission` in [test_round33_review_gemini.py:19](/tmp/test_round33_review_gemini.py:19) (failed for `a`, `b1`, `b2`).
- **Mechanism:** `round33_i0.arm_checks` and `recheck` compute `passes_agree` for all four arms. `BLOCKING_CHECKS` lists `passes_agree` only for `RAO1C` (and `RR78AO1C` in `KIND_CHECKS["b2"]`), omitting it for `SHAO1C` and `AO1C`. Because `check_ii` inspects only `SHAO1C`'s *trace* pass, `i0_price` never verifies that `OUT/SHAO1C` (the priced pass that sets `(a)`'s price and bytes) agrees with `OUT/trace/SHAO1C`, even when `recheck()` returns `passes_agree: {"pass": False}`. (An honest `run_i0` does fail on `SHAO1C` `passes_agree` at [round33_i0.py:741](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_i0.py:741); the gap is in `round33_run.py` admission.)
- **Smallest correct fix:** Set `BLOCKING_CHECKS = {"AO1C": ("i", "passes_agree"), "SHAO1C": ("ii", "passes_agree"), "RAO1C": ("iii", "iv", "passes_agree")}` in [round33_run.py:132](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:132).

### Finding 7 — `certify()` never checks the ledger's `bytes` column against `manifest["caps"]["disk_bytes"]` (or that `done.json`'s segment is the last segment)
- **Severity under A1.1:** **BLOCKING** (certifies an OUT whose audited ledger explicitly records a disk-cap overrun).
- **Where:** [round33_run.py:1058-1067](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:1058), [round33_watchdog.py:175-177](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:175), [round33_watchdog.py:450-455](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:450).
- **Affected arms:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_certify_accepts_ledger_recording_disk_cap_overrun` in [test_round33_review_gemini.py:43](/tmp/test_round33_review_gemini.py:43) (failed).
- **Mechanism:** `certify()` checks `ends[0]["active"] <= man["caps"]["time_seconds"]`, but never checks `int(r["bytes"]) <= man["caps"]["disk_bytes"]` across `rows`, and `read_ledger` never parses `row["bytes"]` as an int. Even without a signal stop, if a watchdog is killed between logging a `tick` with `bytes > disk_cap` ([round33_watchdog.py:450](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:450)) and writing `capped.json` (line 455), a resumed segment that finishes under the cap certifies despite the logged overrun. `certify()` also does not check `ends[0] is rows[-1]`.
- **Smallest correct fix:** Validate `int(row["bytes"])` in `read_ledger` ([round33_watchdog.py:175](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:175)). In `certify` ([round33_run.py:1060-1064](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:1060)), require `ends[0] is rows[-1]`, `type(disk_cap) is int`, and `all(int(r["bytes"]) <= disk_cap for r in rows)`.

### Finding 8 — Lost-watchdog resume after `results.json` write peaks at ~1.50x disk and can cap `(b1)` or `(b2)` on its 1.25x disk cap
- **Severity under A1.1:** **BLOCKING** (can wrongly cap and leave unresolved an admitted `(b1)` or `(b2)` run during the supported lost-watchdog finalization recovery path).
- **Where:** [round33_run.py:956-957](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:956), [round33_run.py:896-908](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:896).
- **Affected arms:** (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_lost_watchdog_resume_after_results_write_exceeds_125pct_disk_cap` in [test_round33_review_gemini.py:67](/tmp/test_round33_review_gemini.py:67) (failed: peak `300,000` bytes > `250,000` byte cap).
- **Mechanism:** If segment 1's watchdog dies after `results.json` is renamed into place (e.g., while `ckpt_sha256` hashes ~1.45 GB of checkpoints at line 959 or during `done.json` write), segment 2 resumes with `ckpt/` (~50%) and `results.json` (~50%) already on disk. `write_atomic(out, "results.json", text)` writes `results.json.tmp` (~50%) before replacing `results.json`, pushing `tree_bytes(out)` to ~1.50x while the frozen disk cap is 1.25x (`DISK_MARGIN = 5/4`). A watchdog tick during that write+fsync caps the run.
- **Smallest correct fix:** Remove any stale `out / "results.json"` (`(out / "results.json").unlink(missing_ok=True)`) immediately before `write_atomic(out, "results.json", text)` at [round33_run.py:957](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:957) (safe because `run()` already refused any finished OUT with a closed segment and `verify()` just passed).

### Finding 9 — Clean Mac stop-and-resume rounds `active` to `:.3f`, which can round down by up to 0.5 ms per segment
- **Severity under A1.1:** **BLOCKING** under the strict upper-bound rule used for Finding 4 (same millisecond-boundary class; multi-segment Mac clean-stop runs only).
- **Where:** [round33_watchdog.py:338](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:338), [round33_watchdog.py:194](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_watchdog.py:194).
- **Affected arms:** (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C (multi-segment Mac runs with clean stops).
- **Reproducing test:** `test_mac_clean_stop_rounds_active_down_below_cap` in [test_round33_review_gemini.py:95](/tmp/test_round33_review_gemini.py:95) (failed: true `1800.0003` s > `1800` s cap, reloaded total `1799.9999` s <= `1800` s).
- **Mechanism:** `write()` formats `s.active` with `:.3f` (round-half-to-even). After a clean Mac stop (no `gap` row), the next segment reloads `led.active = float(last["active"])`, dropping up to 0.5 ms per clean stop.
- **Smallest correct fix:** Round `s.active` up to the next millisecond when writing the ledger (`math.ceil(s.active * 1000) / 1000`), or add `0.001` s when reloading a clean Mac stop's `led.active`.

### Finding 10 — `finish_seconds` and `wall_seconds` use wall-clock `time.time()` instead of `time.perf_counter()`
- **Severity under A1.1:** **NON-BLOCKING** (low probability, requires an NTP wall-clock step during the ~1 s I0 final write; fails closed if negative).
- **Where:** [round33_run.py:946-948](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:946), [round33_run.py:965](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:965).
- **Affected arms:** I0, (a) SHAO1C, (b1) RAO1C, (b2) RR78AO1C.
- **Reproducing test:** `test_finish_seconds_negative_on_backward_wall_clock_step` in [test_round33_review_gemini.py:121](/tmp/test_round33_review_gemini.py:121) (failed: `finish_seconds = -1.0`).
- **Mechanism:** `play_chunk` uses `time.perf_counter()`, but `run()` uses `time.time()` for `t0`, `t1`, and `done["finish_seconds"]`. A backward NTP step during finalization writes a negative `finish_seconds` (which `i0_price` refuses) or understates it; a forward step inflates it.
- **Smallest correct fix:** Use `time.perf_counter()` for `t0`, `t1`, and the elapsed subtraction at [round33_run.py:946-965](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_run.py:946).

### Audit of areas not covered by the previous review

- **Gate arithmetic (`scripts/round33_step1.py`):** **SOUND.** Checked every formula and constant against `step1_prereg.md` v3 and `amendment_a1.md`:
  - Allocation (`ALLOC_KEY`, `ALLOC_SHA256`), 15 `PINS` (identical to `round33_run.MODEL_PINS`), `SLOT1`, `LINEAGES`, `B1_DEALS`, `B2_DEALS`: exact.
  - Gates 1–2 (`GATE1_P=180`, `GATE1_FIT=30`, `GATE1_PROBE=15`, `GATE1_NEG=15`, `GATE2_P=264`), `floor`, `worst`, `check_r33_row`, `could_hide_positive` (using `current_mean > 0`), `fully_scored_negative`, `classify`, `qualifying_cross_check`: exact.
  - Gate 3 (`GATE3_MIN=Fraction(6, 25)`, `CONFLICT_D=Fraction(317, 1000)`, exact `Fraction` for `D_c`, `D_l`, `D`, `df=12`, `s_w`, `SE=s_w/sqrt(15)`, `T12_975=2.1788` CI, `conflict`): exact.
  - Comparator (`compare` whole and prefix), `first_scripted_row` bindings, `i3` / `a_first_pass` / `b1_first_trade`, `validity` step reconciliation (`2 * rao_swaps`, `rr_steps == rr_rerolls + 2 * rr_swaps`), C2-O inventory authentication (`INVENTORY_SHA256`), and certified checkpoint binding (`iter_certified`, `verdict_problems`): exact.
- **Shadow-arm isolation (`scripts/round33_shadow.py`, `scripts/rust_scripted_shop.py`, `scripts/replacement_rule.py`, `scripts/shop26_stage_b.py`):** **SOUND.**
  - `SHAO1C` calls `round33_shadow.shadow_exit` before R/RR/AO1 and never steps the live game.
  - `shadow_exit` saves and restores global `numpy`, `random`, and `torch` RNG states in `finally:`, runs `rao.decide` (identical to `b1`'s decision path, with its own isolation checks around every preflight and evaluation), checks `pre_policy == env.action_masks()`, steps the sale only on an isolated `shop26_stage_b.Rebuilt` copy (fresh `make_env`, fresh Rust game, unpickled `obs_compat`, copied `_np_rng` state), asserts `HalfSwap` on base-mask buy refusal and `AssertionError` on policy-mask rejection, and asserts `isolation_state(rw) == iso0` after restore.
  - Checked `note_agent` vs `archive_exits` on all 900 C2-O allocation copy-deals: 0 skip-tag `pack_opening` events exist, so `qualifying_cross_check` cannot false-fail from out-of-shop pack sales.
  - `SHAO1C`, `RAO1C`, and `RR78AO1C` all keep `ao=True` and `ao_antes=jor.ANTES_AO1`.

---

## 3. Options (A), (B), and (C)

### Is Option (A) sound?
**Yes.** Under Option (A) — run `9947fa2ca` unchanged, with any run that has >1 segment, any signal stop, or any `oob_pause` row counting as unresolved; no commit in the job copy during I0; and the sha256 of `i0_report.json` and each priced `done.json` logged before any manifest — **no blocking defect can affect a 1-segment, exit-0, no-signal, no-`oob_pause` run:**

- **Sol 1 (notes commit during I0):** Prevented by no commit in the job copy during I0 (and fails closed if breached).
- **Sol 2 (`done.json` `finish_seconds` edit):** Closed by logging `i0_report.json` and each priced `done.json` sha256 before `manifest` — stronger than any local-only code fix.
- **Sol 3 (watchdog lost during admission):** Cannot certify a 1-segment run because a dead watchdog leaves no `exit` row in `active_time.tsv` (`certify` refuses it), and Option (A) forbids resuming in segment 2. (Only risk is wasted compute if the watchdog crashes during the few seconds of admission, which immediately stops the watchdog monitor.)
- **Sol 4 (`tail_seconds` rounding):** Unreachable on a 1-segment run (called only on segment >= 2).
- **Sol 5 (disk overrun during signal stop):** Unreachable with no signal stop and exit 0.
- **New 6 (`SHAO1C`/`AO1C` `passes_agree` omitted from `BLOCKING_CHECKS`):** Neutralized in an honest I0 run because `round33_i0.py` itself gates `SHAO1C` and `AO1C` on `passes_agree` at [round33_i0.py:741](/home/lostcase/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc/scripts/round33_i0.py:741) and fails I0 if it fails; Option (A)'s logged sha256s prevent post-hoc edits.
- **New 7 (`certify` omits `bytes <= disk_cap` check on ledger):** On a 1-segment run with no pre-existing `results.json` and no signal stop, `OUT/` grows monotonically to its final size, and the watchdog checks `size > disk_cap` on every tick and strictly on exit (`self.over(size, strict=True)`), exiting 3 (`capped.json`) if exceeded.
- **New 8 (lost-watchdog resume doubles `results.json`):** Unreachable on a 1-segment run (no pre-existing `results.json`).
- **New 9 (Mac clean-stop `:.3f` active rounding):** Unreachable on a 1-segment run (`self.active` stays full float64 in memory through child exit).
- **New 10 (`finish_seconds` uses `time.time()`):** The only defect reachable on a 1-segment run. Requires an NTP clock step during I0's ~1 s final write; a negative value fails closed at admission, and the logged `finish_seconds` is immediately visible in `i0_summary.txt`.

Two cheap checks make Option (A) airtight in the close-out log: check `finish_seconds >= 0` (and plausible) in `i0_summary.txt`, check `passes_agree.pass is True` for all four arms in `i0_report.json`, and check `max(bytes) <= disk_bytes` in each run's `active_time.tsv`.

### Recommendation: **Option (A)**
1. **Why (A) over (B):** Option (B) fixes only Sol's 5 findings and runs with no review. That still leaves Findings 6, 7, 8, 9, and 10 unfixed — meaning multi-segment resumes under (B) would still have real blocking defects (especially Findings 7 and 8), while unreviewed code edits have repeatedly introduced regressions in earlier rounds. Option (A) also respects A1.2a (no unreviewed post-r4 patches).
2. **Why (A) over (C):** The scientific core — shadow isolation, rule hooks, I0–I4 identity checks, C2-O provenance, and the T2 gate arithmetic — is sound. Option (A)'s only downside is availability (an interrupted run becomes unresolved instead of resuming), which fails closed and cannot corrupt a gate or admit bad evidence.
3. **If multi-segment resume is needed later:** Do not take (B) as stated; fix all 10 findings (Findings 1–10) and run both Sol's tests and [test_round33_review_gemini.py](/tmp/test_round33_review_gemini.py) as acceptance checks.
