# Round 32 plan council brief (round 3, the last; both seats)

Review `notes/decisions/rust_port/round32_plan.md` (DRAFT v3). Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round32` (branch `round32`). Read both seats' earlier notes:
`advisor/round32_plan_{sol,opus}_r1.md` and `advisor/round32_plan_{sol,opus}_r2.md` (all four DISAGREE). Section 15
of the plan says what v3 did with each round 2 item; section 13 lists what is settled and the two open conflicts
(Q13a, Q13b), with both seats' texts side by side.

**This is the last round** (AGENTS.md "Autonomy"). After it, if the seats still disagree on an item, the coordinator
applies the more conservative of the two seats' texts for that item, verbatim, and logs why. The coordinator will
apply **seat text only**; anything it would have to write itself becomes a reviewed amendment, not part of this freeze.
So give **exact, verbatim replacement text** for every blocking item.

## Two verdicts

Lever item 6 requires the classes, triggers, first-action rules, public predicates and gates frozen before Phase 1
data; item 8 calls the extended continuation and its AUC Phase 2 deliverables. Give a separate verdict for each part:

1. **Phase 1 freeze**: sections 0-5, 7 (gates and statuses), 8-12, and section 6's contract only as far as it shapes
   what Phase 1 must capture (the decision points, the recorded first decisions and RR78 firing records, the lossless
   artifact split, the replay fixtures and the 20 frozen anchors in `lists/rr78_replay20.tsv`).
2. **Phase 2 protocol**: section 6's mechanics (reconstruction, the arms and V, the adapter and its replay gate, P32 and
   S32, targets and AUC, sampling, draws and timing).

**Pre-declared fallback.** If the Phase 1 freeze gets two AGREEs and the Phase 2 protocol does not, Phase 1 and item
8's contract freeze now and the build and Phase 1 proceed. Section 6 then goes to a reviewed amendment (both seats),
frozen before any rule count is computed from captured records. If the Phase 1 freeze itself does not get two
AGREEs, the more conservative seat text per item is applied and logged.

## Your task

1. For each of your own round 2 blocking items: RESOLVED, or still blocking with verbatim replacement text, and say
   which verdict (Phase 1 or Phase 2) it belongs to.
2. **Q13a** and **Q13b** (plan section 13): AGREE with v3's choice, or verbatim replacement text. (Opus: v3 took Sol's
   text over your N1 on these two points; say whether you can accept it.)
3. Anything new in v3 that blocks: a contradiction, a capture gap that would leave a later check impossible, a rule
   zero by construction without saying so. Rule on the deltas; do not re-review settled text.

New facts in v3: `round32/facts/rr78_replay_list.py` and `round32/lists/rr78_replay20.tsv` (the 20 anchors);
`round32/facts/r_bare.py`/`.out`, `r_seed.py`/`.out`, `board_full.py`/`.out` (probes rerun by the coordinator).

Limits: read-only; no code edits, no commits, no games; at most 2 cores (`nice -n 10`). Scratch under
`/tmp/round32_plan_<seat>_r3/`.

Output (absolute path under the root above, do not commit):
- Sol: `notes/decisions/rust_port/advisor/round32_plan_sol_r3.md`
- Opus: `notes/decisions/rust_port/advisor/round32_plan_opus_r3.md`

First two lines exactly `PHASE 1: AGREE` or `PHASE 1: DISAGREE`, then `PHASE 2: AGREE` or `PHASE 2: DISAGREE`. Then
blocking items with verbatim replacement text (each tagged Phase 1 or Phase 2), should-fix items, Q13a and Q13b, and
the premises you verified. End with one line starting `RECOMMENDATION:`.
