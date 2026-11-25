# Stage 2b A9 tests report: red tests for amendment A9 v3 FROZEN

Brief: `round32/p2_stage2b_a9_tests_brief.md`. File: `tests/test_round32_p2_stage2b_a9.py`. Tests only; no script or
existing test was edited.

## Result

**57 tests: 14 red, 43 guards.** Every red test fails on its last assertion: `direct_pilot_eligible` is True where A9
gives False, and `exposure["note"]` is empty. Every fixture check passes. Each fixture check confirms the cell states
and confirms that the reference calculator gives the declared verdict and failing check.

| Head | Estimator | Result |
|---|---|---|
| 8bee8de53 (brief head), archived with `git archive` to `jobs/round32_p2_stage2b_a9_tests/head/` | as committed | 14 failed, 43 passed |
| 70aa8eb21 (worktree HEAD at commit time) | adds only the `_pilot` timing bool guard (r2 fix E7) | 14 failed, 43 passed |

The A8 suite also passed in the archived copy (10 passed), which confirms the harness works.

Command (Linux, cores 4-5, nothing in `/tmp`):

```bash
TMPDIR=$PWD/jobs/round32_p2_stage2b_a9_tests/tmp taskset -c 4,5 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q \
  tests/test_round32_p2_stage2b_a9.py --basetemp jobs/round32_p2_stage2b_a9_tests/tmp/pytest -p no:cacheprovider
```

## How the tests work

Each member builds a synthetic K1 world with the stage 2b `World`, runs `estimate` and checks three things in order:
1. The cell states the member depends on: validated, `coverage_case`, support and AUC bounds.
2. `_reference`, A9 v3 computed from the estimator's public per-cell outputs (`change_A`, `change_B`, `N`, `support`,
   `auc_pooled`, `auc_rule`), gives the declared verdict and failing check. So each world isolates the check it claims
   to test.
3. The estimator's `direct_pilot_eligible` and the row's note.

Every number in the docstrings was derived by hand. The reference reproduces the seats' round 3 tables exactly:
- the probe and the fourth world: 0.335;
- the positive controls: 0.608;
- Opus straddle: upper 0.375, lower 0.450;
- Opus direction: bank B [-0.042, 0.058];
- Sol direction: bank B [-0.100, 0.100], lower 0.380;
- Sol straddle at 0.6433 and 47/75: lower 0.385 and 0.368.

## Tests

| # | Test (members) | World | Red or guard | Why |
|---|---|---|---|---|
| 1a | `test_guard_route_worlds_are_not_eligible_before_the_refusal` (7) | every route world, full coverage | guard | Not eligible before the refusal: the probe and the fourth world by the lower endpoint, the straddles by E straddling, the direction worlds by unusable E. The pilot coverage set is empty. |
| 1b | `test_refusal_route_is_blocked` (8) | probe; Opus straddle; Opus direction; Sol direction; Sol straddle at 0.6433 and at 47/75; Sol fourth, refused and unfinished | red | After one Small clear is refused (or left unfinished), the A8 item 3 code says eligible. A9 fails one check: lower for the probe and the fourth world, upper for the straddles, direction for the direction worlds. The note must name that check and A8-Small. |
| 2 | `test_guard_positive_controls_stay_eligible` (5) | probe and fourth world at all-later E_max 9/10, before, refused, unfinished | guard | Eligible throughout, with the reference's lower endpoint at 73/120 = 0.608. A fix that refuses everything fails here. |
| 3a | `test_fourth_world_small_enters_by_allocated_support` (1) | Sol fourth, refused | red | After the refusal, Small is neither validated nor an A7 coverage case. It has 2 allocated clears and 10 possible, and its own AUC upper bound is 8/26. Activation by allocated support (clarification 2) adds Small, so the lower endpoint is 0.335 and the rule is not eligible. Activation by possible support would leave Small out: 0.510, eligible. |
| 3b | `test_guard_cells_outside_the_additional_case_stay_out` (2) | `no_own_clear`: no Small clear in K1's frame. `own_auc_active`: 10 allocated clears, own AUC [0, 0]. K2 supplies the pooled support in both. | guard | Small stays out of the set and the rule stays eligible (0.510). With Small forced in, the reference gives 0.335, so the guard bites. |
| 4 | `test_outside_credit_subtracts_every_pilot_cells_emax` (4) | helpful Small cell (contribution +1/40, E_max 1/10), refused; all-later E_max 0.52, 0.47, 0.60, and 0.60 with two harmed Boss winners (W = 1/15) | 3 red, 1 guard | The credit subtracts the E_max of a pilot coverage cell whose contribution is positive. At 0.52 the credit is 0.02 and the lower endpoint 0.320. At 0.47 the credit is -0.03, kept negative, and the endpoint 0.270. The code says eligible in both (0.42 and 0.37). With W, the endpoint 0.400 reaches the floor but 0.400 - 1/15 = 0.333 does not; the code says eligible (0.433). At 0.60 without W both rules give eligible (guard). |
| 5 | `test_direction_runs_at_every_conversion` (2) | `conv_bank_A`, `conv_bank_B`, refused | red | Every check passes at the main conversion. At undiscounted, Small's conversion doubles: bank A goes to [-0.10, 0.30] in `conv_bank_A`, and bank B to [-0.083, 0.117] in `conv_bank_B`. Clarification 1 makes both not eligible. |
| 6 | `test_guard_published_values_do_not_move` (28) | every world and mode above | guard | Hand-derived Fractions: E at main, undiscounted and heavier; E_B at main; W (0, or 1/15 in the W world); the outside ceiling; the plausibility answer; status `unresolved`. |

