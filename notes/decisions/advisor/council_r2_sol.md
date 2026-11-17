# Sol council review — round 2

## Verdict

**OBJECT.** V2 makes substantial corrections, but cannot be frozen as a one-to-one plan yet. Five blocking objections remain below. The problem is not that Stage 0 has work left to prove: the plan may freeze with explicit correctness dependencies. The problem is that it still authorizes non-rule exceptions, and several prescribed compatibility routes contradict the existing callers.

Reviewer: **Sol (GPT-6.1-Sol)**. Independent review of both round-1 reviews, v2 including section 13, project code and read-only upstream source. No other reviewer/advisor was consulted; no child task was launched. References `plan:N` below mean `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:N`; upstream references mean `git -C /home/lostcase/personal_projects/jackdaw-balatro show upstream/dev:<path>` unless otherwise stated.

## Objections

1. **Sampler and encoder implementation changes are still unauthorized exceptions.**

   **Evidence:** plan:12-15 allows only game-rule fixes and Aura targeting, but plan:94-109 admits xoshiro table subsampling and any encoder difference explained by an upstream source line. Plan:266-267 consequently lets these differences pass trajectory parity. Neither a new sampling algorithm nor a different observation formula becomes a game-rule correction merely by being upstream. This also contradicts the index-equality promise at plan:95-96 and :246-248 on oversized tables. The old sampler is readily reproducible: `git show 42404f6:jackdaw/env/gymnasium_wrapper.py:72-78` uses `np.random.Generator.choice`, sorts selected indices, and preserves order. Rust's Python-table path calls module `_subsample` at `jackdaw/env/gymnasium_wrapper.py:95-97,165,168,567-569`; a project compatibility implementation is possible. `scripts/balatro_wrappers.py:64-70` preserves the 200-combo legacy path as well as the 218-combo path, so this matters even for eight-card hands. Observation fields can likewise be computed by project compatibility code from views/snapshots; the absence of the old encoder API is not proof this is unavoidable.

   **Exact change:** restore the old enumeration/subsampling RNG initialization, advancement, selection and ordering contract for both combo and whole-table budgets (200/218, 500/640, forced selections, oversized hands). Gate table identity on matching state **and sampler state**, not state alone. Retain types 21/22 removal before budgeting. Define Aura-caused row shifts/budget effects separately and narrowly; it cannot promise unchanged later indices on an Aura-expanded table. For every differing observation field, distinguish a demonstrated game-rule correction from an encoder-only difference; reproduce the latter in a compatibility encoder. Replace listed differences 2 and 4 and the trajectory classification accordingly. Keep actual game-rule differences only when individually demonstrated. These changes are avoidable on 0.2.3 through project code.

2. **“List the residual” still bypasses exactness for bounds, tallies and BoardSequence.**

   **Evidence:** plan:130 permits Stage 0 to pass when a case is merely “listed with evidence”; plan:177-179 allows a Lucky low-bound failure to be listed with its count; plan:189 allows a tally conflict to become a “listed residual”; plan:210-212 does the same for sequence behavior. Plan:357-362 repeats these escape routes. They contradict plan:194 and :258-259 and are not in the supposedly complete allowed list at :91-109. `scripts/pure_score.py:43-50,79-95,240-247` gives exact extreme RNG semantics, not an exception for certain Lucky effects. Its docstring does **not** grant the proposed Lucky exception. Upstream `crates/jackdaw-core/src/card.rs:1004,1057` has separate Lucky thresholds 5 (mult) and 15 (money): at normal=8 only mult is certain; both are certain at normal=16. Copying a sample-derived bound is not enough.

   **Exact change:** replace every residual escape hatch with: an exact compatibility route is required; if none is established, the affected stage fails and activation is blocked. A non-rule deviation requires the owner's explicit amendment of the one-to-one requirement, never just a council classification/count. Stage 0 must gate exactness for **combinations** of full-deck readers, not a per-joker table alone. Expand certain-effect tests to Lucky mult certain/money uncertain, both certain, and mixed certain/noncertain joker and card effects. Retain exact per-combo comparisons. It is fine to discover during the spike that another compatibility dependency is needed; say that rather than predicting that stock snapshot edits solve every case. I do not claim all tally conflicts are soluble by the suggested dummy-card padding.

