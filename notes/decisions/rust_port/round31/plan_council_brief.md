# Round 31 plan council brief (round 1, both seats)

Review `notes/decisions/rust_port/round31_plan.md` (DRAFT v1) before it is frozen. Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` (branch round31). Background:
- the lever decision `round31/lever_decision.md` and the round 3 brief `round31/lever_brief_r3.md` (items 1-7). **The
  lever and its text are settled** by the three-round lever council; do not reopen LD itself, the 9-net-win gate, the
  8 h cap or the 7 h start rule;
- the facts notes `round31/facts/plan_facts_code.md` (LH/LHF code paths, the bound, The Hook, determinism) and
  `round31/facts/plan_facts_ops.md` (archive, recounts, routing, guards, driver, timing), and the recount
  `round31/facts/exposure.py` / `exposure.out`;
- the lever council notes `advisor/round31_lever_{sol,opus}_r{1,2,3}.md`.

Questions:
1. Is the plan complete, unambiguous and checkable before any Round 31 game is played: LD's trigger and action
   (section 2), each Stage F item's pass rule and consequence (section 3), the pilot's stops and readouts (section 4),
   and the go rule (section 5)?
2. Does the plan carry every lever-decision constraint (Sol r3's bound wording for items 1 and 4, Opus r3's eight
   checks, the "first-trigger fields the archive verifies" item, the pmset rule, AO in both arms, a new module with the
   pinned files unedited)?
3. The plan's own questions (section 9): Q1 the elapsed factor f (1.42 frozen vs 1.096 measured), Q2 the shadow list
   size, Q3 the action's fallback.
4. Anything that would make the pilot or a later fresh test invalid: the screen proof (F2), the fill normalisation of
   the 659 control-fill trigger games archived under LH2RR78AOa4, the bound (F3), information leaks (F4), the repeat
   check, timing.
5. Verify at least two factual premises the plan relies on, in the code or the archive (for example `Scorer._high_pair`
   / `_apply_high` in `scripts/rust_score.py:459-463, 648-662, 822-837`; the trigger-state code in
   `scripts/lookahead_hand_rule.py:356-396`; that every routed decision writes an `lh_log` row; the 1,245 / 152 / 377
   counts; that the production wheel has no score API).

**AGREE** means you would freeze the plan as written. **DISAGREE** only for an objection you consider blocking, with
exact replacement text. List should-fix items separately; they are not blocking.

Limits: read-only; no code edits, no commits, no games or training; small diagnostics only (at most 2 cores,
`nice -n 10`). The archive is at `/home/lostcase/personal_projects/balatro_rl/archive/round29/out`. Scratch under
`/tmp/round31_plan_<seat>/`.

Output (absolute path under the root above):
- Sol: `notes/decisions/rust_port/advisor/round31_plan_sol_r1.md`
- Opus: `notes/decisions/rust_port/advisor/round31_plan_opus_r1.md`

First line exactly `AGREE` or `DISAGREE`. Then blocking items with replacement text, then should-fix items, then the
premises you verified. End with one line starting `RECOMMENDATION:`.
