# Round 32 Phase 2 council, Sol round 2

Reviewed A3 v2 and A4 v2 against plan v4, SHA-256 `3945a7c15515f20f6c98fb8e87c78b7fccbad6834d471a17b000b58db22bb84e`, A1 v2, A2 v4, and the frozen roster. I ran no games and opened no production capture, private fixture, or Phase 2 result. I made no check for overlap between the 49 Check 2 evaluations and the mechanisms named in the round 2 brief.

## A3

### 1. Game-level parameters. AGREE

Items 1 and 6 use the same freeze boundary. Develop the formulas on Round 24, bind the implementation and comparison paths, then run the checker. Its per-state verdict gates dispatch and keeps rejected weight in the bounds. The worker receives the public reconstruction inputs alone. Item 6 fixes where the Boss-end hand is exact, so the checker cannot grant an exception based on a convenient hidden value.

### 2. Private consumable history. AGREE

Fortune Teller can affect a hypothetical trade through R's scorer and AO. Satellite reads usage at CashOut, so a hypothetical R board with Satellite alone needs no extra exclusion. The Fool's guard applies before a required use or legality test. A3's unsupported conditions also apply when A4 item 1 permits an ordinary treatment refusal. [R's scorer and exception paths](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/replacement_rule.py:325) · [The Fool](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/consumables.rs:259) · [Satellite](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:372)

### 3. Check 2 comparison. DISAGREE

"Retain the first complete verdict" leaves room to replace an incomplete verdict even though the preceding sentence sends it down the failure branch. State which verdict binds. Restate Check 1's original initial hash comparison alongside the post-step hashes. Both matter for a firing that stops without stepping. The capture has a separate `pre_hash` for this purpose. [Frozen replay gate](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md:378) · [Fixture writer](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:636)

> Check 2 requires one result for each of the 49 evaluations in the frozen 20 firings. Reconstruct each evaluation at
> its own decision row with the map and the fixed analysis draw `round32-p2-A:0`, with the same suffixes as scoring.
> Use the original deal and visit only for the adapter's R estimator in Check 2. Use the recorded reroll count.
> The archived evaluation and next action are comparison data.
>
> Compare the outcome, the full set of eligible pair identities and the chosen pair. Compare the next resolved action
> or exact stop reason. For a trade compare both action legs by the captured sell and buy identities through the
> canonical rebinding. The chosen pair is the committed swap, or absent for any other outcome. A logged best nonpassing
> pair does not count as a choice. Report pair statistics as diagnostics outside the comparison.
>
> A missing, duplicate, ambiguous or unscorable evaluation, an unavailable required comparison, or any mismatch
> prevents the gate from passing. Run and account for both checks against the full frozen list. Check 1 runs on the
> full fixture with the original deal and visit. Compare its initial hash, its full ordered sequence of resolved
> helper actions, and each post-step hash. Freeze the map, checker inputs and comparison rules before running the
> gate. Report failures and incomplete comparisons separately. The first gate verdict is binding, including an
> incomplete verdict. Apply the same section 6.2 failure branch to either failure or incompleteness.

### 4. Per-round targets. DISAGREE

Keep the uniform Ancient Joker approximation. The engine selects independently for Idol, Mail-In Rebate and Castle from the same pool under distinct seed keys. "Separate non-Stone playing card" leaves open whether an earlier pick removes that card from the next target's pool. Sampling without replacement changes the joint distribution and leaves one- and two-card pools underspecified. [Engine target resets](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:228)

> Preserve each target's public value while its joker is held. An unavailable held target fails reconstruction.
> For each target whose joker is absent, draw the target once per draw before either arm acts. Both arms receive the
> same target. Seed a separate target generator with the draw's analysis seed string plus `:targets`. Freeze the
> exact algorithm in the map under item 6.
>
> For The Idol's suit and rank, Mail-In Rebate's rank and Castle's suit, sample a card uniformly from the full
> reconstructed non-Stone playing-card pool in canonical `sort_id` order. Sample independently with replacement
> across these targets. For an empty pool, use the engine's fallbacks of Ace of Spades for The Idol, Ace for
> Mail-In Rebate, and Spades for Castle. Draw Ancient Joker's suit uniformly from the four suits as a declared
> approximation to the engine's reset, which excludes its hidden prior suit. Process the absent targets in this order:
> Idol, Mail-In Rebate, Ancient Joker, Castle.

### 5. State shapes and visit facts. AGREE

Both pack shapes fail closed at anchor import and keep their allocated weight. Packs opened during a continuation remain supported engine states. The no-paid-count ruling agrees with A4 item 9. At shop entry the engine has reset the increase. A hidden mismatch at a mid-visit free reroll rejects the state without supplying a value or a prior visit record. [Engine reroll update](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/shop.rs:208) · [Pooled evidence](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/phase2_build_facts.md:621)

### 6. Frozen map. AGREE

The public counts determine the Boss-end value until another hand is played. Refusal at an active Ox while that value is unknown avoids deciding scorability by guessing the private hand and checking the guess. The canonical order gives the map a stable input for deck permutations and rebinds captured action identities before execution. The freeze precedes both production replay checks. [Boss-end tie rule](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:43) · [The Ox](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/blind.rs:324)

### Disclosure. AGREE

The text names the overlap between the earlier smoke and the frozen replay set, the five hidden-value comparisons, the production reads, and the extra exposure seen by grep. The earlier comparisons establish feasibility for those paths. The freeze and firewall prevent further fitting to those states.

## A4

### 1. Treatment refusal outside RR78. AGREE

The ordinary refusal applies after a supported candidate sequence and leaves the pair eligible for scoring. The required control action and the special K12, RR78 and pack routes retain their own rules.

