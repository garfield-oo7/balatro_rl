# Round 32 Phase 2 council, Sol round 1

## A3

### 1. Game-level parameters. DISAGREE

The separate comparison is sound. The draft leaves the checked field list open, and its instruction to use the checker on every Check 2 state needs an explicit completion condition. Exact fields and declared approximations need different treatment.

> The reconstruction map lists the exact reconstruction formula for each game-level parameter used by the continuation or by R. It uses the allowlisted public part, the visit facts in item 5, and fixed defaults. The check list includes `game.hand_size`, `joker_slots`, `consumable_slots`, `bankrupt_at`, `interest_amount`, `probabilities_normal`, `round`, `hands_played`, `first_shop_buffoon`, `current_round.voucher`, `current_round.reroll_cost_increase`, and the private `round_resets` fields, including hands, discards, blind ante, base reroll cost and temporary overrides. Freeze the exact path list with the map. Declared approximations and analysis draws stay subject to their own rules.
>
> Before dispatch, a separate checker applies the same map to every allocated anchor and all 49 Check 2 states. It compares the exact fields to the captured snapshot and checks the required source fields and visit facts for completeness. A missing input, missing checker result, or unequal exact field makes the state unscorable with reason "reconstruction gap". Keep the allocated weight in the missing-data bounds. Only the dispatcher receives the verdict and reason. The scoring worker reconstructs the state from the public artifact, declared descriptor and analysis draw. No hidden value, failed-field direction or magnitude, or repair enters the worker. Test scorer invariance against changes to the hidden partition with the dispatched input held fixed. Test separately that changing an exact field in the hidden partition produces a rejection in the checker.

### 2. Private consumable history. DISAGREE

R can score a hypothetical Fortune Teller purchase without committing the trade. The draft also omits a recorded first action that uses The Fool. Its use legality itself reads private history. The restriction below applies to both arms, including hypothetical evaluations.

> An anchor holding Fortune Teller or Satellite is unscorable with reason "private history". Within a draw, the same reason applies if either arm acquires either joker, or if an R trial evaluates a resulting board holding Fortune Teller. Stop that pair and retain its full draw weight as missing. A recorded first decision that attempts to use The Fool, including BuyAndUse or a pack pick that uses it, makes the anchor unscorable with the same reason. Apply the same rule if either arm needs to test the legality of, select, preview, or execute a use of The Fool later in the horizon. Check these conditions before a decision can depend on the fabricated value. For Check 2, an evaluation that requires one of these unsupported operations is unscorable under item 3.
>
> Initialize `consumeable_usage` empty and `last_tarot_planet` unset, and let the engine update them during simulation. Record this initialization as an approximation. The frozen L_T and L_S selectors remain unchanged.

### 3. Check 2 comparison. DISAGREE

The named decision outputs are the frozen comparison. The draft needs a single predetermined reconstruction draw and a rule for unavailable evaluation evidence. R's best logged pair can be a nonpassing pair. The chosen pair means the committed swap.

> Check 2 requires one result for each of the 49 evaluations in the frozen 20 firings. Reconstruct each evaluation at its own decision row with the map and the fixed analysis draw `round32-p2-A:0`, with the same suffixes as scoring. Use the original deal and visit only for the adapter's R estimator in the checker. Use the recorded reroll count. The archived evaluation and next action are comparison data.
>
> Compare the outcome, the full set of eligible pair identities and the chosen pair. Compare the next resolved action or exact stop reason. For a trade compare both action legs by the captured sell and buy identities through the canonical rebinding. The chosen pair is the committed swap, or absent for any other outcome. A logged best nonpassing pair does not count as a choice. Report pair statistics as diagnostics outside the comparison.
>
> A missing, duplicate, ambiguous or unscorable evaluation, an unavailable required comparison, or any mismatch prevents the gate from passing. Run and account for both checks against the full frozen list. Report failures and incomplete comparisons separately and apply the same section 6.2 failure branch to either. Check 1 still runs on the full fixture with the original deal and visit and checks every required action and post-step hash. Freeze the map, checker inputs and comparison rules before running the gate. Retain the first complete verdict.

