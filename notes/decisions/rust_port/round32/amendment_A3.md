# Round 32 amendment A3 v3 DRAFT (25 Nov 2026): reconstruction and the replay gate

**Status.** Draft for council round 3 (the last) (Sol + Opus), at most 3 rounds. Each seat answers per item: AGREE, or a
verbatim replacement text. After round 3 the more conservative text is applied and logged. Nothing in Phase 2 build
stage 1 that depends on these items is briefed before A3 freezes.

**Source.** The Phase 2 build facts note `round32/facts/phase2_build_facts.md` (sections 8, 9 and 11; probes in
`facts/phase2/`) found points where plan v4 (sha256 3945a7c1...) section 6.1 and the replay gate of 6.2 leave a
choice open that could change a score, a scorable set or the gate. A3 covers the reconstruction map and the replay
gate (build stage 1). Amendment A4 covers the arms, P32 and the statuses (stage 2).

**History.** v1 (commit 9a2e04178) was the coordinator's draft. Round 1: Sol DISAGREE on items 1-6 and the
disclosure (`advisor/round32_A3A4_sol_r1.md`); Opus DISAGREE on items 1-6 and the disclosure
(`advisor/round32_A3A4_opus_r1.md`). v2 uses seat text only. Each item names its source. Where one seat's text
already covers the other's point, it is used verbatim. Where each seat adds a point the other lacks, the two texts are
joined sentence by sentence, with the joins named. Where they conflict, the more conservative text is taken and the
conflict is named.

**v3** (round 2: `advisor/round32_A3A4_sol_r2.md`, `advisor/round32_A3A4_opus_r2.md`). Sol DISAGREE on items 3 and 4, AGREE on the rest; Opus DISAGREE on items 1 and 5, AGREE on the rest. v3 takes each replacing seat's round 2 text verbatim for items 1, 3, 4 and 5 (each was agreed by the other seat in its v2 form, and each replacement only narrows or clarifies it). Items 2, 6 and the disclosure are agreed by both seats and unchanged.

**Pre-declared before the gate runs.** These readings are frozen before the adapter is run on any of the 49 Check 2
evaluations from a reconstructed state. If either check misses, plan 6.2's branch applies ("control lacks RR78"); no
reading in A3 or in the map is revised after the gate has run.

The texts below replace or extend the named plan clauses. Everything else in the plan, A1 v2 and A2 v4 stands.

## 1. Game-level parameters (G1; plan 6.1, "private simulator fields are rebuilt from public state ...")

*Source:* Opus r2 item 1 verbatim (round 2: Sol AGREE on v2 item 1; Opus replaced it to restore the visit facts, name where `most_played_poker_hand` is checked, and bar a second freeze after any checker or replay run).

