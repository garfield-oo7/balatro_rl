VERDICT: DISAGREE

I accept guarded public hand order. The plan still needs a sampler that can complete a feasible assignment, a public input contract for the plain path, a terminal rule for empty hypothetical hands, and a prefix check that includes the shops before the F fight.

## Round 1 blocking items

| Item | Status | Round 2 check |
|---|---|---|
| B1. Anonymous pool through scoring | NOT RESOLVED | The hidden path now assigns M, hand and deck explicitly, preserves the draw count and uses synthetic ids. The new plain path reopens the raw-snapshot route and conflicts with that contract. See R2-B2. |
| B2. The Mark and history | NOT RESOLVED | The Mark history guard resolves the original defect. The instruction to decline hand order was superseded by the merge with Opus B4. I accept that change in scope once R2-B1 is fixed. |
| B3. Executable action and continuation | RESOLVED | Steps 2–5 use exact legal table entries, value each entry on the same eight samples, and freeze ties, shortcuts and draw streams. The merged continuation has an uncovered terminal case. See R2-B3. |
| B4. Prefix and archives | RESOLVED | The original step cut, retention updates, no-change exclusions, source-arm archive pins and counts are present. The retained previous-ante cut misses same-ante shop records. See R2-B4. |
| B5. Admission and list finalization | RESOLVED | Section 10 binds Stage A to smoke, Stage B to sizing and per-chunk control receipts, and the panel to HELPS. It covers empty lists, worker admission and compressed read-back. |
| B6. Cost and validity | RESOLVED | One S5 formula, a deal-clustered Δ1 interval, a diagnostic-only boss list, independent progression checks and a complete-stage deadline are frozen. |

Opus B1's area-preserving assignment survives the merge on the hidden path. The synthetic ids also satisfy the stricter Sol invariance check. Opus B2's streams are explicit after the two root-draw and continuation streams were separated. Opus B3's fallback can be retired after R2-B1. Opus B4's use of public rank order is accepted with the replacement below.

## Blocking items

### R2-B1. A feasible deal can fail the sampler

Adjacent runs can share an endpoint. In a Wheel hand with down A♠, up K♠, down K♠ and up Q♠, let the only pool keys at or above Q♠ be A♠ and K♠. The first run can take either key. The second can take only K♠. Drawing K♠ first makes a valid deal raise under §3.3. The counterexample is compatible with the engine's equal-key tie breakers. The near-perfect synthetic completion rate from Opus r1 gives insufficient coverage for a stage that fails on one unfinished game.

A second failure comes from DNA. It appends a copy to the hand after a play. With the hand full after the copy or the draw pile empty, the redraw can queue zero sorting draws. The rank sort mode still says rank. A high copy appended past lower hidden cards can give the final run an impossible lower bound. Lua appends the copy too. [DNA in jackdaw](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/joker/batch_d.rs:333), [sorting draw condition](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/flow.rs:152), [hand append](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/area.rs:865)

Keep the public key definition in §3.3. Replace its order guard and run sampling instructions with this text and cross-reference it from §3.4 step 1.

> The order guard requires rank sort and no consumable use during this blind. Drop it through blind end after any PlayHand with DNA in the pre-action joker list, including when a copier could trigger DNA. Track this from public actions and joker keys. Keep The Mark's history guard separate.
>
> Form maximal hidden runs bounded by adjacent visible keys or the hand's ends. Both bounds are inclusive. Apply The Mark's rank constraint to hand and M places when active. Fill runs top to bottom, then M, one member at a time. At each pick, enumerate the remaining pool members in canonical order. Keep the members that fit the current place and whose removal leaves a complete matching of the remaining constrained places to the remaining pool. Select uniformly among those members using sample s's assignment stream. Members with equal public keys retain their multiplicity. Sort the completed run by descending rank-sort key, then ascending public key on ties. With order off, visit unknown hand slots in slot order. Unconstrained places accept any key. Raise only if the public constraints admit no complete assignment. The unused members form D_s in public-key order.
>
> H5 includes two runs that compete for one endpoint key, an actually infeasible input, and an unsorted DNA insertion with zero sorting draws. Across all fixture sample streams the feasible hand must complete, and the DNA insertion must drop only the order guard.