3. **The new per-caller policy table changes frozen scoring context during lookahead and discards.**

   **Evidence:** plan:190-191 specifies the unseen composition/remaining deck per node and a per-node hand, while plan:183 claims to settle frozen versus changing counts. In `scripts/baselines.py:124-169`, recursive calls pass the **same `gs`** while only `hand`, the draw deck, `hands_left`, `need` and recursion depth change as arguments. `best_play(gs, hand, ...)` scores using that original `gs`; it does not rebuild the scoring context from the recursive deck/counters. `scripts/pure_score.py:136-155` fixes deck count, total composition tallies, money and scoring counters in that view. Likewise `scripts/discard_menu.py:93-109` samples cards and passes `best_low(gs, new_hand)` without replacing the scoring context; `best_low` uses `_score_frozen(gs, ...)` at :64-74. Thus drawing a future card does not reduce the old scorer's Blue Joker deck count, and recursive hands-left does not automatically change the score's Acrobat/Dusk input. Recomputing everything from the hypothetical physical board changes teacher scores/options and discard features without a rule fix.

   **Exact change:** replace these rows with explicit separation between (a) the sampling/search state, which changes as today, and (b) the original frozen scoring-view fields, which remain as today. Enumerate the latter (deck count, composition tallies, money, scoring counters, blind/context and others found by the reader audit). Construct/adjust the Rust board to reproduce those exact fields even when its sampled hand differs. Add multi-node lookahead and discard fixtures with Blue Joker, Steel/Stone/Driver's License, Acrobat/Dusk and draws of enhanced cards, comparing intermediate scores, options, sampled hands and labels, not just final decisions. A fallback must satisfy the same frozen-context contract. This is an avoidable project-side change, not a Rust rule correction.

4. **BoardSequence's real-play prescription does not yet preserve the old sequence contract.**

   **Evidence:** plan:201-212 prescribes real plays and a final low blind target, then subtracts normal round payouts from the reported return; it does not specify the persistent sequence RNG, winner selection procedure, state restoration, or prevention of early round completion. `scripts/pure_score.py:289-305` seeds **`SEQ<seed>` once**, not NOPEEK per hand. At :314-329 it evaluates all combos on copies of the current sequence RNG, picks `max` in caller order, then scores the winner once on the kept RNG and shared card pool. At :331-355 it banks only scoring dollars and the limited joker round-end operation; no ordinary blind payout, interest or leftover-hand cash is ever banked. `scripts/scripted_shop.py:275-286` reuses that card pool across hands/rounds and supplies a particular hands-left schedule. Extra round cash left on a Rust board changes the next hand's Bull/Bootstraps score even if subtracted from the final reported return (Rust `crates/jackdaw-core/src/joker/batch_b.rs:72-75,165-169` reads banked money). Actual flow also deals cards and can advance RNG (`flow.rs:613-627`), unlike the old limited round-end call. Restoring created/destroyed cards alone does not undo that. The result compared must include this state evolution, not only an average and final dollars.

   **Exact change:** specify a sequence compatibility algorithm: persistent `SEQ{seed_base+k}` identity/streams; candidate previews reset to the same current sequence state; deterministic old tie order; exactly one winning score advances it; shared pool identity and Hiker mutations survive; Python's hands-left and scoring-context schedule is retained. Prevent automatic early completion/dealing, restore normal settlement cash and other unmodeled state/RNG changes before the next hand/round, and preserve the original blind target used during scoring (do not change score-sensitive blind chips merely to force settlement). If real-play cannot isolate the old operations exactly, require a compatibility implementation/binding as a dependency instead. Gate each hand, winner, RNG state, card/joker mutation, end-round payout and next-round input, including a high-scoring early hand, random round-end jokers and a subsequent Bull/Bootstraps hand. Remove the residual exemption per objection 2.

