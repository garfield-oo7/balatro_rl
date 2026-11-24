PHASE 1: DISAGREE
PHASE 2: DISAGREE

## Blocking items and verbatim replacements

### R3-1 (Phase 1). Join pre-action states to the preceding trace hash

The new lossless split and fixture coverage compare pre-action states to the trace hash "at its step." The trace tags each action with its pre-action step number and stores its **post-action** hash. At a post-reroll shelf or post-AO exit, the off-by-one can compare the artifact to the state after the next purchase, helper action, or NextRound. The same issue applies to the pre-firing fixtures.

Replace the last two sentences of section 3.2 item 4 with:

> **Lossless split.** The public part stores the allowlisted fields. The private part stores the remaining snapshot fields and any ordering and references needed to recover the original snapshot. Reassembly preserves all original field values. For a decision row at pre-action engine step s, the reassembled state's engine hash must equal the post-action hash of the trace entry for step s - 1, or the post-reset hash when s = 0. Use the same boundary for kind (a) proposals, kind (b) post-reroll shelves, kind (c) post-scripted exits, and private pre-firing fixtures. Multiple rows at the same boundary share that expected hash. The replay checker uses the reassembled state for checks. Scoring uses the public part and the declared control descriptor.

In section 5(c), replace the clauses starting "every artifact record's public and hidden parts" and ending "each with its pre-step hash equal to the trace" with:

> every artifact record reassembles to the pre-action boundary hash defined in section 3.2 item 4. Check every RR78 firing for its firing key, reroll count, and each next decision. For every anchor of `lists/rr78_replay20.tsv` among accepted games, require its private replay fixture. Compare the fixture's initial hash to the pre-action boundary hash at the archived firing step. Compare each resolved helper action and its resulting hash to the corresponding action and post-action hash in the trace.

### R2-2 (Phase 2). Preserve the recorded RR78 action under all applicable hard guards

V3 resolves the old replay-versus-recompute contradiction and records enough to run this check. Its explicit checks still omit guards that can change under the treatment. For example, spending enough to satisfy the reroll floor does not permit a reroll if the candidate bought Bull or Bootstraps. A recorded trade can have two engine-legal legs and still violate R's $25 reserve after the candidate spends. Enforce the deterministic rules at replay and keep the recorded first decision as the reference. Requiring R to choose the same action with the surrogate draws would undo the Q13a choice.

Replace section 6.2's "RR78 at the anchor" bullet with:

> **RR78 at the anchor.** For each firing, join the decision point to the recorded firing key, reroll count, and next decision. At a kind (a) network exit proposal in RR78's scope or a kind (b) point, the control executes the recorded reroll, committed trade, or stop. Check the recorded decision against the modeled state before executing it. A refusal in control makes the draw unsupported. After the candidate action, treatment attempts the same recorded decision under the same checks. If a check refuses it, run the RR78 adapter from the treatment's current state at the recorded reroll count.
>
> For a recorded reroll, require a full board under R's slot test and apply gate J and the held Stone-suppression check. Apply all of `reroll_stop`, including the cash-joker guard, cap, legality, and floor. For a recorded trade, require a full board and apply R's gate J, held Stone-suppression, sellability, and pair eligibility checks, including the exclusion of Negative offers, the purchase affordability check, and the $25 reserve. Resolve both cards by their captured identities. Verify both legs on a disposable copy of the arm's state before adopting the result as one trade. These checks enforce deterministic refusal conditions. The recorded first decision supplies the archived R choice, so the replay checks do not ask a fresh estimator to choose the same trade or authorize the reroll.
>
> After a replayed reroll, increment the reroll count and use the adapter for later decisions. After a completed trade or recorded stop, apply AO v1 and NextRound. A recorded stop carries no purchase. Resume a kind (b) firing at its captured reroll count. Replay other kind (a) first actions by entity and target identity. Test replay and refusal at a nonzero reroll count, a reroll refused after a cash-joker purchase, and a two-leg trade whose final cash would fall below $25.

### R2-3 (Phase 2). Keep deal identity outside the scoring process

V3 now specifies the private fixtures, the two replay checks, the surrogate seed, and the public preview. The capture artifact is keyed by the original deal, which is also the live seed. A scorer that reads those records directly can read that seed even if it never opens the hidden partition. V3 also says the surrogate seed affects only later RR78 decisions. It can affect the first adapter-computed RR78 decision after a network buy or reroll, or one reached after a treatment replay refusal. These are mechanics changes. Phase 1 can retain the real keys.

Replace section 6.2's "R's estimator seed in scoring" bullet with:

> **R's estimator seed in scoring.** Use the first eight bytes, big-endian, of SHA-256 of `round32-rr78-v1:<bank>:<draw>` as R's surrogate deal integer. Keep the qualifying visit ordinal unchanged across both arms and use the same surrogate throughout the firing. The surrogate applies to every adapter-computed decision, including the first R decision after a network non-exit action or a treatment replay refusal. The recorded first decision at an RR78 anchor is replayed under the hard guards above. In the replay checker alone, use the original deal as the estimator seed input with the recorded visit ordinal.
>
> The Phase 2 dispatcher joins the frames and artifact records by their capture keys. It sends the scoring worker an opaque unit ID, the allowlisted public state, the declared control descriptor, the analysis bank and draw, and the target cells to record. Strip the original deal, archive paths, outcomes and labels, and trace hashes from the dispatched input. Deny the worker access to the capture store and the private fixtures. Join worker outputs to the frame in the dispatcher. Extend the build test to verify that changing the original deal identity with the public state and control descriptor held fixed leaves scoring inputs and results identical, apart from the opaque routing ID.

### R2-6 (Phase 2). Freeze AUC multiplicity before timing and scoring

