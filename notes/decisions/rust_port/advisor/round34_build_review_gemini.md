# Round 34 Build Review (Gemini, Blind Review)

- **Commit reviewed:** `5d2341a3707a3ebbae8cba43be44ad500227da6e`
- **Spec:** `notes/decisions/rust_port/round34/prereg.md` (v4 frozen, sections 3–13) and `notes/decisions/rust_port/round34/build_design.md`
- **Scope:** `scripts/round34_run.py`, `scripts/round34_check.py`, Round 34 block in `scripts/rust_scripted_shop.py`, `route_records` in `scripts/rust_shop_panel.py`, diff `46417ce25..5d2341a37` on `scripts/round33_run.py`
- **Test check:** `.venvs/py-rust023/bin/python -m pytest -q tests/test_round34*.py` -> `157 passed, 20 warnings in 28.90s` (the 20 warnings are `DeprecationWarning: This process is multi-threaded, use of fork() may lead to deadlocks in the child`, see Finding 4).

---

## Summary of What Passed

- **Worker admission (`scripts/rust_scripted_shop.py:731-858`) and `route_records` (`scripts/rust_shop_panel.py:370-383`):** `ROUND34_ARMS = ("LHF2RR78AOa4",)` preserves AO; `927000-928499` is refused for every arm without the fresh admission; `round34_admits` refuses beside `ROUND28..32_ADMISSION_ENV`, re-hashes list files and `fresh.json` on every call, and admits only listed `(agent, deal)` pairs; `route_records()` records hand-event steps only (no `trace`, no `reset_hash`).
- **`scripts/round33_run.py` diff (`46417ce25..5d2341a37`):** Clean minimal parametrization (`registry` on `launches`/`register`, optional `timings` on `play`, extracted `certified_ledger`).
- **Pilot gate, fresh verdict, and section 10 formulas (`scripts/round34_check.py:543-595`, `scripts/round34_run.py:79-200, 284-458`):** Exact integer sums (`S >= 90`, `N >= 0`) and exact rational variance comparison (`vb > 3.46**2`) in `pilot_gate`; paired per-deal copy-mean differences with `round28_check.interval` (`Z95 = 1.96`, `ddof = 1`) and exact integer win-sum guard in `fresh_verdict`; `fresh_price_h`, `parent_rate`, `transferred_c`, `price_route`, `mac_workers` (using exact unrounded `Fraction`s), `linux_smoke_factor`, `linux_pilot_factor`, `shared_time_cap`, later Mac smoke `W >= 8` guard, and per-stage disk projections all match prereg sections 6, 7, and 10.
- **Smoke comparator (`scripts/round34_check.py:230-465`):** Archive pin checks, `closed_round_digest` rule, fill gameplay-identity and `lhf`-block checks, `end_to_end_failures` + `hand_step_failures` + `ao_failures` + `termination_failures`, and `first_difference` reporting match prereg section 5.

---

## Findings

### Tier 1 (Wrong Result or Wrong Admission in a Normal Run — Blocking)

#### 1. `export_panel`, `export_pairs`, `stage_evidence`, and `write_receipt` never verify the certified fresh HELPS receipt (or bound preceding receipts)

- **Location:**
  - `scripts/round34_check.py:808-825` (`stage_evidence`)
  - `scripts/round34_check.py:857-870` (`export_panel`)
  - `scripts/round34_check.py:774-805` (`write_receipt`)
- **Prereg requirement:** Section 8 ("Panel (after a certified fresh HELPS only)") and section 13 item 3 ("Bind the applicable smoke and pilot receipts before fresh, and bind the certified fresh HELPS receipt before panel. Use those same bindings at export.").
- **Failing scenario:**
  Given a certified `panel` OUT with `results.json` holding the 3 x 300 candidate keys and a `receipts/panel.json` (`pass: True`), suppose `receipts/fresh.json` is missing, `UNRESOLVED`, `HURTS`, modified, or has a different sha256 than `manifest["fresh_receipt_sha256"]` / `manifest["receipts"]["fresh"]`:
  1. `write_receipt(panel_out)` never checks `receipts/fresh.json` (nor `manifest["receipts"]`) before writing `receipts/panel.json` with `status: "VALID", pass: True`.
  2. `export_panel(panel_out, entry)` calls `stage_evidence(out, "panel")`, which calls `D.certify(out)` (ignores `receipts/`), reads only `have["panel"]` from `D.present_receipts()`, and scans `ckpt/`. Neither `stage_evidence` nor `export_panel` ever checks `fresh.json` or `pilot.json`. `export_panel` calls `rsp.record_results(...)` and writes the panel rows into `data/jackdaw_0.2.3/`.
  3. Likewise, `export_pairs(out)` for `pilot` or `fresh` never checks that the preceding receipts bound in `manifest["receipts"]` (e.g., `smoke_mac`, `smoke_linux` + `cross_host`, `pilot`) exist, passed, and still match their bound hashes.