### 4. Per-round targets. DISAGREE

Ancient Joker's reset excludes the previous suit, which the checker cannot recover as an input when Ancient Joker is absent. The engine's fresh default supplies the prior value. The other three resets sample by canonical sort id and use separate stream keys.

> Preserve each of the four target values when its joker is held. For every absent target, apply the corresponding jackdaw v0.2.3 reset rule using an RNG initialized with the analysis seed string plus `:targets`. Use the reconstructed ante and canonical allocation ids. The Idol, Mail-In Rebate and Castle draw from the reconstructed non-Stone playing-card pool in canonical sort-id order with their own ante-keyed streams and engine empty-pool fallbacks. For Ancient Joker, use the fresh Red Deck value of `current_round.ancient_card` as the prior suit for its engine reset, with the engine suit order and ante-keyed stream. Record the exact algorithm in the map. Keep the target-draw RNG separate from the simulated run RNG. An unavailable held target fails reconstruction.

### 5. State shapes and visit facts. DISAGREE

The archived firing key literally contains copy and deal. The checker and dispatcher need it for the join. The worker only needs the first decision and firing position. Restricting reconstruction to shop anchors is justified for this roster, provided an unexpected shape keeps its mass.

> Build and test reconstruction for the shop anchor shape used by the frozen roster and replay gate. Before scoring, verify the shape of every roster frame anchor without changing any frame, allocation or gate member. A pack opened from a shop and a pack opened by a tag fail closed as "unsupported" when supplied as an anchor, and the build gate checks both refusals. Packs that open after an arm begins are live engine states. Preserve every unsupported anchor's allocated weight and count an unsupported replay evaluation as an incomplete check under item 3.
>
> Join the archived firing key inside the dispatcher or replay checker. Pass the worker only the visit ordinal and, when applicable, the recorded RR78 reroll count and next resolved decision. For each anchor the dispatcher derives the number of successful paid rerolls before the anchor boundary in the same shop visit, including network and RR78 actions. Use only resolved reroll steps and their public pre-action price and free-reroll state. Exclude the action at the anchor boundary. If the prefix is incomplete or a reroll cannot be classified, fail closed when the count is required.
>
> With no active free reroll, derive the reroll-cost increase as the displayed price minus the effective base price, using the reconstructed temporary override when applicable. With a free reroll active, use the earlier paid-reroll count. The count starts at zero at visit entry. Apply item 1's equality check in both cases.

The more conservative scope reading would also build and verify both opened-pack reconstructions as the original plan specifies. The shop-only ruling above is limited to this frozen roster and gate. The more conservative history reading would refuse all free-reroll anchors whose increase cannot be derived from the artifact alone. The paid count is defensible because it uses already observed actions in the same visit and has a fail-closed receipt.

### 6. Frozen map. DISAGREE

The Ox reads the last Boss's most-played hand and can zero the run's cash. A current hand table can have changed since that Boss. A default can change both the arm's play and the next shop. The original plan requires refusal when such a field matters. The pool and id mapping also need a total area order.