5. **Candidate passive handling needs the actual card state and both add/remove semantics.**

   **Evidence:** plan:154-158 correctly copies full joker dicts for scoring, but computes passives by `debug_add` on a throwaway clone and diffing only its `game` fields. `scripts/scripted_shop.py:124-136` instead copies the **actual candidate**, calls either `add_to_deck` or `remove_from_deck` against the caller's scratch state, and returns its hand size/probabilities. Its API handles sales as well as buys. Rust `crates/jackdaw-core/src/debug.rs:125-150` creates a new default joker, including edition polling, before applying its passive (:152-155). A fresh Turtle Bean need not have the current candidate's decayed `ability.extra.h_size`; Rust's real add/remove paths read that field (`cards.rs:120,187`), and Oops uses multiplication/division (:122,188), not a universally interchangeable fresh-card additive delta. The snapshot does put hand size and probabilities in `game` (`docs/snapshot-schema.md:67-78`; `snapshot.rs:865-866`); that part of the plan is correct. The remaining problem is reproducing the actual candidate transformation rather than a fresh default joker addition.

   **Exact change:** retain `_passives(raw, actual_card, add)` semantics explicitly, including candidate removals, actual ability/edition/debuff/added-to-deck state, and the legacy scratch fallback behavior unless a specific rule fix justifies a change. Define the snapshot fields for hand size/probabilities and apply transformations against the correct caller baseline, without double-applying live passives. Prefer carrying the already computed `Valuation._view` hand-size/probability inputs onto the board; otherwise inject the actual candidate dict before invoking the relevant operation. Add buying/selling Oops with another Oops present, a decayed Turtle Bean, and Negative/debuffed candidate fixtures. Compare returned hand size/probabilities and sampled-hand sizes before comparing scores. No live RNG/deck mutation may escape the throwaway calculation.

## Answers to questions 1-5

### 0. Disposition of every round-1 objection

“Resolved” here means resolved **as a plan requirement**, not that unbuilt implementation has already passed.

| Round-1 item | Round-2 disposition | Reason |
|---|---|---|
| Sol 1 — full scope | **RESOLVED** | Inventory, all arms, C3, readouts and encoder rows restored (plan:74-89). |
| Sol 2 — exact bounds | **PARTLY** | Exact route and comparison gate added; Lucky residual still bypasses it (objection 2). |
| Sol 3 — per-hand RNG | **RESOLVED** | Copy/NOPEEK separation, hash/seed/empty streams, schedule and live-RNG invariance specified (:161-172). Sequence has its separate unresolved contract (objection 4). |
| Sol 4 — complete shop boards | **PARTLY** | `from_dict`, phase, card dicts and unique ids fixed; passive route incomplete (objection 5). |
| Sol 5 — tallies/caller context | **NOT RESOLVED** | Residual exceptions and changing per-node scoring context (objections 2-3). |
| Sol 6 — preview compatibility | **RESOLVED** | Hook/Bell, Tooth, counters, masked combo scores and plain evaluator are explicit gated requirements (:214-226); future audit still must pass. |
| Sol 7 — hidden rows/encoder | **PARTLY** | Scatter and hidden-case coverage fixed; upstream encoder changes still broadly exempt (objection 1). |
| Sol 8 — parity contract | **PARTLY** | Coverage/converter/rewards/labels strengthened substantially; acceptance exceptions remain (objections 1-2), sequence intermediate coverage missing (4). |
| Sol 9 — tables/budget | **PARTLY** | 21/22 prefilter and Aura cases fixed; sampler identity still waived (1). |
| Sol 10 — stages/provenance | **RESOLVED** | Frozen checkout, activation separation, namespace/manifests, unknown-provenance failure, enforced hashes and architecture gates added. |
| Sol 11 — council/owner boundary | **RESOLVED** | Three rounds, full scope and only two real owner choices retained. |
| Opus 1 — bounds | **PARTLY** | Proposed route adopted, but certain-Lucky residual is not authorized (2). |
| Opus 2 — NOPEEK | **RESOLVED** | Seed/hash/empty streams, per-hand schedule and bit-equal `best` arrays are specified. |
| Opus 3 — trajectory pairing | **RESOLVED** | Same-opening correction, trajectory walks and paired by-seed reporting added. Pairing does not require identical later games. |
| Opus 4 — shop boards | **PARTLY** | Phase/counters/ids/actual dicts fixed; passive calculation still needs correction (5). |
| Opus 5 — tally/Hiker | **PARTLY** | Full card dict fallback and expanded reader list adopted; listing a residual cannot satisfy the owner's rule (2-3). I disagree with round 1's proposed residual exemption. |
| Opus 6a — rebuild rows | **RESOLVED** | Dropping rows removed. |
| Opus 6b — encoder differences | **PARTLY** | Classification now gated, but source attribution alone cannot authorize a non-rule change (1). I disagree with treating all upstream encoder differences as unavoidable. |
| Opus 6c — Bell/Psychic | **RESOLVED** | Bell flags cleared for hypothetical scoring; Psychic/Eye/Mouth zero behavior verified in cited probes, retained as gates. |
| Opus 7a/b/c — process/seeds/hash | **RESOLVED** | Three rounds, non-panel regeneration, enforced URL hash fragments. |

