# Owner questions, round by round

Per the owner's global rule (6 Nov 2026): before a new phase, every open question goes here in one numbered round,
marked blocking or refining; answers and the rule taken from each are recorded before building.

## Round 1: after shop01b (asked 6-7 Nov 2026, answered 7 Nov 2026)

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | What comes after shop01b? | blocking | A. shop01c: a decision rule on the trained heads (sum the probability on the SellJoker rows), panels only, about 1 h. B. shop02: PPO from shop01b, needs a steps/s smoke and a design round. C. More of C's games: a 10-min learning-curve check, then about 1 h for 3,000 games if it pays. | A, with the shop02 steps/s smoke run alongside (advisor/shop01b_result.md section 3, order line 211) | "Ok go please go ahead with your recommissions sounds good to me" (7 Nov 2026, 10:51 SGT) | Next experiment shop01c, with the shop02 steps/s smoke beside it; shop02's design round comes to the owner after both. The learning-curve diagnostic (option C's first step) runs as part of shop01c's facts if it fits the core budget. |
| 2 | Close shop01b and start the next experiment in a new thread? | blocking | Yes / no | Yes | Yes (same reply) | shop01b closed: heartbeat deleted, trail review, handoff rewritten, shop01c thread launched on Opus 5.5 medium after the trail review. |
| 3 | Pause the 2-hourly heartbeat until the owner replies? | refining | Yes / no | Yes | Yes (same reply) | Heartbeat deleted at close-out; the shop01c thread arms its own before its first unit. |

Side request in the same reply (7 Nov 2026): "explore the spectral cards yourself ... and get back to me with the findings".
Rule: a separate exploration thread ("Spectral cards: how they behave"), read-only, at most 1 core, output
notes/research/spectral_cards.md. shop01c's thread budgets 5 workers so the total stays at 6.

## Round 2: after shop01c, shop02's design (asked 7 Nov 2026, answered 7 Nov 2026)

Evidence: notebook entry 41; notes/decisions/advisor/shop01c_result.md section 6 (ranking); data/shop01c/.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Next experiment? | blocking | A. shop02: PPO trains the shop head on game outcomes. B. Class-weighted retrain of the clone (about 1.5 h). C. A stronger rule (ln 5), tuned on panel results. | A (B only as a fallback) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Next experiment shop02 (PPO on the shop); class-weighted BC only as a fallback; no ln 5. |
| 2 | shop02's start model | blocking | A. shop01b's weights, no rule. B. shop01c3's rule kept at evaluation | A; report a secondary row with the rule applied | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | shop02 starts from runs/shop01b_sK/final.zip, sell_rule off; a secondary evaluation row with the mass/ln3 rule applied. |
| 3 | Freeze the hand-play network (trunk) in shop02? | blocking | A. Frozen, only the shop head learns. B. Everything learns | A (hand play stays ft01's, so any gain is the shop's) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Trunk (hand play) frozen; only the shop head trains. |
| 4 | Anchor PPO to the clone (a KL or BC term)? | blocking | A. No anchor; drift readouts every 250k steps and a pre-registered stop rule. B. Add an anchor (new code) | A | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | No KL/BC anchor in the first run; drift readouts every 250k steps and a pre-registered stop rule. |
| 5 | Budget | blocking | A. 3 seeds x 1M steps, pre-registered extension to 2M (about 11 h at 75 steps/s, one seed after another). B. 1 seed first | A, after a 5-minute second smoke with more learner threads (may halve the time) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | 3 seeds x 1M steps, pre-registered extension to 2M; a 5-minute second smoke with more learner threads first. |
| 6 | Learning rate and entropy | refining | lr 3e-4 or 1e-4; entropy 0.01 | lr 1e-4, entropy 0.01; run10's reward unchanged | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | lr 1e-4, entropy 0.01, run10's reward unchanged. |
| 7 | Cap torch threads in panels from now on? | refining | Yes, after a 20-seed replay shows rows unchanged / no | Yes (shop01c's panels ran several times slower than alone) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Cap torch threads in panel workers after a 20-seed replay shows rows unchanged (shop02 thread does the check). |
| 8 | AGENTS.md line 44 (own-shop wins) | refining | Reword to: own-shop wins only on panel seed 100281 (shop01_s2, shop01b_s2, shop01c_s2, shop01c3_s2) | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | AGENTS.md line 44 reworded (done at shop01c close-out). |
| 9 | Close shop01c and start shop02 in a new thread? | blocking | Yes / no | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | shop01c closed; shop02 thread to be launched (Opus 5.5 medium) after the trail review; launch recorded in the campaign log. |

## Held items folded into round 2 above (7 Nov 2026)

| # | Question | Kind | Note |
|---|---|---|---|
| 1 | shop02's design: trunk frozen or not, KL/BC anchor to the clone, entropy, 3 seeds, step budget | blocking for shop02 | Ask with the false-sell price (shop01c), the learning curve and the smoke's steps/s in hand. |
| 2 | AGENTS.md line 44 says one own-shop win, by shop01_s2 on seed 100281; shop01b_s2 also won seed 100281. Reword? | refining | Suggested: "two own-shop wins in the corrected simulator, both on panel seed 100281 (shop01_s2, shop01b_s2)". Owner's wording; trail_review_shop01b.md flag 7. |