### R2-B2. The plain path needs the same public input boundary

Section 3.1 says to use the same live snapshot and bypass only gate F. In LH v2, `player_view_v2` keeps real sort ids and raw discard order. Its stable deck sort also keeps real order within equal public keys. This cannot satisfy §§3.2, 3.6 and H1–H2 as written. Section 3.5 also assigns all F decisions a preview seed that differs from the plain path's stated seed. Section 3.1 promises per-game draw-counter equality while forbidding F calls to the diagnostic that populates those counters. [LH v2 snapshot](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:253), [LH v2 streams](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:382), [draw diagnostic](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:473)

Replace the plain-path bullet in §3.1 and qualify §§3.5–3.6 and T1 as follows.

> When no hand card is face down and M is empty after any disable reset, use the plain path. Construct a canonical public snapshot first. Preserve visible hand slots and the revealed play area, fill the deck from Π in public-key order, and reconstruct known out-of-draw cards in canonical order. Use synthetic ids for the reconstructed deck and out-of-draw multiset and keep them consistent throughout this decision. The plain path uses LH v2's root, shortcut, options and `pick_discard` procedure on this snapshot, with the empty-hand terminal rule below. It uses `default_rng([LH_SEED, k])` and `seed_base(LH_SEED, k)`. It uses the LH v2 swap model on the canonical snapshot, including its descendant deck-count convention. The exact simulated removal and draw counts of §3.6 apply to the hidden path. Both paths use the independent dict score route and pass H1–H2 for their chosen board model. The three sample streams and `seed_base(LH_SEED + 29, k)` apply to the hidden path only.
>
> No F path calls `_check_draws`. T1 compares LH v2 and LHF's actions, k, logs and draw diagnostics on common non-F decisions. Compare entire draw counters on a game with no F decisions. In a game that routes F decisions, apply the three draw-counter exclusions in §5. Compare the plain-path choice with LH v2's procedure on the same canonical fixture and run H1 with deck order and opaque ids varied on the plain path.

### R2-B3. Define an empty hypothetical hand

With an exhausted sample deck, a legal play can use every remaining card, leave positive need and leave another hand in the counter. The live mask cannot rule out this simulated state. LH v2's continuation scores before testing terminal state, and its greedy loop can also reach an empty hand. The no-Stone helper returns an empty combo list. `honest_best_play` indexes its first element. This turns a losing candidate into a crash. [Continuation](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:289), [combo delegation](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/public_view.py:193), [scorer](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:123)

Add to §3.4 step 5 and reference it from the plain path.

> Before scoring any F continuation node or greedy playout iteration, return 1 if need is met. With positive need, return 0 if the hand is empty or if no hands remain. Such a node consumes no scorer seed. Test a legal all-slot root play with an exhausted draw pile and another hand left, and a later greedy play that exhausts its hand.

### R2-B4. Include the current ante in the pre-F evidence

Section 5 stops the shop and hand-event check at the previous ante. Shop records use the current ante and include shops before its Boss. For example, copy 2 deal 966000 has an Ante 6 shop Reroll and enters its first F fight in Ante 6. The written gate drops that shop. The old hand-event schema has ante and boss fields and lacks step. I counted 97 raw hand events in the 964 played reference archive and 165 across the two raw 966 arms. The raw archive needs an explicit comparison rule. [Shop event ante](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_scripted_shop.py:1274), [HandEventWrapper](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_shop_panel.py:92), [Ante advance](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/round.rs:72)

Replace the shop/hand-event and first-F sentences in §5.

