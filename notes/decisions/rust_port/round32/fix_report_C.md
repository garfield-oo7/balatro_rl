# Round 32 fix report C (capture head) after code review r2

Branch `t3/round32-fix-c`, from `origin/t3/round32-fixes` at `ad3b532b2`. Brief: `round32/fix_brief_C.md` (on
`round32`). Spec: the Sol code review r2 (`advisor/round32_code_review_sol_r2.md`) and its probe
(`round32/facts/cr_sol2_probe.py`), plan v4, amendment A1, and amendment **A2 v4** (frozen, sha256
`39659fdaf4ad27554b0aad226f7bf1defa89601beae3f94827aebf7e3bef650a`) items 1 and 2 as the coordinator's steer gave them.
Files changed: `scripts/round32_capture.py`, `scripts/round32_check.py`, `scripts/round32_dispatch.py`,
`scripts/rust_scripted_shop.py` (the capture's mask reads only), `tests/test_round32.py`,
`tests/test_round32_dispatch.py`, and this report. `scripts/round32_rules.py`, the pinned modules and `native/` are
unchanged. Nothing ran on the Mac. Everything ran on Linux with `nice -n 10`, cores 0-3 and `py-rust023`.

| Commit | Item |
|---|---|
| `4e89cf037` | B2: the public document is an allowlist at every level; one validator at write and at read |
| `73f328f67` | B1, B4 (capture half), fix A point 15, should-fix 7: certification and prefix rebuilt from a finalized accepted-run snapshot |
| `337c0f9fe` | **A2 item 1** (crash handling) and **A2 item 2** (capture mask reads) |
| `ee5e03d36` | B3: coverage rebuilds whole records per family |
| `f1265b72b` | B3: r2's probes as regression tests on the probe's own game |
| `4764528e9` | B5: ledger lock, verified settlement, unit limits, bounded writes |
| `87bf1f157` | B5 settle process scan; A2 item 1 interrupted production and identity test; fixture visit probe |
| (next commit) | this report |

## How "fails before" was shown

The new and rewritten tests were copied into a scratch tree that holds `ad3b532b2`'s `scripts/` and `tests/`
(`runs/fixc_scratch/before/`, git-ignored, with the other top-level folders linked to this worktree). There they were
run against the old code. Results:
- `tests/test_round32_dispatch.py`: **25 failed, 47 passed** at `ad3b532b2`, and 72 passed at the final head. The 25
  are all new or changed tests. Most fail on a missing function or argument. The ones that fail on behaviour are the
  r2 empty-ledger probe (`test_an_empty_acceptance_ledger_never_certifies`, line 567: the old
  `certification_failures` returns `[]`), the drain tests (the old dispatcher drained in-flight games: `(3, 'pass')`
  where the fix gives `terminated`), the worker-crash test, the old heartbeat-based `settle`, and the launcher test.
- `tests/test_round32.py`, the new B2, B3 and A2 tests: **18 failed, 3 passed** at `ad3b532b2`. All 8 allowlist
  cases fail, as do the write and read boundary tests, both mask tests, both every-leaf sweeps, and three of the five
  fixture probes (dealt rank, helper in both copies, erased CashOuts). In that first run the fixture visit probe passed
  at `ad3b532b2`: it edited an exit whose visit has AO swaps, and the old AO step count caught that. `87bf1f157`
  points it at an exit with no AO swaps, as on the probe's own game; it then fails at `ad3b532b2` (**4 of
  the 5 fixture probes fail before**) and passes now. The deleted-rerolls edit is the review's own control: it failed
  reconcile at r2 too (review r2 line 85), so it passes at both heads.
- `test_code_review_r2_probes_on_the_probes_own_game` runs the probe's exact edits on the game the probe used, fix A's
  saved smoke 1:980607, copied read-only into `runs/round32_fixa_smoke/walk1_13`, sha256 equal file by file. The test
  skips when the copy is absent. At `ad3b532b2`: **4 failed, 1 passed**. Dealt rank, visit, helper in both copies and
  erased CashOuts all passed coverage, and the rerolls control was caught. At the final head all 5 pass.
