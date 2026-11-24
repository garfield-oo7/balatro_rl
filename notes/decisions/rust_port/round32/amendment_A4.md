# Round 32 amendment A4 v3 DRAFT (25 Nov 2026): arms, P32, allocation details and statuses

**Status.** Draft for council round 3 (the last) (Sol + Opus), in the same rounds as A3, at most 3. Each seat answers per item:
AGREE, or a verbatim replacement text. After round 3 the more conservative text is applied and logged. A4 gates
Phase 2 build stage 2 (V, P32 and S32, targets and AUC, the allocator's stratum details, timing and D), not stage 1.

**Source.** `round32/facts/phase2_build_facts.md` sections 8, 9 and 11 (G4, G5, G6, G10, M1, M4-M7, the section 7
readouts). The texts below replace or extend the named clauses of plan v4 (sha256 3945a7c1...). Everything else in the
plan, A1 v2, A2 v4 and A3 stands.

**History.** v1 (commit 9a2e04178) was the coordinator's draft. Round 1 (`advisor/round32_A3A4_sol_r1.md`,
`advisor/round32_A3A4_opus_r1.md`): both seats AGREE on items 2-5 and DISAGREE on items 1 and 6-10. v2 uses seat text
only, with each item's source named, as in A3 v2.

**v3** (round 2): Opus AGREE on every item; Sol DISAGREE on item 10 only. v3 takes Sol r2's item 10 verbatim (a readout that enters no gate). Items 1-9 are agreed by both seats and unchanged.

## 1. Treatment refusal outside RR78 (G4; plan 6.2 first bullet)

*Source:* Sol r1 item 1 verbatim. It covers Opus r1 item 1's points (scope the rule; the RR78 clause governs at an
RR78 anchor; other unsupported causes stand).

> Outside RR78, when the treatment's subsequent recorded first action is no longer legal or affordable after a
> supported candidate sequence, skip that recorded action and continue with the applicable section 6.2 route from the
> treatment's resulting state. For a non-exit decision in a shop this means S32 and then the exit sequence. For an
> already open pack, follow its recorded return-phase rule. This refusal alone does not make the pair unsupported.
> Count its draws and allocation-adjusted weight by rule. The required control action, the candidate action and its
> required sequence, RR78 refusal handling, and every other unsupported condition retain their frozen treatment. K12
> and the opened-pack rules still replace the recorded first action where specified.

## 2. The face-down rule (G5; plan 6.3 "Hands"). AGREED in round 1 (v1 text)

> "The first legal play tuple in displayed position order, ordered first by tuple length" orders by ascending length:
> the policy plays the shortest legal tuple, and among tuples of that length the lexicographically smallest tuple of
> displayed positions. The rule applies at any hand decision where a card in the hand or on the joker board is face
> down (in jackdaw v0.2.3: Amber Acorn, The Wheel, The House, The Mark, The Fish; facts section 11). The table reports,
> by rule and target cell, the share of scored draws that reached a face-down decision.

(Sol's non-blocking note, adopted as reporting practice: the share is reported per arm, and the report states whether
its denominator includes draws that ended before the target.)

## 3. Clear (G6; plan 6.4). AGREED in round 1 (v1 text)

> A target is cleared when the run reaches `round_eval` after that blind, including a Mr. Bones save, the definition
> the archived labels use (`scripts/blind_recorder.py:16`). A save is flagged and its count reported.

## 4. Winner risk and an unvalidated Ante 8 Boss cell (G10; plan section 7). AGREED in round 1 (v1 text)

> A scored winner's Ante 8 Boss change counts as a usable estimate only when the rule's Ante 8 Boss cell is validated
> under 6.4. Otherwise every triggered winner of that rule counts as a full loss in W, and the row says "Ante 8 Boss
> not validated" beside W. The scored-winner W is still reported as a readout.

## 5. Encodings and ranking (M1; plan 6.5 and 6.6). AGREED in round 1 (v1 text)

> In `round32-phase2-v1:<rule>:<copy>:<deal>:<target>:<label>`: rule `K1`...`K12`; copy `1`-`3`; deal the integer;
> target `A<ante>-<Small|Big|Boss>`; label `loss` or `clear`. Units rank by ascending SHA-256 hex digest. Bank `A` or
> `B`; draw 0-based. The R surrogate string `round32-rr78-v1:<bank>:<draw>` uses the same bank and draw.

