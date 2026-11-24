# Round 32 amendment A4 v1 DRAFT (25 Nov 2026): arms, P32, allocation details and statuses

**Status.** Draft for the two-seat council (Sol + Opus), in the same rounds as A3, at most 3. Each seat answers per
item: AGREE, or a verbatim replacement text. After round 3 the more conservative text is applied and logged. A4 gates
Phase 2 build stage 2 (V, P32 and S32, targets and AUC, the allocator's stratum details, timing and D), not stage 1.

**Source.** `round32/facts/phase2_build_facts.md` sections 8, 9 and 11 (G4, G5, G6, G10, M1, M4-M7, the section 7
readouts). The texts below replace or extend the named clauses of plan v4 (sha256 3945a7c1...). Everything else in the
plan, A1 v2, A2 v4 and A3 stands.

## 1. Treatment refusal outside RR78 (G4; plan 6.2 first bullet)

> When the treatment cannot execute the recorded first decision because it is no longer legal or affordable, the
> treatment skips it and continues with its V (S32 and the exit sequence, or the pack's return phase). The draw stays
> supported. The table reports the count and weight of such draws by rule. Only a refusal of a required control action
> makes a draw unsupported.

## 2. The face-down rule (G5; plan 6.3 "Hands")

> "The first legal play tuple in displayed position order, ordered first by tuple length" orders by ascending length:
> the policy plays the shortest legal tuple, and among tuples of that length the lexicographically smallest tuple of
> displayed positions. The rule applies at any hand decision where a card in the hand or on the joker board is face
> down (in jackdaw v0.2.3: Amber Acorn, The Wheel, The House, The Mark, The Fish; facts section 11). The table reports,
> by rule and target cell, the share of scored draws that reached a face-down decision.

## 3. Clear (G6; plan 6.4 "Every draw records one reach-and-clear result per target")

> A target is cleared when the run reaches `round_eval` after that blind, including a Mr. Bones save, the definition
> the archived labels use (`scripts/blind_recorder.py:16`). A save is flagged and its count reported.

## 4. Winner risk and an unvalidated Ante 8 Boss cell (G10; plan section 7 "Winner risk")

> A scored winner's Ante 8 Boss change counts as a usable estimate only when the rule's Ante 8 Boss cell is validated
> under 6.4. Otherwise every triggered winner of that rule counts as a full loss in W, and the row says "Ante 8 Boss
> not validated" beside W. The scored-winner W is still reported as a readout.

## 5. Encodings and ranking (M1; plan 6.5 and 6.6)

> In `round32-phase2-v1:<rule>:<copy>:<deal>:<target>:<label>`: rule `K1`...`K12`; copy `1`-`3`; deal the integer;
> target `A<ante>-<Small|Big|Boss>`; label `loss` or `clear`. Units rank by ascending SHA-256 hex digest. Bank `A` or
> `B`; draw 0-based. The R surrogate string `round32-rr78-v1:<bank>:<draw>` uses the same bank and draw.

## 6. The preview copy (M4; plan 6.3 "Hands")

> The preview copy reorders the unseen deck by a permutation drawn from the preview seed `<draw seed>/P<t>`, where t is
> the hand decision's index within the draw, then runs Round 24's preview-best-play sequence on it.

## 7. Stratum details (M5; plan 6.5 "Caps")

> A stratum's design-weighted size is the sum of its units' Phase 1 design weights. Largest-remainder ties go by rule
> id, then copy, then cell order (ante, then Small, Big, Boss). Within a stratum, n of N units are taken by the frozen
> hash and each has inclusion probability n/N. A rule's reserved winner frame takes m = min(M, the rule's clear quota).
> The code reproduces `round32/phase2_roster.md`'s rule-level table and Sol r2's 15 ordinary clear strata for K1 and
> K9, and logs every stratum quota before scoring.

## 8. Timing and D (M6; plan 6.6)

> The timing states are the first 20 distinct anchor states in rule-id order, then ascending unit hash. The forecast is
> the mean measured seconds per state at D = 32 (both arms, both banks), scaled linearly in D, times the predeclared
> distinct-state count, divided by the worker count, times the elapsed factor measured in the timing batch.

## 9. The control descriptor (M7; plan 6.2 "The Phase 2 dispatcher")

> The control descriptor holds: the opaque unit id; the state shape; the rule and its candidate action with captured
> identities; the recorded first decision with captured identities; the visit ordinal; at an RR78 anchor the firing
> key, reroll count and next decision; the visit's earlier paid-reroll count (A3 item 5); the target cells. It holds no
> deal, copy, archive path, outcome, label or trace hash.

## 10. Section 7 readouts

> Bank B's E of exactly zero does not match bank A's sign. "Matched non-winner clears" are the rule's scored clear
> units at the Ante 8 Boss and other validated cells. Phase 2 deal-level intervals resample deals with their copies
> within each allocated stratum (2,000 draws, seed 32), with inclusion weights fixed; they are readouts and enter no
> gate.