Section 13's “18/18 accepted” accurately describes author intent, not resolution: several replacement clauses preserve the same exception under a different name.

### 1. Faithful one-to-one behavior and allowed differences

Not yet. The remaining extra changes are sampler subsets/order, arbitrary upstream encoder formulas, possible Lucky bounds/tally/sequence residuals, recursive scoring-context changes, and incomplete candidate passive reproduction (objections 1-5). None is justified merely by naming it. Stock 0.2.3 may require compatibility code beyond the public snapshot route for some cases; that dependency blocks the feature until solved rather than expanding permission.

The former sampled-bounds interim, scope cuts, per-board random-roll correlation and zeroed refused previews are removed. Good. Types 21/22 pre-enumeration removal is a compatibility restriction because the old wrapper offered neither route; prove old routes/budget preservation. Aura targeting is authorized, including necessary table expansion. Rust game-rule corrections remain authorized **individually**, with a reproducer and source evidence. The free-move cap and refusal truncation require reachability tests and exact old termination behavior if reachable; “not reached in these walks” alone does not prove a general equivalence.

### 2. Hypothetical route, hidden information and parity

`from_dict` with actual card/joker dictionaries is the correct general route. Exact independent RNG reseeding is structurally sound, conditional on the stipulated key/sequence audit and per-hand equality. Copy mode intentionally retains its historical future-roll information; do not silently make legacy features honest. Hidden-card scatter now preserves original rows and index mapping, with appropriate rare-case gates.

Deck/tally/caller and sequence fidelity are not settled (objections 2-4). The bounds board-edit demonstrations establish useful cases, not universal bounds. The new T/A/B/C design is strong in principle: matched trajectories, transferred states, independently constructed boards and in-play checks complement one another. It becomes an acceptance proof only when all non-rule residuals fail closed and intermediate caller/sequence contracts are checked. The premise “no seed plays the same game” is corrected: same openings and valid pairing do not guarantee identical later trajectories.

Refinement: plan:171-172 should test that live stream values were **not copied**, not demand that an independently generated value can never happen to equal a live one. Empty reseeded inputs, provenance/source audit, controlled live-RNG perturbations and expected independent sequences establish this without a false equality prohibition.

### 3. Environment layer

The composition adapter is the correct way to force the Python-table seam. `MAX_ACTIONS` plus `_MASK_TABLE`, `game_state().won`/done, state-cache invalidation, idle masks, rewards/terminal branches, prebudget filtering and Aura gates are appropriate. Objection 1 remains essential for retained action identity. Preserve the existing unfiltered Bell table patch in `scripts/balatro_wrappers.py:108-121` explicitly.

The Aura override needs a concrete insertion seam: the base `_enumerate_actions` builds its own local `actions`, calls `game._g.consumable_target_info`, then subsamples (`gymnasium_wrapper.py:515,550-569`). Merely expanding an external list and “then call[ing] base enumeration” (plan:238-240) cannot modify that local list. Use a compatible target-info interception or copied compatibility enumeration that expands before **both** relevant budgets; the Stage 1 table/cap gates must demonstrate it. This is an implementation clarification, not a sixth independent blocker beyond table compatibility.