> The reconstruction map lists the exact reconstruction formula for each game-level parameter used by the
> continuation or by R. It uses the allowlisted public part and fixed defaults. The check list includes
> `game.hand_size`, `joker_slots`, `consumable_slots`, `bankrupt_at`, `interest_amount`, `probabilities_normal`,
> `round`, `hands_played`, `first_shop_buffoon`, `current_round.voucher`, `current_round.reroll_cost_increase`,
> `current_round.most_played_poker_hand` at an anchor where item 6 derives it (the shop immediately after a Boss), and
> the private `round_resets` fields, including hands, discards, blind ante, base reroll cost and temporary overrides.
> Freeze the exact path list with the map. Declared approximations and analysis draws stay subject to their own rules.
>
> Before dispatch, a separate checker applies the same map to every allocated anchor and all 49 Check 2 states. It
> compares the exact fields to the captured snapshot and checks the required source fields and the descriptor's visit
> facts (item 5) for completeness. A missing input, missing checker result, or unequal exact field makes the state
> unscorable with reason "reconstruction gap". Keep the allocated weight in the missing-data bounds. Only the
> dispatcher receives the verdict and reason. The scoring worker reconstructs the state from the public artifact,
> declared descriptor and analysis draw. No hidden value, failed-field direction or magnitude, or repair enters the
> worker. Test scorer invariance against changes to the hidden partition with the dispatched input held fixed. Test
> separately that changing an exact field in the hidden partition produces a rejection in the checker.
>
> Each formula cites the engine rule it follows (file and line) and holds no per-state value. Before the map is frozen
> (item 6), no rebuild is compared with any Phase 1 hidden part beyond what the facts note already disclosed (pooled
> field-level counts, and the smoke game's probes listed in the disclosure). Formulas are developed on the Round 24
> development states only. The checker first runs on a Check 2 state or a selected unit's anchor after the freeze.
> Before the freeze, the tests in this item run only on the Round 24 development states or on synthetic states. What
> item 6 and item 3 freeze (the map, its implementing revision, the checker inputs and the comparison rules) is frozen
> once. None of it is revised after the checker or either replay check has run on any Phase 1 state. A gap the checker
> finds makes the affected states unscorable and is not repaired. Stage 2 code that changes none of these frozen
> objects may still be added.

## 2. Private consumable history (G2; plan 6.1, "... depends on an unreconstructable flag or private history is unscorable")

*Source:* Sol r1 item 2 verbatim. It covers Opus r1 item 2's point (a recorded use of The Fool) and adds R trials and
later Fool uses.

> An anchor holding Fortune Teller or Satellite is unscorable with reason "private history". Within a draw, the same
> reason applies if either arm acquires either joker, or if an R trial evaluates a resulting board holding Fortune
> Teller. Stop that pair and retain its full draw weight as missing. A recorded first decision that attempts to use The
> Fool, including BuyAndUse or a pack pick that uses it, makes the anchor unscorable with the same reason. Apply the
> same rule if either arm needs to test the legality of, select, preview, or execute a use of The Fool later in the
> horizon. Check these conditions before a decision can depend on the fabricated value. For Check 2, an evaluation
> that requires one of these unsupported operations is unscorable under item 3.
>
> Initialize `consumeable_usage` empty and `last_tarot_planet` unset, and let the engine update them during
> simulation. Record this initialization as an approximation. The frozen L_T and L_S selectors remain unchanged.

## 3. Check 2's comparison and unscorable evaluations (G3; plan 6.2 "Replay gate", Check 2)

*Source:* Sol r2 item 3 verbatim (round 2: Opus AGREE on v2; Sol made the first verdict binding even when incomplete, and restated Check 1's initial-hash comparison).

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

## 4. The per-round targets (G7; plan 6.1, "drawn from the analysis seed (suffix `:targets`)")

*Source:* Sol r2 item 4 verbatim (round 2: Opus AGREE on v2, with a note on the word "separate"; Sol's text keeps the uniform Ancient Joker draw and states independent draws with replacement, as the engine does).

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

## 5. State shapes and the visit facts (G8, G9; plan 6.1 "Build gate")

*Source:* Opus r2 item 5 verbatim (round 2: Sol AGREE on v2; Opus scoped "only" to the facts the firing-key join yields, for consistency with A4 item 9).

> Build and test reconstruction for the shop anchor shape used by the frozen roster and replay gate. Before scoring,
> verify the shape of every roster frame anchor without changing any frame, allocation or gate member. A pack opened
> from a shop and a pack opened by a tag fail closed as "unsupported" when supplied as an anchor, and the build gate
> checks both refusals. Packs that open after an arm begins are live engine states. Preserve every unsupported
> anchor's allocated weight and count an unsupported replay evaluation as an incomplete check under item 3.
>
> Join the archived firing key inside the dispatcher or replay checker. Of the facts that join yields, pass the worker
> only the visit ordinal and, when applicable, the recorded RR78 reroll count and next resolved decision; A4 item 9
> lists the full descriptor. These visit facts are subject to item 1's completeness check.
>
> The reroll-cost increase is the public reroll price minus `round_resets.reroll_cost` when no free reroll shows, and
> 0 when a free reroll shows (exact at visit entry: `jd:flow.rs:86-100`, `jd:shop.rs:208-212`). Item 1's checker
> compares it. A state where it does not match is unscorable, reason "reconstruction gap". Phase 1 has 6 such records,
> all mid-visit, after a Chaos the Clown was gained.

## 6. The frozen map (M2, M3, M8; plan 6.1 "a reconstruction map is frozen")

*Source:* Sol r1 item 6 verbatim, with the reference to "A4 item 6" kept. **Conflict:** for
`current_round.most_played_poker_hand`, Opus r1 derives it from the public play counts and lets item 1's checker
compare it where the current ante's boss is The Ox; Sol r1 uses the derivation only where the anchor is the shop
immediately after a Boss and otherwise marks a draw that reaches an active Ox blind unsupported. Sol's is taken as the
more conservative (it never relies on a hidden comparison to admit a value the public part cannot fix). Opus r1's
engine citations for the three other defaults (`jd:tags.rs:155`, `jd:event.rs:313`, `jd:flow.rs:93` and `:166-168`,
`jd:blind.rs:545`) go into the map's rows for those fields.

> Freeze `round32/phase2_map.md` and the implementing revision by SHA-256 or commit identity in the campaign log
> before running either replay check on production fixtures. For each snapshot path name its allowlisted source,
> derivation, fixed default, or analysis draw. Record every intentional approximation and the dependencies that require
> refusal. Use `round32-p2-<bank>:<draw>` with uppercase banks and zero-based draws. Freeze the RNG implementations and
> encodings for `:deck`, `:targets` and `:run`. Use the preview seed in A4 item 6. The fresh run seed and engine RNG
> seed match.
>
> Assign consecutive canonical sort ids before permuting the deck. Use the displayed order within jokers, consumables,
> shop jokers, shop boosters, shop vouchers, pack cards and hand, in that area order. Then assign ids for deck and
> discard in that order, sorting each by canonical public card text with the old sort id removed. Break ties using the
> order of the canonical public artifact. Rebind all populated card references and the recorded action through the
> map. Require exactly one matching identity for each required reference and set the next sort id above all assigned
> ids. Check visible areas, preserved references and legal actions at import. Keep the pre-action deck permutation
> paired between arms.
>
> Derive `game.round` as the next blind's ordinal minus one and set `first_shop_buffoon` true for the roster's late
> shop anchors. Record the defaults for `unused_discards`, `last_hand_played` and `current_round.hands_played`. A
> default never authorizes a continuation whose required effect depends on an unreconstructed value. For
> `current_round.most_played_poker_hand`, use the pinned engine's Boss-end tie rule on the public hand table when the
> anchor is in the shop immediately after a Boss. Otherwise the previous Boss's hand can be unreconstructable. If
> either arm reaches an active Ox blind before an exact value is available, mark its paired draw unsupported with
> reason "private history". A simulated Boss-end update supplies an exact value for later blinds. Keep the plan's
> declared empty raw pool-flag approximation and the public duplicate-prevention reconstruction.

## Disclosure (adds to plan section 12 and the disclosure addendum)

*Source:* Sol r1 disclosure verbatim, with Opus r1's added sentence (on 980607 copy 1 being Check 2's main game)
inserted verbatim after Sol's second sentence.

> The Phase 2 facts child inspected Round 24 shop-exit sidecars as development inputs for the reconstruction map. It
> used the already disclosed smoke of copy 1 of 980607 to re-step fixture helpers and compare public-only and
> reassembled continuations at five shop exits in Antes 4–8. Copy 1 of 980607 is run order 1 and holds 13 of the 20
> replay anchors, so those 5 exits compared derived with hidden values (facts section 11.2) in the Ante 4-8 visits of
> Check 2's main game. The continuations covered blind selection, hand play, CashOut and the next shop. They were
> feasibility probes.
>
> In production Phase 1 it inspected replay fixture names, schemas and counts, and checked evaluation and
> decision-row joins in the six anchor games' records. It inspected row shapes and roster-anchor action types, counted
> pooled field deviations in the public and hidden artifacts, and checked tags, reroll increments and the round
> ordinal. It read the late roster frames and prefix/label inputs to reproduce allocation. It read Phase 1 checkpoint
> timing and workload fields. A grep of the prior Sol result review exposed K13 counts beyond the roster. The facts
> note inventories the sources and probes. The facts child reported no Phase 2 score or candidate-rule effect. The
> probes and reads predate the amendment freeze.
