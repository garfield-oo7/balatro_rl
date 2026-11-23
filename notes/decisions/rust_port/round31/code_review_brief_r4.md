# Round 31 code review brief (round 4, fresh Sol, narrow)

Review the diff `git diff ce900b316 7fbf31e77` (branch `t3/round31-ld-fix3`), which fixes round 3's findings
(`notes/decisions/rust_port/advisor/round31_code_review_sol_r3.md`: three blocking items, two should-fix). The
coordinator made these fixes itself; the build report's "Fix round 3" section maps each item to its code and test.
Earlier reviews: `advisor/round31_code_review_sol_r{1,2}.md`. Specification: `round31_plan.md` v3 FROZEN,
`round31/amendment_A1.md`, `round31/fix_brief_r2.md` (coordinator decisions).

**Scope.** This round checks only: (1) whether each round 3 blocking and should-fix item is resolved in the code
(re-run your round 3 reproductions under `/tmp/round31_cr_sol3/` against 7fbf31e77); (2) whether this diff introduces a
defect. Code outside the diff was reviewed in rounds 1-3; raise it only if it is a defect that would give a wrong
verdict or gate decision, or crash, on the planned Mac route. Hostile hand-built inputs that the dispatcher never
produces are should-fix, not blocking.

Limits: tests allowed (at most 2 cores, `nice -n 10`, Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`); a
detached checkout under `/tmp/round31_cr_sol4/` or `git show`; no code edits, no commits, no games on archive deals, no
Mac jobs.

Output: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round31_code_review_sol_r4.md`.
First line exactly `CODE: PASS` or `CODE: NEEDS FIXES`. Blocking items with file:line and the fix; should-fix;
verified. End with one line starting `RECOMMENDATION:`.
