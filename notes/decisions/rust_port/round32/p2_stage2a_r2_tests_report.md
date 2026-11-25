# Stage 2a r2 tests-only report: Sol r2 as red tests

Brief: `p2_stage2a_r2_tests_brief.md`. Review: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md`. Code
head: `bd6e6f5b1` (the scoped scripts did not change between it and this commit's parent).

## Test counts

| File | Tests | New | Red at `bd6e6f5b1` |
|---|---|---|---|
| `tests/test_round32_p2_stage2a_r2.py` | 17 | 17 | 17 |
| `tests/test_round32_p2_writers.py` | 15 | 6 (W3 loaders) | 6 new (module not built); the 9 old tests are unchanged in status |
| `tests/test_round32_p2_stage2a.py` | 33 | 0 | 0 (the two call 2 repairs pass) |

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2a_r2.py --basetemp
jobs/round32_p2_stage2a_r2_tests/tmp` (about 90 s on 4 cores).

## Finding and bullet to test map, with red reasons

Every red line below came from an actual run at this head. Each test also holds guards (members that pass now, so a
fix cannot over-refuse). Its docstring names them.

| Finding / bullet | Test | Red reason at `bd6e6f5b1` |
|---|---|---|
| A3 `engine_legal_tuples` | `test_a3_engine_legal_tuples` | K4, K5, K9 return None or SkipPack when U_T's top tuple is illegal and another is legal (6 of 12). |
| A3 `unknown_target_info` | `test_a3_unknown_target_info` | `int(None)` TypeError in `_ut` for K4, K5, K9 (6 of 9). |
| A4 `ox_enabled_unknown_after_boss` | `test_a4_ox_enabled_unknown_after_boss` | Ox flag absent, None or "false" reaches hand policy (3 of 5). |
| A4 `boss_eval_engine_contract`, ruling 7 | `test_a4_boss_eval_engine_contract` | A Boss `round_eval` at the entry ante credits A5-Boss and A8-Boss (2 of 6). The real-engine part is a guard and passes. |
| A5 `rr_route_binding` | `test_a5_rr_route_binding` | 9 of 26: four route-breaking descriptors (kind (b) with Reroll first, in-scope exit without RR78, kind (c) with Reroll first, kind (a) non-exit with RR78 facts) admitted by `input_failure` and at `play_pair`; `_launch` spawns the probe's kind (b) case. The other four are already refused by the map's descriptor check (guards). |
| D1 `m2_required_fields` (4 gaps + trade binding) | `test_d1_m2_required_fields` | 14 of 21: public doc without copy or deal; scripted exclusions differing in next, rule, k, outcome or firing; helper without `card_sids`, `cards` or `entity_sid`; final chosen sell or buy ID changed, accepted at counts 0 and 1. The trade fixture's rows get scripted exclusions that match the trade (`_trade_docs` leaves `stop:floor` on the last row). |
| D2 `malformed_capture_part` | `test_d2_malformed_capture_part` | 4 of 6: AttributeError or TypeError for records as list or string and decisions as an int; a join-failed row keeps the unverified row's firing. |
| D4 `stale_timing_manifest` | `test_d4_stale_timing_manifest` | 4 of 5: a changed public cash, descriptor visit or cells under the same unit name, and another runtime, are accepted (D 256). |
| D4 `dlog_unbound_budget` | `test_d4_dlog_unbound_budget` | 4 of 6: a hand-built receipt on an empty ledger, and the genuine receipt on an emptied, re-timed or re-moded ledger, are accepted (D 256). |
| D4 `dlog_forecast_change` | `test_d4_dlog_forecast_change` | 9 of 11: forecast, remaining cap, ledger snapshot, receipt (digest recomputed) and allocation (digest recomputed) edits verify; `main` spawns under the forecast-edited D log. |
| D4 "preserve the full-cap evidence through shrink" | `test_d4_dlog_forecast_change_after_shrink` | 2 of 4: a shrunk D log verifies with its full-cap digest replaced, or its receipt units replaced (digest recomputed). |
| D6 `incomplete_gzip_unit` (+ call 4 contract) | `test_d6_incomplete_gzip_unit` | 16 of 19: 14 incomplete members (every arm and one draw) pass `unit_problems`; an output missing one arm's flags is published; a planted such file is inherited on resume. |
| D7 `spawn_after_serialization_deadline` | `test_d7_spawn_after_serialization_deadline` | Second worker spawned at 1.02 s against 0.5 s, for payload encoding and for argv building. |
| D7 `first_worker_after_battery` | `test_d7_first_worker_after_battery` | Charge -0.35 s and -1.35 s for pauses before the first spawn. |
| D7 `kill_error_charge` | `test_d7_kill_error_charge` | Second worker not killed, SIGTERM handler not restored, no ledger charge. |
| Isolation `isolation_failure_then_resume` | `test_isolation_failure_then_resume` | 3 of 4: the exit marker has `error` None; a second run on the same OUT spawns, publishes and exits complete. |
| Disk `disk_counted_across_outputs` | `test_disk_counted_across_outputs` | 2 of 3: a new OUT launches and publishes at the prior OUT's size and at prior + half a unit. |
| Loader: pinned hashes | `test_loaders_pinned_artifacts_refuse_a_substituted_file` | `scripts/round32_p2_loaders.py` not built. |
| Loader: per-game evidence before expansion | `test_loaders_per_game_evidence_is_verified_before_expansion` | not built |
| Loader: same keys and pins after shrink | `test_loaders_shrink_keeps_first_keys_and_pins` | not built |
| Loader: deny roots cover every source, relocated root | `test_loaders_deny_roots_cover_every_source_path` | not built |
| Loader: one locked ledger for timing and scoring | `test_loaders_one_locked_ledger_for_timing_and_scoring` | not built |
| Loader: host output inventory through resume | `test_loaders_host_inventory_carried_through_resume` | not built |