> Freeze `round32/phase2_map.md` and the implementing revision by SHA-256 or commit identity in the campaign log before running either replay check on production fixtures. For each snapshot path name its allowlisted source, derivation, fixed default, or analysis draw. Record every intentional approximation and the dependencies that require refusal. Use `round32-p2-<bank>:<draw>` with uppercase banks and zero-based draws. Freeze the RNG implementations and encodings for `:deck`, `:targets` and `:run`. Use the preview seed in A4 item 6. The fresh run seed and engine RNG seed match.
>
> Assign consecutive canonical sort ids before permuting the deck. Use the displayed order within jokers, consumables, shop jokers, shop boosters, shop vouchers, pack cards and hand, in that area order. Then assign ids for deck and discard in that order, sorting each by canonical public card text with the old sort id removed. Break ties using the order of the canonical public artifact. Rebind all populated card references and the recorded action through the map. Require exactly one matching identity for each required reference and set the next sort id above all assigned ids. Check visible areas, preserved references and legal actions at import. Keep the pre-action deck permutation paired between arms.
>
> Derive `game.round` as the next blind's ordinal minus one and set `first_shop_buffoon` true for the roster's late shop anchors. Record the defaults for `unused_discards`, `last_hand_played` and `current_round.hands_played`. A default never authorizes a continuation whose required effect depends on an unreconstructed value. For `current_round.most_played_poker_hand`, use the pinned engine's Boss-end tie rule on the public hand table when the anchor is in the shop immediately after a Boss. Otherwise the previous Boss's hand can be unreconstructable. If either arm reaches an active Ox blind before an exact value is available, mark its paired draw unsupported with reason "private history". A simulated Boss-end update supplies an exact value for later blinds. Keep the plan's declared empty raw pool-flag approximation and the public duplicate-prevention reconstruction.

The reset and Ox dependencies are in [round.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:45) and [blind.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/blind.rs:324).

### Disclosure. DISAGREE

Add the Phase 1 inputs used to derive the shape, firing, frame and timing claims. The fixtures' payload values and the separate Phase 1 firing records are different sources.

> The Phase 2 facts child inspected Round 24 shop-exit sidecars as development inputs for the reconstruction map. It used the already disclosed smoke of copy 1 of 980607 to re-step fixture helpers and compare public-only and reassembled continuations at five shop exits in Antes 4–8. The continuations covered blind selection, hand play, CashOut and the next shop. They were feasibility probes.
>
> In production Phase 1 it inspected replay fixture names, schemas and counts, and checked evaluation and decision-row joins in the six anchor games' records. It inspected row shapes and roster-anchor action types, counted pooled field deviations in the public and hidden artifacts, and checked tags, reroll increments and the round ordinal. It read the late roster frames and prefix/label inputs to reproduce allocation. It read Phase 1 checkpoint timing and workload fields. A grep of the prior Sol result review exposed K13 counts beyond the roster. The facts note inventories the sources and probes. The facts child reported no Phase 2 score or candidate-rule effect. The probes and reads predate the amendment freeze.

## A4

### 1. Treatment refusal outside RR78. DISAGREE

The second sentence can exempt unrelated unsupported operations. Scope it to this one refusal and preserve the special exit routes.

> Outside RR78, when the treatment's subsequent recorded first action is no longer legal or affordable after a supported candidate sequence, skip that recorded action and continue with the applicable section 6.2 route from the treatment's resulting state. For a non-exit decision in a shop this means S32 and then the exit sequence. For an already open pack, follow its recorded return-phase rule. This refusal alone does not make the pair unsupported. Count its draws and allocation-adjusted weight by rule. The required control action, the candidate action and its required sequence, RR78 refusal handling, and every other unsupported condition retain their frozen treatment. K12 and the opened-pack rules still replace the recorded first action where specified.

### 2. Face-down rule. AGREE

Order tuple length ascending and the displayed positions lexicographically, using public constraints. For the diagnostic, report each arm separately and state whether the denominator includes draws that ended before reaching the target. The decision rule is independent of the reporting convention.

### 3. Clear. AGREE

The engine reaches `round_eval` after the successful end-round path, including a Mr. Bones save. Its raw win flag at the final Boss is set before the game-over branch and cannot substitute for that phase. Latch the target's ante and slot at entry, as the archive does. [round.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs:20)

### 4. Winner risk. AGREE

Use validation for the same rule and cell. The scored-only W remains descriptive. The frozen missing-draw rule still applies to winners with partly missing pairs. For the winner-risk gate, take the largest harm consistent with those missing pairs at their prescribed weights.

