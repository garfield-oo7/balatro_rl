# Round 34 build fix round 3: brief (27 Nov 2026)

Goal: close Sol r3 findings 12, 13, 14 (`advisor/round34_build_review_sol_r3.md`), test first, with the smallest
change. Gate: `advisor/round34_r3_tests/test_round34_recovery.py` (3 red now) goes green, mirrored into
`tests/test_round34_fix3.py`; r1 and r2 probes and `tests/test_round34*.py` stay green. Review rounds are spent (three
done); whether this fix gets any further review is the owner's call, so keep it small enough to read in minutes.

| # | Property |
|---|---|
| 12 | An interrupted `manifest` (ledger row written, `manifest.json` not yet) can be retried with the same inputs before launch, or safely restarted, while admission still requires the published row. A pin alone never authorizes play. |
| 13 | After a nonzero producing exit with `done.json` present (driver died after writing it), a later watched segment re-verifies the cached games under bounded accounting and can then exit 0 and certify; the failed segment is never accepted as certification evidence; successful, capped, invalid and unbounded OUTs keep their refusals. `round33_watchdog.py` stays unchanged. |
| 14 | Panel export refuses a retry only when both the shared tables and every required cell file for this certified OUT are complete; an incomplete export is repaired from the same certified OUT; a complete one is preserved. |
| T | `tests/test_round34_fix2.py::test_r2_probe_certify_refuses_a_launch_ledger_that_differs_from_head` errors on the Mac: its fixture launches a synthetic Linux-shaped smoke as the live host and the Mac first-launch window check defers. Skip it off the pinned Linux host like its sibling fixtures (test-only). |

Rules: no new mechanism where a refusal or a removed path will do; no `native/`; do not edit prereg, facts, reviews or
the campaign log; do not push; no games. Run `tests/test_round34*.py`, `test_ao_rule.py`, the three probe folders,
the Round 33 suites and the suites of `record_results` callers. Add a short "Fix round 3" section to `build_design.md`.
