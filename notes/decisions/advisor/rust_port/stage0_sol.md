# Stage 0 round 1 review — GPT-6.1-Sol

## Verdict

**OBJECT.** Two blocking objections remain. All ten numbered items have results, and the measured routes are substantial evidence, but the frozen plan requires the frozen-context routes on **every caller**, including `BoardSequence`. Its missing reader fixtures and explicitly absent destruction route cannot be converted into Stage 3 obligations without changing that gate. The C3 report also needs a supported-domain conclusion rather than treating an already identified exactness limitation solely as a predicted later question.

I accept compatibility edit **(e)**. None of this review certifies a later implementation gate or asks for training, panels, upstream changes, or speed improvements.

Paths below are relative to the repository unless absolute. `plan` means `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`; `S` means `notes/decisions/rust_port/stage0/`.

## Objections

1. **BLOCKING — `BoardSequence` does not complete Stage 0 (iv)/(x).**

   Evidence: plan:157 explicitly requires full-deck readers separately and together on every sampled-hand caller, including `BoardSequence`; plan:228-249 and :279-315 bind the frozen-context and sequence contracts. The complete fixture inventory at `S/x/seq_py.py:58-72` has no Blue Joker, Steel Joker, Stone Joker, Erosion or Driver’s License board. `S/x/report.md:105-110` acknowledges untested changing tallies, final-play shattered-9 payout, and **no route** for destruction by a joker. `S/x/rust_board_sequence.py:190` asserts that a missing card must be Glass. The candidate correction is therefore neither measured for this caller nor implemented for all destruction classes. The unconditional “every spec item 1-8: yes” at stage0.md:43 is too broad.

   Exact change requested: add small Stage 0 prototypes for each required full-deck reader and a combined board through multiple hands and a round end; include enhancement/rank changes that distinguish frozen counts from the carried pool. Demonstrate a route for non-Glass destruction and the final-play shattered-9/Cloud 9 case, comparing post-play mutations and payout as well as totals. Each unsupported case must instead be an explicit **current Stage 0 owner question** with a reproducer, count and options; “untested, revisit at Stage 3” does not satisfy this spike’s exact-route gate. No full Stage 3 suite is requested here.

2. **BLOCKING — close the C3 route’s domain, or raise its unresolved case at this gate.**

   Evidence: `S/deckvalue/report.md:17-22, 175-178, 198-205` distinguishes board equality at counts 0-3 from arithmetic failures at larger counts, explicitly says the latter were not tested on boards, and claims a maximum hand size of 14. But frozen `scripts/scripted_shop.py` sets `Valuation.max_size = min(len(cards), raw.hand_size + 6)`; frozen `scripts/deck_value.py` clamps its size to that value, not a global 14. Thus the report supplies neither a global 14-card invariant nor a board-level counterexample for its large-count failures. An infeasible C3 board with `rc = pc + 1` requires a hand containing those `pc + 1` cards: Stone 18 requires at least 19, Steel 37 at least 38. The arithmetic failures alone do not establish reachable C3 failures on smaller hands. Conversely, “0 in 1,024 valuations” with **neither reader ever held** (`report.md:182-190`) cannot close the supported domain. stage0.md:228 postpones this as merely predicted even though the spike itself identified the limitation.

   Exact change requested: state and justify the supported hand-size/count domain. If the route is exact throughout it, extend the prototype across its feasible count pairs and remove the misleading large-count owner-question claim for excluded states. Otherwise construct the first supported board with unequal final totals after the parameter route, record its count/reproducer, and raise the owner question **now**: extend local compatibility (recommended first), explicitly authorise the changed valuation, or explicitly exclude that case. Preserve Death copying Stone in the case list. Also justify or test the Driver’s License threshold claim if supported hands can reach 16. Do not admit changed C3 semantics through a rarity argument.

