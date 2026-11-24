# Round 32 choice of lever, Sol seat, round 3

I reviewed the brief at commit `74c2fcc2f` and both round 2 findings. Items 4 and 8 address my capture and same-blind objections. Item 9 still needs an explicit outcome for a candidate that clears the Phase 1 gate and then falls short of the plan floor. I used the committed pair list and the source-matched Round 29 archives. [Round 3 brief][brief] · [Sol round 2][sol] · [Opus round 2][opus] · [Recount][recount]

1. **AGREE.** Observe the existing LHF2RR78AOa4 route on spent deals with AO v1. Bind the three shop13c finals, observation v2, greedy mode, engine, and each copy-deal to Round 32's reviewed LHF admission. [Round 29 provenance][world]

2. **AGREE for the full capture.** I recomputed 1,655 games on 599 deals, with 544, 542, and 569 games by copy. The 1,500-game sample includes 186 of the 341 Ante 8 Boss arrivals. There are 1,314 sampled games outside that cell, so the primary weights sum to `341 + 2 × 1,314 = 2,969`. Dividing by 3,000 uses the known population size. The ratio-calibrated sensitivity is `(3,000 − 341) / 1,314 = 2.0236`. Preserve deal clusters for uncertainty. Use the item 10 wording below if capture stops early or extends. [Pair list][pairs] · [Recount][recount]

3. **AGREE.** Use the named cells for the main readout and key decisions to the next actual blind. For item 9's all-later-loss ceiling, retain every archived terminal loss cell after the qualifying decision. The archive includes 37 Ante 8 Big losses and five Ante 8 Small losses outside the named cells. [Pair list][pairs]

4. **AGREE.** The public card-level pool, legality, targets, and continuation state close the capture gap. Round 24's sanitizer rebuilds the public pool and replaces the RNG before simulation. Use that separation in the new artifact. Carry unsupported classes and reconstruction gaps into the gates. [Round 24 sanitizer][scorer]

5. **AGREE.** The full archive comparison and feature-selected on/off batch test different claims. The archive check binds the replay to its historical path. The on/off check traces what capture changes at the new build head, including RR78 and AO helper steps. The Round 31 comparator already handles both archive source types and checks LHF summaries and activity on control fills. [Round 31 comparator][compare]

6. **AGREE.** Freeze the actionability predicates used for the Phase 1 gate. Record which archive joins can answer Phase 0's questions and which fields require the new capture. [Track S records coverage][tracks]

7. **AGREE.** Start with deck building, hand levels, packs, vouchers, and reroll spending. The source-matched archive totals reproduce 3,033 Planet buys, 3,262 Planet uses, 430 Tarot buys, and zero voucher redemptions. Rerolls averaged $63.08 of $81.14 in Antes 4–7 shop spending per game. Those counts motivate the shelf capture. [Recount][recount]

8. **AGREE.** Compare the executable action to the actual baseline choice at that decision point, including any downstream scripted behavior after a network exit proposal. A rollout can credit an intervening Big Blind only if it records that blind's reach-and-clear outcome and meets the observed-board validation gate for that target. Otherwise count the cell outside the validated reach. Round 24's code plays one blind, so the extended continuation and its AUC remain Phase 2 deliverables. [Round 24 estimator][scorer]

9. **Replacement, blocking.** Keep the two formulas, recurrence requirements, winner-risk check, and the 0.363-point floor. I recomputed the inherited floor as 0.363029 percentage points, or 10.89 wins per 3,000. Freeze each candidate's trigger and first-action rule before measuring its Phase 1 exposure. Phase 2 may fill in execution details that preserve that trigger. A changed trigger requires recalculating the gate before any effect estimate. Use the Phase 1 design weight divided by the prespecified Phase 2 inclusion probability for each sampled Phase 2 observation. Replace the status paragraph with the following. [Track S floor][tracks] · [Recount][recount]

   > A class passes when both gates and the winner-risk check pass. A class fails only when adequate coverage establishes that its all-later-loss E_max is below the floor. Every other non-passing class is unresolved. Report the specific reason, including recurrence, unvalidated horizon, Phase 2 effect below the floor, winner risk, or incomplete coverage. A direct spent-deal pilot on horizon grounds is eligible only when exposure outside validated reach could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling from outside validated reach to that E when checking the gap. The winner-risk check still applies. Keep unmeasured effects outside validated reach out of the reported E.

   The current wording leaves a concrete case without a status. Consider a candidate recurring across three copies and 11 distinct Ante 8 Boss losses, all within reach, with a paired effect of zero. Both ceilings are `100 × 11 / 3,000 = 0.3667` points, so Phase 1 passes and the class cannot be labeled failed. E is zero. The class has no out-of-horizon exposure, and the text only assigns unresolved on horizon grounds when the within-reach ceiling fails. Item 12 needs a status and a pilot decision for this case. The replacement records the failed planning screen and leaves the direct-pilot route closed on horizon grounds.

10. **Replacement, non-blocking.** Keep the caps and repricing. Capture all 341 Ante 8 Boss arrivals first, then complete the 500-deal hash sample in deal order, skipping saved copy-deals. The set of games is the same. Under the proposed extras-first order, even a completed 499-deal prefix contains just 234 of 236 Ante 8 Boss loss captures. That creates missing exposure for an otherwise exact cell. For an accepted prefix of `k` complete deals with the full Boss census, use non-census weight `1,000/k`. For all 1,000 deals use weight 1. Report a capped outcome as unresolved whenever incomplete coverage could change either gate. Price the extension on its measured workload under the same amendment rule. The archive-only Phase 1 projection is 4.30 Mac or 17.59 Linux hours before identity and capture overhead. [Prefix recount][prefix] · [Archive timing recount][recount]

11. **AGREE.** Apply the item 9 status rule before declaring "nothing to act on." Preserve the identity, field coverage, resume, and isolation stops.

12. **AGREE.** Use the class table and at most one spent-deal pilot. Apply the direct-pilot eligibility in item 9. Recheck the ledger and Stage C reservations before a powered fresh test. The Stage C pre-registration records that Round 30 released 983000–985999 unplayed. [Stage C reservations][stagec]

[brief]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/round32/lever_brief_r3.md
[sol]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round32_lever_sol_r2.md
[opus]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round32_lever_opus_r2.md
[world]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/data/round29_lhf_980000/README.md
[pairs]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/data/round29_lhf_980000/pairs.csv
[scorer]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/round24_clear.py:39
[compare]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/round31_check.py:140
[tracks]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/round30/facts/trackS.md:168
[stagec]: /home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/shop26/stageC_prereg.md:193
[recount]: /tmp/round32_lever_sol/round2_check.py
[prefix]: /tmp/round32_lever_sol/round3_prefix.py

VERDICT: DISAGREE (blocking: item 9)