- The r2 probe itself (`cr_sol2_probe.py`, adapted to this checkout, on fix A's saved smoke game 980607): at
  `ad3b532b2` the dealt-rank, visit, helper and CashOut edits passed coverage, `load_public` returned the file with
  the unreferenced RNG blob, and the empty-ledger certification returned `[]`. At the final head each fails its field
  (below). r2's B6 Walk probe is on the rules side (open point 3).

## Items

### B1: certification is recomputed, never read (`73f328f67`, `337c0f9fe`)
- `round32_dispatch.certification(out, platform, head, models, lists, host_ledger)` returns `(failures, evidence)`. It
  reads nothing the run printed about itself. It rebuilds the verdict from `round32_check.accepted_snapshot(out,
  recheck_coverage=True)` (B4 below), which re-verifies every line, part and coverage receipt against the acceptance
  ledger and re-runs coverage on the accepted parts. On top of that it requires:
  - exactly the 30 pinned identity keys (`identity_keys()`) in each cell, `off` and `on`;
  - the on/off comparison recomputed on every pair;
  - the launch binding's models, list pins and `walk` None (a walk smoke never certifies);
  - the campaign host ledger, and a start and a stop row for every run ID that accepted a game and for the manifest's
    run ID, at the reviewed head, on one host of the platform;
  - disposition `complete`.
  The evidence is the snapshot digest, the acceptance-ledger and manifest sha256, the run IDs, the host and the coverage
  tally. `certification_failures` wraps it.
- **The production receipt** (`make_receipt`, `receipt_failures`) binds each identity certification by its evidence.
  At check time it rebuilds each one from its files and requires the same snapshot and acceptance-ledger digests. It
  requires the Linux certification for every production route, plus a Mac certification when the Mac produces.
- **First failure kept, in-flight work terminated.** `Dispatcher._finish` calls `_terminate_inflight` on the first gate
  mismatch instead of draining (`round31_dispatch.py`'s drain is not inherited). `invalid.json` is written once (mode
  `"x"`), so a later shutdown error cannot replace it.
- **Tests.** `test_an_empty_acceptance_ledger_never_certifies` (the r2 probe; it fails at `ad3b532b2`),
  `test_a_certification_is_rebuilt_from_the_accepted_files`,
  `test_a_certification_refuses_anything_but_the_frozen_complete_run` (7 cases: an extra key, a missing key, a walk,
  an open launch, a run ID foreign to the ledger, an incomplete run, an invalid run); the rebuild test also refuses
  another head, another host, another ledger, a recomputed on/off difference and a coverage re-run unlike its receipt,
  `test_the_receipt_binds_certifications_rebuilt_from_their_files`,
  `test_a_gate_mismatch_terminates_in_flight_work_instead_of_draining_it`.

### B2: the public document is an allowlist at every level (`4e89cf037`)
- `PUBLIC_SHAPES` replaces `PUBLIC_TYPES`. Every public path has an exact shape: required and optional keys at every
  nesting level (card, base, ability, the ability's `extra`, costs, slots, packs, blind, tags, round targets), with
  scalar types. `shape_failures` walks a value against its shape.
- `public_doc_failures(doc)` checks the whole document: the top-level keys are exactly `PUBLIC_DOC_KEYS`; each record
  envelope is exactly `RECORD_KEYS` (`key`, `parts`), with the key `[copy, deal, step, order, kind]` of this game and
  kind in `a`/`b`/`c`; every part passes its shape; and every blob is referenced by a record. An unreferenced blob fails.
- **One validator at both ends.** At write, `Capture._row` runs `public_schema_failures`, and `finish()` asserts that
  `public_doc_failures` of the whole document is empty before the part is written. At read, `load_public` runs
  `public_doc_failures` and raises `PermissionError` on any failure. `load_part` refuses a part under `public/`, so no
  loader can read around `load_public`.
- **Tests.** `test_public_document_is_an_allowlist_at_every_level` (8 cases, including the r2 unreferenced RNG blob),
  `test_the_capture_refuses_to_write_an_unreferenced_public_blob`, `test_the_write_boundary_runs_the_readers_validator`,
  `test_a_public_part_is_never_read_around_load_public`.

### B3: coverage rebuilds and compares whole records (`ee5e03d36`, `f1265b72b`)
- **The design.** `coverage_failures` no longer runs one check per field. `_rebuild(G)` builds the expected canonical
  record of every family independently of the captured records, from:
  - the verified states: the public and hidden parts, reassembled per step, with each state's engine hash equal to the
    boundary hash;
  - the archive line: events, `rr_log`, `ao_log`, the blind progression (`blinds`, with outcome and `end_step`) and the
    interest series;
  - an engine replay over the event and AO steps (`Game.step(factored_to_engine_action(...))`), which gives each step's
    resolved descriptor and target info;
  - the action table and masks rebuilt offline (`compat_env.table_for_game`).

  `_compare(G, X, fail)` then compares whole canonical records. Decision rows are matched by `(step, order, kind)`;
  a duplicate, extra or missing row fails `decisions`. A row whose state is not verified fails every rebuilt field.
  Each other family is compared as a whole list. `ROW_OWNERS` maps every decision-row key to the fields it blocks, and
  `FAMILY_OWNERS` maps each family: shelves to `shelves`, executed and offers to `reconcile`, cashouts to `values`,
  rr_firings and r_pairs to `firings`, ao_firings to `decisions`. Fixtures are compared whole in
  `_compare_fixtures`. `hidden` and `boundary` keep their checks.
- **Families covered:** dealt cards (the full ordered brief); visit identities (shop entries and exits, the pack
  return phase, no shop visit for tag packs); helper and resolved descriptors, including steps with no decision row;
  CashOut count, order and interest (from the archived interest series and the blind progression); shelf briefs on
  every row (the displayed price included); forced and card masks and target info; offer-point metadata and
  transitions; firings, R pairs and AO firings.
- **Failures block, never raise.** Each field gets its own deduplicated messages, at most 20. A capture that cannot be
  read fails every field (`CaptureUnreadable`). A malformed record fails the fields that own it, and the game keeps its
  weight. Only a pin refusal (`SystemExit` from `anchors_for`) propagates (fix A point 15).
- **Tests.**
  - `test_code_review_r2_probes_fail_their_field`, 5 cases: dealt rank → `packs`; visit → `decisions`; helper identity
    in both copies → `firings` and `fixtures`; erased CashOuts → `values`; deleted rerolls → `reconcile`.
  - `test_every_leaf_of_every_record_family_is_compared[game, pack]` is the per-family test. It rebuilds once, then
    changes **every leaf of every captured record** one at a time, drops and repeats every record, changes every
    fixture leaf and adds top-level keys. Each change must fail the field that owns it. A checker that picks fields
    would miss most of these. Over 500 mutations per game; the r_pairs statistics in interpretation 3 are the only
    exemption.
  - `test_malformed_or_missing_capture_data_is_a_coverage_failure_not_a_crash` and
    `test_an_unreadable_capture_fails_every_coverage_field` are kept.
- **On real games.** On fix A's three saved smoke games, every family rebuilds whole. The only difference is the kind c
  wrapper mask, which those pre-A2 captures recorded as `None`. Coverage takes 2-5 s per game.

### B4, capture half: receipts, the snapshot and `read_prefix` (`73f328f67`)
- **A receipt for every capture-on line.** `game_checker` writes a coverage receipt whenever the job's capture flag is
  on. A line with no capture parts gets an all-failed receipt. `accepted_games` requires a receipt naming the game's
  copy and deal on every capture-on line, and refuses a receipt on a capture-off line.
- **`round32_check.accepted_snapshot(out, recheck_coverage=False)`** is the one function the analysis driver calls.
  It returns `{"doc", "games"}` or raises `ValueError`. Its checks:
  - the run path holds `launch.json`, `manifest.json` and `ledger.jsonl`;
  - an invalid run is refused first, with its first failure;
  - the disposition is final (`FINAL`: complete, capped or interrupted);
  - the manifest's mode, head and platform are the launch binding's;
  - every accepting run ID and the manifest's run ID have start and stop rows in the bound host ledger for this OUT,
    at the launch head, on one host of the platform, and no launch on this OUT is still open;
  - every accepted game is re-verified, and with `recheck_coverage` its coverage is re-run.
  `verify_snapshot(doc)` rebuilds a saved snapshot and compares digests.
- **`read_prefix(path, snapshot=None)`** recomputes the prefix from the snapshot (`prefix_report(out, snapshot)`) and
  compares it canonically with the file. A mismatch raises "stale or altered". `prefix_report` records the
  `snapshot_digest`. `prefix_weights` and `prefix_report` moved from the dispatcher to `round32_check`, so the analysis
  side needs no dispatcher import.
- **Snapshot format** (schema `round32-accepted-snapshot-v1`):

  ```
  {"schema": "round32-accepted-snapshot-v1",
   "out": absolute OUT, "mode": "identity" | "production", "platform": "linux" | "mac", "head": launch head,
   "host": "<platform>:<hostname>", "host_ledger": bound ledger path,
   "run_ids": [every run ID that accepted a game, and the manifest's], "manifest_run_id": ...,
   "disposition": "complete" | "capped" | "interrupted", "closed": manifest "closed",
   "ledger_sha256": sha256 of OUT/ledger.jsonl, "launch_sha256": sha256 of OUT/launch.json,
   "cells": {"production"} or {"off", "on"}: {"<copy>:<deal>": {
       "line_sha256", "parts": {part: sha256}, "coverage_sha256" (None when capture is off),
       "coverage": {field: true when it passes} (None when capture is off), "run_id"}},
   "digest": sha256 of the canonical doc without "digest"}
  ```
- **Tests.** `test_a_capture_on_line_with_no_parts_keeps_its_all_failed_receipt`,
  `test_the_snapshot_refuses_an_unfinished_or_changed_run`, `test_the_prefix_file_round_trips_through_the_reader`,
  `test_prefix_weights_census_first`.

### B5: the budget is cumulative across launches and retries (`73f328f67`, `4764528e9`)
- **The campaign ledger is required.** Certification and production refuse any host ledger but `HOST_LEDGER`
  (`~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl`), or, for another platform's certification,
  that file's path on that host (`ledger_failures`). The receipt's `charged` must equal the ledger's charges up to
  `made_at`, in both directions (`charge_sources`).
- **Serialized per host.** `ledger_lock` takes an exclusive `flock` on `<ledger>.lock`. It is re-entrant within one
  process. `run()` holds it from the unaccounted-run check through the receipt, the prior charge and the deadline to
  the start row. `settle` and `charge` hold it too, so two launches can never see the same remaining budget.
- **Verified termination, conservative bound.** The start row now records `pid`, `boot_id` and `unit` (the systemd unit
  from `ROUND32_UNIT`). `settle` charges a run only on the host it ran on, and only after verifying it ended: another
  boot, or in this boot the dispatcher PID dead, no process whose `--out` resolves to its OUT (resolved against the
  process's working directory, so a relative `--out` is found), and its unit inactive. The charge is the wall time
  from the start row to the unit's `InactiveEnterTimestamp` when systemd still holds the unit, else to now. The
  launcher's units are `--collect`, so systemd forgets a unit once it ends: on the real smoke unit `unit_end` returned
  `(False, None)`, and in practice settle charges to now. The timestamp parse works on a unit systemd keeps (a failed
  probe unit without `--collect`: `(False, 1795511315.0)`). Wall time to now is at least the active time, so the bound
  is conservative; the overcharge grows with the delay before settling. The old charge (last heartbeat plus one
  interval) could undercount a run that kept working.
- **Rows written before this fix.** A start row with no `pid` can be settled only from another boot: in the same boot
  settle refuses it. The campaign ledger had no open start row when this pass began (`unaccounted` was empty), and
  every row from now on carries `pid`.
- **The unit bounds the run.** `linux_unit_cmd` adds `-p KillMode=control-group`, `-p LimitFSIZE=LOG_LIMIT`,
  `-p RuntimeMaxSec=<deadline + STOP_GRACE>` and `--setenv=ROUND32_UNIT=<unit>.service`. `main launch` computes the
  deadline from the ledger before launching. The unit's shell still writes the exit marker, and the dispatcher still
  writes its stop row at exit.
- **Bounded writes between disk scans.** Each worker sets `RLIMIT_FSIZE = FILE_LIMIT`. Python ignores SIGXFSZ, so a
  write past the limit fails with `EFBIG` and the game fails; it cannot grow the disk. A game writes at most
  `FILES_PER_GAME` files: its line, 4 capture parts and a crash record (fix A's real smoke games wrote 6). So
  `DISK_MARGIN = FILE_LIMIT x FILES_PER_GAME` bounds one in-flight game between two samples. The disk is re-sampled
  whenever a game finishes (`Dispatcher._finish`, before acceptance), and a worker gets a new game only after that, so
  each worker plays at most one game between two samples. The cut-off is
  `DISK_CAP - DISK_MARGIN x workers - LOG_LIMIT`, and the ledger lock file counts toward the cap.
- **Tests.** `test_settle_refuses_until_the_run_is_verified_ended` (3 cases),
  `test_settle_finds_a_live_run_process_however_its_out_was_typed` (the real process scan on real processes),
  `test_settle_charges_a_conservative_bound_to_the_verified_end`, `test_launch_and_settlement_hold_the_host_ledger_lock`
  (a second process holds the lock; settlement waits for it), `test_writes_between_disk_samples_are_bounded` (a real
  `EFBIG` under `RLIMIT_FSIZE`), `test_launchers_carry_the_exit_marker` (the unit properties),
  `test_run_charges_the_host_ledger_and_skips_accepted_games_on_resume` (start row fields), and the earlier
  ledger tests.

### Fix A point 15: pins (`73f328f67`)
- `run()` calls `list_pins()` before any job starts. It raises on a mismatch.
- Every gate first runs `list_pin_failures()` (it re-hashes the list bytes) and `model_pin_failures()`. A mismatch is
  a `pin:` failure, which invalidates the pass. The fixture-list read in coverage raises `SystemExit` on a mismatch,
  and `game_checker` turns that into a `pin:` failure, never into missing fields. `KeyboardInterrupt` propagates.
- **Tests.** `test_a_pin_refusal_or_an_interrupt_is_never_turned_into_missing_fields`,
  `test_a_list_changed_after_launch_fails_the_next_gate`.

### Should-fix 7: the earliest failure, with its game and run ID (`73f328f67`)
`invalid.json` is written once and holds the first failure, its game key and run ID. The manifest carries
`first_failure`, and the log prints it. Test: `test_the_earliest_failure_is_kept_with_its_game_and_run_id`.

## Amendment A2

### Item 1: crash rule (`337c0f9fe`)
- A worker error that is neither a pin failure nor the isolation assertion (`ISOLATION_ASSERT`, the text of
  `rust_scripted_shop._captured`'s assert) is a **crash**. Its game gets ledger status `crash` and stays unaccepted.
  Submissions stop, in-flight work is terminated, the time is charged (the stop row), and the manifest closes as
  `"interrupted"`. `run_status` reports `interrupted`.
- A resume is allowed if the caps permit (the usual deadline and disk checks). In production, `FINAL` includes
  `interrupted`, so the checked prefix of an interrupted run can be read. Whether the caps prevent a resume is not
  checked in code (interpretation 9). An identity batch
  still needs all 30 checked pairs: certification requires disposition `complete`.
- Only a pin failure, the isolation assertion, an archive mismatch or an on/off mismatch invalidates the pass.
- A resume under a different binding is rejected before anything is written, and the pass's disposition stays as it
  was.
- **Tests.** `test_a_worker_crash_interrupts_the_launch_and_a_resume_finishes_it`,
  `test_an_interrupted_production_run_keeps_its_checked_prefix_and_an_interrupted_identity_never_certifies`,
  `test_a_pin_failure_or_an_isolation_assertion_in_a_worker_invalidates_the_pass[pin, isolation]`,
  `test_a_resume_under_another_binding_leaves_the_disposition_intact`.

### Item 2: capture mask reads (`337c0f9fe`)
- (a) The recorder's wrapper re-read is gone: `bind_reads(base=...)` takes only the base read.
- (b) The base table-prefix mask is recorded at every boundary.
- (c) The loop keeps the latest wrapper mask: the kind a mask, replaced after RR78 steps and after AO swaps. It passes
  the mask to the last kind b row (`after_rr(..., wrapper_mask=)`) and to kind c (`post_scripted(...,
  wrapper_mask=held_wrapper)`). Elsewhere the wrapper layer is not applicable. Kind a copies the network mask; kind b
  and c record network `"not_applicable"`.
- (d) The masks coverage check (now part of the B3 rebuild) accepts "not applicable" for the wrapper layer where item 2
  allows it and requires a wrapper mask at kind a.
- The game is unchanged: the loop makes the same `env.action_masks()` calls as before and keeps their results.
- **Tests.** `test_mask_layers_are_separate_read_facts`, `test_the_recorder_makes_no_wrapper_or_network_mask_call`,
  plus the masks leaves in the per-family sweep.

## Numbered constants and interpretations

1. **Wrapper "not applicable" is `None`.** The unedited `round32_rules.mask_layers` special-cases only the network
   string `"not_applicable"`, so the wrapper layer records `None` where A2 item 2 says "not applicable".
2. **`EVAL_PAYLOAD_KEYS`**: the frozen key set of an `rr_log` evaluation payload. A key outside it fails `firings`.
3. **R pair statistics are not compared** (`a`, `status`, `mean_old`, `mean_new`, `wins`, `r`, `lb`). The archive holds
   no per-pair evidence for them. The pair count must equal `preflight_attempts`, `(i, slot)` must be unique, the
   passing count must equal `passing`, and the sale and buy must resolve against the state. Open point 2.
4. **Visit rule**: visit = `start_shop` + the number of beaten blinds whose `end_step` < step, where `start_shop` is 1
   when the game starts in an installed shop (the fixture) and 0 otherwise. Checked on 224 real rows.
5. **R pair keys**: `i` is the sold joker's board index and `slot` the shelf slot.
6. **AO swap steps** have no events. They come from `ao_log` (step + i for i < swaps).
7. **Event rule labels** `RR_LABELS = ("RR", "RAO")`: rerolls and trades.
8. **`IDLE_TYPES`** {15..20} and **`CARD_SELECT`** {0, 1} copy `balatro_wrappers`' constants, so the checker needs no
   wrapper import. The wrapper rebuild masks the idle types from the table mask. It does not model `bell_guard` or
   swap masking; on the real games it matched every kind a row.
9. **`FINAL = ("complete", "capped", "interrupted")`**: the snapshot accepts an interrupted production run without
   checking A2's condition "only if the caps prevent a resume". The snapshot records disposition `interrupted`, so the
   analysis driver and the coordinator see it and decide; the code does not judge whether a resume still fits the
   caps. Certification needs `complete`.
10. **Another platform's ledger** is accepted only at `HOST_LEDGER`'s path on that host (a Mac certification read on
    Linux names the Mac's path).
11. **`FILE_LIMIT = 4 MB`** (RLIMIT_FSIZE per worker file; the largest real file is under 0.5 MB), **`FILES_PER_GAME =
    8`** (6 seen), **`DISK_MARGIN = 32 MB`** per in-flight game, **`LOG_LIMIT = 16 MB`** (the unit's LimitFSIZE),
    **`STOP_GRACE = 900 s`** past the deadline before `RuntimeMaxSec` kills the unit.
12. **Settlement bound**: wall time from the start row to now, in practice, because the launcher's `--collect` units
    leave no timestamp once they end (the `InactiveEnterTimestamp` branch fires only for a unit systemd keeps). The
    bound never undercharges; it overcharges by the delay before settling. A Mac run has no unit either.
14. **A pre-fix start row** (no `pid`) settles only from another boot.
13. **`ISOLATION_ASSERT`** is matched by text in the worker's error. If `_captured`'s message changes, the test
    `test_a_pin_failure_or_an_isolation_assertion_in_a_worker_invalidates_the_pass[isolation]` fails.

## Smoke

At the final code, head `f1265b72b` (clean tree), on Linux in a systemd user unit
(`r32fixc-smoke13.service`, built by `linux_unit_cmd` with `-p CPUAffinity=0-3` added for this smoke), `nice -n 10`, 2
workers, charged to the campaign ledger `~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl`:

```
round32_dispatch.py run identity --out runs/round32_fixc_smoke/walk13 --platform linux --workers 2 \
    --hard-hours 22.0 --host-ledger <campaign ledger> --walk 13
```

- **Copy-deals played (A2 disclosure): 1:980607 only, capture off and capture on (2 games).** No other game was played
  in this pass.
- Started 16:57 SGT (08:57 UTC), stopped at 17:05 SGT. Exit 0, `closed: complete`, identity pass on 1 of 1 pair, on/off
  identical. All 11 coverage fields pass on the capture-on game, including `masks`: the kind c wrapper mask that
  failed on fix A's pre-A2 capture now passes. Bytes: line 261,781, public 61,751, hidden 44,527, records 36,298,
  fixtures 61,159.
- Host ledger: the start row carries `pid`, `boot_id` and `unit: r32fixc-smoke13.service`; the stop row charges
  448.6 active seconds (run ID `20261124T085732-74c9ed9b`). The unit is inactive afterwards, so nothing needed
  settling.
- `accepted_snapshot(out, recheck_coverage=True)` returns disposition `complete`, host `linux:lostcase`, digest
  `d4ba9409b95157e4…`, and `verify_snapshot` holds. `certification_failures` refuses the smoke, as it must: walk
  `[13]` and 1 of the 30 identity keys per cell.

## Tests at the final head

All on Linux, `py-rust023`, `nice -n 10`, cores 0-3:
- `tests/test_round32.py`: 93 passed (7 min 33 s) at `4764528e9`; the 5 probe tests added in `f1265b72b` pass.
- At `87bf1f157`: `tests/test_round32_dispatch.py`, `tests/test_round31_dispatch.py`, `tests/test_round32_rules.py`,
  `tests/test_ao_rule.py`, `tests/test_round31.py`, `tests/test_round30.py`: **338 passed**, none skipped (8 min 22 s).
  `test_round31.py` and `test_round30.py` cover the other routes through the changed `rust_scripted_shop._play_seed`.
- At `87bf1f157`: the 10 r2 probe tests in `tests/test_round32.py` pass. The rest of the file is unchanged since the
  93-pass run except for the visit probe's row choice.
- `tests/test_round32_rules.py` is unedited and passes against the new capture and checker.

## Open points

1. **The wrapper "not applicable" value is `None`** (interpretation 1), not the string A2 item 2's text names. The
   coordinator should reconcile it with the analysis checkout, which is editing `round32_rules.mask_layers` now: either
   the rules side reads `None` as not applicable, or the capture switches to the string once the rules accept it.
2. R pair statistics (interpretation 3) are not rebuilt; a changed `mean_new` alone passes coverage. Rebuilding them
   needs R's evaluation inputs, which the archive line does not hold.
3. The B6 Walk probe in r2 is on the rules side (`round32_rules.py`, the analysis checkout), not here.
4. A2 items 3-6 belong to the analysis checkout and are not implemented here.
5. The Mac launcher has no systemd unit: a Mac settle charges to now, and the Mac has no `RuntimeMaxSec`. The Mac is
   not used in this pass.
6. Interpretation 9: whether the caps prevent a resume of an interrupted production run is a judgment for the
   coordinator; the snapshot only exposes the disposition.
7. The settle changes after the smoke (`run_processes` resolving `--out`) touch only settlement, which the smoke did not
   exercise (it stopped cleanly), so the smoke was not rerun.