Notes on coverage:
- **Item 5, first half.** "The direction check applies whatever E's value" can only be seen below the floor, because
  a yes plausibility answer needs E's upper bound below it. The two direction routes in 1b (E 0.35 and 0.10) cover it.
  The A8 item 1 direction code runs only when E clears the floor, so a fix that reuses it fails those two members.
- **Item 6.** Every row is `unresolved`, so this guard cannot see a pass or fail flip; the stage 2b suites hold those
  statuses. The reason string is not pinned, for two reasons: the concurrent r2 fix may reword it, and A9 writes its
  note to `exposure["note"]` (reading 1).
- **Item 6 reads K1 only.** The fourth world and the item 3 worlds also hold a K2 row, which is not pinned.
- **Overlap.** Test 3a and member 1b `sol_fourth-refused` run the same row; 3a adds the support and activation facts.
- **The probe.** `probes.py pilot_refusal_flip` is member 1b `sol_probe-refused`.
- **The estimator is reached through `estimate` only.** The conversions are written out in the test file rather than
  taken from the private `_conversions` helper.

## Reading needed

1. **Which field is "the row's note"?**
   - Options:
     - (a) `exposure["note"]`, the outside-reach note that `round32_p2_table.py` prints beside "direct pilot
       eligible". **Encoded.**
     - (b) the `reason` string.
     - (c) a new field.
   - **Recommendation: (a).** A9 changes no status, and `reason` is the status detail.
   - Under (b) or (c), only the helper `_note_names` changes.
2. **Bank B at non-main conversions** (freeze clarification 1, second half).
   - Options:
     - (a) Recompute bank B at each conversion from the cells' `change_B` and the conversion table. **Encoded.**
     - (b) Check bank A at each conversion against bank B at the main conversion only.
   - Under (b), `conv_bank_B` would be eligible and its member would fail.
   - **Recommendation: (a).** A direction check compares two banks at one conversion. The clarification says "every
     conversion at which E is reported", and the coordinator chose the more conservative reading.
3. **The check names in the note.**
   - Options:
     - (a) The case-insensitive tokens "lower", "upper" and "direction", plus each cell name. **Encoded.**
     - (b) Exact phrases.
   - **Recommendation: (a)**, following r2 ruling 7: no wording is pinned beyond a token.
   - The tests do not check that a passing check is left out of the note.
4. **Clamp order and "keep a negative result" cannot change eligibility, so there is no test for them.**
   - Why: a yes plausibility answer needs E's upper bound below the floor and a published ceiling above zero. The lower
     endpoint is then at most E's upper bound plus the credit. So a credit at or below zero fails the lower check
     whether or not it is clamped again. A negative raw ceiling already gives "not yes".
   - Options:
     - (a) Leave these two untested and record this argument.
     - (b) Have the fix publish the credit and the three endpoints (for example `exposure["pilot_checks"]`) and pin
       them in a follow-up test.
   - **Recommendation: (a).** A9 governs only the boolean and the note, and (b) adds an output field. Choose (b) only if
     the coordinator wants the endpoints auditable in the rule table.
   - The testable half, subtracting E_max over *all* pilot coverage cells, is test 4.
5. **A range end at exactly zero.**
   - Options:
     - (a) Not a fixed sign, as in Opus r3's script. **Encoded in `_reference`.**
     - (b) A7 item 4 as coded, where two ranges at exactly zero match.
   - No world reaches this case, so no test depends on it.
   - **Recommendation: (a)**, the stricter reading. The fix should state its choice.
6. **"Allocated own frame contains both labels"** is read as `support.rule_allocated` at least 1 for each label. A
   refused or unfinished unit is still allocated.
   - A label held only by zero-allocation units does not exercise this condition. Every own comparison is then missing,
     so the own AUC upper bound is 1, and A7 item 2 already admits the cell when the pooled gates hold. I read this
     from the code and did not test it alone.
   - The condition therefore bites only when the label is absent from the rule's frame altogether (`no_own_clear`).
   - No decision is needed unless the coordinator reads "allocated" differently.

## Scope kept

- Synthetic data only. No file under `runs/round32_phase1/` or `runs/round32_phase2/` was opened.
- Scratch files are in `jobs/round32_p2_stage2b_a9_tests/`: the archived head, `scratch.py`, `worlds_scratch.py` and
  `probe2.py`, all git-ignored.
- Only the test file and this report are committed.