- **Property a fix must satisfy:**
  Both `write_receipt()` and `stage_evidence()` (and therefore `export_panel` and `export_pairs`) must verify every required preceding receipt against `present_receipts()` and `manifest["receipts"]` (and `manifest["fresh_receipt_sha256"]` for `panel`). In particular, `panel` receipt writing and `export_panel` must refuse unless `receipts/fresh.json` exists, passes `check_receipt`, has `status == "HELPS"` and `pass is True`, and hashes to both `manifest["fresh_receipt_sha256"]` and `manifest["receipts"]["fresh"]` (and `pilot.json` passes and matches `manifest["receipts"]["pilot"]`). For `fresh` and `pilot`, every required earlier receipt (including a passing `cross_host` comparison whenever both smoke receipts exist or `pilot` ran on Linux) must be present, passing, and equal in sha256 to `manifest["receipts"]`.

#### 2. `certify()` and `write_receipt()` trust `OUT/manifest.json` without verifying pinned lists, stage/host/arm/cap invariants, ledger host rule, or shared allocation reconciliation

- **Location:**
  - `scripts/round34_run.py:840-883` (`certify`)
  - `scripts/round34_check.py:729-751` (`pilot_outcome`, `fresh_outcome`)
  - `scripts/round34_check.py:774-805` (`write_receipt`)
- **Prereg requirement:** Section 7 ("Computed only on a complete, certified stage: 9,000 listed games, each once and valid, within both caps"), section 10 ("For certification, reconcile the audited exits with those same factors and the shared cap" and shared 500,000,000-byte disk charge across hosts/OUTs), and section 13 item 3 ("exact agreement between the committed list, checkpoint keys and result keys... Require the audited checkpoint line count to equal the complete certified game count").
- **Failing scenarios:**
  1. **Incomplete/narrowed list certified and receipted as the pinned list:** `certify()` checks only `man["tool"] == TOOL`, `man["stage"] in STAGES`, and `man["host_key"] in HOSTS` (`round34_run.py:854-856`), then takes `games` and the expected game set straight from `man["deals"]["lists"]` without comparing `man["deals"]` to `stage_lists(stage)` or `ROUND34_LIST_SHA256`. `pilot_outcome` and `fresh_outcome` pass `cert["manifest"]["deals"]["lists"]` to `scan_output()`, `pilot_outcome` calls `world_outcomes(cand)` only for the keys present in `cand`, and `write_receipt()` hardcodes the pinned `ROUND34_LIST_SHA256` values into the receipt's `"lists"` field (`round34_check.py:793`). Consequently, a narrowed output (such as the 12-game `smoke_parent`-only scratch output described in `build_design.md:117`, or a 50-deal `pilot`/`fresh` output) certifies and produces a PASS/HELPS receipt claiming the full pinned list hashes.
  2. **Wrong host, ledger rule mismatch, or wrong caps:** `certify()` never checks `man["host_key"] in STAGES[man["stage"]].hosts` (a `fresh` or `panel` OUT with `host_key: "linux"` certifies), never checks `rows[-1]["rule"] == man["host_key"]` (a ledger recorded under the Linux wall-time rule certifies for a manifest claiming `host_key: "mac"` or vice versa), never checks `man["host"]["id"] == R.HOST_PINS[man["host_key"]]`, `man["arm"] == ARM`, `man["arms"] == [ARM]`, `man["models"]`, `man["training_manifests"]`, `man["engine"] == PLATFORM_ENGINES[host_key]`, `man["chunk_games"] == STAGES[stage].chunk_games`, or `man["caps"]` against `STAGES[stage]`'s caps.
  3. **Shared time and disk allocation not reconciled against actual committed receipts:** In `write_receipt()` (`round34_check.py:786-790`), `before` sums only `man["balance"]["charges"]` (and reads the 12-decimal rounded `c["mac_equivalent"]` strings instead of exact `active / factor`), never checking `present_receipts()` and never checking the shared `500,000,000`-byte disk cap (`sum(peak_bytes) <= SHARED_DISK`). If `smoke_mac` and `smoke_linux` were manifested before either receipt existed, both run and the second `write_receipt()` checks `0 + mac_eq <= 14400` instead of `smoke_mac + smoke_linux <= 14400`, and an overdrawn shared disk total is never refused. Additionally, if `dec()` rounded a non-terminating `mac_equivalent` up by `5e-13`, `before + mac_eq > 14400` can falsely refuse a stage that finished within its exact cap.
