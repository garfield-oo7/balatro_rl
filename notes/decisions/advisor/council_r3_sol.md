# Sol council review — round 3

## Verdict

**OBJECT — two blocking acceptance-contract objections.** V3 substantially answers round 2. The remaining objections concern explicit exceptions to the owner's fidelity rule, not a demand to implement the port before freezing its plan. I would agree with the exact changes below. This is the final council round: unresolved objections go to the owner under the recorded process, not a fourth council round.

Reviewer: **Sol (GPT-6.1-Sol)**. `plan` references below mean `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` v3. Upstream references are read-only `git show upstream/dev:<path>` in `/home/lostcase/personal_projects/jackdaw-balatro`.

## Objections

1. **Blocking: remove the separate permission for encoder “wrong feature value” fixes.**

   **Evidence:** plan:12-16 permits only demonstrated Rust game-rule fixes and Aura, explicitly excluding encoder formulas. But plan:273-278 creates a second encoder exemption: “upstream fixed a wrong feature value (allowed, with the source line and the wrong value shown).” Plan:48-49 and :459 repeat this permission. An encoder bug fix on an unchanged game state changes the agent's input; demonstrating that the old feature was wrong does not make it a game-rule correction. This was the unresolved part of Sol r2 objection 1; accepting Opus r2's broader wording did not resolve that disagreement.

   **Exact change:** replace encoder category (ii) with: “An encoder-only correction on the same game state is reproduced project-side to 42404f6's value, even if the old value was wrong. Only feature differences caused by an individually admitted game-rule correction, or necessary for the authorised Aura change, are exempt. Any additional correction needs an explicit owner amendment before the gate can pass.” Make the overview and section-14 response consistent. Keep field-by-field evidence and full observation gates.

   This is avoidable in principle using the compatibility encoder already required by the plan. If a particular value cannot be reproduced, the existing owner-question gate applies. No specific encoder-only correction has been demonstrated to require an exception now.

2. **Blocking: do not condition bounds-dollar parity on whether today's callers read it.**

   **Evidence:** plan:174-183 now allows the Lucky low-board problem at `5 <= normal < 15` to escape the dollar gate if the usage audit finds no consumer. That contradicts the full-behaviour rule (:12-16), the scoring inventory's “per-combo totals, bounds, dollars bit-equal” (:84), Stage 0's totals-and-dollars requirement (:131), and A's bit-equal outputs (:334-345). `scripts/pure_score.py:240-247` returns two **ScoreResult objects**, not just two totals; `_BoundRandom.random` at :89-95 forces the low roll near 1 for *every* chance key. Upstream `crates/jackdaw-core/src/card.rs:1004,1057-1059` uses distinct Lucky thresholds 5 and 15. At normal=8, keeping normal live makes mult certain but leaves the money roll stochastic; Python's low pass never awards that uncertain money. Equal totals do not establish equal returned results. I verified those source lines with `git show` this round; this is a source-derived counterexample to the proposed waiver, not a new measured game result.

   **Exact change:** delete “the gate compares dollars only where a consumer uses it.” Require both returned bounds' scoring-dollar fields to match Python on the same inputs, including the normal=8 Lucky fixture, regardless of current consumers. A compatibility correction or controlled-RNG route may implement this; Stage 0 determines which is exact, and failure blocks the affected gate as already specified. Do not presume that an upstream filing is the only remedy: local compatibility work is authorised by plan:420.

   The lack of a current production consumer can inform a later owner decision to narrow scope; it cannot narrow this full port silently. Exact snapshots alone are not yet proven to solve this case, and that technical uncertainty can properly remain a Stage 0 finding once the acceptance requirement is unambiguous.

### Non-blocking build refinements

These are covered by existing exactness gates and do **not** add freeze objections:

- **Pad/swap routes are candidates, not proofs.** Plan:195-209 explicitly tests combinations of readers and fails closed. Padding changes total playing-card counts even when Erosion's offset is repaired; swapping must preserve the original discarded-card contribution too. Stage 0 must establish the actual reader outputs, including `starting_deck_size`, instead of treating “inert” as sufficient. The plan already requires this audit.
- **BoardSequence still needs its Stage 0 proof.** Plan:244-258 correctly blocks blind-target edits if scoring reads that target, and checks RNG after round end. Omitting the engine's next deal does not by itself undo RNG/state effects of an automatic transition. Restore or isolate every unmodelled effect and compare the stipulated per-hand/per-round states; otherwise this route fails. This is an implementation uncertainty under a clear gate, unlike an acceptance waiver.
- **Passive operations can have stronger preconditions than Python's scratch call.** Plan:216-226 must demonstrate buys/sales on actual dicts, including debuffed/stickered cards and transformations caused by other jokers. Do not silently convert a refusal into a baseline, or assume all sale side effects leave the two outputs alone. Its all-joker, edition and refusal gates already demand the right result.
- **Aura's downstream sampler differences require causal evidence.** Plan:305-308 correctly acknowledges changed budget arguments and RNG advancement. Record pre-budget tables and sampler state at the first change; do not label an unrelated later difference “Aura” merely because an Aura appeared earlier. T plus transferred-state parity provides this check.
- Treat the Mac wheel hash placeholder and all timing forecasts as pending Stage 4/prototype artefacts. No unverified hash or forecast is an activation result. These are already explicit gates.

## Answers to questions 1-5

### 0. Each round-1 objection: v2 disposition and current disposition

“RESOLVED” means the **plan requirement** is resolved, not that implementation has passed. The v2 column answers the brief's literal question; the v3 column explains the remaining position after section 14. Some round-2 reviewers differed in their v2 labels; this table uses my own reading.

| Round-1 objection | Resolved by v2? | Current v3 position |
|---|---|---|
| Sol 1: full scope, inventory, rows | RESOLVED | RESOLVED; inventory and no cuts retained. |
| Sol 2: exact bounds, no interim | PARTLY: Lucky residual waiver | PARTLY; residual escalation fixed, but new consumer-conditioned dollars waiver remains (objection 2). |
| Sol 3: RNG modes and per-hand schedule | PARTLY: sequence contract incomplete | RESOLVED; copy/NOPEEK/SEQ and provenance tests specified (:158-169, :234-238). |
| Sol 4: shop-origin boards and actual state | PARTLY: passives incomplete | RESOLVED as a requirement; actual dicts and both directions gated (:145-156, :211-226). |
| Sol 5: exact tallies and caller context | NOT RESOLVED: residuals and per-node views | RESOLVED as a requirement; frozen fields, candidate routes and combination gates (:186-209). |
| Sol 6: real-preview versus pure-score | RESOLVED | RESOLVED; Matador coverage strengthens it (:261-271). |
| Sol 7: hidden rows and encoder parity | PARTLY: upstream encoder exception | PARTLY; hidden scatter resolved, encoder-only correction exception remains (objection 1). |
| Sol 8: parity acceptance contract | PARTLY: exceptions and sequence coverage | PARTLY only through objections 1-2; sequence and mandatory coverage otherwise resolved. |
| Sol 9: tables, budgets and Aura | PARTLY: sampler and insertion seam | RESOLVED; full copy, old sampler/seeding, pre-budget expansion and entry-wise tests (:287-317). |
| Sol 10: stages, provenance and installs | RESOLVED | RESOLVED; isolation, namespaces, immutable old artefacts and architecture gates retained. |
| Sol 11: council and owner boundary | RESOLVED | RESOLVED; third-round escalation and original owner choices distinguished. |
| Opus 1: bounds by board edit and edge tests | PARTLY: Lucky residual | PARTLY only for objection 2; exact route and edge coverage otherwise required. |
| Opus 2: independent NOPEEK per hand | RESOLVED | RESOLVED; schedule and leak provenance specified. |
| Opus 3: same opening, trajectories and pairing | RESOLVED | RESOLVED; T and paired reporting retained. |
| Opus 4: shop-phase boards and passives | PARTLY: passive construction | RESOLVED as a requirement; phase/counters/full dicts and passive gates specified. |
| Opus 5: full-card state, tallies, no tolerance | PARTLY: residuals and hypothetical callers | RESOLVED as a requirement; no tolerance or residual passes. I continue to reject r1's suggested residual exemption. |
| Opus 6a: rebuild shop rows | RESOLVED | RESOLVED; no row deletion. |
| Opus 6b: upstream encoder classification | PARTLY: broad exception | PARTLY; classification is required, but its encoder-only correction permission remains broader than the owner's rule (1). |
| Opus 6c: Bell/Psychic hypothetical scores | RESOLVED | RESOLVED; Bell flag cleared, Psychic/Eye/Mouth zero behaviour retained and tested. |
| Opus 7a: three council rounds | RESOLVED | RESOLVED. |
| Opus 7b: non-panel parity inputs | RESOLVED | RESOLVED; panel/pilot exclusion explicit (:353). |
| Opus 7c: enforce wheel hashes | RESOLVED | RESOLVED; wrong-hash tests on both machines required. |

