# Round 32 fix brief B (rules, Phase 1 gates and readouts) after code review r1

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md.

**Goal.** Fix the rule-module findings of the fresh Sol code review r1 and implement amendment A1, so Round 32's Phase 1
counts, gates and readouts are correct before any exposure is read. A parallel child (fix A) fixes the capture,
checker and dispatcher; do not edit `round32_capture.py`, `round32_check.py`, `round32_dispatch.py` or the panel and
shop scripts.

**Start.** Branch `t3/round32-fix-b` from `origin/t3/round32-build` (head eabbfa947). Read:
`git show origin/round32:notes/decisions/rust_port/advisor/round32_code_review_sol_r1.md` and
`git show origin/round32:notes/decisions/rust_port/round32/amendment_A1.md` (commit c0c8749c4), the frozen plan
`notes/decisions/rust_port/round32_plan.md` (v4; A1 replaces two clauses of section 4.2), `round32/build_brief.md`
and `round32/build_report.md`.

**Your items** (the review's text is the specification; each with a test that fails before the fix):
- **A1**: the Suit Tarot and Hanged Man tuple rules exactly as amended.
- Review point **5**: remove Death's extra same-rank receiver ban (the rightmost selected card is the engine donor;
  lowest-rank eligible receiver).
- **B6** admissible first decisions and coverage bounds: coalesce duplicate logical decisions in engine order; track
  possible first anchors by offer and fate including the last legal selection after uncertain rows; bound unknown
  anchors with the archived terminal cell; the same set for horizon and all-later ceilings, recurrence and W_1; an
  empty or unresolved input never produces `failed`; missing coverage keeps its weight or withholds the gate (plan 3.1,
  5(c)); publish the first anchor key, per-copy and per-cell counts and blocked/unknown weights; early rows
  exposure-only; a roster-excluded rule unresolved with the winner-risk reason. Read the checked census and accepted
  prefix through the reader function fix A adds to `round32_check.py`; until it exists, code against a small
  documented interface (a dict of accepted games with weights, census-complete flag, prefix k) and note it in your
  report so the coordinator can wire the two.
- **B7, rules side**: return separate legality, table, base/network membership and scripted-exclusion facts per
  queried action; independent targeted-tuple verification even when the action is in the table; readouts include RR78
  stops and R ineligibility classes; fixture tests for an actual pack pick, an unresolved tuple still in the table,
  scripted exclusions and the base/network distinction.
- **B8** the Phase 1 readouts from the checked design: 1,500-game sample rates, the separate census output, named
  cell / clear / win comparisons, actual accrued interest, L_V's share of K11 exposure, per-exit R headroom with best
  pair; spending aggregated by executed reroll step; phase-specific weights and denominators; the 2.0236 ratio
  sensitivity; the deal-cluster bootstrap (2,000 draws, seed 32). No Phase 2 estimator.

**Rules.** As in `build_brief.md`: pinned files and rule modules untouched; no games except reading the existing smoke
captures (in the build worktree `/home/lostcase/.t3/worktrees/balatro_rl/t3-8a90f4a3-358f47bf9d5983fa` if present, or
re-run at most 2 identity games); no Mac; at most 4 cores, `nice -n 10`. Commit in small verified units; push; do not
merge. Write your section as `round32/fix_report_B.md` (item by item, with test evidence). Final message: branch, head
SHA, tests and results, open points numbered.