- **Property a fix must satisfy:**
  `certify(out)` must validate all offline/host-independent manifest invariants against the frozen definitions: exact `MANIFEST_TYPES` schema, `host_key in STAGES[stage].hosts`, `host["id"] == HOST_PINS[host_key]`, `arm == ARM`, `arms == [ARM]`, `deals` and `agents` equal to `stage_lists(stage)` and `ROUND34_LIST_SHA256`, `models` and `training_manifests` equal to `MODEL_PINS`, `engine == PLATFORM_ENGINES[host_key]`, `chunk_games == STAGES[stage].chunk_games`, `1 <= workers <= min(games, len(chunks))`, `caps` matching fixed caps for `fresh`/`panel`, and the audited ledger's `rule == host_key`. `write_receipt()` must reconcile both shared time (computing exact `active / factor` across all committed shared receipts in `present_receipts()` plus this output, verifying `man["receipts"]` and `factor` match the prereg rule) and shared disk (`sum(peak_bytes) <= SHARED_DISK`) before writing a receipt.

---

### Tier 2 (Crash, Stop, or Resume Handling — Blocking)

#### 3. Resuming after all games (or all games of one smoke arm) were checkpointed crashes `write_receipt` on `pilot` and permanently bricks `smoke` receipts

- **Location:**
  - `scripts/round34_run.py:783-806, 830` (`run`, `done["timings"]`)
  - `scripts/round34_check.py:637-651, 678-685, 739` (`per_game_e2e`, `mean_worker_s`, `smoke_outcome`, `pilot_outcome`)
  - `scripts/round34_run.py:284-325` (`timed`, `smoke_candidate_mean`, `fresh_price`)
- **Prereg requirement:** Section 10 ("Each stage resumes per game (`run_job`'s checkpoint)... To stop a run, terminate its watchdog; restart it under a new watchdog on the same output"; `p` sums the 12 Mac smoke parent replays; `c` uses the pilot mean and, on Linux fallback, the 12 smoke candidate games on both hosts).
- **Failing scenarios:**
  1. **Interrupted final-write / post-last-game recovery bricks `pilot`:** `round34_run.py:783-790` explicitly supports resuming after the watchdog dies or is stopped during `verify()`, `results.json`, or `done.json`. On that recovery segment, all 900 games are already in `OUT/ckpt/`, so `R.play()` plays `0` new games, `done["timings"]` is written as `[]` (`round34_run.py:830` filters `if n > 0`), and `certify()` succeeds. Calling `round34_check.py receipt PILOT_OUT` then calls `mean_worker_s(cert["done"])`, which crashes with `SystemExit("no timed game in done.json; the mean worker-s per game is unknown")`. The completed 900-game pilot cannot be receipted.
  2. **Resumed `smoke` writes a PASS receipt with missing `e2e` timings that crashes downstream stages:** `STAGES["smoke"]` schedules all 12 `smoke_parent` chunks before the 12 `smoke_candidate` chunks (`round34_run.py:66`). If segment 1 completes all 12 parent games and stops mid-candidate, segment 2 finishes the remaining candidate games and writes `done["timings"]` with zero parent games. `write_receipt()` writes a PASS `receipts/smoke_mac.json` (write-once!) with `"e2e": None` for all 12 parent games. Later, after the pilot passes, `fresh_price()` crashes with `SystemExit("round34: the Mac smoke receipt has no timed parent replay")`, and `smoke_mac` cannot be re-run because its receipt already exists. Similarly, if `smoke_mac` and `smoke_linux` resumed on disjoint subsets of `smoke_candidate`, `both = set(m) & set(lx)` in `fresh_price()` is empty and crashes `"no candidate game is timed in both smokes"`.
  3. **Partial-resume pricing distortion:** If 899 of 900 pilot games (or 11 of 12 smoke parent games) ran in segment 1 and only 1 game ran in segment 2, `done["timings"]` drops all segment-1 chunks and prices the 9,000-game fresh stage from that 1 game.
