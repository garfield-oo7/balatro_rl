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
| 3 | Freeze the hand-play network (trunk) in shop02? | blocking | A. Frozen, only the shop head learns. B. Everything learns | A (hand play stays ft01's, so any gain is the shop's) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Trunk (hand play) frozen; the shop head and the value head (critic) train, as advisor/shop01c_result.md section 6 recommended (rule text corrected 8 Nov 2026 after round 3 Q5). |
| 4 | Anchor PPO to the clone (a KL or BC term)? | blocking | A. No anchor; drift readouts every 250k steps and a pre-registered stop rule. B. Add an anchor (new code) | A | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | No KL/BC anchor in the first run; drift readouts every 250k steps and a pre-registered stop rule. |
| 5 | Budget | blocking | A. 3 seeds x 1M steps, pre-registered extension to 2M (about 11 h at 75 steps/s, one seed after another). B. 1 seed first | A, after a 5-minute second smoke with more learner threads (may halve the time) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | 3 seeds x 1M steps, pre-registered extension to 2M; a 5-minute second smoke with more learner threads first. |
| 6 | Learning rate and entropy | refining | lr 3e-4 or 1e-4; entropy 0.01 | lr 1e-4, entropy 0.01; run10's reward unchanged | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | lr 1e-4, entropy 0.01, run10's reward unchanged. |
| 7 | Cap torch threads in panels from now on? | refining | Yes, after a 20-seed replay shows rows unchanged / no | Yes (shop01c's panels ran several times slower than alone) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Cap torch threads in panel workers after a 20-seed replay shows rows unchanged (shop02 thread does the check). |
| 8 | AGENTS.md line 44 (own-shop wins) | refining | Reword to: own-shop wins only on panel seed 100281 (shop01_s2, shop01b_s2, shop01c_s2, shop01c3_s2) | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | AGENTS.md line 44 reworded (done at shop01c close-out). |
| 9 | Close shop01c and start shop02 in a new thread? | blocking | Yes / no | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | shop01c closed; shop02 thread launched (Opus 5.5 medium) after the trail review (campaign log handoff row). |

## Held items folded into round 2 above (7 Nov 2026)

| # | Question | Kind | Note |
|---|---|---|---|
| 1 | shop02's design: trunk frozen or not, KL/BC anchor to the clone, entropy, 3 seeds, step budget | blocking for shop02 | Ask with the false-sell price (shop01c), the learning curve and the smoke's steps/s in hand. |
| 2 | AGENTS.md line 44 says one own-shop win, by shop01_s2 on seed 100281; shop01b_s2 also won seed 100281. Reword? | refining | Suggested: "two own-shop wins in the corrected simulator, both on panel seed 100281 (shop01_s2, shop01b_s2)". Owner's wording; trail_review_shop01b.md flag 7. |

## Round 3: after shop02, the next experiment (asked 8 Nov 2026, answered 8 Nov 2026)

Evidence: notebook entry 42; notes/decisions/advisor/shop02_result.md sections 4-8; data/shop02/.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Next experiment? | blocking | A. shop03: unfreeze hand play, starting from shop02's finals and critic, lr 1e-4, 3 seeds x 1M (hand play can adapt to the shop's boards; seed 2's board-selling can be trained out; + C rows played, not reused). B. A 2M continuation of the shop heads only, as a new pre-registration (seed 1 was still rising). C. Both, A first | A | "Yes to all recommendation" (8 Nov 2026) | Next experiment shop03: hand play unfrozen from runs/shop02_sK/final.zip with shop02's critic, lr 1e-4, 3 seeds x 1M; + C rows played, not reused. |
| 2 | Worker budget for shop03 now that the Spectral thread has finished | blocking | A. 6 workers (one run fills the box; panels 5). B. Keep 5 | A | "Yes to all recommendation" (8 Nov 2026) | Budget 6 workers for shop03. |
| 3 | Seed 2's hand player sells every joker at some boss blinds (The Manacle, The Window, Amber Acorn): what to do? | refining | A. A cheap check now: do ft01_s1 and ft01_s3 do it too (sampled, non-panel seeds), then make it shop03's hand-play drift readout. B. Its own investigation before shop03 | A | "Yes to all recommendation" (8 Nov 2026) | Cheap check of ft01_s1 / ft01_s3 board-selling under sampling on non-panel seeds in shop03's facts; then a shop03 hand-play drift readout. |
| 4 | The shop hoards money above the $25 interest cap from Ante 5 on. An "interest cap" input feature (a feature, not a reward term) could help | refining | A. Wait: first see whether shop03's hand play can use the money. B. Add the feature in shop03 (two changes at once) | A | "Yes to all recommendation" (8 Nov 2026) | No interest-cap feature in shop03; revisit after it. |
| 5 | Confirm: in shop02 the critic (value network) trained along with the shop head, as advisor/shop01c_result.md section 6 recommended | refining | Confirm / should have been frozen | Confirm | "Yes to all recommendation" (8 Nov 2026) | Confirmed: shop02's critic trained with the head (round 2 Q3 rule text corrected). |
| 6 | The results dashboard still lists no shop recipe (shop01-shop02); add them in a quiet hour? | refining | Yes / no | Yes | "Yes to all recommendation" (8 Nov 2026) | Add shop01-shop02 rows to the results dashboard in a quiet hour (shop03 thread). |
| 7 | Close shop02 and start shop03 in a new thread (Opus 5.5 medium, facts first, advisor plan, fresh Fable freeze)? | blocking | Yes / no | Yes | "Yes to all recommendation" (8 Nov 2026) | shop02 closed; shop03 thread launched on Opus 5.5 at HIGH reasoning effort (owner: 'spin up new threads with opus high reasoning'). |

## Lapsed question (7-8 Nov 2026)

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| L1 | Add economy fields (buys by set, Planets, consumables, cash at entry, interest, reroll spend, jokers at end) to shop02's readouts as a dated amendment before they ran? | refining | A. yes / B. no | A | No answer before the readouts ran at 00:23 SGT 8 Nov (asked in four heartbeat replies) | Closed: readouts ran as frozen; the economy numbers in entry 42 come from the result review, after the freeze (trail review flag 7) |

## Round 4: shop03's plan (asked 8 Nov 2026)

Evidence: `notes/decisions/shop03_facts.md`, `notes/decisions/shop03_plan.md` (planned by the advisor tool, Claude
Fable); Spectral items from `notes/research/spectral_cards.md` section 4 (steer from the shop02 thread, 8 Nov).

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Add a control arm? shop03 minus shop02 mixes "hand play trains" with "the shop head trains 1M more". A control (shop02's head trained 1M more with hand play still frozen, after shop03's seeds, about 8 h more) separates them. This goes beyond round 3's option A | blocking | A. Yes, control after shop03. B. No, shop03 alone (attribution stays open) | A | | |
| 2 | Report the jackdaw Spectral mismatches M1-M5 upstream (repro scripts and an issue; no compute)? M1 (Ectoplasm) and M3 (Ankh) could become loopholes once hand play trains | refining | Yes / no | Yes | | |
| 3 | A scripted pack rule: always take The Soul or Black Hole when an open pack shows one? Effect too small to measure alone | refining | A. Only alongside another change, not in shop03. B. Now | A | | |
| 4 | A Spectral-pack teacher arm (C3-style, about a day of work; C3's Arcana version measured no gain)? | refining | Not now / now | Not now | | |
| 5 | A Spectral guard in shop03: panels also record selling and consumable use during blinds (today only shop-phase events are kept), with Ectoplasm-twice and Ankh-keeps-Negative as review triggers | refining | Yes / no | Yes | | |
| 6 | Drop the sell-rule rows (shop03c / shop03c3)? On shop02 they measured +0.05 and -0.01 | refining | Drop / keep | Drop | | |
| 7 | No pre-registered 2M extension for shop03 (a continuation would get its own pre-registration) | refining | Agree / extend rule as shop02 | Agree | | |
| 8 | Approve shop03's plan (`shop03_plan.md`) for build, fresh Opus 5.5 freeze review and launch? | blocking | Yes / changes | Yes | | |
