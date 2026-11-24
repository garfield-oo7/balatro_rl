DISAGREE

## Item rulings

1. **AGREE.** v2 takes my round 1 text. A refused resume leaves the bound pass intact. The checked-prefix fallback applies to production, and identity certification still requires all 30 checked pairs.
2. **AGREE.** v2 takes my round 1 text. The loop computes the wrapper mask after RR78 steps and AO swaps, then discards the value. It can retain and pass that value without another call. The Fix A pairs establish smoke identity for the old reads. Fix C should update the coverage checker to accept an unavailable wrapper mask at the scripted boundaries permitted by this clause. [RR78 loop](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/scripts/rust_scripted_shop.py:2177) · [AO loop](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/scripts/rust_scripted_shop.py:2255) · [Coverage check](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/scripts/round32_check.py:661)
3. **DISAGREE.** I accept Opus's archive-checked prefix and the two exposure scenarios. The last sentence tests only a gate's pass/fail outcome. The plan separately uses the all-later ceiling to decide whether a rule can be declared failed, including the early row, and the winner-risk bound to decide whether a rule gets Phase 2 slots. A synthetic check of the current `status` function gave two cases. A coverage scenario changed a rule from failed to unresolved while both Phase 1 gate results were false. A second scenario changed roster eligibility while both Phase 1 gate results were true. Use the same two recomputations for each decision. [Early readout](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:163) · [Scoring roster](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:460) · [Status rule](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:529) · [Current status function](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/scripts/round32_rules.py:864)

   Replace the item 3 block with:

   > For a rule, form the intersection of its required coverage fields and use the longest complete-deal prefix after the full field-checked census. Use weight 1 for arrivals and 1,000/k for non-arrivals in that prefix. Report coverage-blocked non-arrivals outside the prefix, with their original design weight, in a separate coverage ledger. Do not add those weights on top of the prefix extrapolation. If no usable prefix (k >= 1) or complete census exists, withhold the combined gate.
   >
   > Before declaring a Phase 1 gate outcome, a failed status under the all-later ceiling, or Phase 2 roster eligibility, check whether coverage could change that decision. Recompute on the longest prefix of complete deals whose games are all completed and archive-checked under section 3.1, regardless of the rule's coverage fields. Keep the same census at weight 1 and use 1,000/k' per non-arrival for those k' deals. In one recomputation, count each non-arrival that fails a required field as unexposed. In the other, count it as a possible appearance for its copy and deal. In that upper scenario, count its archived terminal loss toward each applicable ceiling when any anchor in the rule's window could reach it under that ceiling's reach definition. Count the game at most once per ceiling. Preserve section 4.1's certain and possible bounds for all other games. Apply the frozen section 7 gate, the section 3.4 and section 7 all-later failure criterion where applicable, and the section 6.5 scoring roster test to both scenarios. If a determinate decision on the field-checked prefix changes or becomes indeterminate in either scenario, withhold that decision and report the rule as unresolved, reason "incomplete coverage". The scenario that counts blocked games as exposed can only establish that a decision is unresolved.

4. **AGREE.** The quoted text is unchanged. The two implementation clarifications remain compatible with it. Sample all k prefix deals, including those with zero non-arrivals, and share one set of draws among rules with the same prefix.
5. **AGREE.** The quoted text is unchanged. The pinned sample has 341 arrivals, including 186 in the 500-deal sample, leaving 1,314 sampled non-arrivals. The world has 3,000 games, so the calibrated weight is (3,000 − 341) / 1,314 = 2.023592085236. The primary weight remains 1,000/k. [Pinned list](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/lists/sample.tsv) · [Frozen weights](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:90)
6. **AGREE.** The quoted text is unchanged. The unrestricted walk gives both numerator and denominator their common first anchor. The frozen K11 ceiling still governs K11.

## Disclosure

**DISAGREE.** I accept Opus's inventory and the added A1 chronology. Two specific edits remain. Fix A ran every rule's qualifying walk on its three smoke captures, which the v2 excerpt omits. Item 2 also relies on observed on/off identity as evidence, so say what it used. I found no indication that any observed rule or exposure count drove items 1–5. The review record establishes the launches and reads it documents. It cannot establish a complete viewing history. [Fix A smoke results](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/notes/decisions/rust_port/round32/build_report.md:407) · [Fix A qualifying walk](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/notes/decisions/rust_port/round32/build_report.md:447) · [Fix B estimates](/home/lostcase/.t3/worktrees/balatro_rl/round32-fixes/notes/decisions/rust_port/round32/fix_report_B.md:162) · [A1 chronology correction](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:1192)

Add after the build report bullet:

> - **Fix A** checked archive replay, on/off identity and coverage on its smoke captures, reported timing and size diagnostics, and exercised every rule and window's qualifying walk on those captures.

Replace the paragraphs beginning "No other Phase 1 game" and "Item 6 was written" with:

> The recorded Round 32 Phase 1 launches and reads cover these three unique copy-deals. The Linux checkpoint inventory and host ledger agree with the reports. The campaign log records no Mac launch since the freeze, and the build and fix reports record no Mac access. Fix C may play at most 3 more smoke games from `identity30.tsv` under `fix_brief_C.md`. Add their copy-deals and what was read here when played.
>
> Item 2 cites the smoke pairs' on/off identity as evidence about the old capture reads. Item 6 was prompted by the 2.9 mid-window ratio. Its replacement derives a descriptive share from one walk, so the numerator is a subset of the denominator for any observed ratio. That share enters no gate or status. The recovery rule in item 1 and the sample definitions in items 3–5 follow the frozen recovery and sampling design. The recorded smoke observations supply no inputs to those definitions.

## Premises verified

- Reviewed A2 v2 at `428a169ca` against both round 1 notes, frozen plan v4 and lever items 2, 9–11. The plan and sample list match their recorded SHA-256 pins.
- Checked the mask computation and recorder calls at `ad3b532b2`, counted the sample directly, and exercised the current `status` function with synthetic values around the frozen floor.
- Cross-checked the disclosure against the build and fix reports, the two Sol code reviews, the probe source and the Linux host ledger. The Fix C worktree had no Round 32 smoke artifacts at review time. I played no games and wrote only this review.

RECOMMENDATION: Keep items 1, 2 and 4–6. Apply the item 3 and disclosure edits, then return A2 to both seats for round 3.