- **Property a fix must satisfy:**
  Chunk/game timings must be preserved across resumed segments (e.g., recorded atomically as each chunk finishes, or falling back deterministically to the checkpoint line's `seconds` for games from killed segments without e2e chunk timings) so that a `played == 0` recovery segment never loses timings and never crashes `mean_worker_s`, `smoke_candidate_mean`, or `fresh_price`, and a resumed `smoke` / `pilot` always has timings covering all 12 / 900 games rather than an arbitrary last-segment subset.

#### 4. `RssSampler` spawns a background thread before `R.play()` forks workers on Linux (multi-threaded `fork()` deadlock hazard)

- **Location:**
  - `scripts/round34_run.py:803-805` (`RssSampler().start()` before `R.play(out, doc, timings)`)
  - `scripts/round33_run.py:841, 846` (`mp.get_context()`, which defaults to `"fork"` on Linux)
- **Failing scenario:**
  On Linux, `RssSampler().start()` launches `_thread`, which immediately opens and reads `/proc/<pid>/status` files in `proc_table()`. Simultaneously on line 805, `R.play()` creates `ProcessPoolExecutor(..., mp_context=mp.get_context())`, calling `os.fork()` in a multi-threaded Python 3.13 process (emitting 20 `DeprecationWarning: This process is multi-threaded, use of fork() may lead to deadlocks in the child` warnings during `pytest tests/test_round34_run.py`). If `_thread` holds any allocator, I/O, import, or C-library lock at the instant `os.fork()` runs, the forked worker inherits a permanently locked mutex and hangs until the watchdog time cap kills the run, marking the stage capped and unresolved.
- **Property a fix must satisfy:**
  Never call `os.fork()` while `RssSampler`'s thread is alive: either use a non-fork multiprocessing start method (`"spawn"` or `"forkserver"`), or perform periodic RSS sampling without spawning a thread in the parent before `fork()` (e.g., sample inside the main thread's `wait(..., timeout=...)` polling loop or from a helper process spawned after/outside `fork()`).

#### 5. `resume_failures()` checks only `thresholds` and `model_sha256` (not full identity or validity) and leaves malformed `identity` uncaught

- **Location:**
  - `scripts/round34_run.py:739-752` (`resume_failures`)
- **Prereg requirement:** Section 13 item 3 ("Before resuming, refuses torn, duplicate, extra or mismatched checkpoint lines.").
- **Failing scenarios:**
  1. **Mismatched or invalid cached lines pass `resume_failures()`:** A checkpoint line with matching `thresholds` and `model_sha256` but a mismatched `identity.engine` (e.g., copied from the other host), wrong `obs.v2_digest`, or wrong `lhf`/`rr78`/`ao` block passes `resume_failures()`. `run()` then starts the worker pool, where `run_job()` (`rust_shop_panel.py:472, 492-493`) raises `SystemExit` inside a worker chunk, causing `R.play()` (`round33_run.py:862`) to write `OUT/invalid.json` and permanently mark the OUT unresolved instead of refusing cleanly before resume. Furthermore, if a cached line has `masked_taken != 0`, `dead_end == 1`, or `outcome == "truncated"`, neither `resume_failures()` nor `run_job()` refuses it before resume, so the stage can spend hours playing the remaining games before failing at the end in `verify()`.
  2. **Uncaught `AttributeError` on corrupted `identity`:** Line 747 (`(g.get("identity") or {}).get("model_sha256")`) sits outside the `try/except (ValueError, KeyError, TypeError)` block (lines 741-746). A malformed line whose `"identity"` is a truthy non-dict (e.g. `"identity": "bad"` or `[1]`) crashes `resume_failures()` with an unhandled `AttributeError` instead of returning a resume-refusal message.
- **Property a fix must satisfy:**
  `resume_failures()` must validate each cached line's full identity and validity for `(job[0], doc["host_key"])` (using `round34_check.game_failures` plus `round29_hand_step_failures`) inside exception-safe checks covering non-dict JSON/fields, refusing any mismatched, malformed, or invalid cached line before launching workers or writing `invalid.json`.

---

### Tier 3 (Tampering, Hardening, or Cosmetic — Non-Blocking)

#### 6. `RssSampler.sample()` on macOS counts the `ps` subprocess itself as a direct child (`worker_samples` falsely `>= 1`)

- **Location:** `scripts/round34_run.py:672-682` (`RssSampler.sample`, `child_rss_kb`)
- **Failing scenario:** On macOS, `subprocess.run(["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "rss="], ...)` runs `ps` as a direct child of `os.getpid()`. `ps` lists itself with `ppid == os.getpid()`, so `child_rss_kb(text, os.getpid())` always sees at least `ps` itself and increments `self.worker_samples` even when zero pool workers were alive during sampling (for example, in a short/cached segment). On a normal 5–10 minute Mac smoke, workers are sampled many times and `ru_maxrss` still captures worker peak after `joined=True`, so impact is limited to short/empty segments.
- **Property a fix must satisfy:** Exclude `ps`'s own PID from `child_rss_kb` (e.g., via `Popen` and filtering `pid != proc.pid`, or matching actual pool worker PIDs) so `worker_samples` counts only pool workers.