Within-rule pairs, the support requirements, and the validation bounds are carried. V3's new duplicate-weight clause divides by the number of "contributing rules," which can mean the sampled frames, the scored frames, or the frozen population frames. For a unit in two rule frames, refusal in one can double the observed unit's weight under the scored-frame reading. That changes the weights of observed comparisons when computing the missing-comparison bounds.

Replace section 6.4's AUC bullet with:

> **AUC.** For each target cell, compare bank A control scores against archived clear and terminal-loss labels. Compare weighted clear-loss pairs within a rule and give half credit to ties. Before timing or allocation, count the scoring-roster frames that contain each (copy, deal, target, label) unit. Freeze that count for the pooled statistic, including membership in a frame with zero allocation. A unit's pooled population weight is its Phase 1 design weight divided by that count. Its pooled sample weight is the pooled population weight divided by the unit's inclusion probability in that frame. Sum the weighted concordance numerators and pair-weight denominators across rule frames. Keep this multiplicity fixed for observed and missing comparisons. For each separate per-rule AUC, use the rule's usual design and inclusion weights.
>
> Require at least 10 distinct scored copy-deals per label among the contributing frames and a pooled within-rule AUC of at least 0.70. A rule may use the cell only if its scored frame contributed both labels. Where a rule has at least 10 distinct scored copy-deals per label, require its own AUC to reach 0.70 as well. Report per-rule and cell support, deal-level intervals, and coverage. Bound missing comparisons with concordance in [0, 1] using the frozen frame weights. If coverage can change validation, mark the cell unvalidated for the affected rule. Recompute within-reach E_max and E on each rule's validated cells. A rule that then falls below the floor is unresolved with reason "unvalidated horizon".

## Disposition of the remaining round 2 items

- **R2-1 RESOLVED (Phase 1).** Scalar pair records exclude the full post-trade snapshot and draw arrays. The legality fields and the first-state bounds cover unknown tuples, later selections, offer fates, recurrence, and winner coverage. R3-1 applies to the new hash check.
- **R2-4 RESOLVED (Phase 1).** The walk uses only pick or skip for the opened-pack comparisons and compares target identities. The revised selectors require qualifying targets and specify pick order, combined-hand tests, and K4's single attempt.
- **R2-5 RESOLVED (Phase 2).** The roster, W_1, reserved winner frame and its inclusion probability, stratum estimator, and missing-draw bounds are operative. R2-6 handles the separate weights for AUC validation.

## Should-fix

- In the replay gate, compare bare-`Game` actions to the resolved helper descriptors. Keep the original wrapper table indices as trace metadata. A wrapper table index alone cannot identify the same engine action after reconstruction.
- In K12's exit description, say that RR78 declines rerolls that would leave less than `max(25, interest_cap)` and that R trades preserve $25. Entering with cash already below a higher interest cap can leave cash below that cap while still preserving $25.
- Carry the review receipt and the frozen list hashes with the accepted-run handoff.

## Q13a and Q13b

- **Q13a AGREE with v3's choice.** Keep the recorded first RR78 decision in control and the attempt of that same decision in treatment. Apply R2-2's guards before replay. Leave later decisions to the adapter.
- **Q13b AGREE with v3's choice.** Keep the common surrogate seed in scoring and the original seed in the checker. Apply R2-3 to enforce the process boundary and state where the surrogate applies.

## Premises verified

- I reviewed DRAFT v3 at head `d76e2d023` and both seats' first two reviews. The lever decision freezes the Phase 1 predicates and capture requirements separately from the extended estimator and AUC deliverables. [Lever decision](../round32/lever_decision.md) · [DRAFT v3](../round32_plan.md)
- The main loop writes the trace entry after `env.step`. RR78 and AO helper traces follow the same action/post-hash convention. The RR helper hook receives the snapshot before its action. The pre-action boundary fix uses those existing records. [Trace helper](../../../../scripts/rust_scripted_shop.py#L1801) · [RR78 hook](../../../../scripts/rust_scripted_shop.py#L2045) · [Main trace entry](../../../../scripts/rust_scripted_shop.py#L2251)
- R checks the free-slot, gate J, and Stone branches before building eligible pairs. R checks the post-trade reserve independently of engine legality. RR78's reroll stop includes the cash-joker guard and the floor. The archived stop, reroll, and committed trade are distinguishable at each firing cursor. [R eligibility](../../../../scripts/replacement_rule.py#L373) · [R evaluation](../../../../scripts/replacement_rule.py#L435) · [Reroll guards](../../../../scripts/replacement_rule.py#L1389) · [RR78 firing](../../../../scripts/replacement_rule.py#L1487)
- The three list hashes match DRAFT v3. I regenerated the 20 anchors from the archive, and the output matched the frozen TSV byte for byte. The generator found 14,613 firings, reproduced both substitutions, and covered all six recorded stop reasons. [Anchor generator](../round32/facts/rr78_replay_list.py) · [Frozen anchors](../round32/lists/rr78_replay20.tsv)
- The checked-in R probe output reports 87 raw-versus-reconstructed agreements with the original seed and 52 after the seed shift. The probe checks R evaluation on Round 24 exits. The two Phase 2 gates still need to verify the Round 32 fixtures. I read the probe sources and outputs and ran no engine games or probe rollouts. [Bare evaluation probe](../round32/facts/r_bare.py) · [Seed probe output](../round32/facts/r_seed.out) · [Board-fullness probe output](../round32/facts/board_full.out)

RECOMMENDATION: Apply the Phase 1 boundary-hash text before the capture freeze. Carry the three Phase 2 replacements into the reviewed protocol amendment before computing rule counts, with Q13a and Q13b retained.
