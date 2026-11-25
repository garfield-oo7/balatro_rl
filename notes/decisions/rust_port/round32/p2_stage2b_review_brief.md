# Code review brief r1: Round 32 Phase 2 build stage 2b (fresh Sol)

**Goal.** Stage 2b turns the Phase 2 dispatcher output into the plan's verdict for each of the 8 roster rules: the
section 7 status and reason, and the section 8 rule table the owner reads. Your verdict decides whether this code is
fit to freeze before any Phase 2 outcome is read. No Phase 2 run has started.

**Code.**
- Worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32`, branch `round32`, head `6bba67463`.
- Modules under review:
  - `scripts/round32_p2_estimate.py`;
  - `scripts/round32_p2_table.py`;
  - `scripts/round32_p2_load.py`.
- Tests:
  - `tests/test_round32_p2_stage2b.py` has 97 tests. A separate tests-only child wrote them and aligned them to A7, red
    at `99594c862`. The builder could not edit them.
  - `tests/test_round32_p2_load.py` has 39 tests. The builder wrote these.
- Build report: `notes/decisions/rust_port/round32/p2_stage2b_build_report.md`. It lists 29 judgment calls; calls 1-8
  are the brief's open readings.

**Spec, in precedence:** amendment A7 v3 FROZEN (`round32/amendment_A7.md`, 19 items), A6, A5, A4 (items 1-5, 7,
10), A3, plan v4 (`notes/decisions/rust_port/round32_plan.md`) sections 6.4, 6.5, 7 and 8. Also read the roster
`round32/phase2_roster.md`, the briefs `round32/p2_stage2b_brief.md` and `p2_stage2b_build_brief.md`, and A7's council
record `notes/decisions/advisor/round32_A7_{sol,opus}_r{1,2,3}.md`.

**Stage 2a.** Stage 2a, the dispatcher that writes the output this code reads, is in its own review round 2 (FIX). Its
unit record and binding format may still gain fields (Sol 2a r2: D4 receipt provenance, D6 complete cell records). Judge
the loader against the current contract. Name any dependence on 2a details that a 2a fix could break.

**Questions.**
1. **Does each module do what A7 and the frozen texts require?** Look for properties, not examples:
   - a status that a missing or refused draw can flip in the passing direction;
   - a gate evaluated at a point instead of across its bounds;
   - a weight, denominator or conversion that departs from items 7, 9 and 15;
   - an AUC that validates through missing support;
   - a W that treats an unusable winner as usable;
   - a direction check that ignores a bank's open sign;
   - an input the loader accepts that item 14 rejects;
   - a reason or table value that misstates the evidence;
   - nondeterminism;
   - a read of hidden data.
2. **Rule on each of the 29 judgment calls:** ACCEPT, or CHANGE with the required behaviour. Give explicit rulings on:
   - **Call 9.** Status comes only from the gates at their bounds. A cell that more coverage could validate changes the
     reason only.
   - **Call 10.** A rule fails only when no coverage check is open.
   - **Call 29.** The loader's implementation-identity check works without the current source tree.
   - **Calls 1-8.**
3. **Real-data inputs.** Is the loader's real-data path right? This covers the Phase 1 digest, the reproduced
   allocation, the real conversion table, the vouchers built from public anchors, and the exit-marker checks.
4. **Interpretations.** Anything that needs an interpretation the frozen texts do not settle: name it as AMENDMENT
   NEEDED. Do not resolve it in code.

**Verdict, per stage:** (a) estimator and statuses; (b) table; (c) loader. Each is PASS or FIX. For every FIX item,
give:
- the property it breaks;
- a probe that fails on the current code, as a script under
  `notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/`;
- the required behaviour.

End with one line per stage.

**Pre-declared route.** There are at most 3 review rounds.
- After a FIX, a tests-only child turns your probes into red tests, and then a fix child makes them green.
- After round 3, the coordinator applies only fixes whose acceptance is a named probe. Anything that needs judgment
  goes to the Sol + Opus council as an amendment.

**Limits.**
- Read-only except your output file and probe folder. No commits.
- Linux, at most 2 cores.
- Do not use `/tmp`. Use `--basetemp` under `jobs/p2s2b_cr_sol1/`, never under `notes/`.
- Synthetic data only. You may read `notes/decisions/rust_port/round32/results/phase1_*_v2.*`, which are frozen, and
  call `round32_rules.conversion_table`.
- Never open `runs/round32_phase1/` or `runs/round32_phase2/`. Compute no Phase 2 score.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Output:** `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md`.