For round 2: Sol 1 is resolved for the sampler, enumeration and Aura seam but PARTLY for the encoder (1); Sol 2 is resolved for tally/sequence residuals but PARTLY for bounds dollars (2); Sol 3, 4 and 5 are RESOLVED as requirements. Opus r2 1a/1c and 2-6 are addressed as requirements; I disagree with the added permission in 1b, as explained in objection 1.

### 1. One-to-one behaviour and allowed differences

Not fully as written, for the two waivers above. Both can be removed without choosing the implementation in advance. No evidence establishes either as an unavoidable 0.2.3 difference that the owner must accept.

The earlier scope cuts, sampled-bounds interim, `menu_random`, per-board RNG correlation, zeroing refused hypothetical selections, sampler replacement and per-node scoring-context changes are removed. Types 21/22 are excluded before allocation to reproduce old routes, not to add behaviour. Idle legality, no free-move cap and refusal raising are now compatibility requirements with tests. Aura's target expansion and its demonstrated budget/RNG consequences are authorised. Actual Rust game-rule fixes remain admissible individually with a transferred-state reproducer and source evidence. An arbitrary explained discrepancy is still not an allowed correction.

### 2. Hypothetical state, RNG, deck fidelity, face-down handling and parity

The proposed `from_dict` route is a sound construction strategy: correct phase, full card/joker state, caller counters and candidate passives. Copy mode intentionally preserves the legacy future-roll information; independent NOPEEK and sequence SEQ modes are built from their own seed/hash/empty streams, not the live RNG. Per-hand seeds, cross-candidate reuse and serial/pool equality are properly required. The source-key audit and live-RNG perturbation test are appropriate.

Frozen scoring context is now separated from recursive search state, matching `baselines.py:124-169` and `discard_menu.py:93-109`. Pad/swap and sequence isolation are not established implementations yet, but their feasibility checks fail closed. Hidden-card analysis is scattered back to original observation rows, retaining positions/counts; the mandated middle/all-hidden/forced/held-effect cases are appropriate.

T/A/B/C is strong enough as a port acceptance design once objections 1-2 are removed: trajectories until first divergence, audited state transfer, independently built matched boards, rare hand-built cases and in-play bounds checks complement one another. It cannot mathematically exhaust every game, but it explicitly prevents uncovered features from passing. Same seeds do have matching openings; pairing remains valid after trajectories diverge. Neither a matching aggregate win rate nor a final shop decision substitutes for intermediate parity.

### 3. Env composition adapter and required fixes

Yes. Upstream `gymnasium_wrapper.py:259-278` selects the fast path by `isinstance(..., DirectAdapter)`; composition selects the mutable Python table path. The plan now specifies the needed full enumeration override, old numpy sampler and reset lifecycle, 21/22 removal, old idle legality, Aura expansion before budgets, full-card/Bell seam, `MAX_ACTIONS` plus `_MASK_TABLE`, correct won/done source, and cache invalidation including scripted steps.