The six loader test bodies were checked against a throwaway reference stub under `jobs/round32_p2_stage2a_r2_tests/stub/`
(git-ignored, never under `scripts/`). All six passed with it, so the W3 interface in the writers header can be built.
The nine old writers tests pass at this head with the call 4 edit.

## Notes on the probes

- Sol's `engine_legal_tuples` probe was red partly for the wrong reason. Its Aces had no `base.id`, so Magician had no
  preferred rank and U_T was "unavailable" for K4 and K5. The test gives the cards `id` 14. All three rules then reach
  U_T's top tuple (0,), and the red is the ranking-before-legality bug.
- Every r2 test that reaches scoring builds its D log the production way (`_genuine`): `main(["timing", ...])` on the
  run's own ledger with `sh` workers, then `write_dlog`. D and the forecast come from that D log. The probes' hand-built
  D logs (`r1._bound_setup`) would turn the isolation and disk tests green after D4 for the wrong reason.
- The disk test makes its prior output with a real run on the same ledger. It requires `main` to find that prior OUT
  from the host ledger (or a host inventory it keeps) with no extra argument. It does not pin the field or file.
- The D4 guards' later charges come from real runs on the ledger, so they do not pin the ledger row shape.
- The isolation test strips the test's own folder from the exit marker before it looks for "isolation".
- To copy the column format, I read the first three lines of the frozen `lists/sample.tsv`. No test reads it.
- Killing an `sh` worker leaves its `sleep` child holding the pipe, which adds about 30 s to the kill path. The slow
  worker in the isolation guard uses `exec sleep`. Production workers are single Python processes, so this does not
  affect them.

## Edits to existing files

1. **Call 2**, `tests/test_round32_p2_stage2a.py`: `test_q8_an_isolation_failure_stops_phase_2` now also checks
   `glob("*.json.gz")`, and `test_q8_dispatch_stops_at_one_and_a_half_times_the_forecast` now also checks
   `slow-only.json.gz`. The old `.json` checks stay. Both tests pass at this head.