### 5. Encodings and ranking. AGREE

The encoding and sort direction cover all eight roster rules. Hash the literal ASCII strings and use numeric rule-id order wherever a separate rule-order tie break is required.

### 6. Preview copy. DISAGREE

Reseeding and reordering a live snapshot does not alone satisfy section 6.3's public-view test. The counter basis and permutation order also need to be fixed so that hidden order and implementation details cannot affect previews.

> Count P32 hand decisions in each arm from zero across the full draw, including decisions taken under the face-down rule. Use the same counter convention in both arms. At each fully visible decision, construct the preview copy from the current public view and the frozen modeled fields needed for public play selection. Canonicalize the unseen deck as a public multiset before applying a permutation from `<draw seed>/P<t>`, with `t` the hand-decision count. Use a fresh engine RNG and matching run seed from that preview seed. Freeze canonicalization and permutation in the map. Use one preview state and seed for all candidates at the decision. Apply the Round 24 preview-best-play ordering and tie breaks. Step the chosen action on the live arm with its own RNG and order. If public preview or action legality cannot be reconstructed, keep the pair as missing under section 6.5. Test decision invariance when the live arm's unseen order, RNG, or hidden identities change with the public view fixed.

### 7. Stratum details. DISAGREE

The draft defines starting weighted size but leaves the residual weighted frame unspecified for strata containing different Phase 1 weights. Counting the weights of units already picked by hash introduces a selection-dependent quota. The frozen inclusion probability requires quota before within-stratum ranking.

> The starting design-weighted size of a stratum is the sum of its units' Phase 1 design weights. Apply the plan's minimum step before ranking any units. For residual allocation, assign each stratum its remaining capacity times its original mean design weight. Apportion the residual by capped largest remainders: when a continuous proportional share reaches a stratum's remaining capacity, fill that capacity and recalculate on the other strata. Floor the final fractional shares, then assign the remaining places by descending fractional remainder. Ties use numeric rule id, then copy, then ante and Small, Big, Boss order. Determine all quotas from frame counts and weights before selecting by hash.
>
> In a stratum with n of N units allocated, use inclusion probability n/N. A rule's winner reserve takes the smaller of its clear quota and its eligible winner-frame count. The entire reserve frame is excluded from ordinary clear allocation. Preserve the unknown contribution of each non-empty frame with zero allocation. Reproduce the frozen full-cap rule-level allocation and the 15 ordinary clear strata for each of K1 and K9. Log every quota and probability before scoring.

### 8. Timing and D. DISAGREE

Different rules at the same capture boundary can run different candidate actions and different V. Using one raw anchor count for timing and forecast underprices overlaps. "Elapsed factor" and the proportional reduction also need a definition.

> The timing and forecast work unit is one rule at one canonical capture anchor. Reuse its paired simulations across its selected targets. Two different rules at the same anchor are distinct work units. With the full-cap allocation, order the work units by numeric rule id and then the smallest selected unit hash for that rule and anchor across both labels. Time the first 20, or all if fewer, at D = 32 with both arms and banks and the planned worker count. Withhold outcomes and charge the full elapsed time to the existing cap.
>
> Measure the sum of worker active seconds and the batch wall seconds. Define the elapsed factor as batch wall seconds times the planned worker count divided by the sum of worker active seconds. The forecast is the mean active seconds per timing work unit times D/32 times the allocated work-unit count, divided by the planned worker count and multiplied by that factor. Require a complete timing receipt with positive measured time before setting D. Use the plan's D choices and 0.8 remaining-cap test. If none fits, reduce the nominal loss and clear caps by the same fraction, using equal integer caps below 600 and the original allocation rules. Take the largest common integer cap that yields a valid allocation and fits at D = 32. Log the selected quotas and D before reading any outcome. If no valid allocation fits, report the timing shortfall under section 6.5.

### 9. Control descriptor. DISAGREE