3. **REFINEMENT — turn the bounds caveats into an explicit production obligation.**

   Evidence: `S/i/bounds_rs.py:30-38, 61-68` searches a stream prefix of only 12 Lucky-money rolls; the report’s low-route odds remain finite and stage0.md’s bounds section acknowledges the exactly-zero-roll exception. Retriggering can require more than 12 rolls. “Stage 2 can assert none is 0.0” must mean inspect the actual relevant rolls and fail closed, never accept a near-impossible activation or return an approximate bound.

   Requested change before Stage 2 passes: count/bound the required draws per board and combo, search a sufficiently long prefix, verify it on Rust’s actual draws, and add the exactly-zero and retrigger cases to the coverage list. Preserve seed-only provenance for independent/sequence boards. Add the stated missing two-Oops/Lucky (`normal = 4`) fixture. The existing finite prototype measurements are useful Stage 0 evidence; they are not a universal bounds implementation.

4. **REFINEMENT — distinguish documented rule-fix candidates from individually admitted fixes.**

   Evidence: `S/conv_classes/repro.py:17-35` supplies concrete cases for G09/G182, G39, G38, G41, G50, G205 and G57. It has no G12 or G40 case; `S/conv_classes/report.md:52-55` explicitly says neither behavioural G12 example occurred in the walks. `S/field_audit.md` A4 calls G40 a rule difference without the complete Rust/Python source-line and behavioural-reproducer row requested by this brief. The G182 note also acknowledges that upstream’s `pairs` order would benefit from live confirmation.

   Requested change: complete the G12/G40 evidence rows and minimal transferred-state reproducers before admitting them at any parity gate; retain candidate status until then. G40’s relevant release code is `crates/jackdaw-core/src/select.rs:53` onward; Python’s Orbital draw is `engine/tags.py:231-234`. Keep convention mappings and converter gaps out of the allowed-difference list. In particular L, A/M/F history and sort-id handling are project compatibility work, not blanket rule-fix exemptions.

5. **REFINEMENT — reconcile the report’s summary with its measured scope and costs.**

   Evidence: stage0.md:25 retains the superseded C2 estimate of 6.4 seconds while its (ix) narrative replaces it with about 30 seconds per visit for the prototype. stage0.md:35 still calls the Lucky shop combo open; :197 still says the C3 route has not been prototyped. The C3 summary’s 134,892 figure counts feasible boards separately from the additional 96 infeasible-board combos corrected by the joker-parameter route (`S/deckvalue/out/batch.txt`).

   Requested change: update those summaries, separate feasible-pad and corrected-infeasible counts, and qualify “every Tarot,” “every Oops level” and “every spec item” by the actual exercised coverage. Preserve the later-stage obligations and measured/estimated distinction. Speed itself is not a blocker.

## Answers to questions 1-5

### 1. Gate

**Not yet.** All (i)-(x) are represented. The bounds, NOPEEK, passives, stage-1 pad, swap/discard, refill eligibility, action-table prototype, narrow divergence measurement, terminal flag and cost work provide a credible route for the classes actually exercised. Items (iv)/(x) still have the mandatory caller/reader and destruction holes in objection 1. C3 needs the domain resolution in objection 2. A predicted future question is not a substitute for identifying a route-less case at the current spike gate. Stage 0 remains a prototype gate; it need not reproduce every later-stage fixture.

### 2. Rule fixes

Bull/Bootstraps `dollar_buffer`, G22, G203 and G206 are correctly identified engine differences. I checked the release Rust code and corresponding Python code for Bull/Bootstraps, G22 and round-eval legality. The Gold-seal/Lucky/Matador gates support the named buffer exception, not an arbitrary project-side score correction. The bounds gate deliberately overwrites the reported dollars field when suppressing Lucky money (`bounds_rs.py:84`); that is a **total-only switched-effect control**, not evidence that the suppressed board preserves high-bound dollars. This matches the plan’s switched-effect total gate and must remain labelled that way.

The transfer-step table is appropriately a candidate inventory: G09/G182, G38, G39, G41, G50, G57 and G205 have both-engine repro commands and source citations. I have not independently executed all of them or established vanilla correctness for every candidate. G12/G40 need the completion in objection 4. No listed converter mapping becomes a game-rule exception merely because the engines represent timing differently. Frozen-count C3/sequence discrepancies are project compatibility problems; they are not named Rust rule fixes.