I checked upstream's local enumeration and internal subsample (:512-571) and old numpy implementation (`42404f6:...:72-78,238,252-254`). The proposed override fixes the earlier impossible “expand then call base” seam. Entry-by-entry tests at both spaces/budgets and with forced/oversized tables are the right requirements. Reward, cap, refusal, dead-end and Ante-8-loss tests close the earlier env gaps. No additional env freeze blocker.

### 4. Stages, retraining, version reporting, installation, Aura and upstream

The staged isolation and activation boundary are coherent. Stage 0 is expressly a prototype and cannot replace Stages 1-3's gates; activation waits for all arms, readouts, teachers and tests. Old checkout tests and immutable artefacts are separate from Rust fixtures. Versioned outputs, overwrite refusal, checkpoint-specific provenance and unknown-provenance failure are appropriate. Hashed wheels, install provenance, wrong-hash rejection and Mac representative parity checks belong before activation.

The retrain chain is a conservative version-break policy, not proof that every old checkpoint is technically unloadable. Keep per-recipe preregistration and the owner's retrain-scope choice. Scripted-player paired differences, divergence evidence, blind intervals and win intervals are appropriate. Performance and calendar estimates remain forecasts, not verified outcomes of this review.

Aura is core, including held and pack target tests. Spectral v1 observation/action work remains follow-on. The Aura contribution itself needs its two reviews before the already-authorised filing; new outward-facing filings still need authority. A local compatibility implementation does not require renewed filing permission.

### 5. Original six decisions: council versus owner

1. **Timing/shop03:** council can retain the already-authorised Python campaign and bounded overlap. Cancelling it would need the owner.
2. **Hypothetical-state route:** council can require exact construction and stage feasibility tests. A proved failure goes to the owner with an explicit choice of remedy or fidelity amendment; it is not a licence to pass a residual.
3. **Bounds interim:** council rejects the interim under the standing rule. Exact bounds are required, including their returned dollar fields (objection 2).
4. **Retrain scope:** owner decision remains (v3 decision 1): every historical recipe now, or shortest chain first with a dated backlog. Recommend shortest chain first; do not launch dependent retraining before it is settled.
5. **Cuts/naming:** settled: port everything and use versioned names. Council cannot authorise cuts against the standing rule.
6. **Upstream filings:** Aura already authorised subject to contribution review. New filings remain owner decision 2: now/later/not; recommend none now, measured proposals later. Local compatibility work remains in scope.

The final-round contract questions, if the coordinator cannot adopt the exact corrections under existing authority, are: **(1)** preserve old encoder-only values or authorise correcting them during this port? Recommend preserve. **(2)** preserve both full bounds results or authorise narrowing their dollar contract to current consumers? Recommend preserve. These are distinct from unresolved build feasibility; no new technical owner question is warranted before Stage 0 produces evidence.

## What you verified

- Read the round-3 brief, v3 including sections 13-14, both reviewers' round-1 and round-2 reviews, the facts and their coordinator corrections, earlier Rust-port decision, campaign log and handoff. Inspected the v2-to-v3 diff. The claims in earlier diagnostic reports are attributed evidence, not new measurements by me.
- Read current project scoring/RNG/bounds/sequence code in `scripts/pure_score.py`, frozen lookahead paths in `baselines.py`, candidate views/passives/sequence paths in `scripted_shop.py`, and hidden/Tooth/discard paths in `honest_view.py` and `discard_menu.py`. Searched the related bounds tests and diagnostic consumers. Checked the supplied `verify_r1.py` and `verify_v2.py` probe code without executing it.
- Read-only upstream source commands: `git -C /home/lostcase/personal_projects/jackdaw-balatro show upstream/dev:jackdaw/env/gymnasium_wrapper.py` (constructor and full enumeration); the same command at `42404f6` (numpy sampler and seeded reset); `upstream/dev:crates/jackdaw-core/src/card.rs` (Lucky mult and money thresholds). These directly support the concrete source claims above.
- No runtime game diagnostic or benchmark was needed, so none was run. No training, panel, pilot, reevaluation, recording, upstream filing, commit or upstream modification. No game seeds used. Only this output file was written. No further sub-agent/advisor was spawned: this is the independent review requested by the brief.