(Seats' non-blocking notes, adopted as build practice: hash the literal ASCII strings; numeric rule-id order wherever
a rule-order tie break applies; the target string is built as written, not from `sample.tsv`'s `A8_Boss` form.)

## 6. The preview copy (M4; plan 6.3 "Hands")

*Source:* Sol r1 item 6 verbatim, with Opus r1 item 6's "(plays and discards)" inserted after "hand decisions".

> Count P32 hand decisions (plays and discards) in each arm from zero across the full draw, including decisions taken
> under the face-down rule. Use the same counter convention in both arms. At each fully visible decision, construct the
> preview copy from the current public view and the frozen modeled fields needed for public play selection.
> Canonicalize the unseen deck as a public multiset before applying a permutation from `<draw seed>/P<t>`, with `t`
> the hand-decision count. Use a fresh engine RNG and matching run seed from that preview seed. Freeze canonicalization
> and permutation in the map. Use one preview state and seed for all candidates at the decision. Apply the Round 24
> preview-best-play ordering and tie breaks. Step the chosen action on the live arm with its own RNG and order. If
> public preview or action legality cannot be reconstructed, keep the pair as missing under section 6.5. Test decision
> invariance when the live arm's unseen order, RNG, or hidden identities change with the public view fixed.

## 7. Stratum details (M5; plan 6.5 "Caps")

*Source:* Sol r1 item 7 verbatim, then Opus r1 item 7's last sentence verbatim (the stop rule).

> The starting design-weighted size of a stratum is the sum of its units' Phase 1 design weights. Apply the plan's
> minimum step before ranking any units. For residual allocation, assign each stratum its remaining capacity times its
> original mean design weight. Apportion the residual by capped largest remainders: when a continuous proportional
> share reaches a stratum's remaining capacity, fill that capacity and recalculate on the other strata. Floor the final
> fractional shares, then assign the remaining places by descending fractional remainder. Ties use numeric rule id,
> then copy, then ante and Small, Big, Boss order. Determine all quotas from frame counts and weights before selecting
> by hash.
>
> In a stratum with n of N units allocated, use inclusion probability n/N. A rule's winner reserve takes the smaller of
> its clear quota and its eligible winner-frame count. The entire reserve frame is excluded from ordinary clear
> allocation. Preserve the unknown contribution of each non-empty frame with zero allocation. Reproduce the frozen
> full-cap rule-level allocation and the 15 ordinary clear strata for each of K1 and K9. Log every quota and
> probability before scoring. If either reproduction differs, the build stops before timing and the difference goes to
> the council.

## 8. Timing and D (M6; plan 6.6)

*Source:* Sol r1 item 8 verbatim, except its ordering sentence, which is replaced by Opus r1 item 8's ordering
(ascending hash across all rules), adapted to Sol's work unit. **Conflict:** Sol orders work units by numeric rule id
first, which makes all 20 timing units K1's (Opus r1: K1 alone has 161 selected units); Opus's cross-rule hash order
follows the plan's "frozen sampling order" and samples every rule, so it is taken as the less likely to misprice the
forecast and end in a capped interruption.

> The timing and forecast work unit is one rule at one canonical capture anchor. Reuse its paired simulations across
> its selected targets. Two different rules at the same anchor are distinct work units. With the full-cap allocation,
> order the work units by the smallest selected unit hash for that rule and anchor across both labels, ascending
> across all rules, ties by numeric rule id. Time the first 20, or all if fewer, at D = 32 with both arms and banks and
> the planned worker count. Withhold outcomes and charge the full elapsed time to the existing cap.
>
> Measure the sum of worker active seconds and the batch wall seconds. Define the elapsed factor as batch wall seconds
> times the planned worker count divided by the sum of worker active seconds. The forecast is the mean active seconds
> per timing work unit times D/32 times the allocated work-unit count, divided by the planned worker count and
> multiplied by that factor. Require a complete timing receipt with positive measured time before setting D. Use the
> plan's D choices and 0.8 remaining-cap test. If none fits, reduce the nominal loss and clear caps by the same
> fraction, using equal integer caps below 600 and the original allocation rules. Take the largest common integer cap
> that yields a valid allocation and fits at D = 32. Log the selected quotas and D before reading any outcome. If no
> valid allocation fits, report the timing shortfall under section 6.5.

## 9. The control descriptor (M7; plan 6.2 "The Phase 2 dispatcher")

*Source:* Sol r1 item 9 verbatim, with the clause "and the paid-reroll count in A3 item 5 when needed" removed,
because A3 v2 item 5 takes Opus's reading (no paid-reroll count; Opus r1 item 9).

> The dispatcher resolves the capture and RR78 joins. It sends an opaque routing token, the anchor shape and point
> kind, the frozen rule id and candidate action, the recorded first action, and the visit ordinal. At an RR78 replay
> point it sends the recorded reroll count and first resolved decision, including its exact stop reason or both trade
> legs when applicable. For each action send its type and the required captured entity and target sort ids present in
> the public anchor. Resolve those ids through the canonical rebinding. The dispatcher may also send the requested
> target cells for output routing. Use those cells only to identify results, with the simulated policy and horizon
> defined by the frozen plan.
>
> Use a strict descriptor allowlist. The original firing key and capture joins stay within the dispatcher and replay
> checker. Keep the original deal, copy, capture and archive paths, labels, outcomes, wrapper indices, hashes, future
> actions and R statistics out of the worker input. The opaque routing token carries no reversible capture identifier.
> Deny the worker access to the source files, as required by section 6.2. The build test changes the original deal and
> its join keys while preserving the permitted contents and verifies equality of dispatched scoring inputs and outputs
> apart from the routing token.

## 10. Section 7 readouts

*Source:* Sol r2 item 10 verbatim (round 2: Opus AGREE on v2; Sol added bounds for unscored units and zero-allocation frames, and fixed the bootstrap deal list). A readout; it enters no gate.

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
