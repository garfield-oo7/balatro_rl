# Stage 2b r2 tests: report

Brief: `p2_stage2b_r2_tests_brief.md`. Review: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md`.
Tests: `tests/test_round32_p2_stage2b_r2.py`, 12 tests. All 12 are red. The scripts under test are as at stage 2b
`e76e126d7` plus stage 2a `cbbffa198`. After `25d1a4658` the only change under `scripts/` is the wiring child's new
`round32_p2_campaign.py`, which no tested module imports. Every guard member passes. Every other member fails because the loader or
estimator accepts it ("loaded"). No member fails on another check or another exception.

Run (21 s on 4 cores):

```bash
env TMPDIR="$PWD/jobs/round32_p2_stage2b_r2_tests/tmpdir" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 taskset -c 0-3 \
  ~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_r2.py \
  --basetemp jobs/round32_p2_stage2b_r2_tests/tmp -p no:cacheprovider
```

## Fixture

The loader tests do not use `lf.Case`. They use Sol's `genuine` fixture, rebuilt in the test file. A real timing
launch and run launch go through `dispatch.main`, and `write_dlog` writes the D log. There are five variants: full
caps, shrink (cap 10), a receipt-backed shortfall, a no-prepared-unit shortfall, and a full-cap run with a refusal
whose reason is unrecognized. The launch folder is renamed after the build. Each test copies only the reader-side
files. Every load traps `implementation`, `runtime`, `gethostname` and `verify_dlog`.

The new loader input is `load(..., ledger_prefix=None)`. It takes bytes or a path, and the test header defines it.
The tests pass it only when `load` has that parameter. At this head, therefore, only the L9 tests fail on its absence.

## Probe to test

| Finding | Probe | Test | Red reason at head |
|---|---|---|---|
| E7 | `pilot_bad_timing` | `test_pilot_bad_timing` | `active_seconds` true is priced as 1 s (subtotal 3.75). |
| T2 | `auc_interval_table` | `test_auc_interval_table` | The Markdown cell row has no AUC rule or AUC pooled interval and no "interval" label. An absent interval shows no "unavailable". |
| L7 | `nonmaximal_shrink`, `full_work_units`, shortfall search | `test_nonmaximal_shrink` | Cap 9 with a false search loads. A changed search count, `full_work_units` off by 1 or 11, and a receipt shortfall's dropped or changed search entry all load. |
| L8 | `charge_binding` | `test_charge_binding` | An embedded charge row with a wrong or missing `manifest_sha256` or `settings` loads. The edit is mirrored into the prefix. |
| L8 | `ledger_path` | `test_ledger_path` | A receipt ledger path that differs from the snapshot path loads, in either direction and on a shortfall. |
| L8 | `runtime_mismatch` | `test_runtime_mismatch` | A binding runtime that is null, missing or different loads. So does a receipt runtime that is different or null. |
| L9 | `ledger_snapshot` | `test_ledger_snapshot` | `load` has no `ledger_prefix`. The probe's claimed snapshot loads. So do a missing prefix, a changed byte, a dropped line, one extra row in the count, extra charged seconds, and a differing charge row. |
| L9 | (brief item 2) | `test_ledger_snapshot_genuine_prefix` | Fails only because `load` has no `ledger_prefix`. With a shim that accepts the input, the genuine prefix loads as a file and as bytes. |
| L10 | `no_receipt_metadata` | `test_no_receipt_metadata` | `full_work_units` that is 0, +1 or removed loads. So do a charge row and a nonempty search. |
| L10 | `invalid_refusal_reason` | `test_invalid_refusal_reason` | Unrecognized, empty and null shortfall reasons load. So does a refusal reason that the producer wrote in a scoring run. |
| L11 | `malformed_finished_records` | `test_malformed_finished_records` | A draw of true or 1.0 loads. So do an unsupported pair with scored cells and an unsupported pair with only the control's cells unsupported. The guard checks that the genuine unsupported draws load, score, and count as missing mass ("private history"), but not their exact weight. |
| L12 | `implementation_digest` | `test_implementation_digest` | `not-a-digest`, 63 hex digits, 64 non-hex characters and an extra non-digest file all load with no accepted identity. |

## Setup edits

None. No existing test was edited.

## Reading needed

1. **Existing fixtures that the fix will turn red.** These are not edited, because the brief allows only edits that
   the new input forces. Options: (a) the coordinator lets the fix child make these setup-only edits; (b) the tests
   child makes them now. Recommendation: (a).
   The list comes from a grep of the three loader test files for hand-built shrink logs, refusal reasons and identities. Nothing else was found.
   - `tests/test_round32_p2_load.py:145`: `Case`'s ledger snapshot is fake (bytes 80, sha256 "0" x 64, no prefix).
     `Case.load` (`:191`) and `test_round32_p2_stage2b_r1_extra.py:137` `_load` pass no prefix. Under L9 they need a
     real prefix and a matching snapshot.
   - `tests/test_round32_p2_stage2b_r1.py:129`: `_case` writes the same fake snapshot (L9).
   - `tests/test_round32_p2_load.py:50`: `charge_of`'s row has no `manifest_sha256` or `settings` (L8).
   - `tests/test_round32_p2_load.py:171`: the binding runtime is `{"python": "x"}`, but the receipt's is `RUNTIME`
     (L8).
   - `tests/test_round32_p2_load.py:132-155`: the `Case` D log has no `shrink_search` (L7: `choose_D` gives `[]` at
     the full caps). The shortfall forms at `test_round32_p2_load.py:274` and `test_round32_p2_stage2b_r1.py:629` also
     lack `choose_D`'s full search (L7).
   - `tests/test_round32_p2_stage2b_r1_extra.py:92` `_no_receipt_shortfall` keeps `Case`'s non-null charge row and
     has no `shrink_search` (L10).
2. **The prefix for the no-receipt shortfall.** The prefix could be required (with the empty prefix accepted), optional,
   or never consulted. Left out. Recommendation: optional, and verified when given.
3. **The TSV.** The review notes that the TSV has no intervals either. Options: (a) the Markdown only; (b) per-cell
   intervals in the TSV too, in the `effect_by_cell` field or a new column. Recommendation: (a) for this round,
   because the TSV has one row per rule and window, not per cell. Left out.
4. **The unsupported form's cell reasons.** The frozen writer sets each cell's reason to the pair's reason. Options:
   (a) require only that every cell of both arms is "unsupported", which is what the tests do; (b) also require each
   cell's reason to equal the pair's. Recommendation: (a), because the estimator reads the pair's reason. Left out.
5. **The digest form for L12.** Options: (a) 64 lowercase hex digits, any non-empty key; (b) also accept uppercase;
   (c) also require keys named `*.py`. Recommendation: (a), the form `hexdigest()` gives. Uppercase digests and the
   key form are left out.
6. **Missing keys in the no-prepared-unit form (L10).** Options: (a) a missing `charge` or `shrink_search` is refused,
   because the frozen writer always writes `null` and `[]`; (b) a missing key counts as null or `[]`.
   Recommendation: (a). Left out. A missing `full_work_units` is tested as a failure.
7. **T2 wording.** Options: (a) pin no label, which is what the tests do: they parse the numbers, accept 6
   significant figures or 4 decimals, and require the word "interval" in the header or the row; (b) pin a header
   text such as "AUC rule interval". Recommendation: (a).

## Housekeeping

A run of Sol's probe while timing the fixture left `jobs/p2s2b_cr_sol2/fixture-iusjh1nk/`, which is git-ignored and
was not removed.