> Compare ordered shop and pack events through the divergence Boss's ante inclusive. Under the progression gate these shops precede the Boss, and its cash-out shop belongs to the next ante. For new Round 29 games record a pre-action step on hand events in both arms, using the same engine-step count as LH. In Stage B compare hand events with step < S*. For smoke and Stage A compare the complete archived hand-event prefix through Boss entry using earlier antes and the same ante's non-Boss records. For the divergence Boss itself compare treatment hand events with step < S* against the same-length leading sequence of archived Boss hand events. Strip the new step field for archive comparisons. Report the archive check as an ordered partial check for that Boss, since the old rows lack step. For no-change games compare the entire stream under the same schema normalization.
>
> Require a matched first-F entry on both arms before computing Δ1. Compare entry fields and the shop and hand-event prefix through that entry even if S* is in a later blind. Test an Ante 6 shop mismatch before an Ante 6 F Boss, a Boss hand event before S*, and one after S* in a fresh control.

## Should-fix

- Keep the Round 27 RR and blind accounting, and adapt the treatment's LH scope check. The existing `lh_scope_failures` rejects every face-down decision. Exclude `lhf_aside` rows from scored-row counts, reconcile the remaining rows to `lh_decisions`, `lh_replaced` and `lh_changed`, and check the F counts against the live assertions. [Round 27 gate wiring](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/round27_check.py:413), [LH scope check](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/shop20_check.py:223)
- Specify treatment minus control for Δ1. Use the per-game checkpoint `seconds` for c, t and u, while retaining the prescribed 1.42 pipeline factor. A merged job's elapsed seconds divided by row count estimates a different quantity. [Worker timer](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_shop_panel.py:396), [Data timing definition](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/notes/decisions/rust_port/round29/facts/data_facts.py:731)
- Remove the shop25-era fill pins from the smoke's comparison path if its list and skip provenance can be proved from the pinned Round 27 list and source records. The selected smoke references are all played RR78 games. Keep the Stage A fill checks.
- Exercise the panel receipt on both launch and `--record-from` export. Use a nonempty smoke list with an empty copy entry or a fixture for that list path. Compare pair multiplicity as well as membership at finalization.

## Council questions

- **Q2. Accept public hand order.** Vanilla sorts on the true rank key, and its slots are visible. Jackdaw preserves that channel. R2-B1 covers the runtime and test objection. A full matching check and a DNA fixture buy more assurance here than a larger random feasibility test.
- **Q6. Accept the three hidden-path streams.** Each candidate reuses the root draw prefix and starts the same continuation stream for its sample. The merged assignment needs the feasibility rule. The plain procedure can stay after its public input, seed exception, board model and terminal rule are explicit.
- **Q7. Accept the public Mark guard and fail-closed rule.** Checking Pareidolia history covers already-hidden non-faces after a sale. The consumable history covers jackdaw's retained facing after a change. Fail closed on infeasibility of the public constraints, with the order guard and assignment fixed as above.

## What I verified

- Read both r1 notes and DRAFT r2 at `780c54a8f`. Checked the source paths for routing, board replacement, exact-action logging, archive equality, receipts and list finalization. Read the vanilla Lua directly from the executable ZIP without extracting it. Its SHA-256 starts `0d75fe164acc`. Checked vanilla `cardarea.lua:577–580`, `card.lua:950–969, 3501–3509` and `functions/common_events.lua:418–420`, and the matching jackdaw sort, flip and DNA code.
- The Prove It Works skill led me to enumerate the endpoint example and evaluate the actual `structural_combos` function on an empty hand. A single-process stdlib check at nice 19 found one complete endpoint assignment and an empty combo list on the no-card input.
- A read-only CSV pass reproduced 226 / 231 / 240 Stage A eligible pairs and 129 / 141 / 117 eligible control fills. It found 560 ineligible 15+ pairs and 51 Stage B hash hits when applied to these sources.
- A checkpoint pass reproduced the 1,178 played smoke-source pairs, including 30 Round 27 skip checks and 13 LHF-ineligible candidates within those skip checks. The initial ranked 20 contain all four F boss keys. This establishes blind coverage in the reference records. Scored hidden decisions and M coverage still require the smoke.
- The archive checks above were single-process stdlib at nice 19. No games ran. Only this note was written.
