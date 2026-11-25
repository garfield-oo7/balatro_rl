# Two-seat ruling: the gate's r3 fix route (two questions)

**Context.** The replay gate (`scripts/round32_replay_gate.py`, stage 1) got code review r3, the last round:
`notes/decisions/advisor/round32_p2s1_code_review_sol_r3.md`, probes `facts/p2s1_cr_sol3/probe.py`. The pre-declared
route (`round32/process_note_review_rounds.md`): no round 4; the coordinator applies fixes whose acceptance is a named
probe (the probe becomes a test); anything needing judgment goes to the Sol + Opus council. A tests-only child wrote
`tests/test_round32_p2_stage1_r3.py` (red at `2eb715f34`; its header binds the interfaces) and raised two questions.
Background: AGENTS.md "Tests: the minimum, then run" (the owner judged the testing over-engineered).

**Q1. A correct G6a fix collides with harness setup in older tests and probes.** G6a requires the one-run claim to
depend only on verified inputs, ignoring path components the acceptance reader ignores. Two r2 tests
(`test_G6b_retry_binds_the_verified_input_snapshot`, `test_G6c_an_invalid_out_never_spends_the_claim` in
`tests/test_round32_p2_stage1_r2.py`) and four r3 probes (`copied_nonempty_out`, `disappeared_verdict_after_rename`,
`transient_out_replacement`, `corrupt_receipt_can_be_restored`) build several OUTs with identical synthetic content
through the real claim registry and expect each to run as attempt 1. Under a correct fix the second is refused. The
r3 tests avoid this by giving every scenario its own claim root (`gate._claims_root()` replaced). Options:
(a) let the fix child change only the claim-registry setup of those two r2 tests (an isolated claim root per
scenario, assertions untouched) and run the four probes with an isolated claim root per probe (via an environment
override the production launcher never sets, recorded in the freeze row), counting them as "rerun unchanged";
(b) a different construction you name; (c) keep them as they are (then G6a cannot be fixed without failing them).

**Q2. Red test members beyond Sol's named probes:** G1 Check 2 members with a float type; G2's exact status
"ambiguous" (the probe asks only "not equal"); G4 a receipt failure on a game that qualifies; G5 deleted, replaced and
imported-before modes; G6c capture path as a file, and an empty ledger. Options: keep all as acceptance; keep a subset
you name; drop them.

**Verdict.** For each question, the option and any verbatim text. End with `Q1: (a|b|c)` and `Q2: keep|subset|drop`.
Read-only except your output file; no games; no commits.
