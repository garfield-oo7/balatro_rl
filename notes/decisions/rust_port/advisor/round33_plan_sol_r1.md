# Round 33 Step 1 plan council, Sol round 1

## Fidelity

Keep T1's three allocations, AO1, the no-training scope, and all T2 thresholds. The draft preserves the acting estimand and the +0.317 conflict rule. Freeze the interpretations and operating rules in Q1–Q11 as explicit plan decisions. The fixture smoke is a test with its own admission and output. The three evidence runs use 939000–939999.

For I2 and I4, use the first scripted event's recorded event offset and visit to define the archive prefix. Include the completed blind and hands that precede the affected shop. Compare the whole game when b2 takes no scripted action. For I3, take the visit and two sort IDs from the first executed `rao_log` firing. The panel's `events` rows carry the rule label and cash but omit those IDs. Compare against the first shadow pass before applying either eligibility filter. Classify that first trade at its own exit. A later legal shadow exit can still make the copy-deal positive. [R logging](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/scripts/rust_scripted_shop.py:2133) · [Event schema](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/scripts/rust_scripted_shop.py:1683)

## Feasibility and order of runs

Gates 1 and 2 are attainable together. For example, each lineage can contribute 73 fit positives, 15 probe positives and 15 distinct probe negatives within the archive bounds. Those bounds measure qualifying exits before R scores them. The 28.9% shop21 comparison includes any R trade on older copies. It supports budgeting for a likely stop, with the actual pass probability unknown. Gate 3 needs 3,600 net blinds over 15,000 paired games. The historical +0.313 makes +0.24 plausible. Gate 4 needs a later measured spread and an affordable copy count. The 45-per-arm value is illustrative.

Keep (a) first. Check I1 on completion, then check I2/I3 as soon as b1 completes. A shared identity defect blocks dependent launches until corrected. A valid exposure stop still leaves b1's conflict test and the matched RR78 comparison to measure, so keep b1 in full. Keep b2 subject to its own price and validity. A b2-only I0 failure leaves b2 unresolved and permits the other arms to proceed. At 11 workers, b1 and b2 need at most 6.60 and 7.92 worker-seconds per game, respectively, before overhead. Reprice both at the intended concurrency. Enforce the time and disk caps on the run host through completion and the final output write, including resumed work. A two-hour heartbeat can miss an entire capped run.

## Review plan

Accept section 12. Give full review to data admission, I0–I4, mask isolation, step reconciliation, and gate arithmetic. Use named probes for provenance or parser cases that can change admission. Keep one round for low-impact validation. Use the existing minimum checks and one fixture smoke.

## Q1–Q13

- **Q1.** Use the earliest qualifying exit where R's actual chosen pair passes both masks. Report the first-passing-exit count from the same log. Omit the extra rebuilds for non-chosen pairs since they affect neither gate nor the acting comparison. Replace the missing-label rule with this text. “A copy-deal without a verified positive enters positive U if a qualifying exit has an unresolved current score, candidate preflight or score, or chosen-pair mask check that could hide a positive. Include partial scoring with a mask-rejected chosen pair if a failed candidate could have displaced it. Count an observed, mask-verified R choice as positive. Isolation and execution assertions stop the run.”
- **Q2.** Keep the first fully scored negative exit in a copy-deal with no R pass at a qualifying exit. Count it as confirmed only when unresolved scoring elsewhere in that copy-deal cannot hide an R pass. Require a scored current board, at least one eligible pair, and complete, nondegenerate scores for every eligible pair at the kept exit. Apply the 15-negative probe floor directly to confirmed negatives, without borrowing positive U.
- **Q3.** Accept the maximum of the AO1C and RAO1C within-lineage copy spreads and 0.233.
- **Q4.** Accept. An unresolved (a) or b1 stops the teacher.
- **Q5.** Use a per-arm conversion of Mac cap × (Mac games/s ÷ Linux games/s), measured at the intended worker counts when available. If the Mac is unavailable, pin the draft's conservative 11-worker Mac references before freeze (11/7.0, 11/6.8 and 11/8.1 games/s), and price the Linux side with I0. Log the inputs before launch.
- **Q6.** Run all of b1 on one admitted host at a worker count that fits the cap. Wait for an allowed Mac allocation or use the capped Linux route from Q5 when the power rule applies. If neither fits, b1 is unresolved. An uncharged Linux share would buy extra work past the same cap.
- **Q7.** Accept 1.25× for b1 and b2. Measure checkpoint and final-result bytes together. Keep the fixed 0.5 GB for (a).
- **Q8.** Accept whole-run unresolved status. Preserve the frozen allocation.
- **Q9.** Keep recorder-internal checks and reconcile scripted steps. Limit recorder interpretation to before the first scripted action, including a reroll without a trade.
- **Q10.** Keep 24 games and extend in the frozen order to at most 60 per arm. If coverage is still missing, the affected arm fails I0. Apply b2-only failures to b2.
- **Q11.** Verify and pin `IOPlatformUUID` on the Mac. Use `/etc/machine-id` on Linux.
- **Q12.** Already disclosed on campaign row 1398. The partial shard supplies diagnostic evidence only. No duplicate row needed.
- **Q13.** No dependency.

## Facts checked

I reproduced the allocation hash, all six bounds, and the 0.228328 AO1C spread. Correct facts 5.1 to call 0.869–0.923 seconds the time inside R. The paired end-to-end RAO minus AO worker time was +0.750, +1.153 and +1.506 seconds per game across the three copies. Use I0's end-to-end price for launch decisions. [Shop21 timing](/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/shop21/results/stageA/stageA_readout_v2.txt:7)

VERDICT: DISAGREE
