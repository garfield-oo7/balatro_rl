CODE: NEEDS FIXES

# Round 31 code review, round 4

GPT-6.2-Sol reviewed `ce900b316..7fbf31e77` against frozen v3, amendment A1, and the round 3 findings.

## Blocking

1. **F5 rejects a correct unranked fallback.** The new `rule_choice` branch needs `offered_disc` to verify the first largest discard. The F5 worker returns five fields and omits `offered_disc`, so `f5_result_failures` compares the valid chosen discard to `None`. I generated a shadow capture from a one-card engine fixture and timed it through the real F5 worker. The worker returned the correct discard at D=16 and on both D=8 repeats. The checker rejected both cases, and a mismatch makes the F5 gate fail. Pass the captured row's `offered_disc` into the F5 rule check while preserving its five-field equality check. Add a valid fallback retime fixture for both draw counts. [New rule check](/tmp/round31_cr_sol4/checkout/scripts/round31_check.py:473) · [F5 result fields](/tmp/round31_cr_sol4/checkout/scripts/ld_rule.py:195) · [F5 gate](/tmp/round31_cr_sol4/checkout/scripts/round31_dispatch.py:914) · [Reproduction](/tmp/round31_cr_sol4/edge_probes.log)

2. **An idle worker exit still breaks two run paths.** When startup EOF reaches the new branch, the dispatcher records `worker_exit` and the actual exit code. With no game records, the launcher never creates `ledger.jsonl`. I ran the launch path with a subprocess that exited with code 41. The standalone checker refused with “no ledger” before it could report the missing pairs as stop 8. A separate subprocess exited during the next cell's opening power probe, after the last poll. The dispatcher's next write hit `BrokenPipeError` and bypassed the worker-exit path. Create the empty ledger at launch and handle a closed worker pipe at submission as a worker failure that closes dispatch and preserves the cause. Cover startup and the cell-opening window with subprocess regressions. [Ledger creation](/tmp/round31_cr_sol4/checkout/scripts/round31_dispatch.py:856) · [Standalone read](/tmp/round31_cr_sol4/checkout/scripts/round31_check.py:1003) · [Poll and submit](/tmp/round31_cr_sol4/checkout/scripts/round31_dispatch.py:335) · [Pipe write](/tmp/round31_cr_sol4/checkout/scripts/round31_dispatch.py:486) · [Reproduction](/tmp/round31_cr_sol4/edge_probes.log)

## Should fix

- **Reject malformed first-largest offers through the checker.** A hand-built row with `offered_disc=[[0], None]` raises `TypeError` outside the existing candidate parsing guard. Parse and validate the offered targets under the same guard so the live checker can report an invalid choice as stop 8. The worker emits lists of integer lists, so this input falls outside the planned route. [Offer parser](/tmp/round31_cr_sol4/checkout/scripts/round31_check.py:474) · [Reproduction](/tmp/round31_cr_sol4/malformed_offer.log)

## Verified

- The original concurrent deadline reproduction now keeps the clean check as `pass` while a power probe is still pending. The record uses the check's completion time and the run is complete. The original startup EOF also reaches `worker_exit` without the previous `KeyError`. [Round 3 reproductions rerun](/tmp/round31_cr_sol4/deadline_probe.log)
- F8 rejects a shadow from another head after either a D=8 change or an F3 exclusion. The matching amended head passes with the same fixtures. The three post-cut mutations from round 3 now produce stop 5 for a nonzero search value, a baseline discard, and a face-down card. [Gate reproductions](/tmp/round31_cr_sol4/gate_probes.log) · [Exclusion and draw-count fixtures](/tmp/round31_cr_sol4/edge_probes.log)
- The live fallback checker enforces the first largest offer, including ties. A stopped subprocess resumed and exited cleanly through `ProcessRunner.close`. The 11 focused tests passed on Linux with two-core affinity and `nice -n 10`. The initial broader run lacked input files in the sparse checkout. I restored the required tracked inputs for the reproductions and focused rerun. No archive deal was played and no Mac job ran. [Focused pytest log](/tmp/round31_cr_sol4/pytest_focused.log) · [Subprocess verification](/tmp/round31_cr_sol4/edge_probes.log)

RECOMMENDATION: Hold Stage F launch. Fix the F5 fallback check and both idle-worker exit paths, then rerun the focused reproductions at the fixed head.