### 2. Face-down rule. AGREE

Ascending tuple length and lexicographic displayed positions determine the action under public legality constraints. The per-arm diagnostic records the frequency of this fallback.

### 3. Clear. AGREE

Use the target's identity at blind entry and `round_eval` for a clear. The engine can set the raw win flag before a final Boss loss paths to game over. The phase also counts a successful Mr. Bones save. [Round end](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:19) · [Archived blind labels](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/blind_recorder.py:12)

### 4. Winner risk. AGREE

Validation applies to the rule's own Ante 8 Boss cell. An unvalidated cell supplies no usable winner estimate. Apply the prescribed missing-draw bounds to any partly observed winner estimate that can otherwise be used.

### 5. Encodings and ranking. AGREE

The literal ASCII encoding and numeric rule-id tie break distinguish the sampling order from the human-readable anchor labels.

### 6. Preview copy. AGREE

The counter advances for plays, discards, and decisions under the face-down rule. Canonicalize the deck before drawing a preview permutation, since Round 24's reseed alone carries the input deck order. Both preview state and seed are shared across the decision's candidates. [Round 24 policy](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round24_clear.py:75)

### 7. Stratum details. AGREE

Quotas depend on counts and original weight summaries before any unit selection by hash. The winner reserve, minimum step, inclusion probabilities and missing-mass handling follow section 6.5. The reproduction check stops a discrepant allocator before timing.

### 8. Timing and D. AGREE

Rules at one capture anchor can require different simulations, while multiple targets of the same rule and anchor can reuse a pair. A single cross-rule hash order supplies a deterministic sample and avoids putting rule id ahead of the hash. The forecast prices that same work unit and the quota reduction stays within the frozen caps. The source note's claim that the first 20 necessarily cover every rule goes beyond what the order guarantees. The quoted amendment requires no such coverage.

### 9. Control descriptor. AGREE

The firing key embeds copy and deal. Keeping the join in the dispatcher preserves the necessary visit and RR78 information while withholding those identifiers and the paid-reroll history. Dispatch the expanded allowlisted state value. The public part file's outer envelope also contains copy, deal, row keys and blob hashes. [Firing key](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:673) · [Public file envelope](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:930)

### 10. Section 7 readouts. DISAGREE

The matched point estimate deliberately uses scored non-winners. Its coverage bounds need to say what happens to fully unscored allocated units and non-empty zero-allocation strata. "Where a paired change is incomplete" could be implemented only for partially scored units. Spell out the bootstrap's deal list as well. The current phrase "allocated frames" could mean the entire frame whenever its quota is positive, or just the units allocated from it. These changes concern readouts and enter no gate.

> A bank B E of exactly zero does not match a passing bank A sign. Apply section 6.5's direction bounds when coverage
> can change the sign.
>
> For each rule and validated cell, matched non-winner clears are the rule's selected and scored clear units whose
> archived copy-deal did not win. Estimate each cell's harm as the sum of each such unit's design weight divided by
> inclusion probability times the positive part of minus its paired change. Use the bank A paired changes and the same
> cell conversion as E. Multiply the sum across cells by 100/3,000 and show it as the subtraction from E minus W.
> Report coverage and harm bounds. For each allocated non-winner clear unit, bound its bank A paired change using
> every missing pair at its prescribed weight, including units with no scored pairs. Apply the harm function to the
> two endpoints in reverse order. Include the non-winner portion of each zero-allocation clear frame at its full
> Phase 1 design weight with harm per unit in [0, 1]. Apply the same cell conversion and scaling to the bounds.
> This readout enters no gate.
>
> For Phase 2 intervals, draw deals with replacement from the union of distinct deals in the allocated units and
> relevant winner ledgers. Draw as many deals per replicate as there are distinct deals in that union. Give every
> copy and repeated observation of a deal the same multiplicity across strata, frames, banks, and ledgers. Keep
> the original inclusion weights, allocated stratum denominators for E, pooled frame membership counts, validated
> cells, and zero-allocation mass fixed. For AUC apply the multiplicity of each observation to its weight and
> recompute the total pair weight. Mark an AUC replicate with no eligible comparison undefined and report the
> count. Use 2,000 draws, seed 32, and the 2.5th and 97.5th percentiles for the readouts. The intervals enter no gate.

## Other findings

The replacement texts preserve the candidate actions, thresholds, horizon, caps and roster. Check 2 requires every frozen evaluation, with the same consequence for mismatch and unavailable comparison. If the archive did not preserve the full eligible set for an evaluation, the checker must use the unavailable-comparison branch. For example, `evaluate` can return `current_fail` after constructing an eligible list but before appending its entries to the captured pair list. This is a code-path observation. [R eligibility and early return](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/replacement_rule.py:467) · [Captured pair records](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:673)

For the A3 item 2 guard, verify that an unsupported trial reaches the paired refusal path. R catches exceptions raised by its scoring callback and records a scorer failure. A guard that merely throws in that callback can otherwise leave R running and turn the refusal into a scored decision. [R trial handling](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/replacement_rule.py:511)

## Files read

Beyond the drafts, briefs, prior seat reports, facts note, plan, roster and amendments named in the brief:

- The local pstack Claude Code adapter, technical-writing skill, and unslop skill.
- Target, reroll, and history excerpts from the local jackdaw score-API checkout, including `round.rs`, `blind.rs`, `cards.rs`, `shop.rs`, and references to the history fields in `consumables.rs` and `joker/batch_e.rs`. The links above use the source tree cited by the facts note.

A3: DISAGREE (items 3, 4)
A4: DISAGREE (item 10)
