# Council brief: amendment A7 (stage 2b readings)

Read `notes/decisions/rust_port/round32/amendment_A7.md` (v1 draft, 15 items). Then read the clauses each item cites:
- plan v4 sections 4.1, 6.3, 6.4, 6.5, 7 and 8 (`notes/decisions/rust_port/round32_plan.md`);
- amendments A4 (items 1-4, 10) and A6 (item 6), in the same folder;
- `round32/phase2_roster.md` and `round32/lever_decision.md` items 9 and 12;
- the stage 2b brief `round32/p2_stage2b_brief.md`;
- the tests and their header `tests/test_round32_p2_stage2b.py`, plus the tests child's 15 "reading needed" items as
  they are listed in A7.

For each item, answer three questions:
- Is the reading faithful to the frozen text?
- Is there a more conservative reading that the text supports equally well? Conservative means it makes a pass
  harder, a fail harder, or more mass unknown.
- Could the reading change a status?

Also name any other open choice in stage 2b that the list misses.

**Verdict per item:** AGREE, or DISAGREE with verbatim replacement text. End with `A7: AGREE` or
`A7: DISAGREE (items ...)`.

**Limits.**
- Read-only except your output file. No games, no commits.
- At most 2 cores, synthetic data only.
- Do not open `runs/round32_phase1/` or `runs/round32_phase2/`, and compute no Phase 2 score.
- Do not use `/tmp`.

**Output:** `notes/decisions/advisor/round32_A7_<seat>_r1.md`, where seat is `sol` or `opus`.