2. **Call 4**, `tests/test_round32_p2_writers.py` `_raw`: every arm now names each of the unit's declared cells, with
   outcome, reason and save. It also carries `hand_decisions` and `adapter_rr78`, so the record is complete under D6.
   `test_dlog_changed_inputs_cannot_authorize_scoring_or_inherit` passes at this head.
3. **Writers header**: a W3 section defines the loader interface (`Pins`, `PinError`, `docs_of`, `units_of`) for the
   six new tests.
4. **Call 3 is not done.** `_cli`'s `_bound_dlog` is unchanged. See reading needed 1.

## Reading needed

1. **Call 3 and every hand-built D log collide with D4.** The D4 fix must refuse a receipt with no ledger charge
   (`dlog_unbound_budget`). These green tests use exactly that shape:
   - the writers W2 tests (`test_dlog_binds_...`, `test_dlog_logs_...`, `test_dlog_shrink_...`,
     `test_dlog_changed_inputs_...`), with `_receipt` on uncharged ledgers;
   - r1 `_bound_setup` users (`test_d6_resume_incomplete`, the three storage tests) and the extra tests
     `test_ruling12_...` and `test_no_unit_file_...`;
   - every `_cli` run-mode call in stage 2a, and `test_q8_resume_...`;
   - D1 too: `extra._trade_docs` leaves the last row's scripted exclusions at `stop:floor` after turning it into a
     trade. If the fix checks scripted exclusions in `_rr78_facts`, the clean case of
     `test_trade_leg_helpers_are_bound_to_the_chosen_pair` turns red. A one-line fixture fix in `_trade_docs` (set
     them to the trade's outcome and next) is the remedy; it needs the same authorization.

   No helper-only change fixes `_cli`:
   - a verifiable D log needs a timing charge on the run's own ledger, and `test_q8_cap_kills_...`,
     `test_q8_the_cap_counts_...` and `test_q8_resume_...` assert exactly one ledger row;
   - the `after-t` and `res-late` runs need a D log when the remaining cap is already spent;
   - `_units` rows carry no `units` keys and no allocation matches their name-derived hashes.

   Options:
   - (a) Authorize a setup-only switch of these fixtures to the r2 `_genuine` pattern. Allow the named ledger-row
     assertions to count run-mode rows. Allow a spent-cap run to expect a refused D log in place of "capped".
   - (b) Keep the fixtures and let D4 accept an uncharged receipt. This contradicts the review.
   - (c) Have `_cli` patch out only the receipt-charge check for Q8. This hides D4 from the CLI tests.

   Recommend (a), as a coordinator ruling like call 1.
2. **Selected D.** Must `verify_dlog` refuse a D smaller than the largest that fits, when the forecast is
   self-consistent? The review says "selected D" but does not settle it. Options: refuse (plan 6.6's largest fitting D)
   or accept any fitting D. Left out of `test_d4_dlog_forecast_change`.
3. **Isolation scope.** Does "refuse further Phase 2 work under that pass" also bar a new OUT on the same ledger? Does a
   non-isolation worker crash also bar resume? Options: OUT-scoped or ledger-scoped; isolation only or any crash. Only
   same-OUT and the isolation assertion are tested.
4. **Disk cap on resume.** Ruling 14 says "No effective cap rise on resume". Is a raised `--disk-cap-bytes` on resume
   refused, or clamped to the first launch's cap? Not tested.
5. **Out-of-scope exits.** May an out-of-scope kind (a) exit carry RR78 facts? The review lists in-scope exits only.
   Not tested.
6. **Receipt and ledger file identity.** Must a receipt refuse a byte-identical copy of its ledger at another path?
   "One pinned host ledger" suggests yes. Not tested at `write_dlog`. `verify_dlog` already checks the path.
