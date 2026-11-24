# Round 32 plan council brief (round 2, both seats)

Review `notes/decisions/rust_port/round32_plan.md` (DRAFT v2) before it is frozen. Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round32` (branch `round32`). Round 1: both seats DISAGREE
(`advisor/round32_plan_sol_r1.md`, `advisor/round32_plan_opus_r1.md`; read **both**). AGENTS.md "Autonomy": the council
passes when both seats AGREE with no open blocking objection, at most 3 rounds; after round 3 the more conservative
option is taken and logged. This is round 2.

The lever text (`round32/lever_decision.md`, items 1-12) is settled; do not reopen it. Background as in round 1
(`round32/plan_council_brief.md`). New probe: `round32/facts/r_bare.py` (R's `evaluate` on sanitized snapshots from a
bare `Game`).

## What v2 did with each round 1 item

| Item | Disposition | Where in v2 |
|---|---|---|
| Sol B1 capture | taken in substance (keys, proposal vs resolved action, targeting constraints, sale values, accrued interest, tag packs, "unknown" mask class, coverage, quarantine) | 2, 3.2, 3.3, 5 |
| Sol B2 control and exit contract | merged with Opus B1: baseline's first action per point kind, fate as a retrospective label; Sol's "rule action instead of the displaced action" and "direct exit" replaced by Opus's V (Q8, Q10) | 2, 4.1, 6.2 |
| Sol B3 reconstruction | taken (reconstruction map for three shapes, hidden-partition build gate, isolation assertion) | 6.1 |
| Sol B4 rule texts | taken (T\*, preferred rank and suit, fits T\*, U_T, K2 ranking, K4 single use, K13 first affordable joker in shelf order, SkipPack after an opened-pack pick, K12 as a threshold rule); Opus's narrower K11 list L_V added | 4.2, 4.3 |
| Sol B5 estimator | taken (units, quotas, winner ledger at the Ante 8 Boss, targets, timing, missing-data bounds, discounts); AUC pooled per target cell across rules (Q12); rules that cannot pass get no slots (Q11) | 6.4-6.6, 7 |
| Sol B6 caps | taken (Mac launcher, per-host caps, census-first prefix rule) | 3.1, 9 |
| Opus B1 control and V | taken (V, RR78 in the qualifying visit only, the RR78 adapter with a frozen 20-firing replay set; its failure is stated as a single point of failure) | 2, 6.2 |
| Opus B2 cash sentence | taken in substance | 6.3 |
| Opus B3 gaps to status | merged: Sol's missing-data bounds (stricter) replace the 5% threshold; dealt-hand sanitizer and seeded deck order taken | 6.1, 7 |
| Opus B4 K7/K8, K13 | K7/K8 by Sol B4's fuller "fits T\*"; K13's "baseline neither buys nor picks a joker" condition kept, the action is Sol's first affordable joker (R gives no ranking at a free slot) | 4.2, 4.3 |
| Opus should-fix 1-11 | 1 by Sol B5's clear units; 2 by Sol B5's allocator; 3 winners reserved first and scored-only W reported (Q9); 4 L_V; 5 hidden targets from the analysis seed; 6 the item 12 columns (section 8); 7 provisional ceiling; 8 multiplicity; 9 the non-winner harm sensitivity; 10 early Phase 1-only rows; 11 item 3's sentence | 3.4, 4.2, 6.5, 7, 8 |
| Sol should-fix | class row with two window rows; provisional ceiling; conditional D6 wording; full hashes; K12 wording | 4, 7 |

## Your task

1. For each of **your own** round 1 blocking items: RESOLVED, or still blocking with exact replacement text.
2. For the **other seat's** items as v2 took them: any new blocking objection, with replacement text.
3. Q8-Q12 (plan section 13): AGREE or replacement text for each.
4. Anything new in v2 that is blocking (an ambiguity, an arm asymmetry, a gap that would read as zero exposure, a
   rule that is zero by construction without saying so). Rule on the deltas; do not re-review settled text.

**AGREE** means you would freeze v2 as written (should-fix items may still be listed; they are not blocking).

Limits: read-only; no code edits, no commits, no games; at most 2 cores (`nice -n 10`). Scratch under
`/tmp/round32_plan_<seat>_r2/`.

Output (absolute path under the root above, do not commit):
- Sol: `notes/decisions/rust_port/advisor/round32_plan_sol_r2.md`
- Opus: `notes/decisions/rust_port/advisor/round32_plan_opus_r2.md`

First line exactly `AGREE` or `DISAGREE`. Then blocking items with replacement text, should-fix items, Q8-Q12, and
the premises you verified. End with one line starting `RECOMMENDATION:`.
