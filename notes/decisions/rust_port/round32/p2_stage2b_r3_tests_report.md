# Stage 2b r3 tests report: red tests for Sol's last-round probes

Brief: `round32/p2_stage2b_r3_tests_brief.md`. File: `tests/test_round32_p2_stage2b_r3.py`. This pass adds tests only.
It edits no script and no existing test.

## Result

**14 tests at `52a6bdbec`: 11 red, 3 guards green.** Each red test fails on the defect its probe names. The loader
members fail with "loaded" or "loaded, shortfall verdict" where a ValueError is required. The estimator test fails with
`OverflowError: int too large to convert to float`. Every construction check passes.

Command (Linux, cores 4-5, nothing in `/tmp`):

```bash
TMPDIR=$PWD/jobs/round32_p2_stage2b_r3_tests/tmpdir taskset -c 4,5 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest \
  tests/test_round32_p2_stage2b_r3.py --basetemp jobs/round32_p2_stage2b_r3_tests/tmp -p no:cacheprovider -q
# 11 failed, 3 passed in 22.85s
```

Sensitivity check. I copied `tests/` and `scripts/` at `52a6bdbec` to `jobs/round32_p2_stage2b_r3_tests/fixsim/` and
applied two one-line stand-in fixes. The first compares the indexed rows as `rc.canon(...)` in `check_ledger_prefix`.
The second adds `abs(s) < 1e308` before `math.isfinite(s)` in `_pilot`. With those fixes, this file, the r2 suite and
the a9_extra suite all pass (32 passed). So the tests go green under a minimal fix and do not over-constrain it. The
stand-in fixes are not a recommendation for the fix child's wording.

## Tests

| Test | Members | Red or guard | What it checks |
|---|---|---|---|
| `test_embedded_charge_type` | 4 edits x {`full`, `receipt_shortfall`} | 8 red | The embedded charge row's `settings.workers` is `true` for `1` (Sol's probe), `settings.workers` is `1.0` for `1`, `settings.D` is `32.0` for `32` (the nested change elsewhere) or `wall_seconds` is `20` for `20.0`. The run binding's D log is rebound (Sol's `sync`). The archived bytes, digest and receipt are untouched. `load` must raise ValueError. |
| `test_embedded_charge_type_archived_side` | {`full`, `receipt_shortfall`} | 2 red | The same `true` for `1` mismatch on the archived side. The prefix row carries `true` with the snapshot's bytes and digest restamped (`_restamp`), and the embedded row keeps `1`. `load` must raise ValueError. |
| `test_guard_genuine_archive_loads` | {`full`, `shrink`, `receipt_shortfall`} | 3 guards | The review's positive control: the genuine archive loads. It also loads with the embedded row's keys (top level and `settings`) reversed, which canonical JSON ignores. That second member stops a fix that compares unsorted `json.dumps` output. |
| `test_unrepresentable_timing_integer` | 4 members in one test | red (3 members), 1 guard member | Values go through a JSON round trip, as in Sol's probe. A 64 s row followed by a `10**400` row for the same unit must give the `pilot_cost` of the 64 s row alone (the probe). `10**400` alone and `-10**400` alone must give the `pilot_cost` of a `false` timing, which has no subtotal. Guard: the integer `64` prices the pilot at a 64 s mean. |

Construction checks in every loader member: the genuine embedded row equals the archived row. The edited row is still
equal under Python `==`, and its canonical JSON (`round32_capture.canon`) differs. So a member cannot pass vacuously if
the fixture drifts.

Fixture. The loader tests import the r2 suite's genuine dispatcher fixture (`built`, `_reader`, `_sync`, `_rejects`,
`_loads`, `_prefix_rows`, `_restamp` from `tests/test_round32_p2_stage2b_r2.py`), as `test_round32_p2_stage2b_a9_extra.py`
does. Every load runs with launch-host state trapped. Nothing is imported from `notes/` or `jobs/`, and no run folder is
opened.

## Choices

- `-10**400` is a red member. `math.isfinite` runs before `s > 0`, so the negative value raises too.
- Large integers that still fit in a float, such as `10**300`, are not pinned. The brief does not ask for them, and a
  fix that converts with `float()` and catches `OverflowError` would keep them usable.
- `wall_seconds` `20` for `20.0` is an extra member beyond the brief's three. It is a top-level change that Python
  `==` hides, and canonical JSON catches it.

## Reading needed

One item. If the fix child normalises numbers (for example, treats `1.0` and `1` as equal) instead of comparing
canonical JSON, the `1.0`, `32.0` and `20` members stay red.
- Option A (recommended): keep them. The brief names `1.0` for `1` as a required member, and canonical JSON tells
  them apart.
- Option B: drop the float-for-integer members and keep only `true` for `1`. That would weaken L9 below what the review
  asks.

## Left in place

`jobs/round32_p2_stage2b_r3_tests/` holds `explore.py` (a fixture look-up), the pytest temp folders and the `fixsim/`
copy. That folder is outside git. Removing it needs the owner's approval.
