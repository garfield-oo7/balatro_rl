# Round 31 plan council brief (round 2 of 3, both seats)

Review `notes/decisions/rust_port/round31_plan.md` (DRAFT v2) at the head named in your task. Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round31-notes`. Round 1: `advisor/round31_plan_sol_r1.md` (DISAGREE, six
blocking items with replacement text) and `advisor/round31_plan_opus_r1.md` (AGREE, should-fix 1-12). v2 applies all
of Sol's blocking items with Sol's own text and Opus's should-fix items; section 10 lists every change. The lever text
remains settled (`round31/lever_decision.md`).

Two places where v2 departs from a seat's exact wording, for you to accept or reject:
1. **Ranker play set.** Sol r1 item 4 scored "every 1-5-card combination" of the new hand. v2 scores over
   `pv.structural_combos_v2(new hand)`, the play set LH v2's own search uses (Opus r1 should-fix 10), because every
   combination costs about 59,000 previews per trigger and could fail F5 on a design choice.
2. **Screen-check lists.** Sol r1 asked for one namespace shared by F6 and the pilot. v2 keeps that sharing and adds
   Opus r1's quota: 20 hidden-only and 40 no-candidate games in the pilot, of which the shadow's 30 are the first 10
   and 20.
Also new: Cerulean Bell keep sets (Opus 11), four grouped pilot jobs instead of 14 (Opus 12), the power rule at the
pilot launch (Opus 6), the `ld_*` strip list (Opus 1).

Questions: (1) Are your round 1 blocking items resolved as written? (2) Does any v2 change introduce a new blocking
problem? (3) Verify at least one changed premise in code (for example `structural_combos_v2` in `scripts/public_view.py`,
the Bell forced-card filter at `scripts/lookahead_hand_rule.py:376-379`).

**AGREE** means you would freeze v2 exactly as written. **DISAGREE** only for a blocking objection, with exact
replacement text. This is round 2 of at most 3; after round 3 the more conservative option is taken.

Limits: read-only; no code edits, no commits, no games or training; small diagnostics only (at most 2 cores,
`nice -n 10`). Scratch under `/tmp/round31_plan_<seat>/`.

Output: `notes/decisions/rust_port/advisor/round31_plan_{sol,opus}_r2.md` under the root. First line exactly `AGREE` or
`DISAGREE`; then blocking items, should-fix items, premises verified; end with one line starting `RECOMMENDATION:`.