### 4. Stages, chain, version reporting, installation and follow-ons

Isolation, gate sequencing, provenance, overwrite refusal, old artefact immutability and two-machine hashed-wheel installs are substantially corrected. Stage 0 may prototype scoring/greedy paths to measure feasibility, but its report must identify those as prototypes rather than imply later stack gates are already passed. Main activation must wait for every required path, including C2/C2s/D2 and C3; no residual may be promoted into an allowed difference during implementation.

Paired scripted-player reporting with divergence depth and win-rate/blind intervals is appropriate; pairing remains mathematically valid after engines diverge. Do not attribute changes to a rule fix without transferred-state evidence. Keep original checkpoint engine provenance (including older Python pins), rather than labeling everything 42404f6. Namespaced retraining with per-recipe preregistration is sound; legacy-network loading restrictions are a conservative process choice, not evidence that all weights technically cannot load.

Aura is core; Spectral v1 remains follow-on. Existing Aura filing authority stands. New upstream issues/PRs require the remaining owner decision. The instruction “filed when both reviewers agree” should mean the contribution itself has passed the required review, not merely that this plan has passed. No issue is needed to authorize local compatibility work within the port's scope.

### 5. Each of the original six decisions: owner versus council

1. **Timing/shop03:** council settles continuation of the already authorized Python campaign; the port can overlap within its resource limits. Cancelling shop03 would need the owner.
2. **Hypothetical-state route:** council settles the exact compatible design, with dependencies and fail-closed gates above. If no faithful route is possible, changing the owner's fidelity rule goes to the owner; a listed discrepancy does not settle it.
3. **Bounds interim:** council rejects the interim and requires exact bounds. No owner decision needed unless proposing an explicit relaxation after demonstrating a blocker.
4. **Retrain scope:** **owner still needed**, now v2 decision 1. Recommend B first with a dated backlog; code parity does not depend on this answer. Do not launch the dependent retrain chain before scope and each campaign's required process are settled.
5. **Cuts/naming:** council settles **port everything** and versioned names. C2/C2s/D2 and C3 are not new cut questions; the coordinator has settled the default. Any request to drop them would be an explicit owner-rule change.
6. **Upstream:** Aura already authorized, subject to contribution review. **Owner still needed** for new filings, now v2 decision 2. Recommend no additional filing now; prepare measured proposals and request filing authority later. These optional filings do not block exact local implementation.

## What you verified

- Read the round-2 brief, both complete round-1 reviews, v2 (including every section-13 response), the facts, earlier Rust-port decision, campaign log and current handoff. Checked the coordinator probe code and recorded claims; I did not remeasure their timings or treat small examples as general proof.
- Read project `pure_score.py` (RNG/bounds/frozen view and complete BoardSequence), `scripted_shop.py` (candidate passives, composition, view, serial/pool evaluation and sequences), `honest_view.py`, `discard_menu.py`, `baselines.py` and `balatro_wrappers.py` at the cited lines. Inspected requirements and working-tree status.
- Read-only upstream source commands used `git -C /home/lostcase/personal_projects/jackdaw-balatro show upstream/dev:<path>` for `jackdaw/env/gymnasium_wrapper.py`, `crates/jackdaw-core/src/{debug,cards,flow,snapshot}.rs`, `docs/snapshot-schema.md`, and `joker/batch_b.rs`, `joker/batch_c.rs`; used `git grep` for probability readers/Lucky and action flow. Read the old sampler with `git show 42404f6:jackdaw/env/gymnasium_wrapper.py`. The cited source supports the concrete contradictions; no external web lookup was needed.
- Ran `uptime` before considering diagnostics; load was low at that check. **No runtime game diagnostic, benchmark, training, panel, pilot, reevaluation or recorded-shop job was run.** No panel/pilot game seed was used. No upstream checkout modification, commit or filing. Only this review output was written.
