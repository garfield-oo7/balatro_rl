# Round 32 A8 council, Sol round 1

## Item 1. Pass rule over coverage cases

**AGREE.** The draft is faithful to the coverage safeguard in plan sections 6.5 and 7. It changes the literal pass rule in A7 items 2 and 18 and build call 9. Plan section 6.4 still governs actual validation. The reported E still uses the validated cells, and the pass check also considers what missing evidence could restore. [Plan v4](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:433) · [A7 item 18](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:264) · [Build call 9](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/p2_stage2b_build_report.md:143)

The worst subset for the E floor includes every negative lower contribution. The same subset is worst for E minus W because W is fixed. The direction check requires fixed, matching signs in both banks for every subset, as A7 item 4 requires for each set. A blanket veto for every coverage-case cell would be stricter. Sections 6.5 and 7 support a veto when coverage can change a gate, so the blanket veto has weaker support. [A7 item 4](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:56)

The draft can move a pass to unresolved. The empty subset retains every existing pass condition, so it cannot create a pass. In the synthetic probe, the refusal leaves a reported E of 0.400. Restoring Small's possible contribution of -0.075 gives 0.325 at the pass check, below the 0.363029 floor. The rule stays unresolved. I checked the arithmetic against the fixture source. The estimator probe was not rerun because the available Python lacks NumPy. [Synthetic probe](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py:36)

## Item 2. Failure veto

**AGREE with the draft.** The six-refusal E3 case stays unresolved. Completing allocated clears could resolve its AUC check under the frozen allocation. The coverage case that requires zero-allocation evidence is different. Plan section 7 requires adequate coverage for failure, and the all-later ceiling already covers every later loss cell independently of AUC. A7 item 2 gives the zero-allocation counterfactual a diagnostic role. Opus round 3 also read it as affecting reasons only. Keep the cell and its unknown mass visible in the coverage detail. [E3 fixture](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage2b.py:685) · [A7 item 2](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:25) · [Opus round 3](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_A7_opus_r3.md:145)

The alternative makes failure harder. Plan section 7's instruction to retain unallocated mass supports keeping it in the bounds and diagnostics. A7 items 1 and 2 give weaker support to using the diagnostic itself as a veto. Test whether completing the allocated evidence can resolve validation with the zero-allocation evidence still unknown. That preserves the genuine open check accepted in call 10. [Code review calls 9 and 10](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md:62)

Compared with the build, the draft can move an unresolved row to failed only when its all-later upper bound is strictly below the floor and the sole veto requires evidence outside the frozen allocation. Equality still leaves the row unresolved. The alternative would leave that row unresolved. [A7 item 10](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md:143)

A8: AGREE