#### 7. Malformed `ROUND34_ADMISSION` env crashes instead of failing closed; `BALATRO_SCORE_*` scorer overrides are not refused

- **Location:** `scripts/rust_scripted_shop.py:791-796, 811` (`round34_admission`, `round34_admits`); `scripts/round34_run.py:496-552` (`check_manifest`)
- **Failing scenario:**
  1. Setting `ROUND34_ADMISSION="{bad"` or `"[]"` raises `JSONDecodeError` or `AttributeError` in `round34_admission()`/`round34_admits()` instead of failing closed with `Round34ReservedDeal`.
  2. Unlike `rust_shop_panel.py:984, 1114` (Rounds 27–30 and Stage B), `round34_run.py` does not refuse when `BALATRO_SCORE_GUARD`, `BALATRO_SCORE_ROUTE`, or `BALATRO_SCORE_RNG` is set in the environment, even though those change `rust_score.py` behavior without appearing in `identity`.
- **Property a fix must satisfy:** Have `round34_admission()` treat any non-empty unparseable or non-dict env value as an invalid admission that refuses all deals via `Round34ReservedDeal`; refuse any `BALATRO_SCORE_*` override in `round34_run.py` `check_manifest`/`run`.

#### 8. `derive()` for `panel` reads `smoke_mac` RSS without binding `smoke_mac` in `doc["receipts"]`, and raises `KeyError` if `pilot` receipt is absent

- **Location:** `scripts/round34_run.py:341-343, 372` (`workers_rule`, `derive`)
- **Failing scenario:** For `stage == "panel"`, `derive()` sets `bound = {"fresh": have["fresh"], "pilot": have["pilot"]}`. If `receipts/pilot.json` is missing, this raises an unhandled `KeyError: 'pilot'` instead of `SystemExit`. Moreover, `workers_rule()` reads `have["smoke_mac"]`'s `rss.m_gb` and `rss.covered` to compute `W`, but `"smoke_mac"` is omitted from `doc["receipts"]`, so `smoke_mac.json` is neither hashed in the panel manifest nor checked by `tree_clean`.
- **Property a fix must satisfy:** Require `"pilot" in have` with a clear `SystemExit`, and bind `"smoke_mac"` in `panel`'s `doc["receipts"]` whenever `smoke_mac` is present (or whenever `workers_rule` consults it).

#### 9. `code_pins()` omits `lhf_rule.py` and verification helpers (`finalize_panel.py`, `ao_check.py`, `raw_files.py`); minor `panel_outcome` / `ckpt_lines` inconsistencies

- **Location:** `scripts/round34_run.py:55, 225-228` (`ROUND34_FILES`, `code_pins`); `scripts/round34_check.py:421-434, 764-771` (`ckpt_lines`, `panel_outcome`)
- **Failing scenario:**
  1. `ROUND34_FILES` includes only `("round34_run.py", "round34_check.py")`, and `round33_run.code_pins()` does not include `lhf_rule.py` (executed by `LHF2RR78AOa4`) or `finalize_panel.py`, `ao_check.py`, `raw_files.py` (executed by `verify()`/`certify()`). `git_trees()["scripts"]`, `tree_clean`, and `identity["lhf"]["module_sha256"]` still cover them on a clean tree, so this does not alter normal runs.
  2. `panel_outcome()` writes an `INVALID` receipt on `scan["failures"]` rather than raising `SystemExit` as `pilot_outcome()` and `fresh_outcome()` do (per `build_design.md` Departure 8), and `ckpt_lines()` does not refuse twin `.jsonl` + `.jsonl.gz` files when called outside `certify()` (since `raw_files._resolve_csv` only checks `.csv` twins).
- **Property a fix must satisfy:** Add `"lhf_rule.py"`, `"finalize_panel.py"`, `"ao_check.py"`, and `"raw_files.py"` to `ROUND34_FILES`; make `panel_outcome()` raise `SystemExit` on `scan["failures"]` (consistent with `pilot_outcome`/`fresh_outcome`) and make `ckpt_lines()` refuse twin `.jsonl` and `.jsonl.gz` files.

---

FIX (blocking findings: 1, 2, 3, 4, 5)
