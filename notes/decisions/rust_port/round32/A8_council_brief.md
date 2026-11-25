# Council brief: amendment A8 (stage 2b pass rule and failure veto)

**Read:**
- `notes/decisions/rust_port/round32/amendment_A8.md` (v1 draft, 2 items);
- the Sol stage 2b code review that raised them, `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md`. Read
  the section "AMENDMENT NEEDED" and its rulings on calls 9 and 10;
- the probe `validation_drop_pass` in `notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py`;
- A7 items 1, 2, 4, 10 and 18 (`round32/amendment_A7.md`), and the A7 council record
  `advisor/round32_A7_{sol,opus}_r{1,2,3}.md`;
- plan v4 sections 6.4, 6.5 and 7 (`notes/decisions/rust_port/round32_plan.md`);
- the stage 2b build report's calls 9 and 10 (`round32/p2_stage2b_build_report.md`), and the tests
  `test_E3_cell_whose_coverage_can_change_validation_is_unvalidated` and `test_E3_*` in
  `tests/test_round32_p2_stage2b.py`.

**For each item, answer:**
- Is it faithful to the frozen text?
- Is there a more conservative reading the text supports equally well?
- Could it change a status, and in which direction?

For item 2, choose between the draft and the alternative.

**Verdict per item:** AGREE, or DISAGREE with verbatim replacement text. End with `A8: AGREE` or
`A8: DISAGREE (items ...)`.

**Limits.**
- Read-only except your output file. No games, no commits.
- At most 2 cores, synthetic data only. You may run the probe.
- Do not open `runs/round32_phase1/` or `runs/round32_phase2/`, and compute no Phase 2 score.
- Do not use `/tmp`.

**Output:** `notes/decisions/advisor/round32_A8_<seat>_r1.md`, where seat is `sol` or `opus`.
