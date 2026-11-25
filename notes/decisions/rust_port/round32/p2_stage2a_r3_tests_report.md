# Stage 2a r3 tests-only report: Sol r3's named probes as red tests

Brief: `p2_stage2a_r3_tests_brief.md`. Review: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r3.md`. Probes:
`facts/p2s2a_cr_sol3/probe_r3.py`. Code head: `b50b576b5` (the stage 2a scripts are unchanged between it and this
commit's parent; only the stage 2b scripts `round32_p2_estimate.py`, `round32_p2_load.py` and `round32_p2_table.py`
differ).

## Test count

`tests/test_round32_p2_stage2a_r3.py`: 17 tests. 16 red at `b50b576b5`, 1 green guard (K4 and K5 rank id).

Shared files: edits 2 to 4 below touch three stage 2b test files that the stage 2b fix child also works in
(`tests/test_round32_p2_load.py`, `tests/test_round32_p2_stage2b_r1.py`, `tests/test_round32_p2_stage2b_r1_extra.py`).
At commit time those files held only these edits. The stage 2b fix child should pick up this commit before it edits
them.

Run: `TMPDIR=jobs/round32_p2_stage2a_r3_tests/tmp ~/.cache/jdvenvs/py-rust023/bin/python -m pytest
tests/test_round32_p2_stage2a_r3.py --basetemp jobs/round32_p2_stage2a_r3_tests/tmp/bt` (about 70 s, one core).
Output: `jobs/round32_p2_stage2a_r3_tests/r3_head.out` (git-ignored).

## Probe to test map, with red reasons

Every red line came from a run at this head. Each test fails at its final assertion, with the probe's own message.
Every guard inside it passed in that run.

| Finding | Probe | Test | Red reason at `b50b576b5` | Guards inside (green now) |
|---|---|---|---|---|
| A3 (K4, K5) | `engine_legal_tuples_rank_id` | `test_engine_legal_tuples_rank_id` | green (guard test) | all three selectors use (1,) |
| A5 | `route_outside_scope` | `test_route_outside_scope` | `input_failure` admits the out-of-scope kind (b) descriptor. | in-scope kind (b) admitted by `input_failure` and `route_failure`; out-of-scope kind (a) exit without RR78 admitted; with RR78 refused |
| D1 | `m2_shop_phase` | `test_m2_shop_phase` | `prepare` returns "unsupported" ("not a shop anchor (shape pack_tag, ...)"), not "reconstruction gap". | gate binds the clean row; gate refuses the mutated row |
| D2 loader | `capture_schema` | `test_capture_schema` | `docs_of` returns the documents with hidden schema "wrong/hidden". | the clean pinned game loads |
| D3 | `uncovered_capture_root` | `test_uncovered_capture_root` | `main` timing launches with roots that do not cover the relocated capture root. | none |
| D4 | `receipt_changed_after_timing` | `test_receipt_changed_after_timing` | `write_dlog` accepts a receipt whose manifest digest was changed to match changed units. | the changed units with the genuine receipt are refused ("did not time this full-cap manifest") |
| D4 | `scoring_changed_after_timing` | `test_scoring_changed_after_timing` | `verify_dlog` accepts a changed scoring manifest with its digest recomputed. | genuine D log verifies; forecast x 100 refused; D 128 at full caps refused ("largest D") |
| D4 | `portable_missing_provenance` | `test_portable_missing_provenance` | `verify_receipt` accepts a receipt stripped of manifest, runtime and charge (D log charge deleted). | genuine receipt passes |
| D4 | `launcher_pin_boundary` | `test_launcher_pin_boundary` | `main` timing launches on a byte-identical copy of the campaign's pinned ledger. | `write_dlog` and `verify_dlog` refuse a copied ledger ("pinned host ledger") |
| D5 | `nonmaximal_shrink` | `test_nonmaximal_shrink` | `verify_dlog` accepts a coherent shrink D log at cap 1. | writer picks D 32 at a cap between 1 and 600; the writer's own shrink D log verifies (added; r2's `test_d4_dlog_forecast_change_after_shrink` already requires it) |
| D6 | `unit_inconsistent_pair` | `test_unit_inconsistent_pair` | `validate_unit` accepts both members: NaN cash difference; save on an uncleared cell. | the complete stored unit validates |
| D6 | `timing_incomplete_pairs` | `test_timing_incomplete_pairs` | `_timing` exits 0 on 32 empty records per bank. | `_timer` timing exits 0 |
| D7 | `deadline_during_power_probe` | `test_deadline_during_power_probe` | worker killed at 2.125 simulated s against a 0.5 s limit (want <= 0.625). | none |
| Isolation | `isolation_after_other_worker_failure` | `test_isolation_after_other_worker_failure` | no fatal row: the routine error broke collection, the isolation assertion was only logged as killed. | two routine crashes leave no fatal row (added); `isolation_stops_new_outputs` |
| Storage | `timing_disk_cap` | `test_timing_disk_cap` | timing spawns with a 70,000-byte host output at a 70,000-byte cap. | `disk_cap_resume` |
| Storage | `disk_replacement_peak` | `test_disk_replacement_peak` | publication attempted at a 50,683-byte peak against 50,000. | none |
| Storage | `disk_untracked_attempt` | `test_disk_untracked_attempt` | a fresh OUT launches; the first no-spawn attempt's exit artifact is not in the inventory. | the first attempt spawns nothing and writes `exit.json` |

"(added)" marks a guard that is not a probe member. Each one passes now and checks the review's "keep" clause (or the
writer's own output), so a fix cannot pass by over-refusing.

Harness differences from the probes (no assertion changed): `HERE` is `tmp_path`; where a probe calls
`round32_p2_dispatch.main`, a `SystemExit` (an argparse refusal before any launch) is caught and counts as a refusal.

## Fixture edits (tests only, no assertion changed)

1. **Call 2**, `tests/test_round32_p2_stage2a.py` `_exact_timing`: the exact-wall process double now returns a valid
   synthetic draw record for every draw of both banks (status ok, cash difference 0, every requested cell cleared
   without a save, all five flags false, exit cash 4, one hand decision, no adapter use, a start hash and an empty
   trace), not `{}`. The deterministic clock and the real ledger charge are unchanged. Checked: `unit_problems` of the
   stored unit of that output is empty.
2. **D4**, `tests/test_round32_p2_load.py`: new setup helpers `RUNTIME`, `LAUNCH`, `with_provenance(receipt,
   timing_units, ledger_path)` (adds `units_sha256`, `runtime`, `charge`) and `charge_of(receipt)` (the D log's
   `{"index": 0, "row": ...}` charge row in `_launch`'s ledger-row shape). `Case._dlog` gives its receipt these
   fields and its D log `charge` and `full_work_units`. `test_timing_shortfall_gives_every_roster_rule_the_shortfall_reason`
   gives its shortfall receipt the same fields and its D log the charge row.
3. **D4**, `tests/test_round32_p2_stage2b_r1.py`: `_receipt` adds the production fields (before `over`); `_case`
   sets the D log's charge row from its receipt; `_shortfall_form` sets the charge row of its shortfall receipt;
   `test_optional_keys`'s `strip` setup calls `lf.retimed` after it recomputes the timed manifest digest.
4. **D4**, `tests/test_round32_p2_load.py` `retimed(dlog)` (setup helper): when a setup recomputes the D log's
   `timing_units_sha256`, the receipt's `units_sha256` and the D log's `receipt_sha256` follow (the receipt timed
   that manifest). Used by edit 3 and by `tests/test_round32_p2_stage2b_r1_extra.py`
   `test_score_accepts_reproduced_keys_beside_documents_without_keys`. Without it those two setups are refused at
   this head ("the full-cap evidence is not the timed manifest"), because `dlog_failures` already checks a receipt
   that carries its provenance.

Evidence for edit 2 and 3: with `dlog_failures` wrapped to refuse a successful receipt or D log that lacks the
`RECEIPT_BINDING_KEYS` or `DLOG_BINDING_KEYS` (a simulation of the D4 fix, a pytest plugin under
`jobs/round32_p2_stage2a_r3_tests/plug/`), 20 of 175 loader and stage 2b tests failed before the edits. After the edits: 175 of 175 pass both with and without the simulation
(`jobs/round32_p2_stage2a_r3_tests/strict3.out`, `base3.out`). Before them, without the simulation: 175 of 175
(`base.out`).

Evidence for edit 1: `tests/test_round32_p2_stage2a.py`, `_r1.py`, `_r1_extra.py`, `_r2.py` and
`tests/test_round32_p2_writers.py` pass after the edit, 107 of 107 (`s2a.out`, 11 min on 2 cores).

## Reading needed

1. **r1's `_worker_out` holds records the D6 fix will refuse.** `tests/test_round32_p2_stage2a_r1.py` `_worker_out`
   (used by many stage 2a tests as a worker output, and by r2's `_genuine` timing worker) puts a save on a
   "not_cleared" cell (control draws 6 and 21, treatment draws 5 and 20, in both banks) and sets
   `refused_first_action` without `refused_recorded` (control draws 3, 14 and 25, treatment draws 2, 13 and 24),
   counted by a check over `_worker_out(TOKEN, 32)`. Once `unit_inconsistent_pair` and
   `timing_incomplete_pairs` pass, those publishes and r2's `_genuine` timing are refused. Options: (a) a ruling
   lets the fix child make `_worker_out`'s records valid the way the probe's `complete_worker` does (fixture only, no
   assertion); (b) leave it and accept the existing tests going red. Recommendation: (a). Left out here: the brief
   names only the call 2 and D4 fixture edits.
2. **How `main` learns the campaign pin (D3, D4 ruling 6).** `launcher_pin_boundary` and `uncovered_capture_root`
   call `main(["timing", ...])` with no campaign record. They pass only if `main` refuses without one, or derives the
   pin from somewhere other than argv. Then `cases._exact_timing` and r2's `_genuine` (both call `main` timing with
   no campaign record) also refuse, and most D-log fixtures break. Options: (a) `main` takes a pinned campaign record
   argument and refuses without it; the fixtures that call `main` timing get a synthetic pinned campaign
   (`writers._campaign`) as a fixture edit; (b) a default pin location read by `main`. The review and frozen texts do
   not name the interface. Recommendation: (a), with the argument name chosen by the fix child and the fixture edit
   ruled on. Left out here: a positive control (a pinned timing launch reaches `_launch` with roots covering the
   capture root), because it needs that interface.
3. **Ledger totals in the D4 compatibility fixtures.** The loader fixtures' ledger record says one row charging
   100 s, while the embedded charge row now charges the receipt's 300 s. The portable check reads no ledger, so this
   passes now. Options: (a) the portable check does not compare the charge row with the recorded ledger totals (the
   host check in `verify_dlog` does); (b) it does, and the fixture moves to a 300 s charge and a 1200 s hard cap
   (remaining 900 s, so D and the forecast stay). Recommendation: (a). Edits left as in (a).
4. **"Successful receipt" and a shortfall that carries a receipt (D4, call 6).** The review requires provenance for
   any successful receipt and keeps the no-receipt shortfall. A no-fitting-allocation shortfall D log carries a
   receipt. The two such fixtures now carry the production fields and a charge row, so either reading passes them.
   No test here asserts which reading applies.
5. **A5 in `prepare`.** The test checks worker admission and arm entry. `prepare` reaches the same
   `route_failure`, but an out-of-scope kind (b) capture row was not built. Not a reading; noted for coverage.

Note for the fix child (settled by the probe, not a reading): the probe's `timer` passes `_timing` an `args` with
only `ledger`, `workers` and `cap_seconds`. A timing disk-cap check must read `disk_cap_bytes` and `host_output` with
defaults, as `_run` does, or `_timer` (the setup of 11 tests) breaks.