The raw key is built as `copy:deal:visit:step`. Forwarding it breaches plan section 6.2 directly. [round32_capture.py](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:673)

> The dispatcher resolves the capture and RR78 joins. It sends an opaque routing token, the anchor shape and point kind, the frozen rule id and candidate action, the recorded first action, the visit ordinal, and the paid-reroll count in A3 item 5 when needed. At an RR78 replay point it sends the recorded reroll count and first resolved decision, including its exact stop reason or both trade legs when applicable. For each action send its type and the required captured entity and target sort ids present in the public anchor. Resolve those ids through the canonical rebinding. The dispatcher may also send the requested target cells for output routing. Use those cells only to identify results, with the simulated policy and horizon defined by the frozen plan.
>
> Use a strict descriptor allowlist. The original firing key and capture joins stay within the dispatcher and replay checker. Keep the original deal, copy, capture and archive paths, labels, outcomes, wrapper indices, hashes, future actions and R statistics out of the worker input. The opaque routing token carries no reversible capture identifier. Deny the worker access to the source files, as required by section 6.2. The build test changes the original deal and its join keys while preserving the permitted contents and verifies equality of dispatched scoring inputs and outputs apart from the routing token.

### 10. Section 7 readouts. DISAGREE

A winner may contribute ordinary clears before the Ante 8 Boss. The draft includes those in a non-winner statistic. Independent resampling by stratum also splits repeated observations of the same deal, which section 3.1 expressly groups.

> A bank B E of exactly zero does not match a passing bank A sign. Apply section 6.5's direction bounds when coverage can change the sign.
>
> For each rule and validated cell, matched non-winner clears are the rule's selected and scored clear units whose archived copy-deal did not win. Estimate each cell's harm as the sum of each such unit's design weight divided by inclusion probability times the positive part of minus its paired change. Use the bank A paired changes and the same cell conversion as E. Multiply the sum across cells by 100/3,000 and show it as the subtraction from E minus W. Report coverage. Where a paired change is incomplete, also show the harm bounds from the prescribed missing-pair weights. This readout enters no gate.
>
> For Phase 2 intervals, draw deals with replacement from the distinct deals represented by the allocated frames and relevant winner ledgers, keeping the number of deals in each draw equal to that set's size. In each replicate give every copy and every repeated observation of the same deal the same multiplicity across all strata, frames, banks, and ledgers. Keep the original inclusion weights, allocated stratum denominators for E, pooled multiplicities, validated cells, and zero-allocation mass fixed. For AUC apply the multiplicities to the weighted clear-loss pairs and recompute their total weight. Mark an AUC replicate with no eligible comparison undefined and report how many such replicates occurred. Use 2,000 draws, seed 32, and the 2.5th and 97.5th percentiles for the readouts. The intervals enter no gate.

## Other points

No additional blocking point beyond the replacements. The source check, recorded replay gate, and production scorer have distinct privileges. A favorable reconstruction comparison on a disclosed smoke is evidence for feasibility. The frozen 20-firing gate still decides whether adapter-dependent anchors can score. A fixed Check 2 draw gives a reproducible test of those 49 decisions. Its pass would not establish equality across all analysis draws or certify every simulator field.

S32 affordability uses section 4.2's displayed cost versus cash, even when Credit Card makes a purchase engine-legal. Candidate rules and their target selectors, thresholds, horizons, caps and the roster stay as frozen. I did not run games or open the production captures or per-rule results.

## Files read

Beyond the brief, amendments, facts note, roster, plan and code named in the brief:

- [Continuation probe](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/phase2/continuation_probe.py), read as source.
- Source excerpts from jackdaw [round.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/round.rs), [blind.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/blind.rs), [cards.rs](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/cards.rs) and search hits in the cited engine modules. These are within the source tree named by the facts note.
- The local pstack Claude Code adapter, technical-writing skill, and unslop skill.

A3: DISAGREE (items 1–6 and disclosure)
A4: DISAGREE (items 1, 6–10)