### 3. Compatibility edit (e)

**Accept (e).** Keep Python’s no-sell legality at round eval, while retaining its consumable-use actions. The measured sells-off result removes that table class; it is the same kind of compatibility work as idle edit (b). G203 can remain recorded as a genuine engine correction whose extra actions this policy interface suppresses. Admitting shifted consumable indices is unnecessary and would expand the approved behavioural differences. This acceptance does not waive Stage 1’s execution, mask or terminal tests.

### 4. Routes

The inspected implementations support seed-only `NOPEEK`/`SEQ` construction, live-copy RNG for swap boards, pad/swap conservation, caller-specific counters, Hook/Bell/Tooth edits, per-joker odds and the Lucky-money stream route on tested fixtures. Enhanced C3 pads are supported by their negative control and comparisons. Accept the conservative refill class rule: default per-card fields, deterministic scoring, no full-deck reader; outside it use per-hand import. Incidental equality on a random fixture does not enlarge that class.

The sequence undo list is well sourced for the paths exercised, but is incomplete as a route proof for the omissions in objection 1. In particular restoring a destroyed card after the final payout cannot retroactively repair Cloud 9’s payout. Converter classes A/M/F justify tape history; do not advertise a stateless converter for those cases. Carry the relevant historical values and rank identities consistently. None of this authorises approximate floats or live RNG leakage.

### 5. Open items

**Stage 0 blockers:** objection 1’s mandatory sequence reader coverage, changed tallies and route-less destruction; final-play shattered-9 payout needs its proposed route demonstrated or a current question. C3’s unresolved supported-domain conclusion is objection 2.

**Acceptable later obligations:** the narrow no-shop scope of (vii) satisfies its specified 30-seed prototype measurement; Stage 3 T must cover shopping. Stage 1’s listed Aura execution, cache, refusal/cap, terminal, sticker and pack cases remain Stage 1 requirements. Two-Oops/Lucky and robust draw-prefix/zero-roll handling remain explicit Stage 2 obligations. Satellite, an actual Cavendish extinction, DNA creation and G22’s sequence interaction can remain targeted Stage 3 tests, provided every resulting mismatch is rebuilt, individually admitted as a proven rule fix, or blocks that gate. This is not permission to silently carry Rust-only created cards or streams. Strength is not a spontaneous sequence-play effect: identify the actual rank-changing handler/fixture rather than counting a named Tarot as sequence coverage.

## What you verified

- Read the round-1 brief, frozen plan, freeze reviews and pertinent council history, stage report, field audit, converter-class report, all item reports/results, campaign decision log, walk regeneration instructions, and C3 report/code/output.
- Inspected `convert`-route documentation, `board.py`, bounds edits, C3 builder/float search, sequence fixture inventory, sequence carry/destruction/round-end implementation, and frozen Python `DeckValuation`, `Valuation`, `HandPool` and `BoardSequence` contracts.
- Verified the frozen plan SHA-256 is exactly `3ea36fa83ae548e356ce27417a3aac98728abca723123f73f5d264307504d1be`.
- Read release `v0.2.3` source using read-only `git show`: derived card tallies, buffered dollars, G22 and phase legality; checked corresponding 42404f6 Python functions. Used the release tag rather than assuming the nearby source checkout version.
- Independently reran only the tiny offline `float_check.py` with `python3 -B -I`, on CPU 6. It reproduces the reported diagonal misses and neighbour-search results; it does not establish board-level mismatches or reachability. Spot-checked the saved C3 batch totals and other cited outputs. Did not rerun the large parity batches or claim independent reproduction of all headline counts.
- Checked uptime before diagnostics (load about 1.1). Every shell/read/diagnostic command was pinned with `taskset -c 6`. No training, evaluation panel, pilot, prohibited game seeds, upstream writes, commits or delegation. Only this requested output file was written. This is the independent GPT-6.1-Sol reviewer’s verdict; no additional advisor was consulted.
