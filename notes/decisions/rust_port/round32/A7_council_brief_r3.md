# Council brief: amendment A7 (stage 2b readings)

Read `notes/decisions/rust_port/round32/amendment_A7.md` (v3 draft, 18 items; round 1 and 2 reviews `advisor/round32_A7_{sol,opus}_r{1,2}.md`). Then read the clauses each item cites:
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

**Output:** `notes/decisions/advisor/round32_A7_<seat>_r3.md`, where seat is `sol` or `opus`.

**Round 3 (the last).** v3 takes Sol r2's replacement text for items 1, 2, 5, 9, 10, 11 (pilot cost), 14, 16 and 17,
joins Opus r2's item 2 coverage-case bullet and its gaps A-C (items 9, 13, 16), and adds item 18 from Sol r2's further
choices. Check that your round 2 objections are met and that nothing new can change a status in a direction neither
seat asked for. If any disagreement remains after this round, the more conservative text is adopted; say which text
you consider more conservative for any item you still dispute.
